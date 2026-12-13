import io
import json
import time
from email.parser import BytesParser
from pathlib import Path

import pytest

from lecture_planner.server import JobManager, list_runs, make_handler


class _FakeSocket:
    def __init__(self, raw_request: bytes):
        self._rfile = io.BytesIO(raw_request)
        self._wfile = io.BytesIO()

    def makefile(self, mode, *args, **kwargs):
        return self._rfile if 'r' in mode else self._wfile

    def sendall(self, data: bytes):
        self._wfile.write(data)


def _dispatch(handler_cls, method: str, path: str, body: dict | None = None):
    raw_body = json.dumps(body).encode('utf-8') if body is not None else b''
    headers = [f'{method} {path} HTTP/1.1', 'Host: localhost']
    if body is not None:
        headers.append('Content-Type: application/json')
        headers.append(f'Content-Length: {len(raw_body)}')
    raw_req = ('\r\n'.join(headers) + '\r\n\r\n').encode('utf-8') + raw_body
    sock = _FakeSocket(raw_req)
    handler_cls(sock, ('127.0.0.1', 0), None)
    raw_resp = sock._wfile.getvalue()
    head, _, resp_body = raw_resp.partition(b'\r\n\r\n')
    status_line, _, header_bytes = head.partition(b'\r\n')
    status = int(status_line.split(b' ')[1])
    parsed_headers = BytesParser().parsebytes(header_bytes)
    ct = parsed_headers.get('Content-Type', '')
    text = resp_body.decode('utf-8')
    return status, ct, (json.loads(text) if 'application/json' in ct else text)


@pytest.fixture
def server_ctx(tmp_path):
    runs_dir = tmp_path / 'runs'
    runs_dir.mkdir()

    legacy_dir = runs_dir / 'legacy-run-1'
    (legacy_dir / 'diagrams').mkdir(parents=True)
    (legacy_dir / 'diagrams' / 'd1.svg').write_text('<svg xmlns="http://www.w3.org/2000/svg"><rect width="10" height="10"/></svg>')
    legacy_result = {
        'schema_version': '1.0',
        'status': 'needs_review',
        'source': {'url': 'https://www.youtube.com/watch?v=DEMO0000000', 'model': 'gemini-3-flash-preview'},
        'evidence': {
            'title': 'Legacy Calculus Lecture',
            'language': 'English',
            'duration_seconds': 300.0,
            'topics': [{'id': 't1', 'title': 'Power Rule', 'span': {'start_seconds': 10.0, 'end_seconds': 120.0}}],
            'evidence': [{
                'id': 'e1', 'topic_id': 't1', 'kind': 'equation',
                'statement': 'The derivative of x^2 is 2x.', 'modality': 'both',
                'spans': [{'start_seconds': 45.0, 'end_seconds': 60.0}],
                'concepts': ['power rule', 'derivative'], 'latex': '2x', 'symbols': ['x'], 'uncertainty': None,
            }],
            'unexamined_or_unclear': [],
        },
        'plan': {
            'blocks': [{
                'id': 'b1', 'order': 1, 'title': 'Power Rule for x^2',
                'learning_objective': 'Compute derivative of x^2.',
                'topic_ids': ['t1'], 'evidence_ids': ['e1'], 'prerequisite_block_ids': [],
                'elements': [{
                    'id': 'el1', 'kind': 'diagram', 'objective': 'Show square expansion',
                    'key_points': ['Area increases by 2x dx'], 'evidence_ids': ['e1'], 'diagram_id': 'd1', 'latex': '2x',
                }],
            }],
            'diagrams': [{
                'id': 'd1', 'kind': 'schematic', 'purpose': 'Square area', 'origin': 'lecture_reconstruction',
                'evidence_ids': ['e1'], 'elements': [], 'connections': [], 'constraints': [], 'unresolved_details': [],
            }],
            'excluded_evidence': [],
            'uncertainties': [],
        },
        'audit': {'issues': [], 'coverage_assessment': 'Complete'},
        'diagram_assets': [{'diagram_id': 'd1', 'block_ids': ['b1'], 'svg': 'd1.svg', 'status': 'generated_needs_review'}],
    }
    (legacy_dir / 'result.json').write_text(json.dumps(legacy_result))

    jobs = JobManager(runs_dir)
    handler_cls = make_handler(runs_dir, jobs, use_llm=False)
    return handler_cls, runs_dir


def test_ui_and_list_runs(server_ctx):
    handler_cls, _ = server_ctx
    status, ct, html = _dispatch(handler_cls, 'GET', '/')
    assert status == 200
    assert 'text/html' in ct
    assert 'Lecture Whiteboard' in html

    status, _, data = _dispatch(handler_cls, 'GET', '/api/runs')
    assert status == 200
    assert len(data['runs']) == 1
    assert data['runs'][0]['run_id'] == 'legacy-run-1'
    assert 'Inbox' in data['notebooks']


def test_get_run_normalizes_and_serves_diagram(server_ctx):
    handler_cls, _ = server_ctx
    status, _, run = _dispatch(handler_cls, 'GET', '/api/runs/legacy-run-1')
    assert status == 200
    assert len(run['block_records']) == 1
    assert 'canvas_bounds' in run['block_records'][0]

    status, ct, svg = _dispatch(handler_cls, 'GET', '/api/runs/legacy-run-1/diagrams/d1.svg')
    assert status == 200
    assert 'image/svg+xml' in ct
    assert '<svg' in svg

    status, _, err = _dispatch(handler_cls, 'GET', '/api/runs/legacy-run-1/diagrams/..%2Fresult.json')
    assert status == 400
    assert 'Invalid' in err['error']


def test_patch_block_bounds_and_edit_persists(server_ctx):
    handler_cls, runs_dir = server_ctx
    status, _, updated = _dispatch(
        handler_cls, 'PATCH', '/api/runs/legacy-run-1/blocks/b1',
        body={
            'canvas_bounds': {'x': 120, 'y': 240, 'width': 500, 'height': 310},
            'title': 'Updated Power Rule',
            'expected_revision': 1,
        },
    )
    assert status == 200
    assert updated['record']['canvas_bounds']['x'] == 120
    assert updated['record']['revision'] == 2
    assert updated['record']['edit_source'] == 'manual'
    assert len(updated['record']['revisions']) == 2
    assert updated['record']['revisions'][0]['content']['title'] == 'Power Rule for x^2'
    assert updated['block']['title'] == 'Updated Power Rule'

    persisted = json.loads((runs_dir / 'legacy-run-1' / 'notebook.json').read_text())
    generated = json.loads((runs_dir / 'legacy-run-1' / 'result.json').read_text())
    assert generated['plan']['blocks'][0]['title'] == 'Power Rule for x^2'
    assert persisted['block_records'][0]['canvas_bounds']['y'] == 240
    assert persisted['plan']['blocks'][0]['title'] == 'Updated Power Rule'


def test_patch_metadata_updates_sidebar_grouping(server_ctx):
    handler_cls, _ = server_ctx
    status, _, res = _dispatch(
        handler_cls, 'PATCH', '/api/runs/legacy-run-1/metadata',
        body={'notebook_id': 'Calculus', 'chapter_id': 'Derivatives'},
    )
    assert status == 200
    assert res['notebook_id'] == 'Calculus'

    _, _, runs_payload = _dispatch(handler_cls, 'GET', '/api/runs')
    assert 'Calculus' in runs_payload['notebooks']
    assert 'Derivatives' in runs_payload['notebooks']['Calculus']


def test_query_locate_and_ask(server_ctx):
    handler_cls, _ = server_ctx
    status, _, res = _dispatch(
        handler_cls, 'POST', '/api/query',
        body={'run_id': 'legacy-run-1', 'query': 'where is power rule?', 'mode': 'locate'},
    )
    assert status == 200
    assert res['mode'] == 'locate'
    assert res['matched_block_ids'] == ['b1']
    assert res['timestamps'][0]['seconds'] == 45

    status, _, ask = _dispatch(
        handler_cls, 'POST', '/api/query',
        body={'run_id': 'legacy-run-1', 'query': 'explain this', 'selected_block_ids': ['b1'], 'mode': 'ask'},
    )
    assert status == 200
    assert 'Power Rule' in ask['answer']


def test_start_demo_run_and_invalid_url(server_ctx):
    handler_cls, _ = server_ctx
    status, _, bad = _dispatch(
        handler_cls, 'POST', '/api/runs',
        body={'url': 'https://example.com/not-youtube', 'demo': False},
    )
    assert status == 400
    assert 'YouTube' in bad['error']

    status, _, job = _dispatch(
        handler_cls, 'POST', '/api/runs',
        body={'demo': True, 'notebook_id': 'Physics', 'chapter_id': 'Circuits'},
    )
    assert status == 202
    job_id = job['job_id']

    deadline = time.time() + 15
    final = None
    while time.time() < deadline:
        _, _, current = _dispatch(handler_cls, 'GET', f'/api/jobs/{job_id}')
        if current['status'] in ('completed', 'failed'):
            final = current
            break
        time.sleep(0.2)
    assert final is not None and final['status'] == 'completed', final
    assert final['run_id']


def test_real_runs_directory_if_present():
    real_runs = Path(__file__).resolve().parents[1] / 'runs'
    if not real_runs.exists():
        pytest.skip('No local runs directory')
    data = list_runs(real_runs)
    assert 'runs' in data and 'notebooks' in data
    if data['runs']:
        handler_cls = make_handler(real_runs, JobManager(real_runs), use_llm=False)
        first_id = data['runs'][0]['run_id']
        status, _, run = _dispatch(handler_cls, 'GET', f'/api/runs/{first_id}')
        assert status == 200
        assert len(run['block_records']) >= 1


def test_v2_demo_revisions_and_source_read_only(tmp_path):
    from lecture_planner.block_records import BlockRecord
    import subprocess
    import sys
    from uuid import uuid4
    root = Path(__file__).resolve().parents[1]
    run_id = str(uuid4())
    runs = tmp_path/'runs'
    subprocess.run([sys.executable,'-m','lecture_planner','--demo','--run-id',run_id,
                    '--output',str(runs)], cwd=root, check=True, capture_output=True)
    result_file = runs/run_id/'result.json'
    original = result_file.read_bytes()
    handler = make_handler(runs,JobManager(runs),use_llm=False)
    path = f'/api/runs/{run_id}'
    _,_,data = _dispatch(handler,'GET',path)
    assert data['schema_version']=='2.0'
    rec = data['block_records'][0]
    block = data['plan']['blocks'][0]
    assert block['elements'][0]['body_markdown']
    route = path+'/blocks/'+rec['block_id']
    status,_,edited = _dispatch(handler,'PATCH',route,{'title':'Simplified title','expected_revision':1})
    assert status==200
    r = BlockRecord.model_validate(edited['record'])
    assert r.revision==2 and r.revisions[0].content.title==block['title']
    status,_,_ = _dispatch(handler,'PATCH',route,{'title':'Stale title','expected_revision':1})
    assert status==409
    status,_,moved = _dispatch(handler,'PATCH',route,{'canvas_bounds':{'x':250,'y':150}})
    assert status==200 and moved['record']['revision']==2
    assert result_file.read_bytes()==original
    _,_,saved = _dispatch(handler,'GET',path)
    assert saved['block_records'][0]['canvas_bounds']['x']==250
    assert saved['evidence']==data['evidence']
    assert saved['status']=='needs_review'
    assert saved['metrics']['stale_after_edit']
    assert saved['block_records'][0]['block_id']==rec['block_id']


def test_bad_updates_and_query_do_not_mutate(server_ctx):
    handler,runs = server_ctx
    path = '/api/runs/legacy-run-1'
    for body in ({'canvas_bounds':{'width':-1}},
                 {'elements':[{'evidence_ids':['fake']}]},
                 {'title':'Missing expected revision'}):
        status,_,_ = _dispatch(handler,'PATCH',path+'/blocks/b1',body)
        assert status in (400,409)
    assert not (runs/'legacy-run-1'/'notebook.json').exists()
    status,_,_ = _dispatch(handler,'POST','/api/query',{'run_id':'legacy-run-1','query':42})
    assert status==400


def test_local_katex_and_resume_demo(tmp_path):
    from lecture_planner.server import KATEX_DIR
    runs = tmp_path/'runs'
    handler=make_handler(runs,JobManager(runs),use_llm=False)
    status,_,html=_dispatch(handler,'GET','/')
    assert status==200 and '/assets/katex/katex.min.js' in html
    assert 'cdn.jsdelivr.net' not in html
    if (KATEX_DIR/'katex.min.js').exists():
        status,_,js=_dispatch(handler,'GET','/assets/katex/katex.min.js')
        assert status==200 and len(js)>10000
    status,_,_=_dispatch(handler,'GET','/assets/katex/../package.json')
    assert status==404
    def wait(job):
        deadline=time.time()+15
        while time.time()<deadline:
            _,_,r=_dispatch(handler,'GET','/api/jobs/'+job['job_id'])
            if r['status'] in ('completed','failed'):
                return r
            time.sleep(.05)
        raise AssertionError('job timed out')
    status,_,job=_dispatch(handler,'POST','/api/runs',{'demo':True})
    assert status==202
    finished=wait(job)
    assert finished['status']=='completed' and finished['run_id']==job['run_id']
    status,_,resuming=_dispatch(handler,'POST','/api/runs',{'resume_run_id':job['run_id']})
    assert status==202
    resumed=wait(resuming)
    assert resumed['status']=='completed' and resumed['run_id']==job['run_id']
    assert [p.name for p in runs.iterdir() if not p.name.startswith('.')]==[job['run_id']]


def test_preview_remove_apply_undo(server_ctx,monkeypatch):
    from lecture_planner import provider
    from lecture_planner.assistant import Changes
    _,runs=server_ctx
    run=runs/'legacy-run-1'
    file=run/'result.json'
    data=json.loads(file.read_text())
    elements=data['plan']['blocks'][0]['elements']
    elements.append(dict(elements[0],id='duplicate'))
    file.write_text(json.dumps(data))
    class Model:
        def __init__(self,*args): pass
        def generate(self,prompt,schema):
            assert 'duplicate' in prompt
            return Changes(changes=[dict(action='remove',target='duplicate',element=None)])
        def close(self): pass
    monkeypatch.setattr(provider,'Gemini',Model)
    monkeypatch.setenv('GEMINI_API_KEY','mock')
    handler=make_handler(runs,JobManager(runs))
    path='/api/runs/'+run.name
    rec=_dispatch(handler,'GET',path)[2]['block_records'][0]
    base=dict(run_id=run.name,block_id=rec['block_id'],expected_revision=1)
    status,_,reply=_dispatch(handler,'POST','/api/edit',dict(base,action='preview',prompt='Remove duplicate'))
    assert status==200 and len(reply['block']['elements'])==1
    assert not (run/'notebook.json').exists()
    apply=dict(base,action='apply',token=reply['token'])
    assert _dispatch(handler,'POST','/api/edit',apply)[0]==200
    assert _dispatch(handler,'POST','/api/edit',apply)[0]==409
    assert _dispatch(handler,'POST','/api/edit',dict(base,action='undo',expected_revision=2))[0]==200
    saved=_dispatch(handler,'GET',path)[2]
    assert len(saved['plan']['blocks'][0]['elements'])==2
    assert saved['block_records'][0]['revision']==3


def test_accounts_are_isolated(tmp_path,monkeypatch):
    from lecture_planner import accounts
    from uuid import uuid4
    import shutil
    monkeypatch.setenv('SUPABASE_URL','https://example.invalid')
    monkeypatch.setenv('SUPABASE_PUBLISHABLE_KEY','sb_publishable_test')
    a,b=str(uuid4()),str(uuid4())
    user=[a]
    def request(self,method,path,**kw):
        if path=='/auth/v1/user': return {'id':user[0]}
        return []
    monkeypatch.setattr(accounts.Account,'request',request)
    runs=tmp_path/'runs'
    handler=make_handler(runs,JobManager(runs))
    assert _dispatch(handler,'GET','/api/runs')[0]==401
    monkeypatch.setattr(accounts.Account,'__init__',lambda self,c,h:setattr(self,'id',user[0]))
    run=tmp_path/'account-runs'/a/'private'
    run.mkdir(parents=True)
    shutil.copy(Path(__file__).parents[1]/'examples/demo.json',run/'result.json')
    assert _dispatch(handler,'GET','/api/runs/private')[0]==200
    user[0]=b
    assert _dispatch(handler,'GET','/api/runs/private')[0]==404
    assert _dispatch(handler,'GET','/api/runs')[2]['runs']==[]


def test_ask_resolves_real_number(server_ctx,monkeypatch):
    from lecture_planner import provider
    _,runs=server_ctx
    class Model:
        def __init__(self,*args): pass
        def generate(self,prompt,schema):
            return schema(sections=[dict(heading='Power rule',points=['Example'],block_ids=['b1','fake'],supplementary=False)])
        def close(self): pass
    monkeypatch.setattr(provider,'Gemini',Model)
    monkeypatch.setenv('GEMINI_API_KEY','test')
    handler=make_handler(runs,JobManager(runs))
    reply=_dispatch(handler,'POST','/api/query',dict(run_id='legacy-run-1',query='what is this?'))[2]
    refs=reply['sections'][0]['refs']
    assert len(refs)==1 and refs[0]['number']==1 and refs[0]['seconds']==45


def test_library_lifecycle(server_ctx):
    handler,root=server_ctx
    original=(root/'legacy-run-1/result.json').read_bytes()
    def update(action,**fields):
        current=_dispatch(handler,'GET','/api/runs')[2]
        code,_,data=_dispatch(handler,'POST','/api/library',dict(action=action,version=current['version'],**fields))
        assert code==200,data
        return data
    assert update('create',book='Math')['notebooks']['Math']=={}
    update('create',book='Math',chapter='Limits')
    update('create',book='Math',chapter='Empty')
    update('move',kind='lecture',book='Inbox',chapter='General',id='legacy-run-1',destination='Math',name='Limits')
    update('rename',kind='lecture',book='Math',chapter='Limits',id='legacy-run-1',name='Intro')
    update('rename',kind='book',book='Math',name='Calculus')
    update('rename',kind='chapter',book='Calculus',chapter='Limits',name='Derivatives')
    hidden=update('trash',kind='book',book='Calculus')
    assert not hidden['runs'] and 'Calculus' not in hidden['notebooks']
    restored=update('restore',id=hidden['trash'][0]['id'])
    assert restored['notebooks']['Calculus']['Empty']==[]
    assert restored['notebooks']['Calculus']['Derivatives'][0]['title']=='Intro'
    moved=update('move',kind='chapter',book='Calculus',chapter='Derivatives',destination='Physics',name='Motion')
    assert moved['notebooks']['Physics']['Motion'][0]['title']=='Intro'
    assert original==(root/'legacy-run-1/result.json').read_bytes()
    for kind in ('lecture','chapter'):
        hidden=update('trash',kind=kind,book='Physics',chapter='Motion',id='legacy-run-1')
        assert not hidden['runs']
        assert update('restore',id=hidden['trash'][0]['id'])['runs'][0]['title']=='Intro'


def test_library_conflicts(server_ctx):
    handler,_=server_ctx
    def create(version,book):
        return _dispatch(handler,'POST','/api/library',dict(action='create',version=version,book=book))[0]
    assert create(0,'   ')==409
    assert create(0,'Math')==200
    assert create(0,'Other')==409
    assert create(1,'Math')==409


def test_board_history_and_annotations(server_ctx):
    handler,root=server_ctx
    rid='legacy-run-1'
    path='/api/runs/'+rid
    def read():
        return _dispatch(handler,'GET',path)[2]
    def do(action,**fields):
        version=read().get('board_version',0)
        code,_,reply=_dispatch(handler,'POST','/api/board',dict(action=action,run_id=rid,version=version,**fields))
        assert code==200,reply
        return read()
    source=(root/rid/'result.json').read_bytes()
    bounds=dict(x=400,y=100,width=460,height=300)
    a=do('add',title='My note',body='**Bold** and $x$',bounds=bounds)
    assert len(a['visible'])==2
    card=a['visible'][1]
    do('write',id=card['id'],title='New',values={'body':'Edited'})
    b=do('copy',id=card['id'],bounds=bounds)
    assert b['visible'][-1]['elements'][0]['body_markdown']=='Edited'
    assert b['visible'][-1]['id']!=card['id']
    assert len(do('delete',id='b1')['visible'])==2
    assert len(do('undo')['visible'])==3
    assert len(do('redo')['visible'])==2
    do('undo')
    assert do('write',id='b1',values={'el1':'Edited diagram'})['block_records'][0]['revision']==2
    stroke=dict(id='s1',width=3,color='#009988',tool='pen',points=[[20,30],[50,65]])
    assert do('ink',stroke=stroke)['board']['ink']==[stroke]
    assert do('erase',id='s1')['board']['ink']==[]
    assert do('undo')['board']['ink']==[stroke]
    assert do('clear')['board']['ink']==[]
    assert do('grid')['block_records'][0]['canvas_bounds']['x']==40
    assert do('undo')['block_records'][0]['canvas_bounds']['x']==0
    assert source==(root/rid/'result.json').read_bytes()
    assert _dispatch(handler,'POST','/api/board',dict(action='clear',run_id=rid,version=0))[0]==409


def test_notebook_search_scope(server_ctx):
    handler,root=server_ctx
    import shutil
    for rid in ('same','other'):
        shutil.copytree(root/'legacy-run-1',root/rid)
    _dispatch(handler,'PATCH','/api/runs/other/metadata',{'notebook_id':'Other','chapter_id':'Test'})
    _,_,data=_dispatch(handler,'POST','/api/query',dict(run_id='legacy-run-1',query='power rule',scope='notebook'))
    assert {x['refs'][0]['origin'][0] for x in data['sections']}=={'same','legacy-run-1'}


def test_import_endpoint(server_ctx):
    handler,root=server_ctx
    assert _dispatch(handler,'GET','/imports.js')[0]==200
    def post(**payload):
        return _dispatch(handler,'POST','/api/import',payload)[2]
    job=post(action='import',items=[dict(kind='text',text='Physics')])
    for _ in range(100):
        reply=post(action='poll',**job)
        if reply['status']!='running':
            break
        time.sleep(.01)
    assert reply['status']=='done',reply
    assert post(action='list')['drafts'][0]['id']==reply['result']['draft']
    assert 'error' in post(action='poll',job='../invalid')


def test_board_accepts_negative_world_coordinates(server_ctx):
    handler,root=server_ctx
    rid='legacy-run-1'
    def do(action,**fields):
        _,_,state=_dispatch(handler,'GET','/api/runs/'+rid)
        code,_,reply=_dispatch(handler,'POST','/api/board',dict(action=action,run_id=rid,version=state.get('board_version',0),**fields))
        assert code==200,reply
        return _dispatch(handler,'GET','/api/runs/'+rid)[2]
    bounds=dict(x=-480,y=-360,width=460,height=320)
    state=do('layout',id='b1',bounds=bounds)
    assert state['block_records'][0]['canvas_bounds']==bounds
    state=do('add',title='Left of origin',body='Negative coordinates',bounds=bounds)
    assert state['visible'][-1]['bounds']==bounds
    stroke=dict(id='neg',width=3,color='#009988',tool='pen',points=[[-20,-30],[50,-65]])
    assert do('ink',stroke=stroke)['board']['ink']==[stroke]
    assert do('undo')['board'].get('ink',[])==[]
    assert do('redo')['board']['ink']==[stroke]
    status,_,js=_dispatch(handler,'GET','/canvas-camera.js')
    assert status==200


def test_image_note_preview_and_save(server_ctx,monkeypatch):
    import base64
    from lecture_planner.image_notes import ImageNoteDraft
    import lecture_planner.provider as provider
    _,runs=server_ctx
    run='legacy-run-1'
    raw=base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jR0cAAAAASUVORK5CYII=')
    calls=[]
    class FakeGemini:
        def __init__(self,model):
            calls.append(('model',model))
        def generate(self,prompt,schema,**kwargs):
            calls.append(('generate',schema,kwargs['attachment'],prompt))
            return ImageNoteDraft(status='ready',title='Derivative from image',
                body_markdown='## Formula\n$$\\frac{d}{dx}x^2=2x$$',
                uncertainties=['A small handwritten label is unclear.'])
        def close(self):
            calls.append(('close',))
    monkeypatch.setenv('GEMINI_API_KEY','mock-key-not-used')
    monkeypatch.setenv('GEMINI_MODEL','mock-vision')
    monkeypatch.setattr(provider,'Gemini',FakeGemini)
    handler=make_handler(runs,JobManager(runs),use_llm=True)
    payload=dict(run_id=run,mime_type='image/png',data=base64.b64encode(raw).decode(),instruction='Explain the derivation.')
    original=(runs/run/'result.json').read_bytes()
    status,_,reply=_dispatch(handler,'POST','/api/note-image',payload)
    assert status==200,reply
    assert calls[0]==('model','mock-vision')
    assert calls[1][1] is ImageNoteDraft and calls[1][2]==('image/png',raw)
    assert 'Explain the derivation.' in calls[1][3]
    assert calls[2]==('close',)
    assert reply['draft']['title']=='Derivative from image'
    assert not (runs/run/'notebook.json').exists()
    note=reply['draft']
    status,_,saved=_dispatch(handler,'POST','/api/board',dict(run_id=run,version=0,action='add',
        title=note['title'],body=note['body_markdown'],bounds=dict(x=-200,y=125,width=460,height=320)))
    assert status==200,saved
    _,_,data=_dispatch(handler,'GET','/api/runs/'+run)
    assert data['visible'][-1]['elements'][0]['body_markdown']==note['body_markdown']
    assert data['visible'][-1]['title']==note['title']
    assert data['visible'][-1]['evidence_ids']==[]
    assert payload['data'] not in (runs/run/'notebook.json').read_text()
    assert (runs/run/'result.json').read_bytes()==original


def test_image_note_validates_before_provider(server_ctx,monkeypatch):
    import base64
    from lecture_planner.image_notes import MAX_IMAGE_BYTES
    handler,runs=server_ctx
    p={'run_id':'legacy-run-1','mime_type':'image/png',
        'data':base64.b64encode(b'\x89PNG\r\n\x1a\nvalid signature').decode()}
    for invalid in ({'mime_type':'image/svg+xml'},{'data':'!!!!'},
                    {'data':base64.b64encode(b'not png').decode()},{'instruction':'x'*2001},
                    {'data':'A'*(((MAX_IMAGE_BYTES+2)//3)*4+4)}):
        status,_,reply=_dispatch(handler,'POST','/api/note-image',{**p,**invalid})
        assert status==400,reply
    assert _dispatch(handler,'POST','/api/note-image',{**p,'run_id':'../other'})[0]==404
    assert _dispatch(handler,'POST','/api/note-image',p)[0]==503
    assert not (runs/'legacy-run-1'/'notebook.json').exists()


def test_image_note_provider_error_and_unreadable(server_ctx,monkeypatch):
    import base64
    import lecture_planner.provider as provider
    from lecture_planner.image_notes import ImageNoteDraft
    _,runs=server_ctx
    class FakeGemini:
        code=429
        def __init__(self,model):pass
        def generate(self,*args,**kwargs):
            if self.code:
                e=RuntimeError('secret provider details');e.code=self.code;raise e
            return ImageNoteDraft(status='unreadable',title='',body_markdown='',uncertainties=['Blurry'])
        def close(self):pass
    monkeypatch.setattr(provider,'Gemini',FakeGemini)
    monkeypatch.setenv('GEMINI_API_KEY','mock-key')
    handler=make_handler(runs,JobManager(runs),use_llm=True)
    payload=dict(run_id='legacy-run-1',mime_type='image/jpeg',data=base64.b64encode(b'\xff\xd8\xffmock').decode())
    status,_,reply=_dispatch(handler,'POST','/api/note-image',payload)
    assert status==429 and 'quota' in reply['error'] and 'secret' not in reply['error']
    FakeGemini.code=None
    status,_,reply=_dispatch(handler,'POST','/api/note-image',payload)
    assert status==422 and 'clearer' in reply['error']


def test_model_catalog_failed_jobs_and_bulk_erase(server_ctx):
    from lecture_planner.runtime import PIPELINE_VERSION
    handler,root=server_ctx
    _,_,config=_dispatch(handler,'GET','/api/config')
    assert {'gemini-3.8-flash','gemini-3.5-flash-lite'}<={m['id'] for m in config['models']}
    failed=root/'failed-run';failed.mkdir()
    (failed/'manifest.json').write_text(json.dumps({'config':{'pipeline_version':PIPELINE_VERSION,
        'model':'gemini-3-flash-preview','chapter_id':'Review','url':'https://www.youtube.com/watch?v=abcdefghijk'},
        'status':'failed','execution_completed':False}))
    _,_,runs=_dispatch(handler,'GET','/api/runs')
    assert runs['resumable'][0]['run_id']=='failed-run'
    rid='legacy-run-1'
    def do(action,**fields):
        _,_,data=_dispatch(handler,'GET','/api/runs/'+rid)
        code,_,reply=_dispatch(handler,'POST','/api/board',dict(action=action,run_id=rid,version=data.get('board_version',0),**fields))
        assert code==200,reply
        return _dispatch(handler,'GET','/api/runs/'+rid)[2]
    for id in ('a','b','c'):
        do('ink',stroke=dict(id=id,color='#009988',width=3,tool='pen',points=[[10,10],[12,20]]))
    assert [s['id'] for s in do('erase',ids=['a','c'])['board']['ink']]==['b']
    assert [s['id'] for s in do('undo')['board']['ink']]==['a','b','c']


def test_workspace_styling_group_move_partial_erase_and_search(server_ctx):
    handler,root=server_ctx
    rid='legacy-run-1'
    def do(action,**fields):
        _,_,data=_dispatch(handler,'GET','/api/runs/'+rid)
        code,_,reply=_dispatch(handler,'POST','/api/board',dict(action=action,run_id=rid,version=data.get('board_version',0),**fields))
        assert code==200,reply
        return _dispatch(handler,'GET','/api/runs/'+rid)[2]
    before=_dispatch(handler,'GET','/api/runs/'+rid)[2]['block_records'][0]['canvas_bounds']
    assert do('style',id='b1',tone='mint',collapsed=True)['board']['styles']['b1']=={'tone':'mint','collapsed':True}
    stroke=dict(id='old',width=4,color='#123456',tool='pen',opacity=.75,points=[[0,0],[20,0]])
    do('ink',stroke=stroke)
    data=do('move_selection',block_ids=['b1'],stroke_ids=['old'],dx=-50,dy=30)
    assert data['block_records'][0]['canvas_bounds']['x']==before['x']-50
    assert data['board']['ink'][0]['points']==[[-50,30],[-30,30]]
    part={**stroke,'id':'fragment','points':[[-50,30],[-45,30]]}
    assert do('replace_ink',ids=['old'],strokes=[part])['board']['ink']==[part]
    assert do('undo')['board']['ink'][0]['id']=='old'
    status,_,results=_dispatch(handler,'GET','/api/search?q=derivative')
    assert status==200 and results['matches'][0]['block_id']=='b1'


def test_local_query_stream_and_attachment_validation(server_ctx):
    import base64
    from lecture_planner.query_attachments import partial_answer_preview,parse_attachment
    handler,_=server_ctx
    status,ct,body=_dispatch(handler,'POST','/api/query-stream',{'run_id':'legacy-run-1','query':'derivative'})
    assert status==200 and 'ndjson' in ct
    final=json.loads(body.strip())
    assert final['type']=='final' and final['data']['code']=='ai_disabled'
    assert partial_answer_preview('{"sections":[{"heading":"Power rule","points":["First","Incomplete')=='Power rule\n• First'
    data=base64.b64encode(b'The formula is x squared').decode()
    assert parse_attachment({'name':'notes.txt','mime_type':'text/plain','data':data})==(None,'The formula is x squared')
    assert _dispatch(handler,'POST','/api/query-stream',{'run_id':'legacy-run-1','query':'help','attachment':{'name':'bad.zip','data':data}})[0]==400


def test_text_box_and_linked_connectors(server_ctx):
    handler,_=server_ctx
    rid='legacy-run-1'
    def do(action,**fields):
        _,_,data=_dispatch(handler,'GET','/api/runs/'+rid)
        status,_,reply=_dispatch(handler,'POST','/api/board',dict(action=action,run_id=rid,version=data.get('board_version',0),**fields))
        assert status==200,reply
        return _dispatch(handler,'GET','/api/runs/'+rid)[2]
    state=do('add',kind='text',title='Remark',body='Text box',bounds=dict(x=300,y=100,width=320,height=180))
    new=next(c for c in state['visible'] if c['title']=='Remark')
    assert new['kind']=='text'
    state=do('link',**{'from':'b1','to':new['id']})
    assert state['board']['connectors'][0]['to']==new['id']
    assert do('unlink',id='b1')['board']['connectors']==[]
    assert len(do('undo')['board']['connectors'])==1

def test_assistant_quiz_and_followup_stream(server_ctx, monkeypatch):
    from lecture_planner import provider
    _, runs = server_ctx
    monkeypatch.setenv('GEMINI_API_KEY', 'test-key')
    calls = []
    class Model:
        def __init__(self, model): self.model = model
        def generate(self, prompt, schema, **kwargs):
            calls.append((self.model, prompt))
            result = schema(sections=[dict(heading='Question 1',
                points=['What is the derivative of x squared?'], block_ids=['b1'], supplementary=False)])
            callback = kwargs.get('on_chunk')
            if callback:
                callback(None)
                callback(result.model_dump_json())
            return result
        def close(self): pass
    monkeypatch.setattr(provider, 'Gemini', Model)
    handler = make_handler(runs, JobManager(runs))
    status, ct, body = _dispatch(handler, 'POST', '/api/query-stream',
        dict(run_id='legacy-run-1', query='Quiz me', model='gemini-3.5-flash-lite',
             history=[['Previous question', 'Previous answer']]))
    events = [json.loads(line) for line in body.splitlines()]
    assert status == 200 and any(e['type']=='preview' for e in events)
    reply = events[-1]['data']
    assert reply['used_llm'] and reply['model']=='gemini-3.5-flash-lite'
    assert reply['sections'][0]['points']==['What is the derivative of x squared?']
    assert reply['sections'][0]['refs'][0]['id']=='b1'
    assert len(calls)==1 and 'ONE meaningful question' in calls[0][1]
    assert 'Previous question' in calls[0][1]

def test_assistant_no_silent_fallback(server_ctx, monkeypatch):
    from lecture_planner import provider
    _, runs = server_ctx
    handler = make_handler(runs, JobManager(runs))
    monkeypatch.delenv('GEMINI_API_KEY', raising=False)
    payload = dict(run_id='legacy-run-1', query='Quiz me')
    reply = json.loads(_dispatch(handler, 'POST', '/api/query-stream', payload)[2])['data']
    assert reply['code']=='missing_key' and 'answer' not in reply
    monkeypatch.setenv('GEMINI_API_KEY', 'test-key')
    class Model:
        def __init__(self, model): pass
        def generate(self, *args, **kwargs):
            error=RuntimeError('secret provider payload')
            error.code=429
            raise error
        def close(self): pass
    monkeypatch.setattr(provider, 'Gemini', Model)
    reply = json.loads(_dispatch(handler, 'POST', '/api/query-stream', payload)[2])['data']
    assert reply['code']==429 and 'quota' in reply['error']
    assert 'secret' not in str(reply) and 'answer' not in reply
    status, _, reply = _dispatch(handler, 'POST', '/api/query', {**payload, 'mode':'locate', 'query':'power rule'})
    assert status==200 and reply['matched_block_ids']==['b1']

def test_completed_draft_with_pending_quality_stage_is_resumable(server_ctx):
    from lecture_planner.runtime import PIPELINE_VERSION
    handler,runs=server_ctx
    folder=runs/"legacy-run-1"
    (folder/"manifest.json").write_text(json.dumps({"config":{"pipeline_version":PIPELINE_VERSION,"model":"gemini-3.5-flash-lite","video_id":"DEMO0000000"},
        "status":"needs_review","execution_completed":True,"stages":{"s1.extract":{"status":"completed"},"s1.author":{"status":"pending"}}}))
    status,_,payload=_dispatch(handler,'GET','/api/runs')
    assert status==200
    item=next(r for r in payload['resumable'] if r['run_id']=='legacy-run-1')
    assert item['status']=='pending_quality' and item['pending_stages']==['s1.author']

def test_quota_endpoint_returns_local_counters_not_credentials(server_ctx,monkeypatch,tmp_path):
    from lecture_planner.quota import QuotaLedger,quota_project_key
    monkeypatch.setenv("GEMINI_API_KEY","private-test-key")
    monkeypatch.delenv("GEMINI_QUOTA_PROJECT",raising=False)
    monkeypatch.setenv("GEMINI_QUOTA_DB",str(tmp_path/"quota.sqlite3"))
    key=quota_project_key("private-test-key")
    book=QuotaLedger();book.reserve_first(key,("gemini-3.5-flash-lite",),1000)
    handler,_=server_ctx
    status,_,data=_dispatch(handler,"GET","/api/quota")
    assert status==200 and data["configured"]
    row=next(x for x in data["models"] if x["model"]=="gemini-3.5-flash-lite")
    assert row["usage"]=={"rpm":1,"tpm":1000,"rpd":1}
    assert "private-test-key" not in json.dumps(data) and key not in json.dumps(data)
