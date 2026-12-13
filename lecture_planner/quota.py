"""Shared, conservative quota reservations across threads and server subprocesses.

The ledger stores timestamps, model IDs and estimated/observed token counts only.
It is application-local accounting, not Google's project-wide live usage API.
"""
from dataclasses import dataclass
from contextlib import contextmanager
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from pathlib import Path
import math
import hashlib
import os
import sqlite3
import time
import uuid
from .model_catalog import MODEL_LIMITS

MINUTE=60
DAY=86400
MAX_WAIT=65
TOKEN_HEADROOM=.90
DAY_HEADROOM=.90

@dataclass(frozen=True)
class Reservation:
    id:str
    model:str
    estimated_tokens:int

@dataclass(frozen=True)
class Decision:
    reservation:Reservation|None
    wait_seconds:float
    reason:str

def quota_project_key(key):
    # Google quotas are PER PROJECT, not per key. Assume key rotations in this
    # workspace belong to the same project until the owner explicitly labels
    # a different project. Never persist a key or key-derived identifier.
    project=os.getenv("GEMINI_QUOTA_PROJECT","default").strip() or "default"
    return hashlib.sha256(("project:"+project).encode()).hexdigest()

def provider_day_bounds(now):
    """Gemini daily request quota resets at midnight Pacific time (DST aware)."""
    local=datetime.fromtimestamp(now,ZoneInfo("America/Los_Angeles"))
    start=local.replace(hour=0,minute=0,second=0,microsecond=0)
    return start.timestamp(),(start+timedelta(days=1)).timestamp()

def seconds_until_daily_reset(now=None):
    current=time.time() if now is None else now
    return max(0,provider_day_bounds(current)[1]-current)

def effective_limits(model):
    limits=MODEL_LIMITS.get(model)
    if not limits:return None
    rpm,tpm,rpd=limits
    return max(1,rpm-1),int(tpm*TOKEN_HEADROOM),max(1,int(rpd*DAY_HEADROOM))

def estimate_input_tokens(prompt,schema,video_url=None,video_range=None,attachment=None):
    # The live baseline observed ~91 video tokens/second; reserve 120/s plus
    # overhead. Text/schema UTF-8 and attachment estimates include margin.
    text=math.ceil(len(prompt.encode("utf-8"))/2)+math.ceil(len(str(schema.model_json_schema()).encode("utf-8"))/2)+1024
    if video_url:
        text+=math.ceil((max(0,video_range[1]-video_range[0]) if video_range else 1800)*120)+2048
    if attachment:
        mime,data=attachment
        if mime.startswith("image/"):text+=8192
        elif mime=="application/pdf":text+=max(4096,math.ceil(len(data)/45))
        elif mime.startswith(("audio/","video/")):text+=max(8192,math.ceil(len(data)/40))
        else:text+=math.ceil(len(data)/2)
    return max(1,text)

class QuotaLedger:
    def __init__(self,path=None,clock=time.time):
        self.path=Path(path or os.getenv("GEMINI_QUOTA_DB") or Path(__file__).resolve().parents[1]/"runs"/".gemini-quota.sqlite3")
        self.path.parent.mkdir(parents=True,exist_ok=True)
        self.clock=clock
        with self._connect() as db:
            db.execute("CREATE TABLE IF NOT EXISTS requests (id TEXT PRIMARY KEY, project TEXT NOT NULL, model TEXT NOT NULL, at REAL NOT NULL, tokens INTEGER NOT NULL)")
            db.execute("CREATE INDEX IF NOT EXISTS quota_window ON requests(project,model,at)")
            db.execute("CREATE TABLE IF NOT EXISTS cooldowns (project TEXT NOT NULL, model TEXT NOT NULL, until REAL NOT NULL, code INTEGER, PRIMARY KEY(project,model))")
    @contextmanager
    def _connect(self):
        db=sqlite3.connect(self.path,timeout=15)
        try:
            with db:yield db
        finally:db.close()

    def block(self,key,model,seconds,code):
        with self._connect() as db:
            db.execute("""INSERT INTO cooldowns(project,model,until,code) VALUES(?,?,?,?)
                ON CONFLICT(project,model) DO UPDATE SET until=max(cooldowns.until,excluded.until),code=excluded.code""",
                (key,model,self.clock()+seconds,code))
    def _cooldown(self,db,key,model,now):
        row=db.execute("SELECT until,code FROM cooldowns WHERE project=? AND model IN (?, '*') ORDER BY until DESC LIMIT 1",(key,model)).fetchone()
        return (max(0,row[0]-now),row[1]) if row else (0,None)
    def available(self,key,model):
        with self._connect() as db:return self._cooldown(db,key,model,self.clock())[0]<=0
    def reason(self,key,model):
        with self._connect() as db:return self._cooldown(db,key,model,self.clock())[1]

    def reserve_first(self,key,candidates,tokens):
        """Atomically choose the first model with room for the estimated input."""
        now=self.clock();day_start,day_end=provider_day_bounds(now)
        tokens=max(1,int(tokens));waits=[];choices=list(dict.fromkeys(candidates))
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            # Preserve the rolling minute across midnight; keep today's daily
            # records. Old prior-day attempts are no longer needed.
            db.execute("DELETE FROM requests WHERE at<?",(min(day_start,now-MINUTE),))
            db.execute("DELETE FROM cooldowns WHERE until<=?",(now,))
            for model in choices:
                cooldown,_=self._cooldown(db,key,model,now)
                wait=cooldown;reasons=["provider cooldown"] if cooldown else []
                limits=effective_limits(model)
                if limits:
                    rpm,tpm,rpd=limits
                    if tokens>tpm:
                        waits.append((float("inf"),"request exceeds local per-minute token budget"));continue
                    rows=db.execute("SELECT at,tokens FROM requests WHERE project=? AND model=? AND at>=? ORDER BY at",(key,model,min(day_start,now-MINUTE))).fetchall()
                    recent=[(t,n) for t,n in rows if t>now-MINUTE]
                    daily=sum(at>=day_start for at,_ in rows)
                    n=len(recent);total=sum(t for _,t in recent)
                    if n>=rpm or total+tokens>tpm:
                        for at,used in recent:
                            n-=1;total-=used
                            if n<rpm and total+tokens<=tpm:
                                wait=max(wait,at+MINUTE-now+.05);break
                        reasons.append("local RPM/TPM budget")
                    if daily>=rpd:
                        wait=max(wait,day_end-now+.05)
                        reasons.append("local daily budget")
                if wait>0:
                    waits.append((wait,", ".join(reasons)));continue
                reservation=Reservation(uuid.uuid4().hex,model,tokens)
                db.execute("INSERT INTO requests VALUES(?,?,?,?,?)",(reservation.id,key,model,now,tokens))
                return Decision(reservation,0,"reserved")
            if not waits:return Decision(None,float("inf"),"no configured candidates")
            wait,reason=min(waits,key=lambda x:x[0])
            return Decision(None,wait,reason)

    def snapshot(self,key):
        """Application-local counters (not the provider dashboard)."""
        now=self.clock();day_start,day_end=provider_day_bounds(now);result=[]
        with self._connect() as db:
            for model,limits in MODEL_LIMITS.items():
                rows=db.execute("SELECT at,tokens FROM requests WHERE project=? AND model=? AND at>=?",(key,model,min(day_start,now-MINUTE))).fetchall()
                recent=[n for at,n in rows if at>now-MINUTE]
                cooldown,_=self._cooldown(db,key,model,now)
                result.append({"model":model,"provider_limits":dict(zip(("rpm","tpm","rpd"),limits)),
                    "local_limits":dict(zip(("rpm","tpm","rpd"),effective_limits(model))),
                    "usage":{"rpm":len(recent),"tpm":sum(recent),"rpd":sum(at>=day_start for at,_ in rows)},
                    "daily_reset_at":day_end,
                    "cooldown_seconds":math.ceil(cooldown)})
        return result

    def settle(self,reservation,usage):
        # Gemini TPM refers to input tokens. Failed/unknown responses retain their
        # reservation rather than incorrectly refunding an attempted request.
        actual=usage.get("prompt_token_count")
        if type(actual)==int and actual>0:
            with self._connect() as db:db.execute("UPDATE requests SET tokens=? WHERE id=?",(actual,reservation.id))
