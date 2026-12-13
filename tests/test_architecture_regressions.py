"""Regression gates derived from the offline architecture audit."""
import json
import time
from copy import deepcopy
from uuid import uuid4
import httpx
import pytest
from lecture_planner.accounts import Account, CloudConflict
from lecture_planner.ai import create_client, catalog
from lecture_planner.ai.compatible import Compatible
from lecture_planner.runtime import save
from lecture_planner.server import JobManager, _read_result, answer_query, QueryReply
from test_server import server_ctx, _dispatch
from test_imports import execute

RUN='/api/runs/legacy-run-1'


def test_revision_identity_and_board_command_integrity(server_ctx):
    handler,root=server_ctx
    def read():return _dispatch(handler,'GET',RUN)[2]
    def edit(title,rev):
        return _dispatch(handler,'PATCH',RUN+'/blocks/b1',dict(title=title,expected_revision=rev))[0]
    def board(action,**fields):
        return _dispatch(handler,'POST','/api/board',dict(run_id='legacy-run-1',version=read().get('board_version',0),action=action,**fields))[0]
    assert edit('First edit',1)==200
    assert board('undo')==200
    assert read()['block_records'][0]['revision']==3
    assert edit('Different edit',3)==200
    assert edit('Stale edit',2)==409
    stroke=dict(id='same-stroke',color='#123456',width=2,tool='pen',points=[[0,0],[1,1]])
    assert board('ink',stroke=stroke,command_id='cmd1')==200
    assert board('ink',stroke=stroke,command_id='cmd1')==200
    assert board('ink',stroke=stroke)==400
    assert len(read()['board']['ink'])==1
    assert board('layout',id='missing',bounds=dict(x=1,y=1,width=300,height=300))==400
    assert board('undo',command_id='undo-1')==200
    assert board('undo',command_id='undo-1')==200
    assert read().get('board',{}).get('ink',[])==[]


def test_resume_reconciles_compatible_assets_preserves_edits(server_ctx):
    handler,root=server_ctx
    assert _dispatch(handler,'PATCH',RUN+'/blocks/b1',dict(title='My edit',expected_revision=1))[0]==200
    folder=root/'legacy-run-1'
    generated=json.loads((folder/'result.json').read_text())
    generated['diagram_assets'][0]['status']='new-result-marker'
    save(folder/'result.json',generated)
    data=_read_result(folder)
    assert data['diagram_assets'][0]['status']=='new-result-marker'
    assert data['plan']['blocks'][0]['title']=='My edit'
    # A structural change is never silently merged; new version remains readable.
    generated['evidence']['evidence'][0]['statement']='Different source fact'
    save(folder/'result.json',generated)
    data=_read_result(folder)
    assert data['source']['generation_conflicts']
    assert data['plan']['blocks'][0]['title']=='My edit'
    assert _dispatch(handler,'GET',RUN+'/generated')[2]['evidence']['evidence'][0]['statement']=='Different source fact'


def test_stale_selection_rejected_before_provider(server_ctx,monkeypatch):
    from lecture_planner import provider
    _,root=server_ctx
    monkeypatch.setenv('GEMINI_API_KEY','synthetic')
    def fail(*args):pytest.fail('Provider should not be called for invalid scope')
    monkeypatch.setattr(provider,'Gemini',fail)
    data=_read_result(root/'legacy-run-1')
    assert answer_query(data,'legacy-run-1','quiz me',selected_block_ids=['missing'])['code']=='stale_selection'
    assert answer_query(data,'legacy-run-1','quiz me',area_bounds=dict(x=9000,y=9000,width=1,height=1))['code']=='empty_selection'


def test_import_authors_and_stable_generation_model_switch(tmp_path):
    doc=execute(tmp_path,'import',items=[dict(kind='text',text='Source material.')])
    payload={k:doc[k] for k in ['draft','version','outline']}
    result=execute(tmp_path,'generate',**payload,book='Synthetic',approved=True)
    folder=tmp_path/result['ids'][0]
    data=json.loads((folder/'result.json').read_text())
    assert data['metrics']['authored_elements']==data['metrics']['total_elements']>0
    assert json.loads((folder/'manifest.json').read_text())['stages']['author1']['status']=='completed'
    assert result==execute(tmp_path,'generate',**payload,book='Synthetic',approved=True,model='compatible/test')


def test_cloud_stale_baseline_cannot_overwrite(tmp_path):
    doc=execute(tmp_path,'import',items=[dict(kind='text',text='Synthetic source')])
    payload={k:doc[k] for k in ['draft','version','outline']}
    result=execute(tmp_path,'generate',**payload,book='Test',approved=True)
    base=json.loads((tmp_path/result['ids'][0]/'result.json').read_text())
    rid=str(uuid4());folder=tmp_path/rid
    save(folder/'result.json',base);save(folder/'notebook.json',base);save(folder/'cloud-version.json',1)
    stale=deepcopy(base);stale['source']['chapter_id']='stale'
    newer=deepcopy(base);newer['source']['chapter_id']='remote'
    cloud={'version':2,'snapshot':newer}
    account=Account.__new__(Account)
    def request(method,path,**kw):
        assert method=='GET','Stale save must fail before any remote write'
        return [dict(run_id=rid,**cloud)]
    account.request=request
    account.restore(tmp_path)
    with pytest.raises(CloudConflict):
        account.persist(folder,stale,expected_version=1)
    assert json.loads((folder/'notebook.json').read_text())['source']['chapter_id']=='remote'


def test_durable_job_identity_idempotency_and_restart(tmp_path):
    manager=JobManager(tmp_path)
    job=manager.start_run(dict(demo=True,idempotency_key='one'))
    assert manager.start_run(dict(demo=True,idempotency_key='one'))['job_id']==job['job_id']
    with pytest.raises(ValueError):manager.start_run(dict(demo=True,idempotency_key='one',language='French'))
    deadline=time.time()+15
    while manager.get(job['job_id'])['status'] not in ('completed','failed') and time.time()<deadline:
        time.sleep(.05)
    assert manager.get(job['job_id'])['status']=='completed'
    assert JobManager(tmp_path).get(job['job_id'])['status']=='completed'
    assert JobManager(tmp_path).start_run(dict(demo=True,idempotency_key='one'))['job_id']==job['job_id']


def test_compatible_provider_without_gemini_key(tmp_path,monkeypatch,server_ctx):
    monkeypatch.delenv('GEMINI_API_KEY',raising=False)
    monkeypatch.setenv('AI_COMPAT_URL','http://127.0.0.1:9999/v1')
    monkeypatch.setenv('AI_COMPAT_MODELS','local-test')
    monkeypatch.setenv('AI_COMPAT_MAX_REQUESTS_PER_DAY','2')
    monkeypatch.setenv('AI_COMPAT_QUOTA_DB',str(tmp_path/'compat.sqlite'))
    monkeypatch.setenv('AI_MODEL','compatible/local-test')
    from lecture_planner import provider
    monkeypatch.setattr(provider,'Gemini',lambda *_:pytest.fail('Gemini should not be constructed'))
    requests=[]
    def respond(req):
        requests.append(json.loads(req.content))
        return httpx.Response(200,json={'model':'local-test','choices':[{'finish_reason':'stop','message':{
            'content':json.dumps({'sections':[dict(heading='Quiz',points=['Question?'],block_ids=['b1'],supplementary=False)]})}}],
            'usage':{'prompt_tokens':10,'completion_tokens':5,'total_tokens':15}})
    original=Compatible.__init__
    def init(self,model):
        original(self,model)
        self.client.close()
        self.client=httpx.Client(transport=httpx.MockTransport(respond))
    monkeypatch.setattr(Compatible,'__init__',init)
    assert any(x['id']=='compatible/local-test' for x in catalog())
    handler,root=server_ctx
    data=_read_result(root/'legacy-run-1')
    reply=answer_query(data,'legacy-run-1','Quiz me')
    assert reply['used_llm'] and reply['model']=='compatible/local-test'
    assert reply['sections'][0]['refs'][0]['source_anchors'][0]['kind']=='time'
    c=create_client()
    try:
        with pytest.raises(RuntimeError,match='cannot process'):
            c.generate('extract',QueryReply,video_url='https://example.invalid/video')
        assert len(requests)==1
        c.generate('Question',QueryReply)
        with pytest.raises(RuntimeError,match='quota'):
            c.generate('Question',QueryReply)
    finally:c.close()
    assert len(requests)==2


def test_explicit_task_policy_routes_to_second_adapter(monkeypatch):
    from lecture_planner import ai
    from lecture_planner.academic_quality import AuthoredNotes
    monkeypatch.setenv('GEMINI_API_KEY','synthetic')
    class Fake:
        def generate(self,prompt,schema,**kwargs):
            return AuthoredNotes(elements=[])
        def close(self):pass
    provider=ai.Provider(lambda model:Fake(),lambda:True,lambda:[
        ai.ModelProfile('second/text','second',frozenset({'text','json'}))])
    monkeypatch.setitem(ai.PROVIDERS,'second',provider)
    monkeypatch.setenv('AI_TASK_MODELS',json.dumps({'author':'second/text'}))
    c=ai.create_client('auto')
    try:
        assert c.generate('Synthetic',AuthoredNotes).elements==[]
        assert c.model_switches[0]['to']=='second/text'
        with pytest.raises(RuntimeError,match='cannot process'):
            c.generate('Synthetic',AuthoredNotes,video_url='https://example.invalid')
    finally:c.close()


def test_v1_command_boundary_and_openapi(server_ctx):
    handler,_=server_ctx
    spec=_dispatch(handler,'GET','/v1/openapi.json')[2]
    assert spec['openapi']=='3.1.0'
    assert _dispatch(handler,'POST','/v1/jobs',dict(demo=True))[0]==422
    path='/v1/boards/legacy-run-1/commands'
    cmd=dict(command_id='1',expected_board_version=0,action='layout',id='b1',
             bounds=dict(x=12,y=20,width=300,height=400))
    assert _dispatch(handler,'POST',path,cmd)[0]==200
    assert _dispatch(handler,'POST',path,{**cmd,'command_id':'2'})[0]==409
    assert _dispatch(handler,'GET','/v1/boards/legacy-run-1')[2]['block_records'][0]['canvas_bounds']['x']==12


def test_core_server_import_has_no_google_sdk_dependency(monkeypatch):
    import subprocess
    import sys
    script="""
import builtins
original=builtins.__import__
def guarded(name,*args,**kwargs):
    if name=='google' or name.startswith('google.'):
        raise ImportError('Google SDK intentionally unavailable')
    return original(name,*args,**kwargs)
builtins.__import__=guarded
from lecture_planner import server, segmented, imports, diagrams
from lecture_planner.ai import catalog
assert catalog()
"""
    subprocess.run([sys.executable,'-c',script],check=True)


def test_refresh_does_not_replace_running_job_and_interrupted_status(tmp_path):
    from lecture_planner.job_store import JobJournal
    job_id=str(uuid4())
    job=dict(job_id=job_id,run_id=str(uuid4()),status='running',created_at=time.time(),logs='')
    manager=JobManager(tmp_path)
    manager._jobs[job_id]=job
    manager._live.add(job_id)
    JobJournal(tmp_path).write(job)
    manager.get('some-other-job')
    assert manager._jobs[job_id] is job
    manager._live.clear()
    assert manager.get(job_id)['status']=='failed'
    assert manager.active_jobs()==[]
    assert JobManager(tmp_path).get(job_id)['status']=='failed'
