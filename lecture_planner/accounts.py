"""Optional Supabase user sessions and version-checked notebook snapshots."""
import os
import json
import threading
from uuid import UUID
import httpx
from .runtime import save

lock=threading.RLock()


def config():
    url=os.getenv('SUPABASE_URL','').rstrip('/')
    key=os.getenv('SUPABASE_PUBLISHABLE_KEY','')
    if not url and not key:
        return None
    if not url.startswith('https://') or not key.startswith('sb_publishable_'):
        raise ValueError('Set HTTPS SUPABASE_URL and sb_publishable_ key together')
    return dict(url=url,key=key)


class CloudConflict(ValueError):
    """The baseline version is no longer current."""


def snapshot_version(folder):
    file=folder/'cloud-version.json'
    return int(json.loads(file.read_text())) if file.exists() else None


class Account:
    def __init__(self,settings,authorization):
        if not authorization.startswith('Bearer '):
            raise PermissionError()
        self.headers={'apikey':settings['key'],'Authorization':authorization}
        self.url=settings['url']
        user=self.request('GET','/auth/v1/user')
        self.id=str(UUID(user['id']))

    def request(self,method,path,**options):
        response=httpx.request(method,self.url+path,headers={**self.headers,'Prefer':'return=representation'},
                               timeout=20,**options)
        response.raise_for_status()
        return response.json()

    def restore(self,root):
        from .output import RunResult
        from .server import _notebook_write_lock
        rows=self.request('GET','/rest/v1/lecture_notebooks?select=run_id,version,snapshot')
        for row in rows:
            folder=root/str(UUID(row['run_id']))
            folder.mkdir(parents=True,exist_ok=True)
            # Same lock order as handler mutations; protect snapshot/version pair.
            with _notebook_write_lock(folder), lock:
                version=snapshot_version(folder)
                if version is not None and version>=row['version']:
                    continue
                data=RunResult.model_validate(row['snapshot']).model_dump(mode='json')
                if not (folder/'result.json').exists():
                    save(folder/'result.json',data)
                save(folder/'notebook.json',data)
                save(folder/'cloud-version.json',row['version'])

    def persist(self,folder,data,*,expected_version):
        """CAS against the version observed with the snapshot, never a re-read baseline.
        Caller holds the notebook lock for the read/modify/write transaction.
        """
        with lock:
            rid=str(UUID(folder.name))
            file=folder/'cloud-version.json'
            path='/rest/v1/lecture_notebooks'
            if snapshot_version(folder)!=expected_version:
                raise CloudConflict('Concurrent notebook change; reload before saving')
            if expected_version is not None:
                rows=self.request('PATCH',path+f'?run_id=eq.{rid}&version=eq.{expected_version}',
                                  json={'snapshot':data,'version':expected_version+1})
            else:
                rows=self.request('POST',path,json={'run_id':rid,'snapshot':data})
            if len(rows)!=1:
                raise CloudConflict('Concurrent notebook change; reload before saving')
            save(folder/'notebook.json',data)
            save(file,rows[0]['version'])
