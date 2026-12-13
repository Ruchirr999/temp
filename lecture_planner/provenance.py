"""Canonical read model for source anchors without inventing media identity.

Legacy imported extracts identify source content by SHA-256 (video imports
hash the locator, not video bytes). Inferred page/location labels remain
unverified. The original v2 evidence/schema stays readable.
"""
from typing import Literal
from .models import Record
from .validation import content_hash


class SourceAnchor(Record):
    source_id: str
    revision_id: str
    revision_kind: Literal['content_hash','locator_hash','unknown']
    locator: str | None
    label: str
    kind: Literal['time','page','paragraph','location','unknown']
    location: str | None
    start_seconds: float | None = None
    end_seconds: float | None = None
    modality: str
    verification: Literal['reported','extracted','unresolved']
    uncertainty: str | None = None


def anchors(result):
    source=result.get('source',{})
    citations=source.get('citations',{})
    url=source.get('url') or None
    output={}
    for e in result.get('evidence',{}).get('evidence',[]):
        eid=e['id']
        ref=citations.get(eid)
        modality=e.get('modality','imported')
        common=dict(modality=modality,uncertainty=e.get('uncertainty'))
        if ref:
            location=ref.get('location')
            locator=ref.get('url') or None
            digest=ref.get('source') or content_hash([locator,ref.get('label')])
            kind='time' if ref.get('start') is not None and ref.get('end') is not None else (
                'page' if (location or '').lower().startswith('page ') else
                'paragraph' if (location or '').lower().startswith('paragraph ') else 'location')
            output[eid]=[SourceAnchor(source_id=digest,revision_id=digest,
                revision_kind='locator_hash' if kind=='time' and locator else 'content_hash',
                locator=locator,label=ref.get('label','Source'),kind=kind,location=location,
                start_seconds=ref.get('start'),end_seconds=ref.get('end'),
                verification='reported' if kind in ('time','page','location') else 'extracted',**common).model_dump(mode='json')]
        else:
            digest=content_hash([url,source.get('video_id')])
            base=dict(source_id=digest,revision_id=digest,revision_kind='locator_hash' if url else 'unknown',
                      locator=url,label=result.get('evidence',{}).get('title','Source'),location=None,**common)
            output[eid]=[SourceAnchor(**base,kind='time',verification='reported',**span).model_dump(mode='json')
                         for span in e.get('spans',[])] or [
                         SourceAnchor(**base,kind='unknown',verification='unresolved').model_dump(mode='json')]
    return output
