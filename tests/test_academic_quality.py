from pathlib import Path
import json
import pytest
from lecture_planner.models import LectureEvidence, BlockPlan, AuditIssue, Evidence, Topic, ContentElement
from lecture_planner.academic_quality import (
    CoverageAdditions, AuthoredNotes, merge_coverage, ensure_instructional_elements,
    apply_authoring, complete_authoring, repair_authoring, quality_issues, should_recover,
)
from lecture_planner.reconcile import consolidate_neighboring_topics
from lecture_planner.segmented import locate_segment, merge
from lecture_planner.validation import validate_plan

ROOT=Path(__file__).parents[1]

def fixture():
    raw=json.loads((ROOT/"examples/demo.json").read_text())
    return LectureEvidence.model_validate(raw["evidence"]),BlockPlan.model_validate(raw["plan"])

def test_coverage_additions_retains_initial_evidence_and_rejects_conflicts():
    e,_=fixture()
    new=e.evidence[0].model_copy(update={"id":"add_e1","kind":"example","statement":"A worked numerical example."})
    additions=CoverageAdditions(duration_seconds=e.duration_seconds,topics=[],evidence=[new],unexamined_or_unclear=[],coverage_assessment="Example was missing.")
    merged=merge_coverage(e,additions)
    assert len(merged.evidence)==2 and merged.evidence[0]==e.evidence[0]
    assert len(e.evidence)==1
    additions.evidence[0].id=e.evidence[0].id
    merged=merge_coverage(e,additions)
    assert len(merged.evidence)==2 and merged.evidence[0]==e.evidence[0]
    assert merged.evidence[1].id!=e.evidence[0].id
    repeated=CoverageAdditions(duration_seconds=e.duration_seconds,topics=e.topics,evidence=e.evidence,unexamined_or_unclear=[],coverage_assessment="Repeated existing observations")
    assert merge_coverage(e,repeated)==e

def test_required_equation_example_and_diagram_preserve_source():
    ev,plan=fixture()
    base=ev.evidence[0]
    example=base.model_copy(update={"id":"example","kind":"example","statement":"Substitute the measured values in the expression.","latex":None})
    diagram=base.model_copy(update={"id":"visual","kind":"diagram","statement":"Two labelled components connected in series.","latex":None})
    ev.evidence.extend([example,diagram])
    b=plan.blocks[0];b.evidence_ids.extend([example.id,diagram.id])
    b.elements=[ContentElement(id="summary",kind="explanation",objective="Overview",key_points=["Overview"],
                               evidence_ids=b.evidence_ids,diagram_id=None)]
    plan.diagrams=[]
    validate_plan(ev,plan)
    fixed=ensure_instructional_elements(ev,plan)
    validate_plan(ev,fixed)
    els=fixed.blocks[0].elements
    assert any(x.kind=="equation" and x.latex==base.latex for x in els)
    assert any(x.kind=="example" and example.id in x.evidence_ids for x in els)
    assert any(x.kind=="diagram" and diagram.id in x.evidence_ids for x in els)
    assert fixed.diagrams[0].evidence_ids==[diagram.id]
    assert {eid for b in fixed.blocks for eid in b.evidence_ids}=={e.id for e in ev.evidence}
    assert len(plan.blocks[0].elements)==1

def test_missing_prose_is_flagged_and_authoring_keeps_structural_identity(tmp_path):
    ev,plan=fixture()
    for el in plan.blocks[0].elements:el.body_markdown=None
    b=plan.blocks[0];first=b.elements[0]
    partial=AuthoredNotes(elements=[dict(block_id=b.id,element_id=first.id,body_markdown="Explain the source formula and how it relates to the observed circuit.")])
    assert not complete_authoring(partial,plan)
    draft=apply_authoring(plan,partial)
    assert draft.blocks[0].elements[0].latex==first.latex
    assert any(i.severity=="blocking" and i.category=="authoring" for i in quality_issues(ev,draft))
    class Writer:
        def generate(self,prompt,schema,**kw):
            assert "missing block_id/element_id" in prompt
            return AuthoredNotes(elements=[dict(block_id=b.id,element_id=el.id,body_markdown="Explain the visual using its source relationships.") for el in b.elements[1:]])
    full=repair_authoring(partial,plan,Writer(),"Author",tmp_path/"notes.json")
    assert complete_authoring(full,plan)
    final=apply_authoring(plan,full)
    assert [el.evidence_ids for el in final.blocks[0].elements]==[el.evidence_ids for el in b.elements]
    assert all(el.body_markdown for el in final.blocks[0].elements)

def test_academic_warning_recovers_not_cosmetic_warning():
    a=AuditIssue(severity="warning",category="missing_content",description="Numerical example omitted",span=None,block_ids=[])
    assert should_recover(a)
    assert should_recover(AuditIssue(severity="warning",description="The plan omits several examples",span=None,block_ids=[]))
    assert not should_recover(AuditIssue(severity="warning",description="Ambiguous timestamp",category="timestamp",span=None,block_ids=[]))

def test_consolidation_merges_topic_containers_not_distinct_observations():
    e,p=fixture()
    e1=locate_segment(e,0,60,120,"s1")
    e2=e.model_copy(deep=True);e2.evidence[0].statement+=" Unique additional observation."
    e2=locate_segment(e2,45,105,120,"s2")
    def prefixed(plan,prefix):
        plan=plan.model_copy(deep=True)
        for b in plan.blocks:
            b.topic_ids=[f"{prefix}_{x}" for x in b.topic_ids];b.evidence_ids=[f"{prefix}_{x}" for x in b.evidence_ids]
            for el in b.elements:el.evidence_ids=[f"{prefix}_{x}" for x in el.evidence_ids]
        for d in plan.diagrams:d.evidence_ids=[f"{prefix}_{x}" for x in d.evidence_ids]
        return plan
    p2=p.model_copy(deep=True)
    p2.blocks[0].elements[0].key_points.append("Unique additional worked content")
    all_e,combined=merge([(e1,prefixed(p,"s1")),(e2,prefixed(p2,"s2"))])
    assert len(combined.blocks)==2
    consolidated,log=consolidate_neighboring_topics(all_e,combined)
    assert len(consolidated.blocks)==1 and log
    validate_plan(all_e,consolidated)
    assert {x for b in consolidated.blocks for x in b.evidence_ids}=={x.id for x in all_e.evidence}
    assert any("Unique additional worked content" in el.key_points for el in consolidated.blocks[0].elements)
