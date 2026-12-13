"""User-owned additions and annotations, separate from lecture evidence."""
from copy import deepcopy
from uuid import uuid4
import math
from typing import Literal
from pydantic import Field
from .models import Record
from .block_records import CanvasBounds, BlockRevision, block_hash, search_text
from .models import NoteBlock


class Stroke(Record):
    id: str = Field(pattern=r'^[a-zA-Z0-9-]{1,64}$')
    color: str = Field(pattern=r'^#[0-9a-fA-F]{6}$')
    width: float = Field(gt=0,le=1000)
    opacity: float | None = Field(default=None,ge=0.05,le=1)
    tool: Literal['pen','marker']
    points: list[tuple[float,float]] = Field(min_length=1,max_length=6000)


def visible(data):
    board=data.get('board',{})
    hidden=set(board.get('hidden',[]))
    rows=[]
    for b in data['plan']['blocks']+board.get('cards',[]):
        if b['id'] in hidden:
            continue
        b=deepcopy(b)
        rows.append(b)
    return rows


def snapshot(data):
    return {k:v for k,v in data.items() if k not in ('history','board_version','evidence','diagram_assets')}


def history_state(data):
    history=data.get('history',{})
    return {'can_undo':bool(history.get('undo')), 'can_redo':bool(history.get('redo'))}


def remember(data,old):
    history=data.setdefault('history',{})
    history['undo']=(history.get('undo',[])+[old])[-30:]
    history['redo']=[]
    data['board_version']=data.get('board_version',0)+1


def change(data,p):
    action=p['action']
    if action in ('undo','redo'):
        history=data.get('history',{})
        if not history.get(action): raise ValueError('Nothing to '+action)
        previous=deepcopy(history[action].pop())
        recent=deepcopy(data.get('source',{}).get('recent_board_commands',{}))
        # Undo/redo restores content and geometry, never rewinds revision identity.
        current={r['local_id']:r for r in data['block_records']}
        for rec in previous['block_records']:
            old=current.get(rec['local_id'])
            if not old: continue
            target=NoteBlock.model_validate(rec['revisions'][-1]['content'])
            if old['revisions'][-1]['content'] != rec['revisions'][-1]['content']:
                revision=BlockRevision(revision=old['revision']+1,parent_revision=old['revision'],
                    edit_source='manual',prompt=None,model=None,content_hash=block_hash(target),content=target)
                rec.update(revision=revision.revision,content_hash=revision.content_hash,
                           search_text=search_text(target),edit_source='manual',
                           revisions=deepcopy(old['revisions'])+[revision.model_dump(mode='json')])
            else:
                for key in ('revision','revisions','content_hash','search_text','edit_source'):
                    rec[key]=deepcopy(old[key])
        history.setdefault('undo' if action=='redo' else 'redo',[]).append(snapshot(data))
        for k in snapshot(data):
            del data[k]
        data.update(previous)
        data.setdefault('source',{})['recent_board_commands']=recent
        data['board_version']+=1
        return
    board=data.setdefault('board',{})
    cards=board.setdefault('cards',[])
    rows=visible(data)
    target=p.get('id')
    by_id={b['id']:b for b in rows}
    if action=='ink':
        stroke=Stroke.model_validate(p['stroke'])
        if any(s['id']==stroke.id for s in board.get('ink',[])):
            raise ValueError("Duplicate stroke ID")
        board.setdefault('ink',[]).append(stroke.model_dump(mode='json',exclude_none=True))
    elif action=='erase':
        ids=p.get('ids',[target])
        if not isinstance(ids,list) or not ids or any(not isinstance(i,str) for i in ids):
            raise ValueError("Invalid stroke selection")
        removed=set(ids)
        if not removed <= {s['id'] for s in board.get('ink',[])}:
            raise ValueError("Unknown stroke")
        board['ink']=[s for s in board.get('ink',[]) if s['id'] not in removed]
    elif action=='replace_ink':
        ids=p.get('ids')
        if not isinstance(ids,list) or not ids or any(not isinstance(i,str) for i in ids):
            raise ValueError("Invalid stroke selection")
        replacement=[Stroke.model_validate(x).model_dump(mode='json',exclude_none=True) for x in p.get('strokes',[])]
        original=board.get('ink',[])
        if not set(ids) <= {s['id'] for s in original}:
            raise ValueError("Unknown stroke")
        keep=[s for s in original if s['id'] not in set(ids)]
        all_ids=[s['id'] for s in keep+replacement]
        if len(all_ids)!=len(set(all_ids)):
            raise ValueError("Duplicate stroke ID")
        board['ink']=keep+replacement
    elif action=='move_selection':
        dx,dy=p.get('dx'),p.get('dy')
        if not all(isinstance(v,(int,float)) and not isinstance(v,bool) and math.isfinite(v) for v in (dx,dy)):
            raise ValueError("Invalid movement")
        notes,ink=p.get('block_ids',[]),p.get('stroke_ids',[])
        if not all(isinstance(v,list) and all(isinstance(i,str) for i in v) for v in (notes,ink)):
            raise ValueError("Invalid selection")
        if not set(notes)<=by_id.keys() or not set(ink)<={s['id'] for s in board.get('ink',[])}:
            raise ValueError("Unknown selection")
        for bid in set(notes):
            b=by_id[bid]
            rec=next((r for r in data['block_records'] if r['local_id']==bid),None)
            bounds=b.get('bounds') or rec['canvas_bounds']
            bounds=CanvasBounds.model_validate({**bounds,'x':bounds['x']+dx,'y':bounds['y']+dy}).model_dump()
            if 'bounds' in b: next(c for c in cards if c['id']==bid)['bounds']=bounds
            else: rec['canvas_bounds']=bounds
        for stroke in board.get('ink',[]):
            if stroke['id'] in ink:
                stroke['points']=[[x+dx,y+dy] for x,y in stroke['points']]
                Stroke.model_validate(stroke)
    elif action=='link':
        source,destination=p.get('from'),p.get('to')
        if source==destination or source not in by_id or destination not in by_id:
            raise ValueError("Choose two different visible blocks")
        connections=board.setdefault('connectors',[])
        if not any(c['from']==source and c['to']==destination for c in connections):
            connections.append({'id':str(uuid4()),'from':source,'to':destination})
    elif action=='unlink_edge':
        connections=board.get('connectors',[])
        if not any(c['id']==target for c in connections): raise ValueError('Unknown connector')
        board['connectors']=[c for c in connections if c['id']!=target]
    elif action=='unlink':
        if target not in by_id:raise ValueError("Unknown block")
        board['connectors']=[c for c in board.get('connectors',[]) if target not in (c['from'],c['to'])]
    elif action=='style':
        if target not in by_id: raise ValueError("Unknown block")
        style=board.setdefault('styles',{}).setdefault(target,{})
        if 'tone' in p:
            if p['tone'] not in ('default','mint','blue','lavender','amber','rose'): raise ValueError("Invalid note color")
            style['tone']=p['tone']
        if 'collapsed' in p:
            if not isinstance(p['collapsed'],bool): raise ValueError("Invalid collapse state")
            style['collapsed']=p['collapsed']
    elif action=='clear':
        board['ink']=[]
    elif action in ('delete','delete_selection'):
        targets=[target] if action=='delete' else p.get('block_ids',[])
        strokes=[] if action=='delete' else p.get('stroke_ids',[])
        if not all(isinstance(v,list) and all(isinstance(i,str) for i in v) for v in (targets,strokes)):
            raise ValueError('Invalid selection')
        if not (targets or strokes) or not set(targets)<=by_id.keys() or not set(strokes)<={s['id'] for s in board.get('ink',[])}:
            raise ValueError('Selection changed')
        board.setdefault('hidden',[]).extend(dict.fromkeys(targets))
        board['connectors']=[c for c in board.get('connectors',[]) if c['from'] not in targets and c['to'] not in targets]
        board['ink']=[s for s in board.get('ink',[]) if s['id'] not in strokes]
    elif action in ('add','copy'):
        body=p.get('body','')
        if not isinstance(body,str): raise ValueError()
        card=deepcopy(by_id[target]) if action=='copy' else dict(
            title='Note',learning_objective='',evidence_ids=[],elements=[
                dict(id='body',kind='note',objective='',body_markdown=body,key_points=[],evidence_ids=[])])
        card.update(id=str(uuid4()),order=1+max((b['order'] for b in data['plan']['blocks']+cards),default=0))
        if action=='add' and p.get('kind')=='text':card['kind']='text'
        card['title']=card['title']+' (copy)' if action=='copy' else p['title'].strip() or 'Note'
        card['bounds']=CanvasBounds.model_validate(p['bounds']).model_dump()
        cards.append(card)
    elif action=='write':
        b=by_id[target]
        values=p['values']
        if set(values)!={e['id'] for e in b['elements']} or any(not isinstance(v,str) for v in values.values()):
            raise ValueError()
        if target in {c['id'] for c in cards}:
            card=next(c for c in cards if c['id']==target)
            card['title']=p['title'].strip() or 'Note'
            card['evidence_ids']=[]
            card['provenance']='user_edited'
            for el in card['elements']:
                el.update(body_markdown=values[el['id']],key_points=[values[el['id']]],latex=None,evidence_ids=[])
        else:
            from .assistant import commit_revision
            rec=next(r for r in data['block_records'] if r['local_id']==target)
            for el in b['elements']:
                text=values[el['id']]
                latex=el.get('latex')
                if latex and text.endswith('$$'+latex+'$$'):
                    text=text[:-(len(latex)+4)].rstrip()
                elif latex:
                    el['latex']=None
                el.update(body_markdown=text,key_points=[text])
            commit_revision(data,rec,NoteBlock.model_validate(b),None,None)
    elif action in ('layout','grid'):
        if action=='layout' and target not in by_id:
            raise ValueError("Unknown block")
        for i,b in enumerate(rows):
            if action=='layout' and b['id']!=target: continue
            bounds=CanvasBounds.model_validate(p['bounds'] if action=='layout' else
                dict(x=40+i%2*510,y=40+i//2*440,width=460,height=340)).model_dump()
            if 'bounds' in b:
                next(c for c in cards if c['id']==b['id'])['bounds']=bounds
            else:
                next(r for r in data['block_records'] if r['local_id']==b['id'])['canvas_bounds']=bounds
    else:
        raise ValueError()
