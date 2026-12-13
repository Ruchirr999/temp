"""Chunked local uploads for user-authorized lecture recordings.

These are ordinary uploaded media, not private-site downloads. Local
FFmpeg preprocessing uses only the uploaded file and bounded clip sizes.
"""
import base64
import hashlib
import json
import math
import os
import shutil
import subprocess
from pathlib import Path
from uuid import UUID,uuid4

from .runtime import save
from .sources import Problem, Unit, Readings, READ

MAX_RECORDING=512*1024*1024
MAX_WORKSPACE=2*MAX_RECORDING
CHUNK=2*1024*1024
CLIP_SECONDS=240
MAX_DURATION=3*60*60
ALLOWED={'mp4','mov','webm'}


def _folder(root,identifier):
    try:return Path(root)/'.recordings'/str(UUID(identifier))
    except (ValueError,TypeError,AttributeError):raise Problem('Unknown recording upload.') from None


def upload(root,payload):
    """Private per-workspace, size-bounded, sequential upload with retry-safe offsets."""
    from .server import _notebook_write_lock
    base=Path(root)/'.recordings';base.mkdir(parents=True,exist_ok=True)
    with _notebook_write_lock(base):
        if payload.get('action')=='list':
            rows=[]
            for item in base.glob('*/upload.json'):
                try:
                    meta=json.loads(item.read_text());size=(item.parent/'source').stat().st_size
                    rows.append({'recording_id':str(UUID(item.parent.name)),'name':meta['name'],
                        'size':meta['size'],'offset':size,'complete':size==meta['size']})
                except (OSError,ValueError,KeyError,TypeError):continue
            return {'recordings':rows}
        if payload.get('action')=='start':
            name=payload.get('name')
            size=payload.get('size')
            if not isinstance(name,str) or len(name)>200 or name.rsplit('.',1)[-1].lower() not in ALLOWED:
                raise Problem('Use an MP4, MOV or WebM recording.')
            if type(size)!=int or not 0<size<=MAX_RECORDING:
                raise Problem('Recordings must be between 1 byte and 512 MB.')
            reserved=sum(json.loads(p.read_text()).get('size',0) for p in base.glob('*/upload.json'))
            if reserved+size>MAX_WORKSPACE:raise Problem('The local recording storage limit is reached. Remove unneeded uploads first.')
            identifier=str(uuid4());folder=_folder(root,identifier);folder.mkdir()
            save(folder/'upload.json',{'name':Path(name).name,'size':size})
            (folder/'source').touch()
            return {'recording_id':identifier,'offset':0}
        folder=_folder(root,payload.get('recording_id'))
        try:meta=json.loads((folder/'upload.json').read_text())
        except (OSError,ValueError):raise Problem('Recording upload unavailable.')
        path=folder/'source'
        if payload.get('action')=='discard':
            # Do not delete media being used by an import worker. Deletion is
            # exposed as an explicit, confirmed user action in the import UI.
            from .job_store import acquire_worker
            try:slot=acquire_worker(root)
            except ValueError:raise Problem('Wait for the active lecture or import before deleting a recording.') from None
            try:shutil.rmtree(folder)
            finally:slot.close()
            return {'discarded':True}
        if payload.get('action')=='status':
            return {'offset':path.stat().st_size,'size':meta['size'],'complete':path.stat().st_size==meta['size']}
        if payload.get('action')!='append':raise Problem('Invalid recording upload action.')
        offset=payload.get('offset');encoded=payload.get('data')
        if type(offset)!=int or offset<0 or not isinstance(encoded,str) or len(encoded)>4*((CHUNK+2)//3):
            raise Problem('Invalid recording chunk.')
        try:raw=base64.b64decode(encoded,validate=True)
        except ValueError:raise Problem('Invalid recording chunk.')
        current=path.stat().st_size
        if not raw or len(raw)>CHUNK or offset+len(raw)>meta['size']:
            raise Problem('Recording exceeds its declared size.')
        if offset<current and offset+len(raw)<=current:
            with path.open('rb') as f:
                f.seek(offset)
                if f.read(len(raw))==raw:return {'offset':current,'complete':current==meta['size']}
        if offset!=current:raise Problem('Upload offset changed; reopen and retry.')
        with path.open('ab') as f:
            f.write(raw);f.flush();os.fsync(f.fileno())
        current+=len(raw)
        return {'offset':current,'complete':current==meta['size']}


def _probe(path):
    if not shutil.which('ffprobe') or not shutil.which('ffmpeg'):
        raise Problem('Install FFmpeg (including ffprobe) to import long recordings.')
    with path.open('rb') as f:header=f.read(16)
    if header.startswith(b'\x1aE\xdf\xa3'):format_name='matroska'
    elif header[4:8]==b'ftyp':format_name='mov'
    else:raise Problem('Recording file contents do not match a supported video container.')
    try:
        result=subprocess.run(['ffprobe','-v','error','-protocol_whitelist','file,pipe','-f',format_name,
            '-show_entries','format=duration:stream=codec_type','-of','json',str(path)],capture_output=True,check=True,timeout=30)
        data=json.loads(result.stdout)
        if not any(s.get('codec_type')=='video' for s in data.get('streams',[])):raise ValueError()
        # Browser MediaRecorder WebM files often lack container duration.
        # Derive the end from video packets without trusting a user-supplied time.
        try:duration=float(data['format']['duration'])
        except (KeyError,ValueError,TypeError):
            packets=subprocess.run(['ffprobe','-v','error','-protocol_whitelist','file,pipe','-f',format_name,
                '-select_streams','v:0','-show_entries','packet=pts_time,duration_time','-of','csv=p=0',str(path)],
                capture_output=True,check=True,timeout=60)
            duration=0.
            for row in packets.stdout.decode('ascii',errors='ignore').splitlines():
                values=row.split(',')
                try:
                    start=float(values[0]);length=float(values[1]) if len(values)>1 and values[1]!='N/A' else 0.
                    if math.isfinite(start) and math.isfinite(length):duration=max(duration,start+max(length,0))
                except ValueError:continue
    except (OSError,subprocess.SubprocessError,ValueError,KeyError):
        raise Problem('Recording duration or video track could not be read. Export a normal MP4 recording first.') from None
    if not math.isfinite(duration) or not 0<duration<=MAX_DURATION:raise Problem('Recordings must be up to 3 hours long.')
    return format_name,duration


def _clip(path,output,fmt,start,end):
    # Clip size is checked before external inference. Preserve screen content
    # at a readable 720p ceiling; never skip audio if it is present.
    tmp=output.with_suffix('.tmp.mp4')
    try:
        subprocess.run(['ffmpeg','-nostdin','-v','error','-y','-protocol_whitelist','file,pipe',
            '-ss',str(start),'-f',fmt,'-i',str(path),'-t',str(end-start),
            '-map','0:v:0','-map','0:a:0?','-vf',"scale=-2:trunc(min(720\\,ih)/2)*2",'-r','12',
            '-c:v','libx264','-preset','fast','-b:v','250k','-maxrate','270k','-bufsize','540k',
            '-c:a','aac','-b:a','48k','-movflags','+faststart',str(tmp)],
            check=True,capture_output=True,timeout=180)
        if not 0<tmp.stat().st_size<=12_000_000:raise Problem('A recording clip exceeds the media limit. Use a shorter recording.')
        os.replace(tmp,output)
    except (OSError,subprocess.SubprocessError):
        raise Problem('Could not prepare a recording clip. Export a standard MP4 or WebM recording.') from None
    finally:tmp.unlink(missing_ok=True)


def read_recording(root,identifier,generate,progress):
    folder=_folder(root,identifier)
    try:meta=json.loads((folder/'upload.json').read_text());path=folder/'source'
    except (OSError,ValueError):raise Problem('Recording unavailable.')
    if not path.exists() or path.stat().st_size!=meta['size']:raise Problem('Recording upload is incomplete.')
    fmt,duration=_probe(path)
    sha=hashlib.sha256()
    with path.open('rb') as source:
        for chunk in iter(lambda:source.read(CHUNK),b''):sha.update(chunk)
    digest=sha.hexdigest()
    units=[]
    for start in range(0,math.ceil(duration),CLIP_SECONDS):
        end=min(duration,start+CLIP_SECONDS)
        progress(f'Recording · minutes {start//60}–{math.ceil(end/60)}')
        clip=folder/f'clip-{start}.mp4'
        if not clip.exists():_clip(path,clip,fmt,start,end)
        raw=clip.read_bytes()
        if not 0<len(raw)<=12_000_000:raise Problem('Prepared clip exceeds the media limit.')
        reading=generate(READ+f' Analyze only this supplied clip (source range {start}–{end:.1f}s). '
                         'If audio or visuals are unreadable, explicitly report the limitation; do not invent missing material.',
                         Readings,attachment=('video/mp4',raw))
        if not any(part.notes.strip() for part in reading.items):raise Problem(f'Recording clip starting at {start//60} minutes has no readable material. Review it before retrying.')
        for part in reading.items:
            for offset in range(0,len(part.notes),6000):
                if len(units)>=500:raise Problem('Recording has too many source sections. Split into smaller recordings.')
                units.append(Unit(id=digest[:16]+'-'+str(len(units)+1),source=digest,label=meta['name'],
                    location=f'{start//60}:{start%60:02}–{math.ceil(end)//60}:{math.ceil(end)%60:02} (clip; reported: {part.location})',
                    text=part.notes[offset:offset+6000],start=start,end=math.ceil(end)))
    return units
