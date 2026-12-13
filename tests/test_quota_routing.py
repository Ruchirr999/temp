from types import SimpleNamespace
from concurrent.futures import ThreadPoolExecutor
import json
import pytest
from google.genai import types
from lecture_planner.model_catalog import (
    AUTO_MODEL, DEFAULT_MODEL, HYDROGEN, FLASH, LEGACY_FLASH, LITE_MODELS,
    MODEL_LIMITS, route_candidates, default_model,
)
from lecture_planner.quota import QuotaLedger, effective_limits, estimate_input_tokens
from lecture_planner.server import QueryReply
from lecture_planner.models import Audit
from lecture_planner.academic_quality import CoverageAdditions
from lecture_planner.provider import Gemini

PRIMARY,SECOND=LITE_MODELS
class Clock:
    def __init__(self):self.now=1_000_000.
    def __call__(self):return self.now
    def advance(self,seconds):self.now+=seconds

def test_policy_matches_project_rate_limit_screenshots(monkeypatch):
    monkeypatch.delenv("GEMINI_FALLBACK_MODELS",raising=False)
    monkeypatch.setenv("GEMINI_AUTO_SWITCH","1")
    assert MODEL_LIMITS[PRIMARY]==MODEL_LIMITS[SECOND]==(15,250_000,500)
    assert MODEL_LIMITS[HYDROGEN]==MODEL_LIMITS[FLASH]==MODEL_LIMITS[LEGACY_FLASH]==(5,250_000,20)
    for schema in ("LectureEvidence","BlockPlan","AuthoredNotes","QueryReply","RelevanceReview"):
        assert route_candidates(AUTO_MODEL,schema)==LITE_MODELS
    assert route_candidates(AUTO_MODEL,"CoverageAdditions")== (FLASH,*LITE_MODELS)
    assert route_candidates(AUTO_MODEL,"DiagramScene")== (FLASH,*LITE_MODELS)
    assert route_candidates(AUTO_MODEL,"Audit")== (HYDROGEN,FLASH,*LITE_MODELS)
    assert route_candidates(AUTO_MODEL,"RecoveryAudit")== (HYDROGEN,FLASH,*LITE_MODELS)
    assert route_candidates(AUTO_MODEL,"LectureEvidence","fix1.extract.attempt-1.json")[0]==HYDROGEN
    assert route_candidates(LEGACY_FLASH,"Audit")== (LEGACY_FLASH,*LITE_MODELS)
    monkeypatch.setenv("GEMINI_MODEL",LEGACY_FLASH)
    assert default_model()==AUTO_MODEL
    monkeypatch.setenv("GEMINI_AUTO_SWITCH","0")
    assert route_candidates(AUTO_MODEL,"Audit")== (PRIMARY,)
    assert route_candidates(LEGACY_FLASH,"Audit")== (LEGACY_FLASH,)

def test_shared_rpm_and_minute_rollover(tmp_path):
    clock=Clock();path=tmp_path/"quota.sqlite3"
    first=QuotaLedger(path,clock);second=QuotaLedger(path,clock)
    cap=effective_limits(PRIMARY)[0]
    for i in range(cap):
        assert first.reserve_first("project",LITE_MODELS,100).reservation.model==PRIMARY
    assert second.reserve_first("project",LITE_MODELS,100).reservation.model==SECOND
    blocked=second.reserve_first("project",(PRIMARY,),100)
    assert not blocked.reservation and 60<=blocked.wait_seconds<61
    clock.advance(61)
    assert second.reserve_first("project",LITE_MODELS,100).reservation.model==PRIMARY

def test_tpm_accounts_for_concurrent_reservations_and_actual_usage(tmp_path):
    book=QuotaLedger(tmp_path/"quota.sqlite3",Clock())
    cap=effective_limits(PRIMARY)[1]
    one=book.reserve_first("p",LITE_MODELS,100_000).reservation
    two=book.reserve_first("p",LITE_MODELS,100_000).reservation
    assert one.model==two.model==PRIMARY
    assert book.reserve_first("p",LITE_MODELS,100_000).reservation.model==SECOND
    book.settle(one,{"prompt_token_count":30_000})
    assert book.reserve_first("p",(PRIMARY,),80_000).reservation.model==PRIMARY
    impossible=book.reserve_first("p",LITE_MODELS,cap+1)
    assert impossible.reservation is None and "token budget" in impossible.reason

def test_daily_premium_budget_and_persistent_cooldown(tmp_path):
    clock=Clock();path=tmp_path/"quota.sqlite3"
    book=QuotaLedger(path,clock)
    for _ in range(effective_limits(HYDROGEN)[2]):
        assert book.reserve_first("one",(HYDROGEN,),100).reservation
        clock.advance(61)
    other=QuotaLedger(path,clock)
    assert other.reserve_first("one",(HYDROGEN,FLASH,*LITE_MODELS),100).reservation.model==FLASH
    assert other.reserve_first("another",(HYDROGEN,),100).reservation.model==HYDROGEN
    other.block("one",FLASH,120,429)
    assert not book.available("one",FLASH)
    assert book.reserve_first("one",(HYDROGEN,FLASH,*LITE_MODELS),100).reservation.model==PRIMARY
    clock.advance(121)
    assert book.available("one",FLASH)
    clock.advance(86400)
    assert other.reserve_first("one",(HYDROGEN,),100).reservation.model==HYDROGEN

def test_parallel_workers_do_not_overbook_shared_ledger(tmp_path):
    path=tmp_path/"quota.sqlite3";clock=Clock()
    ledgers=[QuotaLedger(path,clock) for _ in range(4)]
    def reserve(i):return ledgers[i%4].reserve_first("p",(PRIMARY,),50_000)
    with ThreadPoolExecutor(max_workers=16) as pool:
        decisions=list(pool.map(reserve,range(16)))
    winners=[d for d in decisions if d.reservation]
    assert len(winners)==effective_limits(PRIMARY)[1]//50_000
    assert all(d.wait_seconds>0 for d in decisions if not d.reservation)

def test_input_estimate_accounts_for_video_duration():
    short=estimate_input_tokens("Analyze",QueryReply,"https://example.test",(0,90))
    long=estimate_input_tokens("Analyze",QueryReply,"https://example.test",(0,360))
    assert long-short==270*120
    assert long<effective_limits(PRIMARY)[1]

def test_provider_really_routes_and_skips_full_model_without_api_call(tmp_path,monkeypatch):
    import lecture_planner.provider as provider
    monkeypatch.setenv("GEMINI_API_KEY","test-key")
    monkeypatch.setenv("GEMINI_QUOTA_DB",str(tmp_path/"quota.sqlite3"))
    monkeypatch.setenv("GEMINI_AUTO_SWITCH","1")
    monkeypatch.delenv("GEMINI_FALLBACK_MODELS",raising=False)
    monkeypatch.delenv("GEMINI_QUOTA_PROJECT",raising=False)
    calls=[]
    def request(**kw):
        model=kw["model"];calls.append(model)
        schema=kw["config"].response_json_schema
        if "coverage_assessment" in schema.get("properties",{}):
            data={"issues":[],"coverage_assessment":"checked"}
        else:
            data={"sections":[{"heading":"Test","points":["One"],"block_ids":[],"supplementary":True}]}
        return SimpleNamespace(text=json.dumps(data),usage_metadata=SimpleNamespace(model_dump=lambda **_:{"prompt_token_count":500}),
                              candidates=[SimpleNamespace(finish_reason=types.FinishReason.STOP)])
    monkeypatch.setattr(provider.genai,"Client",lambda **_:SimpleNamespace(models=SimpleNamespace(generate_content=request),close=lambda:None))
    a=Gemini(AUTO_MODEL)
    for _ in range(effective_limits(PRIMARY)[0]):
        assert a.quota_ledger.reserve_first(a.pool_key,(PRIMARY,),1).reservation
    a.generate("Routine",QueryReply)
    assert calls==[SECOND] and a.producer_model==SECOND
    b=Gemini(AUTO_MODEL);b.generate("Check grounding",Audit)
    assert calls==[SECOND,HYDROGEN] and b.producer_model==HYDROGEN
    b.quota_ledger.block(b.pool_key,HYDROGEN,86400,429)
    c=Gemini(AUTO_MODEL);c.generate("Check more",Audit)
    assert calls==[SECOND,HYDROGEN,FLASH] and c.producer_model==FLASH

def test_quota_snapshot_and_project_labels(tmp_path,monkeypatch):
    from lecture_planner.quota import quota_project_key
    monkeypatch.setenv("GEMINI_QUOTA_PROJECT","same-project")
    assert quota_project_key("key-a")==quota_project_key("key-b")
    monkeypatch.delenv("GEMINI_QUOTA_PROJECT")
    assert quota_project_key("key-a")==quota_project_key("key-b")
    default=quota_project_key("key-a")
    monkeypatch.setenv("GEMINI_QUOTA_PROJECT","separate-project")
    assert quota_project_key("key-a")!=default
    monkeypatch.delenv("GEMINI_QUOTA_PROJECT")
    book=QuotaLedger(tmp_path/"quota.sqlite3",Clock())
    grant=book.reserve_first("p",(PRIMARY,),12345).reservation
    book.settle(grant,{"prompt_token_count":12000})
    row=next(x for x in book.snapshot("p") if x["model"]==PRIMARY)
    assert row["usage"]=={"rpm":1,"tpm":12000,"rpd":1}
    assert row["provider_limits"]=={"rpm":15,"tpm":250000,"rpd":500}
    assert row["local_limits"]=={"rpm":14,"tpm":225000,"rpd":450}
    assert next(x for x in book.snapshot("other") if x["model"]==PRIMARY)["usage"]["rpd"]==0

def test_daily_resets_at_pacific_midnight_without_refunding_minute(tmp_path):
    from datetime import datetime
    from zoneinfo import ZoneInfo
    clock=Clock()
    clock.now=datetime(2026,12,13,23,42,tzinfo=ZoneInfo("America/Los_Angeles")).timestamp()
    book=QuotaLedger(tmp_path/"quota.sqlite3",clock)
    for _ in range(effective_limits(HYDROGEN)[2]):
        assert book.reserve_first("p",(HYDROGEN,),100).reservation
        clock.advance(59)
    # We have used all 18 requests; crossing midnight resets the daily count.
    assert not book.reserve_first("p",(HYDROGEN,),100).reservation
    clock.advance(30)
    assert book.reserve_first("p",(HYDROGEN,),100).reservation
    row=next(x for x in book.snapshot("p") if x["model"]==HYDROGEN)
    assert row["usage"]["rpd"]==1
    assert row["usage"]["rpm"]>=1

def test_project_spend_limit_does_not_try_other_models(tmp_path,monkeypatch):
    import lecture_planner.provider as provider
    monkeypatch.setenv("GEMINI_API_KEY","test-key")
    monkeypatch.setenv("GEMINI_QUOTA_DB",str(tmp_path/"quota.sqlite3"))
    monkeypatch.setenv("GEMINI_AUTO_SWITCH","1")
    calls=[]
    def request(**kw):
        calls.append(kw["model"])
        error=RuntimeError("spend-based rate limit");error.code=429;error.message="Spend-based rate limit exceeded"
        raise error
    monkeypatch.setattr(provider.genai,"Client",lambda **kw:SimpleNamespace(models=SimpleNamespace(generate_content=request),close=lambda:None))
    g=Gemini(AUTO_MODEL)
    with pytest.raises(RuntimeError,match="spend or billing"):g.generate("Quiz",QueryReply)
    assert calls==[PRIMARY]
    # A project-wide spend throttle applies to premium models too on a new client.
    another=Gemini(AUTO_MODEL)
    with pytest.raises(RuntimeError,match="local quota scheduler"):another.generate("Audit",Audit)
    assert calls==[PRIMARY]

def test_minute_window_crosses_daily_reset(tmp_path):
    from datetime import datetime
    from zoneinfo import ZoneInfo
    clock=Clock();clock.now=datetime(2026,12,13,23,59,40,tzinfo=ZoneInfo("America/Los_Angeles")).timestamp()
    book=QuotaLedger(tmp_path/"quota.sqlite3",clock)
    book.reserve_first("p",(PRIMARY,),2000)
    clock.advance(30)
    book.reserve_first("p",(PRIMARY,),3000)
    row=next(x for x in book.snapshot("p") if x["model"]==PRIMARY)
    assert row["usage"]=={"rpm":2,"tpm":5000,"rpd":1}
