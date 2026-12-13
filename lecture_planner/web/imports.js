(() => {
  const dialog=document.createElement('dialog');
  document.body.append(dialog);
  dialog.id='importDialog';
  const paths={
    source:'M5 3h10l4 4v14H5zM15 3v5h5M8 12h8M8 16h5',
    link:'M10 14l4-4M8 16l-2 2a4 4 0 0 1-6-6l4-4a4 4 0 0 1 6 0m4 0 2-2a4 4 0 0 1 6 6l-4 4a4 4 0 0 1-6 0',
    upload:'M12 16V3m-5 5 5-5 5 5M4 16v4h16v-4',
    text:'M4 5h16M4 10h16M4 15h12M4 20h8',
    close:'m6 6 12 12M18 6 6 18',
    arrow:'M4 12h16m-6-6 6 6-6 6',
    back:'M20 12H4m6-6-6 6 6 6',
    folder:'M3 6h7l3 3h8v11H3z',
    info:'M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18Zm0 8v6m0-10h.01',
    sparkle:'M12 3l2.5 6.5L21 12l-6.5 2.5L12 21l-2.5-6.5L3 12l6.5-2.5z',
    book:'M4 4h14a2 2 0 0 1 2 2v14H6a2 2 0 0 1-2-2V4zm4 0v16M12 9h5',
    grip:'M9 5h.01M15 5h.01M9 12h.01M15 12h.01M9 19h.01M15 19h.01'
  };
  const icon=name=>'<svg class="imp-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="'+paths[name]+'"/></svg>';
  dialog.setAttribute('aria-labelledby','impTitle');
  dialog.innerHTML=`<style>
    #importDialog{width:min(820px,calc(100vw - 32px));max-height:calc(100dvh - 40px);margin:auto;padding:0;color:var(--text);background:var(--surface);box-shadow:var(--modal-shadow);border-radius:16px;overflow:hidden}
    #importDialog[open]{display:flex;flex-direction:column}
    #importDialog .imp-icon{width:18px;height:18px;flex:none}
    #importDialog button{font:inherit;font-size:12px;font-weight:550;display:inline-flex;align-items:center;justify-content:center;gap:7px;min-height:34px;border:1px solid var(--border);border-radius:8px;color:var(--text);background:var(--surface);padding:7px 11px;cursor:pointer}
    #importDialog button:hover:not(:disabled){background:var(--hover)}
    #importDialog button:disabled{opacity:.47;cursor:default}
    #importDialog button.primary{color:var(--on-accent);background:var(--accent);border-color:var(--accent);font-weight:600}
    #importDialog button.primary:hover:not(:disabled){background:var(--accent);filter:brightness(.94)}
    #importDialog button.ghost{border-color:transparent;background:transparent;color:var(--muted)}
    #importDialog button.icon-btn{width:34px;padding:6px;flex:none}
    #importDialog :is(input:not([type=file]):not([type=radio]):not([type=range]),textarea,select){display:block;font:inherit;font-size:13px;min-width:0;width:100%;color:var(--text);background:var(--surface);border:1px solid var(--border);border-radius:8px;padding:10px 11px;margin:0}
    #importDialog select{padding-right:32px;background-image:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='16' height='16' viewBox='0 0 16 16'%3E%3Cpath d='m4 6 4 4 4-4' fill='none' stroke='%23888e89' stroke-width='1.6' stroke-linecap='round'/%3E%3C/svg%3E");background-repeat:no-repeat;background-position:right 9px center;cursor:pointer}
    #importDialog select:hover,#importDialog input[list]:hover{border-color:var(--accent)}
    @supports (appearance:base-select){#importDialog select{background-image:none;padding-right:12px;display:flex}}
    #importDialog textarea{resize:vertical;line-height:1.5;min-height:68px}
    #importDialog :is(input,textarea,select)::placeholder{color:var(--muted);opacity:.85}
    #importDialog :is(input,textarea,select):focus-visible{outline:2px solid var(--accent);outline-offset:1px}
    #importDialog input[type=range],#importDialog input[type=radio]{accent-color:var(--accent)}
    #importDialog h2,#importDialog h3,#importDialog p{margin:0}
    #importDialog small,.imp-help{display:block;color:var(--muted);font-size:11px;line-height:1.5}
    .imp-modal-head{display:flex;align-items:flex-start;gap:13px;padding:18px 24px 12px;flex:none}
    .imp-mark{display:grid;place-items:center;width:40px;height:40px;border-radius:12px;flex:none;background:var(--accent-soft);color:var(--accent)}
    .imp-mark .imp-icon{width:22px;height:22px}
    .imp-heading{flex:1;min-width:0}
    #impTitle{font-size:21px;font-weight:650;letter-spacing:-.025em;line-height:1.25}
    #impSubtitle{font-size:12px;color:var(--muted);line-height:1.5;margin-top:5px!important}
    .imp-steps{display:flex;align-items:center;gap:12px;padding:0 24px 12px;border-bottom:1px solid var(--border);font-size:11px;color:var(--muted)}
    .imp-step{display:flex;align-items:center;gap:6px;font-weight:550}
    .imp-step-num{display:grid;place-items:center;width:20px;height:20px;border-radius:50%;background:var(--surface-2);color:var(--muted);font-size:10px}
    .imp-step[aria-current=step]{color:var(--text)}
    .imp-step[aria-current=step] .imp-step-num{background:var(--accent);color:var(--on-accent)}
    .imp-step-line{height:1px;width:35px;background:var(--border)}
    #impStatus{flex:none;margin:12px 24px 0;padding:10px 12px;border:1px solid var(--border);border-radius:9px;background:var(--surface-2);color:var(--text);font-size:12px;line-height:1.5;overflow-wrap:anywhere;max-height:100px;overflow:auto}
    #impStatus[data-kind=error]{color:var(--danger);border-color:var(--danger)}
    #impStatus[data-kind=busy]{color:var(--accent);background:var(--accent-soft)}
    #impBody{min-height:0;overflow:auto;overscroll-behavior:contain}
    .imp-content{padding:17px 24px;display:grid;gap:13px}
    .imp-source-grid{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:14px}
    .imp-section{border:1px solid var(--border);background:var(--surface);border-radius:12px;padding:14px;min-width:0}
    .imp-field-head{display:flex;align-items:center;gap:8px;margin-bottom:6px}
    .imp-field-head .imp-icon{color:var(--accent);width:17px;height:17px}
    .imp-field-head h3,.imp-section h3{font-size:13px;font-weight:650}
    .imp-field-description{color:var(--muted);font-size:11px;line-height:1.45;margin-bottom:10px!important}
    .imp-help{margin-top:7px}
    #impUrls{min-height:72px}
    #impText{min-height:72px}
    .imp-upload-layout{display:grid;grid-template-columns:1fr 1.15fr;gap:16px;align-items:center}
    #importDialog button.imp-drop{display:flex;width:100%;min-height:70px;padding:11px;gap:11px;border:1.5px dashed var(--border);border-radius:9px;background:var(--surface-2)}
    .imp-drop-copy{display:grid;gap:4px;text-align:left}
    #importDialog button.imp-drop:hover,#importDialog button.imp-drop.drag-active{border-color:var(--accent);background:var(--accent-soft)}
    .imp-drop .imp-icon{width:23px;height:23px;color:var(--muted)}
    .imp-drop strong{font-size:12px;font-weight:600;color:var(--text)}
    .imp-drop span{font-size:11px;color:var(--muted)}
    #impFileList{display:grid;gap:6px;margin-top:10px}
    #impFileList:empty{display:none}
    .imp-file{display:flex;align-items:center;gap:8px;min-width:0;padding:6px 8px;border:1px solid var(--border);border-radius:8px;background:var(--surface)}
    .imp-file>.imp-icon{color:var(--muted);width:16px;height:16px}
    .imp-file-info{flex:1;min-width:0;display:grid;gap:2px}
    .imp-file-name{font-size:12px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
    #impFileList .icon-btn{min-height:28px;width:28px}
    .imp-mode{display:grid;grid-template-columns:1fr 1fr;gap:8px;margin:9px 0 0}
    .imp-mode label{display:flex;align-items:flex-start;gap:9px;border:1px solid var(--border);padding:10px 11px;border-radius:9px;cursor:pointer;min-width:0}
    .imp-mode label:has(input:checked){border-color:var(--accent);background:var(--accent-soft)}
    .imp-mode input{margin:2px 0 0;flex:none}
    .imp-mode label strong{display:block;font-size:12px;font-weight:600;margin-bottom:3px}
    .imp-notice{display:flex;align-items:flex-start;gap:8px;color:var(--muted);font-size:11px;line-height:1.5}
    .imp-notice .imp-icon{width:15px;height:15px;flex:none;margin-top:1px}
    .imp-drafts{border-top:1px solid var(--border);padding-top:14px;display:grid;gap:8px}
    .imp-drafts-head{display:flex;align-items:center;gap:7px;font-size:12px;font-weight:650}
    .imp-drafts-head .imp-icon{color:var(--muted);width:15px;height:15px}
    .imp-draft-row{width:100%;justify-content:space-between!important;text-align:left;min-width:0}
    .imp-draft-meta{min-width:0;display:grid;gap:3px;flex:1}
    .imp-draft-name{white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
    .imp-empty{padding:9px 12px;border:1px dashed var(--border);border-radius:8px;color:var(--muted);font-size:11px}
    .imp-footer{position:sticky;bottom:0;z-index:2;display:flex;align-items:center;justify-content:space-between;gap:12px;padding:14px 24px;border-top:1px solid var(--border);background:var(--surface)}
    .imp-footer button.primary{min-height:39px;padding:9px 13px;font-size:13px}
    .imp-footer-note{color:var(--muted);font-size:11px;line-height:1.5;min-width:0}
    .imp-editor-grid{display:grid;grid-template-columns:2fr 1fr;gap:12px}
    .imp-editor-grid label{display:grid;gap:6px;color:var(--muted);font-size:12px}
    .imp-action-row{display:flex;align-items:center;gap:6px;flex-wrap:wrap}
    .imp-ai-panel{background:var(--surface-2)}
    #impPrompt{margin:9px 0!important}
    #impControls{display:flex;align-items:center;flex-wrap:wrap;gap:6px}
    #impControls small{width:100%;margin-top:2px}
    #impControls input[type=range]{max-width:110px}
    #impRows{display:grid;gap:10px}
    .imp-chapter{border:1px solid var(--border);border-radius:11px;padding:12px;min-width:0}
    .imp-chapter-header{display:flex;align-items:center;gap:7px;margin-bottom:8px}
    .imp-chapter-header input{flex:1;width:auto!important;font-weight:600!important}
    .imp-chapter-actions{display:flex;align-items:center;gap:5px;flex-wrap:wrap;margin-bottom:8px}
    .imp-grip{cursor:grab;color:var(--muted);display:flex}
    .imp-chapter details,#impPreview details{border-top:1px solid var(--border);padding:8px 0;overflow-wrap:anywhere}
    .imp-chapter summary,#impPreview summary{font-size:12px;font-weight:550;line-height:1.5;cursor:grab}
    .imp-chapter details p{white-space:pre-wrap;font-size:12px;line-height:1.55;color:var(--muted);margin:8px 0!important}
    .imp-chapter details textarea{margin:8px 0!important}
    .imp-topic-actions{display:flex;gap:6px;align-items:center;flex-wrap:wrap;margin-top:8px}
    .imp-topic-actions select{width:auto!important;max-width:100%}
    .imp-chapter.is-excluded{background:var(--surface-2)}
    #impPreview{border:1px solid var(--accent);background:var(--accent-soft)}
    #impConfirm{padding:0;width:min(410px,calc(100vw - 32px));color:var(--text);background:var(--surface);border-radius:14px}
    #impConfirm .imp-confirm-content{padding:22px;display:grid;gap:10px}
    #impConfirm h3{margin:0;font-size:16px;font-weight:650}
    #impConfirm p{margin:0;color:var(--muted);font-size:13px;line-height:1.5}
    #impConfirm .imp-confirm-actions{display:flex;justify-content:flex-end;gap:8px;margin-top:6px}
    @media(max-width:620px){
      #importDialog{width:calc(100vw - 20px);max-height:calc(100dvh - 20px)}
      .imp-modal-head{padding:17px 16px 12px}
      .imp-steps{padding:0 16px 12px}
      .imp-content{padding:15px 16px;gap:12px}
      .imp-source-grid,.imp-editor-grid,.imp-upload-layout{grid-template-columns:1fr}
      .imp-footer{padding:12px 16px;flex-wrap:wrap}
      #impStatus{margin:10px 16px 0}
      .imp-footer-note{flex:1 1 100%}
      .imp-mode label{padding:9px 7px;gap:5px}
    }
  </style>
  <header class="imp-modal-head">
    <span class="imp-mark">${icon('source')}</span>
    <div class="imp-heading"><h2 id="impTitle">Import sources</h2><p id="impSubtitle">Bring your study materials together in one notebook.</p></div>
    <button class="ghost icon-btn" id="impClose" aria-label="Close import" title="Close">${icon('close')}</button>
  </header>
  <div class="imp-steps" aria-label="Import progress">
    <span class="imp-step" id="impStepSources" aria-current="step"><span class="imp-step-num">1</span>Add sources</span><span class="imp-step-line" aria-hidden="true"></span>
    <span class="imp-step" id="impStepReview"><span class="imp-step-num">2</span>Review outline</span>
  </div>
  <div id="impStatus" role="status" aria-live="polite" hidden></div>
  <div id="impBody">
    <div id="impSetup">
      <div class="imp-content">
        <div class="imp-source-grid">
          <section class="imp-section">
            <div class="imp-field-head">${icon('link')}<h3><label for="impUrls">Add links</label></h3></div>
            <p class="imp-field-description">YouTube videos, public NPTEL lecture pages, playlists or public articles.</p>
            <textarea id="impUrls" rows="3" placeholder="https://www.youtube.com/watch?v=…"></textarea>
            <small class="imp-help">One URL per line. For a video, you can include its duration in seconds after a space.</small>
          </section>
          <section class="imp-section">
            <div class="imp-field-head">${icon('text')}<h3><label for="impText">Paste notes</label></h3></div>
            <p class="imp-field-description">Lecture notes, transcripts or any study text.</p>
            <textarea id="impText" rows="3" placeholder="Paste your notes here…"></textarea>
            <small class="imp-help">Separate topics with blank lines.</small>
          </section>
        </div>
        <section class="imp-section">
          <div class="imp-upload-layout">
            <div><div class="imp-field-head">${icon('upload')}<h3>Upload files</h3></div>
              <p class="imp-field-description">Documents, slides, images, audio and video.</p>
              <small>Office documents are imported as text.</small>
            </div>
            <div><input type="file" multiple id="impFiles" accept=".md,.txt,.pdf,.docx,.pptx,.jpg,.jpeg,.webp,.png,.mp3,.wav,.mp4,.webm,.mov" hidden>
              <button type="button" class="imp-drop" id="impDrop" aria-label="Choose source files or drop files here">
                ${icon('upload')}<span class="imp-drop-copy"><strong>Click to browse or drop files</strong><span>Documents: 12 MB total · recordings: up to 512 MB each</span></span>
              </button>
            </div>
          </div>
          <div id="impFileList" aria-live="polite"></div>
          <div class="imp-action-row" style="margin-top:12px">
            <button type="button" id="impCapture">Record a screen or tab</button>
            <button type="button" id="impStopCapture" hidden>Stop recording</button>
            <span id="impCaptureStatus" role="status"></span>
          </div>
          <div id="impSavedRecordings" aria-live="polite"></div>
          <small class="imp-help">Record only material you have permission to capture. Select a tab and enable audio sharing if available. Nothing is uploaded until you prepare the outline.</small>
        </section>
        <section class="imp-section">
          <div class="imp-field-head">${icon('book')}<h3>Chapter organization</h3></div>
          <div class="imp-mode" role="group" aria-label="Chapter organization">
            <label><input type="radio" name="impMode" id="impModeQuick" value="quick" checked><span><strong>By source</strong><small>One chapter per source.</small></span></label>
            <label><input type="radio" name="impMode" id="impModeSmart" value="smart"><span><strong>AI grouping</strong><small>Group related topics with the configured AI.</small></span></label>
          </div>
        </section>
        <div class="imp-notice">${icon('info')}<span>Media and PDFs are sent to the configured AI provider for extraction. AI grouping and generation send extracted content to Gemini and may incur charges. Drafts are stored locally. Check AI-reported pages and times.</span></div>
        <section class="imp-drafts" id="impDrafts"></section>
      </div>
      <footer class="imp-footer"><span class="imp-footer-note" id="impSelectionSummary">Add links, files or text to get started.</span><button class="primary" id="impStart" disabled>Prepare outline ${icon('arrow')}</button></footer>
    </div>
    <div id="impEditor" hidden>
      <div class="imp-content">
        <div class="imp-action-row"><button class="ghost" id="impBack">${icon('back')} Sources and drafts</button></div>
        <section class="imp-section">
          <div class="imp-field-head">${icon('book')}<h3>Destination</h3></div>
          <div class="imp-editor-grid"><label>Notebook<input placeholder="Notebook name" id="impBook" maxlength="150" list="books"></label><label>Output language<input id="impLanguage" value="English" aria-label="Output language"></label></div>
          <small class="imp-help">Use an existing chapter name to add a separate board there.</small>
        </section>
        <section class="imp-section imp-ai-panel">
          <div class="imp-field-head">${icon('sparkle')}<h3>Refine with AI</h3></div>
          <p class="imp-field-description">Preview changes before applying them to your outline.</p>
          <textarea rows="2" id="impPrompt" aria-label="Outline instructions" placeholder="Describe how to organize your chapters…"></textarea>
          <div class="imp-action-row"><button id="impAI">Preview AI grouping</button><button id="impMatch">Suggest placement in existing chapters</button></div>
        </section>
        <section class="imp-section" hidden id="impPreview"></section>
        <section class="imp-section">
          <div class="imp-field-head">${icon('folder')}<h3>Chapter outline</h3></div>
          <p class="imp-field-description">Drag chapters or topics to reorder. Open a topic to read its source.</p>
          <div id="impControls"></div>
        </section>
        <div id="impRows"></div>
      </div>
      <footer class="imp-footer"><div class="imp-action-row"><button id="impSave">Save draft</button><button id="impReference">Use as notebook reference</button></div><button id="impGenerate" class="primary">Approve and generate ${icon('arrow')}</button></footer>
    </div>
  </div>`;
  const el=id=>document.getElementById('imp'+id);
  function confirmImport(title,message,label){
    return new Promise(resolve=>{
      const confirm=document.createElement('dialog');
      confirm.id='impConfirm';confirm.setAttribute('aria-labelledby','impConfirmTitle');
      confirm.innerHTML='<div class="imp-confirm-content"><h3 id="impConfirmTitle"></h3><p></p><div class="imp-confirm-actions"><button class="btn btn-outline">Cancel</button><button class="btn btn-primary"></button></div></div>';
      confirm.querySelector('h3').textContent=title;
      confirm.querySelector('p').textContent=message;
      const [cancel,proceed]=confirm.querySelectorAll('button');
      proceed.textContent=label;
      cancel.onclick=()=>confirm.close('cancel');
      proceed.onclick=()=>confirm.close('yes');
      confirm.onclose=()=>{const accepted=confirm.returnValue==='yes';confirm.remove();resolve(accepted)};
      document.body.append(confirm);confirm.showModal();cancel.focus();
    });
  }
  const msg=(text,kind='info')=>{
    const status=el('Status');
    status.textContent=text||'';status.hidden=!text;status.dataset.kind=kind;
  };
  function showStage(stage){
    const review=stage==='review';
    el('Setup').hidden=review;el('Editor').hidden=!review;
    el('Title').textContent=review?'Review outline':'Import sources';
    el('Subtitle').textContent=review?'Organize the chapters before generating your whiteboards.':'Bring your study materials together in one notebook.';
    el('StepSources').toggleAttribute('aria-current',!review);
    el('StepReview').toggleAttribute('aria-current',review);
    (review?el('StepReview'):el('StepSources')).setAttribute('aria-current','step');
    el('Body').scrollTop=0;
  }
  const allowedExt=new Set(['md','txt','pdf','docx','pptx','jpg','jpeg','webp','png','mp3','wav','mp4','webm','mov']);
  const maxBytes=12000000,maxRecording=512*1024*1024;
  const isRecording=f=>/\.(mp4|webm|mov)$/i.test(f.name);
  const uploadedRecordings=new WeakMap();
  let recorder=null,captureStream=null,captureBytes=0;
  const b64=blob=>new Promise((resolve,reject)=>{
    const reader=new FileReader();reader.onload=()=>resolve(reader.result.split(',')[1]);
    reader.onerror=()=>reject(Error('Could not read upload'));reader.readAsDataURL(blob);
  });
  async function recordingRequest(payload){
    const r=await fetch('/api/recordings',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)});
    const data=await r.json();if(!r.ok)throw Error(data.error||'Recording upload failed');return data;
  }
  async function uploadRecording(file){
    let id=uploadedRecordings.get(file);
    if(!id){const created=await recordingRequest({action:'start',name:file.name,size:file.size});id=created.recording_id;uploadedRecordings.set(file,id)}
    let {offset}=await recordingRequest({action:'status',recording_id:id});
    while(offset<file.size){
      msg('Uploading '+file.name+' · '+Math.round(100*offset/file.size)+'%');
      const data=await b64(file.slice(offset,offset+2*1024*1024));
      const next=await recordingRequest({action:'append',recording_id:id,offset,data});
      if(next.offset<=offset)throw Error('Recording upload did not advance');
      offset=next.offset;
    }
    return {kind:'recording',recording_id:id};
  }
  function stopCapture(){if(recorder&&recorder.state!=='inactive')recorder.stop();captureStream?.getTracks().forEach(t=>t.stop())}
  el('StopCapture').onclick=stopCapture;
  el('Capture').onclick=async()=>{
    if(!navigator.mediaDevices?.getDisplayMedia||!window.MediaRecorder){msg('Screen capture is unavailable in this browser. Upload a saved recording instead.','error');return}
    try{
      captureStream=await navigator.mediaDevices.getDisplayMedia({video:true,audio:true});
      if(!dialog.open){captureStream.getTracks().forEach(t=>t.stop());captureStream=null;return}
      const formats=['video/webm;codecs=vp9,opus','video/webm;codecs=vp8,opus','video/webm','video/mp4'];
      const mime=formats.find(m=>MediaRecorder.isTypeSupported(m));
      if(!mime)throw Error('This browser cannot record a supported video format');
      recorder=new MediaRecorder(captureStream,{mimeType:mime,videoBitsPerSecond:650000,audioBitsPerSecond:64000});
      const parts=[];captureBytes=0;
      recorder.ondataavailable=e=>{if(e.data.size){if(captureBytes+e.data.size>maxRecording){stopCapture();msg('Recording reached the size limit. The available portion can be imported.','error');return}parts.push(e.data);captureBytes+=e.data.size;el('CaptureStatus').textContent='Recording · '+fileSize(captureBytes)+(captureStream?.getAudioTracks().length?' · audio shared':' · no shared audio')}};
      recorder.onstop=()=>{captureStream?.getTracks().forEach(t=>t.stop());captureStream=null;recorder=null;el('Capture').disabled=false;el('StopCapture').hidden=true;el('CaptureStatus').textContent='Recording stopped';if(parts.length){const ext=mime.startsWith('video/mp4')?'mp4':'webm';addFiles([new File(parts,'Screen recording '+new Date().toISOString().slice(0,19).replaceAll(':','-')+'.'+ext,{type:mime})])}};
      captureStream.getVideoTracks()[0].addEventListener('ended',stopCapture,{once:true});
      el('Capture').disabled=true;el('StopCapture').hidden=false;el('CaptureStatus').textContent='Recording…'+(captureStream.getAudioTracks().length?'':' · no shared audio');
      recorder.start(1000);
    }catch(error){captureStream?.getTracks().forEach(t=>t.stop());captureStream=null;recorder=null;el('Capture').disabled=false;el('StopCapture').hidden=true;msg(error.message||'Screen capture cancelled','error')}
  };
  dialog.addEventListener('close',stopCapture);
  let selectedFiles=[],selectedRecordingIds=new Set();
  async function refreshRecordings(){
    const list=el('SavedRecordings');list.replaceChildren();
    const {recordings}=await recordingRequest({action:'list'});
    if(!recordings.length)return;
    node(list,'strong','Saved local recordings');
    for(const r of recordings){
      const row=node(list,'div');row.className='imp-file';
      const title=node(row,'span',r.name+' · '+fileSize(r.offset)+(r.complete?'':' (incomplete)'));title.className='imp-file-info';
      const toggle=button(row,selectedRecordingIds.has(r.recording_id)?'Selected':'Use',()=>{
        if(selectedRecordingIds.has(r.recording_id))selectedRecordingIds.delete(r.recording_id);
        else selectedRecordingIds.add(r.recording_id);
        updateSummary();refreshRecordings().catch(e=>msg(e.message,'error'));
      },!r.complete);
      button(row,'Delete upload',async()=>{
        if(!await confirmImport('Delete saved recording?', 'The local recording and prepared clips will be permanently removed. Generated notes are retained.','Delete upload'))return;
        try{
          await recordingRequest({action:'discard',recording_id:r.recording_id});
          selectedRecordingIds.delete(r.recording_id);
          for(const f of selectedFiles)if(uploadedRecordings.get(f)===r.recording_id)uploadedRecordings.delete(f);
          updateSummary();await refreshRecordings();
        }catch(error){msg(error.message,'error')}
      });
    }
  }
  const fileSize=bytes=>bytes>=1000000?(bytes/1000000).toFixed(1)+' MB':Math.max(1,Math.ceil(bytes/1000))+' KB';
  function updateSummary(){
    const links=el('Urls').value.split('\n').filter(x=>x.trim()).length, text=!!el('Text').value.trim();
    const pieces=[links?links+' '+(links===1?'link':'links'):'',selectedFiles.length?selectedFiles.length+' '+(selectedFiles.length===1?'file':'files'):'',selectedRecordingIds.size?selectedRecordingIds.size+' saved recording(s)':'',text?'pasted notes':''].filter(Boolean);
    el('SelectionSummary').textContent=pieces.length?pieces.join(' · ')+' selected':'Add links, files or text to get started.';
    el('Start').disabled=!pieces.length;
  }
  function renderFiles(){
    const list=el('FileList');list.replaceChildren();
    selectedFiles.forEach((file,index)=>{
      const row=node(list,'div');row.className='imp-file';
      const symbol=node(row,'span');symbol.innerHTML=icon('source');
      const meta=node(row,'span');meta.className='imp-file-info';
      const name=node(meta,'span',file.name);name.className='imp-file-name';name.title=file.name;
      node(meta,'small',fileSize(file.size));
      const remove=button(row,'',()=>{selectedFiles.splice(index,1);renderFiles();msg('')});
      remove.className='ghost icon-btn';remove.innerHTML=icon('close');remove.title='Remove '+file.name;remove.setAttribute('aria-label',remove.title);
    });
    updateSummary();
  }
  function addFiles(files){
    if(!files.length)return;
    const incoming=Array.from(files), next=[...selectedFiles];
    for(const f of incoming){
      const ext=f.name.split('.').pop().toLowerCase();
      if(!allowedExt.has(ext)){msg('Unsupported file: '+f.name,'error');return}
      if(!next.some(x=>x.name===f.name&&x.size===f.size&&x.lastModified===f.lastModified))next.push(f);
    }
    if(next.some(f=>isRecording(f)&&f.size>maxRecording)||next.filter(isRecording).length>2){
      msg('Choose up to two recordings, each 512 MB or less.','error');return;
    }
    if(next.filter(f=>!isRecording(f)).reduce((n,f)=>n+f.size,0)+new Blob([el('Text').value.trim()]).size>maxBytes){
      msg('Documents and pasted notes must fit within 12 MB total.','error');return;
    }
    selectedFiles=next;renderFiles();msg('');
  }
  el('Drop').onclick=()=>el('Files').click();
  el('Files').onchange=()=>{addFiles(el('Files').files);el('Files').value=''};
  el('Drop').ondragover=e=>{e.preventDefault();el('Drop').classList.add('drag-active')};
  el('Drop').ondragleave=()=>el('Drop').classList.remove('drag-active');
  el('Drop').ondrop=e=>{e.preventDefault();el('Drop').classList.remove('drag-active');addFiles(e.dataTransfer.files)};
  el('Urls').oninput=el('Text').oninput=updateSummary;
  updateSummary();
  let doc,outline,units,undo=[],redo=[],drag,busy=false;
  function node(parent,tag,text){
    const x=document.createElement(tag);
    if(text!=null)x.textContent=text;
    parent.append(x);
    return x;
  }
  function button(parent,text,handler,disabled=false){
    const b=node(parent,'button',text);
    b.onclick=handler;b.disabled=disabled;
    return b;
  }
  async function request(payload){
    let r,d;
    try{
      r=await fetch('/api/import',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({...payload,model:document.getElementById('defaultModelChoice')?.value||undefined})});
      d=await r.json();
    }catch{
      throw Error('Connection interrupted. Check the server and reopen drafts before retrying.');
    }
    if(!r.ok)throw Error(d.error||'Could not process this request. Please retry.');
    return d;
  }
  async function run(fn){
    if(busy)return;
    busy=true;el('Body').inert=true;msg('Preparing…','busy');
    try{await fn()}catch(e){msg(e.message,'error')}
    finally{busy=false;el('Body').inert=false}
  }
  async function job(payload){
    const {job}=await request(payload);
    return poll(job);
  }
  async function poll(job){
    let delay=500;
    for(;;){
      await new Promise(resolve=>setTimeout(resolve,delay));
      delay=Math.min(4500,delay*1.3);
      const d=await request({action:'poll',job});
      if(d.status==='done'){msg('');return d.result}
      if(d.status==='failed')throw Error(d.message);
      msg(d.message,'busy');
    }
  }
  function payload(action){
    return {action,draft:doc.draft,version:doc.version,outline,book:el('Book').value.trim(),language:el('Language').value};
  }
  function openDraft(d){
    doc=d;outline=structuredClone(d.outline);undo=[];redo=[];
    units=new Map(d.units.map(u=>[u.id,u]));
    showStage('review');
    el('Prompt').value='';
    el('Book').value=d.reference||state.currentData?.source?.notebook_id||'Inbox';
    msg(d.warning||'');render();el('Body').scrollTop=0;
  }
  function setup(){
    run(async()=>{
      showStage('sources');await refreshRecordings();
      const list=el('Drafts');list.replaceChildren();
      const heading=node(list,'div');heading.className='imp-drafts-head';heading.innerHTML=icon('folder')+' Saved drafts';
      const {drafts,active}=await request({action:'list'});
      if(active)button(list,'Follow active job',()=>run(async()=>{
        const result=await poll(active);
        if(result.ids){await loadRuns(result.ids[0]);dialog.close()}
        else if(result.draft)openDraft(result);
        else msg('Job finished. Reopen your saved draft.');
      }));
      for(const d of drafts){
        const row=button(list,'',()=>run(async()=>openDraft(await job({action:'load',draft:d.id}))));
        row.className='imp-draft-row';
        const meta=node(row,'span');meta.className='imp-draft-meta';
        node(meta,'span',d.title).className='imp-draft-name';
        node(meta,'small',new Date(d.time*1000).toLocaleString());
        const arrow=node(row,'span');arrow.innerHTML=icon('arrow');
      }
      if(!drafts.length&&!active){const empty=node(list,'div','No saved drafts yet. Prepared outlines will appear here.');empty.className='imp-empty';}
      msg('');
    });
  }
  document.getElementById('importsOpen').onclick=()=>{dialog.showModal();if(!doc)setup()};
  el('Close').onclick=()=>dialog.close();
  el('Back').onclick=async()=>{
    if(JSON.stringify(doc.outline)!==JSON.stringify(outline)&&!await confirmImport('Discard unsaved changes?','Your last saved outline will still be available in Saved drafts.','Discard changes'))return;
    doc=null;setup();
  };
  el('Start').onclick=()=>run(async()=>{
    const items=[];
    for(const line of el('Urls').value.split('\n').map(x=>x.trim()).filter(Boolean)){
      const [url,length,extra]=line.split(/\s+/);
      let u;
      try{u=new URL(url)}catch{throw Error('Check the link on line '+(items.length+1))}
      const yt=/^(www\.|m\.)?(youtube\.com|youtu\.be)$/.test(u.hostname);
      const nptel=u.hostname==='nptel.ac.in'||u.hostname.endsWith('.nptel.ac.in');
      const kind=yt?(u.pathname==='/playlist'?'playlist':'youtube'):nptel?'nptel':'web';
      if(extra||length&&(kind!=='youtube'||!/^\d+$/.test(length)||+length<1))throw Error('Enter one URL per line and optional video duration in seconds.');
      items.push({kind,url,duration:length?+length:null});
    }
    const text=el('Text').value.trim();
    let bytes=new Blob([text]).size;
    if(recorder)throw Error('Stop the recording before importing.');
    for(const f of selectedFiles){
      if(isRecording(f)){items.push(await uploadRecording(f));continue}
      bytes+=f.size;
      if(bytes>12000000)throw Error('Choose smaller files. The upload limit is 12 MB total.');
      const data=await new Promise((resolve,reject)=>{
        const reader=new FileReader();
        reader.onload=()=>resolve(reader.result.split(',')[1]);
        reader.onerror=()=>reject(Error('Could not read '+f.name));
        reader.readAsDataURL(f);
      });
      items.push({kind:'file',name:f.name,data});
    }
    for(const id of selectedRecordingIds)if(!items.some(x=>x.recording_id===id))items.push({kind:'recording',recording_id:id});
    if(text)items.push({kind:'text',text});
    if(!items.length)throw Error('Add a link, file or pasted notes first.');
    const body={action:'import',items,mode:el('ModeSmart').checked?'smart':'quick'};
    if(new Blob([JSON.stringify(body)]).size>18000000)throw Error('Split the upload into smaller batches.');
    openDraft(await job(body));
  });
  function change(fn){
    undo.push(structuredClone(outline));if(undo.length>50)undo.shift();
    redo=[];fn();render();
  }
  function move(id,target,before){
    const from=outline.chapters.find(c=>c.units.includes(id));
    if(from?.locked||target?.locked||id===before)return;
    if(!target&&from&&from.units.length===1&&outline.chapters.length===1){
      msg('Keep at least one topic in the outline.');return;
    }
    change(()=>{
      const src=from?.units||outline.excluded;
      src.splice(src.indexOf(id),1);
      const dest=target?.units||outline.excluded;
      dest.splice(before?dest.indexOf(before):dest.length,0,id);
      if(from&&!src.length)outline.chapters.splice(outline.chapters.indexOf(from),1);
    });
  }
  function draggable(x,item,drop){
    x.draggable=true;
    x.ondragstart=e=>{drag=item;e.dataTransfer.setData('text/plain','move');e.stopPropagation()};
    x.ondragover=e=>e.preventDefault();
    x.ondrop=e=>{e.preventDefault();e.stopPropagation();if(drag)drop(drag);drag=null};
    x.ondragend=()=>{drag=null};
  }
  function render(){
    el('Preview').hidden=true;
    const rows=el('Rows'),bar=el('Controls'),cs=outline.chapters;
    rows.replaceChildren();bar.replaceChildren();
    el('Reference').textContent=doc.anchor?'Remove notebook reference':'Use as notebook reference';
    for(const [label,src,dst] of [['Undo',undo,redo],['Redo',redo,undo]]){
      button(bar,label,()=>{dst.push(outline);outline=src.pop();render()},!src.length);
    }
    button(bar,'Reset',()=>change(()=>outline=structuredClone(doc.initial)));
    button(bar,'＋ Chapter',()=>change(()=>cs.push({title:'Chapter '+(cs.length+1),units:[],locked:false})),cs.length>=60);
    const slider=node(bar,'input');slider.type='range';slider.id='impCount';slider.min=1;
    slider.max=Math.min(units.size-outline.excluded.length,60)||1;slider.value=cs.length;
    const count=node(bar,'span',cs.length+' chapters');
    slider.oninput=()=>{slider.dataset.changed='1';count.textContent=slider.value+' chapters'};
    button(bar,'Preview count',()=>propose('count'));
    const assigned=cs.flatMap(c=>c.units);
    node(bar,'small',assigned.length+' of '+units.size+' topics included · '+outline.excluded.length+' excluded');
    const seen=new Map();
    for(const id of assigned){
      const u=units.get(id),pos=doc.units.indexOf(u);
      if(seen.get(u.source)>pos){node(bar,'small','Source order changed. Check prerequisites before generating.');break}
      seen.set(u.source,pos);
    }
    for(const [i,c] of [...cs,null].entries()){
      const box=node(rows,'section');box.className='imp-chapter'+(c?'':' is-excluded');
      if(c){
        const header=node(box,'div');header.className='imp-chapter-header';
        const handle=node(header,'span');handle.className='imp-grip';handle.innerHTML=icon('grip');
        const title=node(header,'input');title.value=c.title;title.maxLength=180;title.size=35;title.disabled=c.locked;
        title.setAttribute('aria-label','Chapter '+(i+1));
        title.oninput=()=>{
          if(!title.dataset.edited){undo.push(structuredClone(outline));title.dataset.edited='1'}
          redo=[];c.title=title.value;el('Preview').hidden=true;
          bar.querySelector('button').disabled=false;bar.querySelectorAll('button')[1].disabled=true;
        };
        title.onblur=()=>delete title.dataset.edited;
        button(header,c.locked?'Unlock':'Lock',()=>change(()=>c.locked=!c.locked),!c.units.length);
        const reorder=j=>{if(j!==i&&!c.locked&&!cs[j].locked)change(()=>cs.splice(j,0,cs.splice(i,1)[0]))};
        const chapterActions=node(box,'div');chapterActions.className='imp-chapter-actions';
        if(!c.locked)draggable(handle,{chapter:i},d=>{if(d.chapter!=null)reorderFrom(d.chapter)});
        function reorderFrom(j){if(!cs[j].locked)change(()=>cs.splice(i,0,cs.splice(j,1)[0]))}
        for(const j of [i-1,i+1])button(chapterActions,j<i?'↑ Move up':'↓ Move down',()=>reorder(j),c.locked||!cs[j]||cs[j].locked);
        button(chapterActions,'Merge ↓',()=>change(()=>c.units.push(...cs.splice(i+1,1)[0].units)),c.locked||!cs[i+1]||cs[i+1].locked);
        button(chapterActions,'Exclude chapter',()=>change(()=>outline.excluded.push(...cs.splice(i,1)[0].units)),c.locked||cs.length===1);
        box.ondragover=e=>e.preventDefault();
        box.ondrop=e=>{e.preventDefault();if(drag?.id)move(drag.id,c);else if(drag&&!c.locked)reorderFrom(drag.chapter);drag=null};
      }else node(box,'strong','Excluded');
      const ids=c?.units||outline.excluded;
      ids.forEach((id,j)=>{
        const u=units.get(id),detail=node(box,'details');
        const summary=node(detail,'summary',u.label+' · '+u.location+' — '+u.text.slice(0,85));
        if(!c?.locked)draggable(summary,{id},d=>{if(d.id)move(d.id,c,id)});
        if(!c||c.locked)node(detail,'p',u.text);
        if(c?.locked)return;
        if(c){
          const text=node(detail,'textarea');text.readOnly=true;text.rows=5;text.value=u.text;
          text.setAttribute('aria-label','Place the cursor where this topic should split');
          button(detail,'Split text at cursor',()=>run(async()=>{
            check();
            const offset=Array.from(text.value.slice(0,text.selectionStart)).length;
            if(!offset||offset===Array.from(text.value).length)throw Error('Place the cursor between two passages.');
            if(!await confirmImport('Save topic split?','This saves your current changes and starts a new undo history.','Save split')){msg('');return}
            const book=el('Book').value;
            openDraft(await job({...payload('split'),unit:id,offset}));
            el('Book').value=book;
          }));
        }
        const topicActions=node(detail,'div');topicActions.className='imp-topic-actions';
        const select=node(topicActions,'select');select.setAttribute('aria-label','Move topic to chapter');
        node(select,'option','Move to…');
        [...cs,null].forEach((dest,k)=>{
          if(dest!==c&&!dest?.locked)node(select,'option',dest?.title||'Excluded').value=k;
        });
        select.onchange=()=>{if(select.selectedIndex)move(id,cs[+select.value])};
        button(topicActions,'↑',()=>move(id,c,ids[j-1]),!j);
        button(topicActions,'↓',()=>move(id,c,ids[j+2]),j===ids.length-1);
        if(c&&j)button(topicActions,'Split here',()=>change(()=>cs.splice(i+1,0,{title:c.title.slice(0,160)+' · '+(cs.length+1),units:ids.splice(j),locked:false})),cs.length>=60);
      });
    }
  }
  function check(){
    if(!outline.chapters.length||outline.chapters.some(c=>!c.units.length||!c.title.trim()))throw Error('Every chapter needs a name and at least one topic.');
    if(!el('Book').value.trim())throw Error('Choose a notebook first.');
  }
  function propose(action,match=false){
    run(async()=>{
      check();
      const names=Object.keys(state.notebooks[el('Book').value.trim()]||{});
      if(match&&!names.length)throw Error('Select a notebook with existing chapters.');
      const prompt=(match?'Use these exact chapter names for matching topics and create new chapters for unrelated topics. '+JSON.stringify(names)+' ':'')+el('Prompt').value;
      const {proposal}=await job({...payload(action),prompt,count:match||action==='suggest'&&!el('Count').dataset.changed?null:+el('Count').value});
      const box=el('Preview');box.replaceChildren();box.hidden=false;
      for(const c of proposal.chapters){
        const line=node(box,'details');
        node(line,'summary',c.title+' · '+c.units.length+' topics');
        for(const id of c.units)node(line,'small',units.get(id).location+' · '+units.get(id).text.slice(0,150));
      }
      const actions=node(box,'div');actions.className='imp-action-row';
      button(actions,'Apply proposal',()=>change(()=>outline=proposal)).className='primary';
      button(actions,'Discard',()=>box.hidden=true);
      box.scrollIntoView({block:'nearest'});
    });
  }
  el('AI').onclick=()=>propose('suggest');
  el('Match').onclick=()=>propose('suggest',true);
  async function save(action='save'){
    check();doc=await job(payload(action));render();msg('Draft saved.');
  }
  el('Save').onclick=()=>run(()=>save());
  el('Reference').onclick=()=>run(()=>save(doc.anchor?'detach':'reference'));
  el('Generate').onclick=()=>run(async()=>{
    check();
    if(!await confirmImport('Generate whiteboards?',outline.chapters.length+' boards will be created in '+el('Book').value+'. '+outline.excluded.length+' topics will be excluded. AI provider usage may incur charges.','Generate boards')){msg('');return}
    await save();
    const result=await job({...payload('generate'),approved:true});
    await loadRuns(result.ids[0]);dialog.close();
  });
})();
