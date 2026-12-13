from .models import BlockPlan, ContentElement
from .validation import validate_plan


def repair_diagram_references(evidence, plan):
    """Repair only unambiguous links to existing semantic diagram specs.

    Keep explanation, derivation and example elements (and their formulas)
    intact. Give each referenced visual its own diagram element carrying the
    spec's actual source IDs. Never manufacture a spec or source reference.
    All other invariants still require strict validation.
    """
    try:
        validate_plan(evidence, plan)
        return plan
    except ValueError:
        pass
    result=plan.model_copy(deep=True)
    facts={ev.id:ev for ev in evidence.evidence}
    diagrams={d.id:d for d in result.diagrams}
    if len(diagrams)!=len(result.diagrams):
        raise ValueError("Ambiguous duplicate diagram IDs")
    used=set()

    def link(block, diagram):
        if not set(diagram.evidence_ids)<=facts.keys():
            raise ValueError("Unknown diagram evidence")
        refs=list(dict.fromkeys(diagram.evidence_ids))
        # A separate element protects the original instructional explanation.
        existing=next((el for el in block.elements if el.kind=='diagram' and el.diagram_id==diagram.id),None)
        if existing:
            existing.evidence_ids=list(dict.fromkeys(existing.evidence_ids+refs))
        else:
            ids={el.id for el in block.elements}
            base='visual_'+diagram.id
            eid=base
            counter=1
            while eid in ids:
                counter+=1;eid=f'{base}_{counter}'
            block.elements.append(ContentElement(id=eid,kind='diagram',diagram_id=diagram.id,
                objective=diagram.purpose,key_points=[facts[r].statement for r in refs],
                evidence_ids=refs))
        block.evidence_ids=list(dict.fromkeys(block.evidence_ids+refs))
        block.topic_ids=list(dict.fromkeys(block.topic_ids+[facts[r].topic_id for r in refs]))
        used.add(diagram.id)

    for block in result.blocks:
        # Prefer existing typed elements, then relocate erroneous cross-kind links.
        for el in list(block.elements):
            if el.diagram_id and el.diagram_id not in diagrams:
                raise ValueError("Unknown diagram reference")
            if el.kind=='diagram' and el.diagram_id:
                diagram=diagrams[el.diagram_id]
                if not set(diagram.evidence_ids)<=facts.keys():
                    raise ValueError("Unknown diagram evidence")
                el.evidence_ids=list(dict.fromkeys(el.evidence_ids+diagram.evidence_ids))
                link(block,diagram)
        for el in list(block.elements):
            if el.kind!='diagram' and el.diagram_id:
                diagram=diagrams[el.diagram_id]
                el.diagram_id=None
                link(block,diagram)
    for diagram in result.diagrams:
        if diagram.id in used:
            continue
        # An orphan spec can only be attached where known evidence overlaps.
        owners=[b for b in result.blocks if set(b.evidence_ids)&set(diagram.evidence_ids)]
        if not owners:
            raise ValueError("Unused diagram has no matching block evidence")
        owner=max(owners,key=lambda b:len(set(b.evidence_ids)&set(diagram.evidence_ids)))
        link(owner,diagram)
    # Do not resolve unrelated validation failures by deleting exclusions or evidence.
    validate_plan(evidence,result)
    return result


def validate_or_repair_plan(evidence, plan, client, raw_path=None):
    try:
        return repair_diagram_references(evidence,plan)
    except ValueError as exc:
        problem = str(exc)
    if client is None:
        raise ValueError(problem)
    print(f'Repairing plan references (one attempt): {problem}', flush=True)
    repaired = client.generate(
        'Correct this block plan to satisfy the validation error. Preserve all learning content. '
        'Use ONLY evidence IDs present in the evidence data. Exclusions may only reference existing '
        'evidence IDs; source gaps or non-instructional time ranges belong in uncertainties, not exclusions. '
        'Every evidence ID must be covered or explicitly excluded, never both. Keep diagram and element '
        'references consistent. Only elements of kind diagram may have diagram_id; preserve explanation, '
        'example and derivation elements and create separate diagram elements containing all diagram evidence IDs. '
        'Return the complete corrected plan.\nERROR: ' + problem +
        '\nEVIDENCE:\n' + evidence.model_dump_json() + '\nPLAN:\n' + plan.model_dump_json(),
        BlockPlan, raw_path=raw_path)
    return repair_diagram_references(evidence,repaired)
