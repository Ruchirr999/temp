"""Offline regressions for the minor-bugs and source-workflow update."""
import base64
import json
import shutil
import subprocess
import time
from pathlib import Path

import pytest
from lecture_planner import recordings,sources
from lecture_planner.job_store import acquire_worker
from lecture_planner.server import JobManager
from lecture_planner.tutor_context import rank,select_context
from test_server import server_ctx,_dispatch
from test_diagrams import fixture,Client
from lecture_planner.diagrams import export_diagrams


def test_blank_whiteboard_note_ink_delete_and_history(server_ctx):
    handler,_=server_ctx
    status,_,created=_dispatch(handler,'POST','/api/whiteboards',{'title':'My board'})
    assert status==201,created
    rid=created['run_id']
    route='/api/runs/'+rid
    def read():return _dispatch(handler,'GET',route)[2]
    def cmd(action,**fields):
        status,_,reply=_dispatch(handler,'POST','/api/board',dict(run_id=rid,action=action,version=read()['board_version'],**fields))
        assert status==200,reply
        return reply
    assert read()['visible']==[] and read()['history_state']=={'can_undo':False,'can_redo':False}
    assert any(row['kind']=='whiteboard' and row['run_id']==rid for row in _dispatch(handler,'GET','/api/runs')[2]['runs'])
    bounds=dict(x=0,y=0,width=300,height=200)
    cmd('add',title='First note',body='Code:\n```python\nprint(1)\n```',bounds=bounds)
    note=read()['visible'][0]['id']
    cmd('add',title='Second note',body='Text',bounds={**bounds,'x':400})
    other=read()['visible'][1]['id']
    cmd('link',**{'from':note,'to':other})
    cmd('ink',stroke=dict(id='ink1',tool='pen',color='#222222',width=2,points=[[10,20],[30,40]]))
    cmd('delete_selection',block_ids=[note],stroke_ids=['ink1'])
    assert [b['id'] for b in read()['visible']]==[other]
    assert not read()['board']['connectors'] and not read()['board']['ink']
    reply=cmd('undo')
    assert reply['can_redo'] and len(read()['visible'])==2
    assert read()['board']['ink'][0]['id']=='ink1' and len(read()['board']['connectors'])==1
    cmd('redo')
    assert len(read()['visible'])==1
    cmd('undo')
    edge=read()['board']['connectors'][0]['id']
    cmd('unlink_edge',id=edge)
    assert not read()['board']['connectors'] and not read()['history_state']['can_redo']
    cmd('undo')
    assert read()['board']['connectors'][0]['id']==edge


def test_queue_submissions_wait_and_cancel(tmp_path):
    manager=JobManager(tmp_path)
    slot=acquire_worker(tmp_path)
    try:
        a=manager.start_run({'demo':True,'idempotency_key':'a'})
        b=manager.start_run({'demo':True,'idempotency_key':'b'})
        c=manager.start_run({'demo':True,'idempotency_key':'c'})
        assert manager.get(a['job_id'])['status']=='queued'
        assert manager.get(b['job_id'])['queue_position']==2
        assert manager.cancel(c['job_id'])['status']=='cancel_requested'
    finally:slot.close()
    deadline=time.monotonic()+20
    while time.monotonic()<deadline:
        states=[manager.get(x['job_id'])['status'] for x in (a,b,c)]
        if states==['completed','completed','cancelled']:break
        time.sleep(.1)
    assert states==['completed','completed','cancelled'],states
    assert (tmp_path/a['run_id']/'result.json').exists()
    assert (tmp_path/b['run_id']/'result.json').exists()
    assert not (tmp_path/c['run_id']/'result.json').exists()


def test_diagram_omitted_without_visual_relationship(tmp_path):
    evidence,plan=fixture()
    for e in evidence.evidence:
        if e.kind=='diagram':e.kind='explanation'
    d=plan.diagrams[0];d.connections=[];d.elements=[]
    client=Client()
    asset=export_diagrams(plan,evidence,'',tmp_path,client)[0]
    assert asset['status']=='omitted_not_needed' and asset['svg'] is None
    assert not client.calls
    assert plan.blocks[0].elements


def test_tutor_focus_and_global_context():
    blocks=[dict(id=str(i),order=i,title=('Eigenvectors' if i==20 else f'Concept {i}'),
                 learning_objective='Understand this',evidence_ids=[],elements=[
                     dict(kind='explanation',objective='Explain',key_points=['fact'],body_markdown='x'*1000,evidence_ids=[])])
            for i in range(1,41)]
    ranked=rank('Explain eigenvectors please',blocks,{})
    assert ranked[0][2]['id']=='20'
    context,_,brief=select_context('Quiz me',blocks,[],{},limit=5000)
    assert brief and len(context)>2 and context[-1]['order']>20
    assert all('body_markdown' not in b['elements'][0] for b in context)
    with pytest.raises(ValueError,match='Selected notes'):
        select_context('Explain',blocks,[],{},selected=True,limit=300)


def test_nptel_resolves_only_one_public_lecture(monkeypatch):
    url='https://nptel.ac.in/courses/123'
    monkeypatch.setattr(sources,'_public_page',lambda _:('text/html','<iframe src="//www.youtube-nocookie.com/embed/abcdefghijk"></iframe><a href="http://[">broken</a>'))
    assert sources.nptel_video(url)=='https://www.youtube.com/watch?v=abcdefghijk'
    monkeypatch.setattr(sources,'_public_page',lambda _:('text/html','<a href="https://youtu.be/abcdefghijk">one</a><a href="https://youtu.be/12345678901">two</a>'))
    with pytest.raises(sources.Problem,match='exactly one'):sources.nptel_video(url)
    with pytest.raises(sources.Problem,match='public NPTEL'):sources.nptel_video('https://nptel.ac.in.example.org')


def test_chunked_upload_idempotency_and_workspace_isolation(tmp_path):
    data=b'1234567890'
    root=tmp_path/'a'
    ident=recordings.upload(root,dict(action='start',name='sample.webm',size=len(data)))['recording_id']
    def action(action,**kw):return recordings.upload(root,dict(action=action,recording_id=ident,**kw))
    assert action('status')['offset']==0
    assert action('append',offset=0,data=base64.b64encode(data[:5]).decode())['offset']==5
    assert action('append',offset=0,data=base64.b64encode(data[:5]).decode())['offset']==5
    with pytest.raises(sources.Problem):action('append',offset=3,data='YWJj')
    with pytest.raises(sources.Problem):recordings.upload(tmp_path/'b',dict(action='status',recording_id=ident))
    with pytest.raises(sources.Problem):recordings.read_recording(root,ident,lambda *a,**k:None,lambda *a:None)
    assert action('append',offset=5,data=base64.b64encode(data[5:]).decode())['complete']
    assert action('status')['complete']


@pytest.mark.skipif(not shutil.which('ffmpeg') or not shutil.which('ffprobe'),reason='FFmpeg not installed')
@pytest.mark.parametrize('ext',['mp4','webm'])
def test_recording_real_media_preprocessing_with_mock_inference(tmp_path,ext):
    media=tmp_path/('sample.'+ext)
    codec=['-c:v','libx264','-c:a','aac'] if ext=='mp4' else ['-c:v','libvpx','-c:a','libopus','-live','1']
    subprocess.run(['ffmpeg','-v','error','-y','-f','lavfi','-i','color=c=blue:s=320x240:r=12',
                    '-f','lavfi','-i','sine=frequency=440:sample_rate=48000','-t','1.5',*codec,str(media)],
                    check=True,capture_output=True,timeout=30)
    raw=media.read_bytes();root=tmp_path/'runs'
    rid=recordings.upload(root,dict(action='start',name=media.name,size=len(raw)))['recording_id']
    recordings.upload(root,dict(action='append',recording_id=rid,offset=0,data=base64.b64encode(raw).decode()))
    calls=[]
    def fake(prompt,schema,**kwargs):
        payload=kwargs['attachment']
        assert payload[0]=='video/mp4' and payload[1][4:8]==b'ftyp'
        calls.append(prompt)
        return sources.Readings(items=[dict(location='clip',notes='Synthetic demonstration')])
    units=recordings.read_recording(root,rid,fake,lambda _:None)
    assert len(calls)==1 and len(units)==1
    assert units[0].start==0 and units[0].end in (2,3) and units[0].url==''
    clip=root/'.recordings'/rid/'clip-0.mp4'
    result=subprocess.run(['ffprobe','-v','error','-show_entries','stream=codec_type','-of','json',str(clip)],capture_output=True,check=True,timeout=20)
    assert {s['codec_type'] for s in json.loads(result.stdout)['streams']}=={'video','audio'}


def test_recording_storage_list_and_explicit_delete(tmp_path):
    root=tmp_path/'root'
    rid=recordings.upload(root,dict(action='start',name='sample.mp4',size=3))['recording_id']
    recordings.upload(root,dict(action='append',recording_id=rid,offset=0,data='YWJj'))
    assert recordings.upload(root,dict(action='list'))['recordings'][0]['complete']
    slot=acquire_worker(root)
    try:
        with pytest.raises(sources.Problem,match='active'):
            recordings.upload(root,dict(action='discard',recording_id=rid))
    finally:slot.close()
    assert recordings.upload(root,dict(action='discard',recording_id=rid))['discarded']
    assert not recordings.upload(root,dict(action='list'))['recordings']


def test_unstarted_queue_request_can_be_retried_after_restart(tmp_path):
    from lecture_planner.job_store import JobJournal
    from uuid import uuid4
    job_id=str(uuid4())
    JobJournal(tmp_path).write(dict(job_id=job_id,run_id=str(uuid4()),status='queued',created_at=time.time(),
        submission={'demo':True,'chapter_id':'Queued demo'},model='auto',url='',logs=''))
    manager=JobManager(tmp_path)
    assert manager.get(job_id)['status']=='failed'
    assert manager.unstarted_requests()[0]['job_id']==job_id
    new=manager.start_run({'retry_job_id':job_id,'idempotency_key':'retry-demo'})
    deadline=time.monotonic()+10
    while time.monotonic()<deadline and manager.get(new['job_id'])['status'] not in ('completed','failed'):
        time.sleep(.1)
    assert manager.get(new['job_id'])['status']=='completed'
    assert not manager.unstarted_requests()
