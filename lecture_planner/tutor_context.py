"""Bounded, source-aware tutor retrieval without a second AI call."""
import json
import re

STOP=set('a an the is are was were be been of to from for in on at and or with this that these those it as by do does did can could would should what which why how explain about please me my lecture notes chapter'.split())


def terms(text):
    return {x for x in re.findall(r'\w+',text.casefold()) if len(x)>1 and x not in STOP}


def rank(query,blocks,evidence_map):
    wanted=terms(query)
    rows=[]
    for b in blocks:
        title=terms(b.get('title',''))
        body=terms(' '.join([b.get('learning_objective','')]+[
            e.get('body_markdown') or ' '.join(e.get('key_points',[])) for e in b.get('elements',[])]
            +[evidence_map.get(i,{}).get('statement','') for i in b.get('evidence_ids',[])]))
        score=4*len(wanted&title)+len(wanted&body)
        if score:rows.append((score,b['order'],b))
    return sorted(rows,key=lambda row:(-row[0],row[1]))


def compact(block,brief=False):
    out={k:block[k] for k in ('id','title','order','learning_objective','evidence_ids','provenance') if k in block}
    out['elements']=[]
    for el in block['elements']:
        row={k:el[k] for k in ('kind','objective','key_points','latex','evidence_ids') if k in el}
        if not brief and el.get('body_markdown'):row['body_markdown']=el['body_markdown']
        out['elements'].append(row)
    return out


def select_context(query,blocks,ranked,evidence_map,selected=False,history=None,limit=24_000):
    """Prioritize exact concepts for focused questions and compact coverage for quizzes.
    Selected notes are never silently shortened or broadened.
    """
    broad=bool(re.search(r'\b(quiz|summari[sz]e|overview|test me|revise|revision|key concepts)\b',query,re.I))
    if history and any(re.search(r'\bquiz\b',q,re.I) for q,_ in history):broad=True
    def evidence_for(rows):
        ids=dict.fromkeys(i for b in rows for i in b.get('evidence_ids',[]) if i in evidence_map)
        return [evidence_map[i] for i in ids]
    def fits(rows):
        return len(json.dumps([rows,evidence_for(rows)],ensure_ascii=False))<=limit
    if selected:
        rows=[compact(b) for b in blocks]
        if not fits(rows):raise ValueError('Selected notes exceed the assistant context budget. Choose fewer notes.')
        return rows,evidence_for(rows),False
    if not blocks:return [],[],False
    priority=list(dict.fromkeys(b['id'] for b in ranked+blocks))
    lookup={b['id']:b for b in blocks}
    if broad:
        full=[compact(b,brief=True) for b in blocks]
        if fits(full):return full,evidence_for(full),True
        # Spread coverage across the actual lecture, not just the first segment.
        indices=list(dict.fromkeys(round(i*(len(blocks)-1)/max(1,min(len(blocks),24)-1)) for i in range(min(len(blocks),24))))
        priority=list(dict.fromkeys([b['id'] for b in ranked[:3]]+[blocks[i]['id'] for i in indices]+priority))
    rows=[]
    for bid in priority:
        row=compact(lookup[bid],brief=broad)
        if not fits(rows+[row]) and not broad:row=compact(lookup[bid],brief=True)
        if fits(rows+[row]):rows.append(row)
        if len(rows)>=40:break
    if not rows:raise ValueError('Notes exceed the assistant context budget; choose a smaller section.')
    rows.sort(key=lambda b:b['order'])
    return rows,evidence_for(rows),broad
