"""Regression coverage for repeated invalid diagram links on long lectures."""
from pathlib import Path
from copy import deepcopy
from types import SimpleNamespace
import json
import pytest
from lecture_planner.models import LectureEvidence, BlockPlan
from lecture_planner.planning import repair_diagram_references, validate_or_repair_plan
from lecture_planner.runtime import RunStore, save
from lecture_planner.validation import validate_plan


def fixture():
    data=json.loads((Path(__file__).parents[1]/'examples/demo.json').read_text())
    return LectureEvidence.model_validate(data['evidence']), BlockPlan.model_validate(data['plan'])


def no_call(*args,**kwargs):
    pytest.fail('A valid structural repair must not consume another AI request')


@pytest.mark.parametrize('kind',['explanation','example','derivation','equation'])
def test_repair_wrong_kind_link_preserves_instructional_content(kind):
    ev,plan=fixture()
    block=plan.blocks[0]
    el=block.elements[0]
    el.kind=kind
    el.diagram_id='d1'
    block.elements.pop(1)
    original=plan.model_copy(deep=True)
    with pytest.raises(ValueError,match='Only diagram elements'):
        validate_plan(ev,plan)
    out=validate_or_repair_plan(ev,plan,SimpleNamespace(generate=no_call))
    validate_plan(ev,out)
    assert plan==original
    assert out.blocks[0].elements[0].kind==kind
    assert out.blocks[0].elements[0].latex==el.latex
    assert out.blocks[0].elements[0].key_points==el.key_points
    assert out.blocks[0].elements[0].diagram_id is None
    assert out.blocks[0].elements[1].diagram_id=='d1'
    assert repair_diagram_references(ev,out)==out


def test_repair_incomplete_and_orphan_diagram_refs():
    ev,plan=fixture()
    extra=ev.evidence[0].model_copy(update={'id':'extra'})
    ev.evidence.append(extra)
    block=plan.blocks[0]
    block.evidence_ids.append('extra')
    block.elements[0].evidence_ids.append('extra')
    plan.diagrams[0].evidence_ids.append('extra')
    with pytest.raises(ValueError,match='Diagram evidence'):
        validate_plan(ev,plan)
    out=repair_diagram_references(ev,plan)
    assert set(out.blocks[0].elements[1].evidence_ids)=={'e1','extra'}
    plan.blocks[0].elements.pop(1)
    out=repair_diagram_references(ev,plan)
    assert out.blocks[0].elements[-1].diagram_id=='d1'
    validate_plan(ev,out)


def test_unknown_references_still_fail_closed():
    ev,plan=fixture()
    plan.blocks[0].elements[0].diagram_id='not-present'
    with pytest.raises(ValueError,match='Unknown diagram'):
        repair_diagram_references(ev,plan)
    ev,plan=fixture()
    plan.diagrams[0].evidence_ids.append('fabricated')
    with pytest.raises(ValueError,match='Unknown diagram evidence'):
        repair_diagram_references(ev,plan)


@pytest.mark.parametrize('finish,changed,expected',[
    ('FinishReason.STOP',False,True),
    ('FinishReason.SAFETY',False,False),
    ('FinishReason.STOP',True,False)])
def test_resume_recovers_only_complete_matching_failed_response(tmp_path,finish,changed,expected):
    ev,plan=fixture()
    plan.blocks[0].elements[0].diagram_id='d1'
    inputs={'prompt':'same evidence','model':'lite'}
    store=RunStore(tmp_path,{'model':'lite'})
    def fail(client,raw):
        save(raw,plan.model_dump(mode='json'))
        save(raw.with_name(raw.name+'.metadata.json'),{'finish_reason':finish,'model':'lite'})
        validate_plan(ev,plan)
    try:
        with pytest.raises(ValueError):
            store.stage('s4.plan',BlockPlan,inputs,fail)
    finally:
        store.close()
    store=RunStore(tmp_path,{'model':'auto'})
    try:
        new_inputs={**inputs,'model':'auto','prompt':'different evidence' if changed else inputs['prompt']}
        calls=[]
        def fresh(*args):
            calls.append(1)
            return repair_diagram_references(ev,plan)
        result=store.stage('s4.plan',BlockPlan,new_inputs,fresh,check=lambda p:validate_plan(ev,p),
                           recover_raw=lambda p:repair_diagram_references(ev,p))
        assert bool(store.manifest['stages']['s4.plan'].get('recovered_from_raw'))==expected
        assert len(calls)==(0 if expected else 1)
        validate_plan(ev,result)
    finally:
        store.close()
