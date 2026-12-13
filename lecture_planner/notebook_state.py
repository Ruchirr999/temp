"""Read-only generation reconciliation; never discard edited content on resume."""
from copy import deepcopy
from .models import NoteBlock
from .block_records import BlockRevision, block_hash, search_text
from .validation import content_hash


def generation_hash(data):
    return content_hash({key:data.get(key) for key in ('plan','evidence','diagram_assets','audit')})


def reconcile_generation(edited, generated):
    """Merge only exact, compatible source/identity matches.

    On structural changes preserve the user's complete board and expose the
    newer immutable generation for review rather than guessing correspondence.
    """
    revision=generation_hash(generated)
    source=edited.setdefault('source',{})
    if source.get('generation_base')==revision:
        return edited
    old_blocks={b['id']:b for b in edited['plan']['blocks']}
    new_blocks={b['id']:b for b in generated['plan']['blocks']}
    records={r['local_id']:r for r in edited['block_records']}
    old_diagrams={d['id']:d for d in edited['plan']['diagrams']}
    new_diagrams={d['id']:d for d in generated['plan']['diagrams']}
    conflicts=[]
    # A first read of a legacy overlay should not create a version unless a
    # known generated field actually changed.
    changed=False
    if (edited['evidence']!=generated['evidence'] or old_blocks.keys()!=new_blocks.keys()
            or not set(old_diagrams)<=set(new_diagrams)
            or any(old_diagrams[k]!=new_diagrams[k] for k in old_diagrams)):
        conflicts.append('Source evidence or block/diagram identities changed. Review the new generated version before merging.')
    else:
        for bid,current in old_blocks.items():
            rec=records[bid]
            new=new_blocks[bid]
            baseline=rec['revisions'][0]['content']
            # Respect later edits, including an intentional undo; only merge
            # content if the generated baseline actually differs.
            if new==current or new==baseline:
                continue
            if rec['edit_source']!='ai_generated' or any(r['edit_source']!='ai_generated' for r in rec['revisions']):
                conflicts.append('Generated content changed for edited block '+bid+'. Your edit was retained.')
                continue
            # Reuse the exact structure only; no guessed new prerequisites or references.
            fields=('id','order','topic_ids','evidence_ids','prerequisite_block_ids')
            if any(current[k]!=new[k] for k in fields):
                conflicts.append('Generated references changed for block '+bid+'. Review required.')
                continue
            if {(e['id'],e.get('diagram_id')) for e in current['elements']} != {(e['id'],e.get('diagram_id')) for e in new['elements']}:
                conflicts.append('Generated element identities changed for block '+bid+'. Review required.')
                continue
            candidate=NoteBlock.model_validate(new)
            rev=BlockRevision(revision=rec['revision']+1,parent_revision=rec['revision'],
                edit_source='ai_generated',prompt=None,model=generated.get('source',{}).get('model'),
                content_hash=block_hash(candidate),content=candidate)
            rec.update(revision=rev.revision,content_hash=rev.content_hash,
                       search_text=search_text(candidate),edit_source=rev.edit_source)
            rec['revisions'].append(rev.model_dump(mode='json'))
            current.clear();current.update(deepcopy(new));changed=True
        # Asset refresh is safe only for identical retained diagram specs.
        refreshed=[a for a in generated.get('diagram_assets',[]) if a.get('diagram_id') in old_diagrams]
        if refreshed!=edited.get('diagram_assets',[]):
            edited['diagram_assets']=deepcopy(refreshed);changed=True
    if conflicts:
        edited['status']='needs_review'
        source['generation_conflicts']=conflicts
    else:
        source.pop('generation_conflicts',None)
    source['generation_base']=revision
    if changed:
        edited['status']='needs_review'
        edited.setdefault('metrics',{})['stale_after_edit']=True
        # Pre-reconciliation undo snapshots must not roll back a generation
        # revision. Archive them in the stored overlay before the next mutation.
        edited['history']={'undo':[],'redo':[]}
        edited['board_version']=edited.get('board_version',0)+1
        source['generation_refresh']='Updated compatible generated content; previous undo history archived on next save.'
    return edited
