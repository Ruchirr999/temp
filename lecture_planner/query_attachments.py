"""Bounded temporary assistant attachments and incremental structured response display."""
import base64
import binascii
import json
import re

from .image_notes import IMAGE_TYPES, MAX_IMAGE_BYTES, image_payload
from .sources import Problem, office

def parse_attachment(obj):
    if obj is None:
        return None, ""
    if not isinstance(obj,dict):
        raise Problem("Invalid attachment.")
    name=obj.get("name","")
    mime=obj.get("mime_type","")
    if not isinstance(name,str) or len(name)>300 or not isinstance(mime,str):
        raise Problem("Invalid attachment name or type.")
    if mime in IMAGE_TYPES:
        mime,raw,_=image_payload({"mime_type":mime,"data":obj.get("data")})
        return (mime,raw),""
    data=obj.get("data")
    if not isinstance(data,str) or len(data)>((MAX_IMAGE_BYTES+2)//3)*4:
        raise Problem("Attachments must be 8 MB or less.")
    try:
        raw=base64.b64decode(data,validate=True)
    except (ValueError,binascii.Error):
        raise Problem("Invalid attachment. Choose it again.") from None
    if not raw or len(raw)>MAX_IMAGE_BYTES:
        raise Problem("Attachments must be 8 MB or less.")
    ext=name.rsplit(".",1)[-1].lower()
    if ext=="pdf" and raw.startswith(b"%PDF-"):
        return ("application/pdf",raw),""
    try:
        if ext in ("txt","md"):text=raw.decode("utf-8-sig")
        elif ext in ("docx","pptx"):text="\n".join(part for _,part in office(raw,ext))
        else:raise Problem("Use an image, PDF, TXT, Markdown, DOCX or PPTX.")
    except Problem:raise
    except Exception:raise Problem("Could not read this document. Export a fresh copy.") from None
    if not text.strip() or len(text)>120_000:
        raise Problem("Use a readable, shorter document, or import it as a source.")
    return None,text

def partial_answer_preview(buffer):
    """Show only fully decoded headings and bullet strings from streaming JSON."""
    decoder=json.JSONDecoder()
    pieces=[]
    for match in re.finditer(r'"(heading|points)"\s*:\s*',buffer):
        start=match.end()
        if match.group(1)=="heading":
            try:
                value,_=decoder.raw_decode(buffer[start:])
                if isinstance(value,str):pieces.append(value)
            except ValueError:pass
        elif buffer[start:start+1]=="[":
            rest=buffer[start+1:].lstrip()
            while rest and not rest.startswith("]"):
                try:value,n=decoder.raw_decode(rest)
                except ValueError:break
                if not isinstance(value,str):break
                pieces.append("• "+value)
                rest=rest[n:].lstrip()
                if not rest.startswith(","):break
                rest=rest[1:].lstrip()
    return "\n".join(pieces)
