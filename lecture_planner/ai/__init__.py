"""Provider composition root. Domain services use this interface, never vendor SDKs."""
from dataclasses import dataclass
from typing import Protocol
import os
import json
from .. import model_catalog as gemini_catalog


class ProviderError(RuntimeError):
    def __init__(self, message, code=None):
        super().__init__(message)
        self.code=code


@dataclass(frozen=True)
class ModelProfile:
    id: str
    provider: str
    capabilities: frozenset[str]


class Adapter(Protocol):
    def generate(self, prompt, schema, video_url=None, **kwargs): ...
    def close(self): ...


@dataclass(frozen=True)
class Provider:
    factory: object
    configured: object
    profiles: object


def _gemini(model):
    # Lazy: importing the application does not import Google's SDK.
    from ..provider import Gemini
    return Gemini(model.removeprefix('gemini/'))


def _compat(model):
    from .compatible import Compatible
    return Compatible(model.removeprefix('compatible/'))


def _compat_profiles():
    return [ModelProfile('compatible/'+m.strip(),'compatible',frozenset({'text','json'}))
            for m in dict.fromkeys(os.getenv('AI_COMPAT_MODELS','').split(',')) if m.strip()]


PROVIDERS={
    'gemini': Provider(_gemini,lambda:bool(os.getenv('GEMINI_API_KEY')),lambda:[
        ModelProfile(row['id'],'gemini',frozenset({'text','json','native_video','attachment','stream'}))
        for row in gemini_catalog.catalog()]),
    'compatible': Provider(_compat,lambda:bool(os.getenv('AI_COMPAT_URL') and _compat_profiles()
                        and os.getenv('AI_COMPAT_MAX_REQUESTS_PER_DAY')), _compat_profiles),
}


def register_provider(name, provider):
    """Register a trusted server-side adapter. No plugin code loaded from user input."""
    if not name or '/' in name or name in PROVIDERS:
        raise ValueError('Invalid or duplicate provider name')
    PROVIDERS[name]=provider


def provider_name(model):
    if not isinstance(model,str): return ''
    return model.split('/',1)[0] if '/' in model else 'gemini'


def default_model():
    return os.getenv('AI_MODEL','').strip() or gemini_catalog.default_model()


def is_configured(model=None):
    provider=PROVIDERS.get(provider_name(model or default_model()))
    return bool(provider and provider.configured())


def catalog():
    rows=[{**row,'provider':'gemini','configured':PROVIDERS['gemini'].configured()} for row in gemini_catalog.catalog()]
    for name,provider in PROVIDERS.items():
        if name=='gemini' or not provider.configured(): continue
        rows.extend(dict(id=p.id,label=p.id,provider=p.provider,capabilities=sorted(p.capabilities))
                    for p in provider.profiles())
    return rows


def valid_model(model):
    if not isinstance(model,str) or not model or len(model)>200: return False
    return model in {r['id'] for r in catalog()} or model==os.getenv('GEMINI_MODEL')


def fallback_candidates(model):
    return gemini_catalog.fallback_candidates(model) if provider_name(model)=='gemini' else (model,)


# Legacy callers derive a semantic task centrally; future typed service calls
# can pass task explicitly. Provider model selection never relies on raw prompts.
TASKS={
    'Accessibility':'source_probe','InputAssessment':'source_probe',
    'LectureEvidence':'extract_media','Readings':'extract_source',
    'CoverageAdditions':'coverage','BlockPlan':'plan','AuthoredNotes':'author',
    'Audit':'audit','RecoveryAudit':'recovery','RelevanceReview':'relevance',
    'DiagramScene':'diagram','QueryReply':'tutor','Changes':'edit',
    'EditContent':'edit','ImageNoteDraft':'image_note','Outline':'outline',
}


def task_model(requested,task):
    if requested!='auto': return requested
    try: policy=json.loads(os.getenv('AI_TASK_MODELS','{}'))
    except ValueError: raise ProviderError('Invalid configured AI task policy.',400) from None
    if not isinstance(policy,dict): raise ProviderError('Invalid configured AI task policy.',400)
    chosen=policy.get(task,requested)
    if not valid_model(chosen): raise ProviderError('AI task policy references an unavailable model.',404)
    return chosen


class Gateway:
    """Compatibility facade with explicit, opt-in per-task provider routing."""
    def __init__(self, model=None):
        self.requested_model=model or default_model()
        self._adapters={}
        self.adapter=None
        self._routes=[]
        if not is_configured(self.requested_model):
            raise ProviderError('The selected AI provider is not configured.',401)

    def generate(self,prompt,schema,video_url=None,task=None,**kwargs):
        task=task or TASKS.get(schema.__name__,'text')
        model=task_model(self.requested_model,task)
        name=provider_name(model)
        entry=PROVIDERS.get(name)
        if not entry or not entry.configured():
            raise ProviderError('The selected AI provider is not configured.',401)
        profile=next((p for p in entry.profiles() if p.id==model),None)
        if name!='gemini' and profile is None:
            raise ProviderError('Model is not in the configured provider catalog.',404)
        required={'text','json'}
        if video_url: required.add('native_video')
        if kwargs.get('attachment'): required.add('attachment')
        if profile and not required<=profile.capabilities:
            raise ProviderError('Selected model cannot process this source. Choose a compatible model or import authorized text extracts.',400)
        if model not in self._adapters:
            self._adapters[model]=entry.factory(model)
        self.adapter=self._adapters[model]
        if model!=self.requested_model and (not self._routes or self._routes[-1]['to']!=model):
            self._routes.append({'from':self.requested_model,'to':model,'reason':'explicit task policy: '+task})
        result=self.adapter.generate(prompt,schema,video_url=video_url,**kwargs) if video_url else self.adapter.generate(prompt,schema,**kwargs)
        return schema.model_validate(result)

    @property
    def usage(self): return [u for a in self._adapters.values() for u in getattr(a,'usage',[])]
    @property
    def request_count(self): return sum(getattr(a,'request_count',len(getattr(a,'usage',[]))) for a in self._adapters.values())
    @property
    def producer_models(self):
        return list(dict.fromkeys(m for a in self._adapters.values() for m in
            (getattr(a,'producer_models',[]) or [getattr(a,'producer_model',None)]) if m))
    @property
    def producer_model(self): return getattr(self.adapter,'producer_model',None)
    @property
    def model_attempts(self): return [u for a in self._adapters.values() for u in getattr(a,'model_attempts',[])]
    @property
    def model_switches(self): return self._routes+[u for a in self._adapters.values() for u in getattr(a,'model_switches',[])]

    def close(self):
        for adapter in self._adapters.values():
            try: adapter.close()
            except Exception: pass

    def __getattr__(self,key):
        if self.adapter is None: raise AttributeError(key)
        return getattr(self.adapter,key)


def create_client(model=None):
    return Gateway(model)
