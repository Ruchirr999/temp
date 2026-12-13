from types import SimpleNamespace
import json
import pytest
from google.genai import types
from lecture_planner.provider import Gemini, ModelCooldowns
from lecture_planner.model_catalog import fallback_candidates, DEFAULT_MODEL
from lecture_planner.server import QueryReply
from lecture_planner.runtime import RunStore, PIPELINE_VERSION

PRIMARY = DEFAULT_MODEL
SECOND = "gemini-3.1-flash-lite"
THIRD = "gemini-2.5-flash-lite"

def failure(code, message):
    exc=RuntimeError(message)
    exc.code=code
    exc.message=message
    return exc

def response():
    reply=QueryReply(sections=[dict(heading="Quiz", points=["What is a limit?"], block_ids=[], supplementary=True)])
    return SimpleNamespace(candidates=[SimpleNamespace(finish_reason=types.FinishReason.STOP)], text=reply.model_dump_json(), usage_metadata=None)

def fake_client(generate, candidates=(PRIMARY,SECOND,THIRD), pool=None, stream=None):
    g=Gemini.__new__(Gemini)
    g.model=PRIMARY;g.requested_model=PRIMARY;g.candidates=candidates
    g.cooldowns=pool or ModelCooldowns();g.pool_key="mock-key";g.model_attempts=[];g.model_switches=[]
    g.response_models=[];g.producer_models=[];g.producer_model=None;g.usage=[];g.request_count=0;g.max_transient_attempts=1
    g.client=SimpleNamespace(models=SimpleNamespace(generate_content=generate,generate_content_stream=stream),close=lambda:None)
    return g

def test_candidates_are_bounded_to_catalog_and_fixed_mode(monkeypatch):
    monkeypatch.setenv("GEMINI_AUTO_SWITCH","1")
    monkeypatch.setenv("GEMINI_FALLBACK_MODELS",f"unlisted-paid-model,{SECOND},{PRIMARY},{SECOND}")
    assert fallback_candidates(PRIMARY)==(PRIMARY,SECOND)
    assert fallback_candidates("custom-model")==("custom-model",)
    monkeypatch.setenv("GEMINI_AUTO_SWITCH","0")
    assert fallback_candidates(PRIMARY)==(PRIMARY,)

def test_quota_switch_uses_same_prompt_and_skips_cooling_model(tmp_path):
    calls=[]
    def generate(**kw):
        calls.append(kw)
        if kw["model"]==PRIMARY:
            raise failure(429,"Quota exceeded per day")
        return response()
    pool=ModelCooldowns()
    g=fake_client(generate,pool=pool)
    result=g.generate("Quiz me",QueryReply,raw_path=tmp_path/"reply.json")
    assert result.sections[0].heading=="Quiz"
    assert [x["model"] for x in calls]==[PRIMARY,SECOND]
    assert calls[0]["contents"]==calls[1]["contents"]
    assert g.producer_model==SECOND
    assert g.model_switches==[{"from":PRIMARY,"to":SECOND,"reason":"quota"}]
    assert g.usage[0]["model"]==SECOND
    assert json.loads((tmp_path/"reply.json.metadata.json").read_text())["model"]==SECOND
    other=fake_client(generate,pool=pool)
    other.generate("next segment",QueryReply)
    assert calls[-1]["model"]==SECOND and other.request_count==1

@pytest.mark.parametrize("code,message",[(401,"bad API key"),(403,"Permission denied"),(400,"Invalid media input")])
def test_auth_and_invalid_input_fail_without_switching(code,message):
    calls=[]
    def generate(**kw):
        calls.append(kw["model"]);raise failure(code,message)
    g=fake_client(generate)
    with pytest.raises(RuntimeError) as e:g.generate("test",QueryReply)
    assert e.value.code==code
    assert calls==[PRIMARY] and not g.model_switches

def test_all_candidates_exhausted_and_budget_bounded():
    calls=[]
    def generate(**kw):
        calls.append(kw["model"]);raise failure(429,"Quota exceeded per day")
    g=fake_client(generate)
    with pytest.raises(RuntimeError):g.generate("test",QueryReply)
    assert calls==[PRIMARY,SECOND,THIRD]
    with pytest.raises(RuntimeError,match="cooling down"):g.generate("another",QueryReply)
    assert len(calls)==3
    g=fake_client(generate)
    with pytest.raises(RuntimeError):g.generate("test",QueryReply,budget=[1])
    assert g.request_count==1

def test_model_unavailable_and_stream_restarts():
    calls=[];chunks=[]
    def stream(**kw):
        calls.append(kw["model"])
        if kw["model"]==PRIMARY:
            yield SimpleNamespace(candidates=[],usage_metadata=None,text='{"sections":')
            raise failure(404,"Model not found")
        yield response()
    g=fake_client(None,stream=stream)
    assert g.generate("quiz",QueryReply,on_chunk=chunks.append).sections
    assert calls==[PRIMARY,SECOND]
    assert chunks[0] is None and None in chunks[2:]
    assert g.producer_model==SECOND

def test_checkpoint_keeps_preferred_fingerprint_and_actual_producer(tmp_path):
    calls=[]
    def generate(**kw):
        calls.append(kw["model"])
        if kw["model"]==PRIMARY:raise failure(429,"Quota exceeded per day")
        return response()
    config={"model":PRIMARY,"pipeline_version":PIPELINE_VERSION}
    args={"model":PRIMARY,"prompt":"quiz"}
    store=RunStore(tmp_path,config)
    try:
        r=store.stage("quiz",QueryReply,args,lambda c,raw:c.generate("quiz",QueryReply,raw_path=raw),
                      factory=lambda:fake_client(generate))
        stage=store.manifest["stages"]["quiz"]
        assert stage["model"]==PRIMARY and stage["producer_model"]==SECOND
        assert stage["producer_models"]==[SECOND] and len(stage["model_attempts"])==2
        assert stage["model_switches"][0]["to"]==SECOND
        assert store.stage("quiz",QueryReply,args,lambda *_:pytest.fail("Valid checkpoint must be reused"))==r
    finally:store.close()
    assert calls==[PRIMARY,SECOND]
