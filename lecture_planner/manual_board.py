"""A true empty, user-owned whiteboard, separate from strict generated plans."""
from typing import Literal
from pydantic import Field
from .models import Record, Audit
from .runtime import SCHEMA_VERSION


class EmptyEvidence(Record):
    title: str
    language: str
    duration_seconds: Literal[0]=0
    topics: list[dict]=Field(default_factory=list,max_length=0)
    evidence: list[dict]=Field(default_factory=list,max_length=0)
    unexamined_or_unclear: list[dict]=Field(default_factory=list,max_length=0)


class EmptyPlan(Record):
    blocks: list[dict]=Field(default_factory=list,max_length=0)
    diagrams: list[dict]=Field(default_factory=list,max_length=0)
    excluded_evidence: list[dict]=Field(default_factory=list,max_length=0)
    uncertainties: list[str]=Field(default_factory=list,max_length=0)


class ManualBoard(Record):
    schema_version: Literal['2.0']=SCHEMA_VERSION
    status: Literal['manual']='manual'
    source: dict
    evidence: EmptyEvidence
    plan: EmptyPlan=Field(default_factory=EmptyPlan)
    audit: Audit
    block_records: list[dict]=Field(default_factory=list,max_length=0)
    diagram_assets: list[dict]=Field(default_factory=list,max_length=0)
    metrics: dict=Field(default_factory=dict)
    board: dict=Field(default_factory=dict)
    history: dict=Field(default_factory=dict)
    board_version: int=0
    edited_block_ids: list[str]=Field(default_factory=list,max_length=0)


def new_board(title,notebook,chapter):
    return ManualBoard(source={'kind':'whiteboard','url':'','model':'','notebook_id':notebook,'chapter_id':chapter},
                       evidence=EmptyEvidence(title=title,language='English'),
                       audit=Audit(issues=[],coverage_assessment='Manually created whiteboard.')).model_dump(mode='json')


def validate_saved(data):
    if data.get('source',{}).get('kind')=='whiteboard':
        return ManualBoard.model_validate(data).model_dump(mode='json')
    from .output import RunResult
    return RunResult.model_validate(data).model_dump(mode='json')
