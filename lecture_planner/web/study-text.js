/* Minimal safe study Markdown: fenced code, inline code, math and emphasis.
   No raw HTML; code is escaped and isolated from math rendering. */
(function(root,factory){const api=factory();if(typeof module==='object'&&module.exports)module.exports=api;else root.studyText=api})(typeof globalThis!=='undefined'?globalThis:this,()=>{
  const escape=s=>String(s??'').replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');
  function inline(s){
    return String(s).split(/(`[^`\n]+`|\$\$[\s\S]*?\$\$|\$[^$\n]+\$)/g).map((p,i)=>{
      if(i%2)return p.startsWith('`')?'<code>'+escape(p.slice(1,-1))+'</code>':escape(p);
      return escape(p).replace(/^#{1,3} (.+)$/gm,'<strong class="study-heading">$1</strong>')
        .replace(/^[-*] /gm,'• ').replace(/\*\*(.+?)\*\*/g,'<b>$1</b>')
        .replace(/==(.+?)==/g,'<mark>$1</mark>').replace(/\*([^*\n]+)\*/g,'<i>$1</i>');
    }).join('');
  }
  function rich(text){
    const lines=String(text??'').replace(/\r\n/g,'\n').split('\n'), chunks=[];
    let prose=[],code=[],language=null;
    function flush(){if(prose.length){chunks.push(inline(prose.join('\n')));prose=[]}}
    function flushCode(){chunks.push('<pre class="study-code">'+(language?'<span class="code-language">'+escape(language)+'</span>':'')+'<code>'+escape(code.join('\n'))+'</code></pre>');code=[];language=null}
    for(const line of lines){
      if(language!==null){if(/^\s*```\s*$/.test(line))flushCode();else code.push(line);continue}
      const start=line.match(/^\s*```([\w+#.-]*)\s*$/);
      if(start){flush();language=start[1];continue}
      prose.push(line);
    }
    if(language!==null)flushCode();flush();
    return chunks.join('\n');
  }
  return {escape,rich};
});
