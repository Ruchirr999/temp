"""Versioned local API boundary. Existing /api routes remain compatible."""
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field


class JobSubmission(BaseModel):
    model_config=ConfigDict(extra='forbid',allow_inf_nan=False)
    task: Literal['generate_lecture']='generate_lecture'
    url: str | None=None
    demo: bool=False
    model: str | None=None
    workers: int=Field(default=1,ge=1,le=8)
    language: str | None=None
    duration: float | None=Field(default=None,gt=0)
    notebook_id: str | None=None
    chapter_id: str | None=None
    idempotency_key: str=Field(min_length=1,max_length=120)


class ResumeSubmission(BaseModel):
    model_config=ConfigDict(extra='forbid')
    model: str | None=None
    workers: int=Field(default=1,ge=1,le=8)
    idempotency_key: str=Field(min_length=1,max_length=120)


class BoardCommand(BaseModel):
    # Individual operation fields are validated by the board service.
    model_config=ConfigDict(extra='allow',allow_inf_nan=False)
    command_id: str=Field(min_length=1,max_length=120)
    expected_board_version: int=Field(ge=0)
    action: Literal['ink','erase','replace_ink','move_selection','link','unlink','unlink_edge',
                    'style','clear','delete','delete_selection','add','copy','write','layout','grid','undo','redo']


def api_spec():
    """Machine-readable schema for the first migrated command surfaces."""
    def operation(schema,code):
        return {'requestBody':{'required':True,'content':{'application/json':{'schema':schema.model_json_schema()}}},
                'responses':{str(code):{'description':'Accepted'},'400':{'description':'Invalid request'},
                             '409':{'description':'Conflict'},'422':{'description':'Validation failed'}}}
    # These simple models do not use nested $defs.
    return {'openapi':'3.1.0','info':{'title':'Lecture Whiteboard local API','version':'1.0'},
            'paths':{
                '/v1/jobs':{'post':operation(JobSubmission,202)},
                '/v1/jobs/{id}/resume':{'post':{**operation(ResumeSubmission,202),
                    'parameters':[{'name':'id','in':'path','required':True,'schema':{'type':'string'}}]}},
                '/v1/boards/{id}/commands':{'post':{**operation(BoardCommand,200),
                    'parameters':[{'name':'id','in':'path','required':True,'schema':{'type':'string'}}]}}
            }}
