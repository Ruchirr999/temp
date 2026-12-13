"""Conservative overlap reconciliation: only exact content equivalence, never discard evidence."""
from .models import BlockPlan
from .validation import content_hash, validate_plan


def _span(block, evidence):
    spans = [s for eid in block.evidence_ids for s in evidence[eid].spans]
    return (min(s.start_seconds for s in spans), max(s.end_seconds for s in spans)) if spans else None


def _diagram_signature(d):
    return content_hash(d.model_dump(mode="json", exclude={"id", "evidence_ids"}))


def _signature(b, diagrams, evidence):
    # No title similarity heuristic. Distinct equations, prose, examples, diagram
    # specs or teaching objectives keep distinct blocks.
    payload = {"title": b.title, "objective": b.learning_objective, "elements": []}
    for el in b.elements:
        x = el.model_dump(mode="json", exclude={"id", "evidence_ids", "diagram_id"})
        x["observations"] = sorted(content_hash(evidence[eid].model_dump(mode="json", exclude={"id", "topic_id", "spans"})) for eid in el.evidence_ids)
        x["diagram"] = _diagram_signature(diagrams[el.diagram_id]) if el.diagram_id else None
        payload["elements"].append(x)
    return content_hash(payload)


def reconcile(evidence, plan):
    ev = {e.id: e for e in evidence.evidence}
    diagrams = {d.id: d.model_copy(deep=True) for d in plan.diagrams}
    kept, aliases, signatures = [], {}, {}
    for initial in sorted(plan.blocks, key=lambda b: b.order):
        b = initial.model_copy(deep=True)
        sig = _signature(b, diagrams, ev)
        span = _span(b, ev)
        duplicate = None
        for prev in signatures.get(sig, []):
            other = _span(prev, ev)
            if (prev.id.split("_", 1)[0] != b.id.split("_", 1)[0]
                    and span and other and min(span[1], other[1]) > max(span[0], other[0])):
                duplicate = prev
                break
        if duplicate is None:
            kept.append(b)
            signatures.setdefault(sig, []).append(b)
            aliases[b.id] = b.id
            continue
        aliases[b.id] = duplicate.id
        duplicate.topic_ids = list(dict.fromkeys(duplicate.topic_ids + b.topic_ids))
        duplicate.evidence_ids = list(dict.fromkeys(duplicate.evidence_ids + b.evidence_ids))
        duplicate.prerequisite_block_ids = list(dict.fromkeys(duplicate.prerequisite_block_ids + b.prerequisite_block_ids))
        for previous, current in zip(duplicate.elements, b.elements):
            previous.evidence_ids = list(dict.fromkeys(previous.evidence_ids + current.evidence_ids))
            if previous.diagram_id:
                a, d = diagrams[previous.diagram_id], diagrams[current.diagram_id]
                a.evidence_ids = list(dict.fromkeys(a.evidence_ids + d.evidence_ids))
    # Order by source time; unknown spans retain their original relative position after timed blocks.
    # Keep original topological order where a prerequisite would otherwise be moved forward.
    ranks = {b.id: b.order for b in kept}
    for b in kept:
        b.prerequisite_block_ids = list(dict.fromkeys(
            aliases.get(p, p) for p in b.prerequisite_block_ids
            if aliases.get(p, p) != b.id))
    pending = {b.id: b for b in kept}
    ordered, done = [], set()
    while pending:
        ready = [b for b in pending.values() if set(b.prerequisite_block_ids) <= done]
        if not ready:
            # A duplicate may introduce a cycle; preserve original plan rather than dropping a dependency.
            validate_plan(evidence, plan)
            return plan, {b.id: b.id for b in plan.blocks}
        b = min(ready, key=lambda b: ((_span(b, ev) or (float("inf"),))[0], ranks[b.id]))
        b.order = len(ordered) + 1
        ordered.append(b)
        done.add(b.id)
        del pending[b.id]
    used = {el.diagram_id for b in ordered for el in b.elements if el.diagram_id}
    covered = {eid for b in ordered for eid in b.evidence_ids}
    result = BlockPlan(blocks=ordered, diagrams=[d for d in diagrams.values() if d.id in used],
                       excluded_evidence=[e for e in plan.excluded_evidence if e.evidence_id not in covered],
                       uncertainties=plan.uncertainties)
    try:
        validate_plan(evidence, result)
    except ValueError:
        validate_plan(evidence, plan)
        return plan, {b.id: b.id for b in plan.blocks}
    return result, aliases


def consolidate_neighboring_topics(evidence, plan):
    """Group identical topic titles from adjacent source clips without dropping distinct elements.

    Exact reconciliation remains separate. Here we merge block containers, not approximate
    evidence. A same-title block far away, or a dependency-cycle risk, is left intact.
    """
    import re
    ev={x.id:x for x in evidence.evidence}
    def title(b):return re.sub(r"[^\w]+"," ",b.title.casefold()).strip()
    def clips(b):
        return {int(m.group(1)) for eid in b.evidence_ids if (m:=re.match(r"s(\d+)_",eid))}
    result=plan.model_copy(deep=True)
    kept=[];aliases={};groups=[]
    for block in sorted(result.blocks,key=lambda b:b.order):
        source=clips(block)
        match=next((b for b in kept if title(b)==title(block) and
                    any(abs(i-j)==1 for i in clips(b) for j in source)),None)
        if match is None:
            kept.append(block);aliases[block.id]=block.id;continue
        aliases[block.id]=match.id
        groups.append({"kept":match.id,"merged":block.id,"reason":"Same topic in neighboring source clips; content retained"})
        match.topic_ids=list(dict.fromkeys(match.topic_ids+block.topic_ids))
        match.evidence_ids=list(dict.fromkeys(match.evidence_ids+block.evidence_ids))
        match.prerequisite_block_ids=list(dict.fromkeys(match.prerequisite_block_ids+block.prerequisite_block_ids))
        if block.learning_objective!=match.learning_objective:
            match.learning_objective+=" "+block.learning_objective
        for el in block.elements:
            # Only identical, non-diagram elements can be collapsed; unique teaching material remains.
            sig=el.model_dump(mode="json",exclude={"id","evidence_ids"})
            previous=next((x for x in match.elements if not el.diagram_id and x.model_dump(mode="json",exclude={"id","evidence_ids"})==sig),None)
            if previous:
                previous.evidence_ids=list(dict.fromkeys(previous.evidence_ids+el.evidence_ids))
            else:
                ids={x.id for x in match.elements}
                if el.id in ids:
                    n=2
                    while f"{el.id}_{n}" in ids:n+=1
                    el.id=f"{el.id}_{n}"
                match.elements.append(el)
    if not groups:return plan,[]
    for b in kept:
        b.prerequisite_block_ids=list(dict.fromkeys(aliases.get(p,p) for p in b.prerequisite_block_ids if aliases.get(p,p)!=b.id))
    pending=list(kept);ordered=[];done=set()
    while pending:
        ready=next((b for b in pending if set(b.prerequisite_block_ids)<=done),None)
        if ready is None:return plan,[]
        pending.remove(ready);ready.order=len(ordered)+1;ordered.append(ready);done.add(ready.id)
    result.blocks=ordered
    try:validate_plan(evidence,result)
    except ValueError:return plan,[]
    return result,groups
