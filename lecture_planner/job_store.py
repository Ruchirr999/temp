"""Durable local job journal and cross-process worker admission.

A process crash releases the admission lock. RunStore's separate run lock
prevents overlapping recovery of an in-flight/orphaned subprocess.
"""
import fcntl
import json
import sqlite3
from pathlib import Path
from .runtime import save


class Busy(ValueError):
    pass


def acquire_worker(root):
    root=Path(root)
    root.mkdir(parents=True,exist_ok=True)
    fp=(root/'.worker.lock').open('a')
    try:
        fcntl.flock(fp,fcntl.LOCK_EX|fcntl.LOCK_NB)
    except BlockingIOError:
        fp.close()
        raise Busy('Another source or lecture is processing. Wait or cancel it.') from None
    return fp


def lock_busy(path):
    path=Path(path)
    if not path.exists(): return False
    with path.open('a') as fp:
        try:
            fcntl.flock(fp,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:
            return True
        return False


def run_busy(folder):
    return lock_busy(folder/'.run.lock')


def worker_busy(root):
    return lock_busy(root/'.worker.lock')


class JobJournal:
    """SQLite-backed durable local job repository, lazily created."""
    def __init__(self,root):
        self.root=Path(root)/'.jobs'
        self.path=self.root/'journal.sqlite3'

    def connect(self):
        self.root.mkdir(parents=True,exist_ok=True)
        db=sqlite3.connect(self.path,timeout=20)
        db.execute('CREATE TABLE IF NOT EXISTS jobs(id TEXT PRIMARY KEY, payload TEXT NOT NULL)')
        return db

    def write(self,job):
        with self.connect() as db:
            db.execute('INSERT INTO jobs VALUES(?,?) ON CONFLICT(id) DO UPDATE SET payload=excluded.payload',
                       (job['job_id'],json.dumps(job,ensure_ascii=False,allow_nan=False)))

    def all(self):
        jobs={}
        if not self.path.exists() and not self.root.exists(): return jobs
        # Compatibility for the transitional JSON journal; keep originals.
        with self.connect() as db:
            for path in self.root.glob('*.json'):
                try:
                    job=json.loads(path.read_text())
                    if job['job_id']==path.stem:
                        db.execute('INSERT OR IGNORE INTO jobs VALUES(?,?)',(job['job_id'],json.dumps(job)))
                except (OSError,ValueError,KeyError,TypeError):
                    continue
            for job_id,payload in db.execute('SELECT id,payload FROM jobs'):
                jobs[job_id]=json.loads(payload)
        return jobs
