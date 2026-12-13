// Pure affine camera geometry. World coordinates are independent of the viewport.
(function(root, factory) {
  const api = factory();
  if (typeof module === 'object' && module.exports) module.exports = api;
  else root.CanvasCamera = api;
})(typeof globalThis !== 'undefined' ? globalThis : this, function() {
  const clampZoom = z => Math.max(.05, Math.min(3, z));
  const worldAt = (camera, point) => ({
    x: (point.x - camera.x) / camera.zoom,
    y: (point.y - camera.y) / camera.zoom,
  });
  const screenAt = (camera, point) => ({
    x: camera.x + point.x * camera.zoom,
    y: camera.y + point.y * camera.zoom,
  });
  function zoomAt(camera, zoom, anchor) {
    const world = worldAt(camera, anchor);
    zoom = clampZoom(zoom);
    return {x: anchor.x - world.x * zoom, y: anchor.y - world.y * zoom, zoom};
  }
  function centerOn(point, size, zoom) {
    zoom = clampZoom(zoom);
    return {x: size.width / 2 - point.x * zoom, y: size.height / 2 - point.y * zoom, zoom};
  }
  const pan = (camera, dx, dy) => ({...camera, x: camera.x + dx, y: camera.y + dy});
  const centerOf = bounds => ({x: bounds.x + bounds.width / 2, y: bounds.y + bounds.height / 2});
  function fitZoom(bounds, size, base=1, padding=56) {
    const width = Math.max(1, size.width - padding), height = Math.max(1, size.height - padding);
    return clampZoom(Math.min(base, width / bounds.width, height / bounds.height));
  }
  // Put a personal note in the nearest empty spot; never bury an existing card.
  function freePlacement(point, width, height, occupied, gap=24) {
    const initial={x:Math.round(point.x-width/2),y:Math.round(point.y-height/2),width,height};
    const clear=b=>occupied.every(o=>b.x+b.width+gap<=o.x||o.x+o.width+gap<=b.x||
      b.y+b.height+gap<=o.y||o.y+o.height+gap<=b.y);
    if(clear(initial))return initial;
    const candidates=[];
    for(const o of occupied){
      for(const [x,y] of [[o.x-width-gap,initial.y],[o.x+o.width+gap,initial.y],
        [initial.x,o.y-height-gap],[initial.x,o.y+o.height+gap]]){
        const b={x:Math.round(x),y:Math.round(y),width,height};
        if(clear(b))candidates.push(b);
      }
    }
    candidates.sort((a,b)=>Math.hypot(a.x-initial.x,a.y-initial.y)-Math.hypot(b.x-initial.x,b.y-initial.y));
    return candidates[0]||{...initial,y:Math.ceil(Math.max(...occupied.map(o=>o.y+o.height)))+gap};
  }
  const pointDistance2=(p,a,b)=>{
    const dx=b[0]-a[0],dy=b[1]-a[1],len=dx*dx+dy*dy;
    const t=len?Math.max(0,Math.min(1,((p[0]-a[0])*dx+(p[1]-a[1])*dy)/len)):0;
    return (p[0]-a[0]-t*dx)**2+(p[1]-a[1]-t*dy)**2;
  };
  const cross=(a,b,c)=>(b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0]);
  function segmentsIntersect(a,b,c,d){
    const overlap=(i)=>Math.max(Math.min(a[i],b[i]),Math.min(c[i],d[i]))<=Math.min(Math.max(a[i],b[i]),Math.max(c[i],d[i]));
    return overlap(0)&&overlap(1)&&cross(a,b,c)*cross(a,b,d)<=0&&cross(c,d,a)*cross(c,d,b)<=0;
  }
  function segmentDistance2(a,b,c,d){
    return segmentsIntersect(a,b,c,d)?0:Math.min(pointDistance2(a,c,d),pointDistance2(b,c,d),pointDistance2(c,a,b),pointDistance2(d,a,b));
  }
  function strokeHitsSweep(stroke,from,to,radius){
    const limit=(radius+stroke.width/2)**2,pts=stroke.points;
    for(let i=0;i<pts.length;i++){
      if(segmentDistance2(from,to,pts[i],pts[Math.min(i+1,pts.length-1)])<=limit)return true;
    }
    return false;
  }
  function strokeIntersectsRect(stroke,rect){
    const pad=stroke.width/2,x=rect.x-pad,y=rect.y-pad,r=rect.x+rect.width+pad,b=rect.y+rect.height+pad;
    const corners=[[x,y],[r,y],[r,b],[x,b]];
    const inside=p=>p[0]>=x&&p[0]<=r&&p[1]>=y&&p[1]<=b;
    for(let i=0;i<stroke.points.length;i++){
      const a=stroke.points[i],d=stroke.points[Math.min(i+1,stroke.points.length-1)];
      if(inside(a)||inside(d)||corners.some((c,j)=>segmentsIntersect(a,d,c,corners[(j+1)%4])))return true;
    }
    return false;
  }
  function selectionRect(a,b,pad=0){
    return {x:Math.min(a.x,b.x)-pad,y:Math.min(a.y,b.y)-pad,width:Math.abs(a.x-b.x)+2*pad,height:Math.abs(a.y-b.y)+2*pad};
  }
  function extent(rects){
    if(!rects.length)return {x:-100,y:-100,width:200,height:200};
    const x=Math.min(...rects.map(b=>b.x)),y=Math.min(...rects.map(b=>b.y));
    return {x,y,width:Math.max(1,Math.max(...rects.map(b=>b.x+b.width))-x),height:Math.max(1,Math.max(...rects.map(b=>b.y+b.height))-y)};
  }
  function strokeBounds(s){
    const xs=s.points.map(p=>p[0]),ys=s.points.map(p=>p[1]),pad=s.width/2;
    return {x:Math.min(...xs)-pad,y:Math.min(...ys)-pad,width:Math.max(...xs)-Math.min(...xs)+2*pad,height:Math.max(...ys)-Math.min(...ys)+2*pad};
  }
  function shapePoints(kind,a,b,zoom=1){
    const [x,y]=a,[u,v]=b,dx=u-x,dy=v-y;
    if(kind==='rect')return [[x,y],[u,y],[u,v],[x,v],[x,y]];
    if(kind==='ellipse')return Array.from({length:65},(_,i)=>{
      const t=i*Math.PI/32;return [(x+u)/2+dx/2*Math.cos(t),(y+v)/2+dy/2*Math.sin(t)];
    });
    if(kind==='arrow'){
      const angle=Math.atan2(dy,dx),length=Math.min(Math.hypot(dx,dy)*.33,24/clampZoom(zoom));
      const end=theta=>[u-length*Math.cos(theta),v-length*Math.sin(theta)];
      return [[x,y],[u,v],end(angle-.55),[u,v],end(angle+.55)];
    }
    return [[x,y],[u,v]];
  }
  function pointInsidePolygon(point,poly){
    let inside=false;
    for(let i=0,j=poly.length-1;i<poly.length;j=i++){
      const a=poly[i],b=poly[j];
      if(((a[1]>point[1])!==(b[1]>point[1]))&&point[0]<(b[0]-a[0])*(point[1]-a[1])/(b[1]-a[1])+a[0])inside=!inside;
    }
    return inside;
  }
  function strokeIntersectsPolygon(stroke,poly){
    for(let i=0;i<stroke.points.length;i++){
      const a=stroke.points[i],b=stroke.points[Math.min(i+1,stroke.points.length-1)];
      if(pointInsidePolygon(a,poly)||poly.some((p,j)=>segmentDistance2(a,b,p,poly[(j+1)%poly.length])<=stroke.width**2/4))return true;
    }
    return false;
  }
  function rectIntersectsPolygon(rect,poly){
    const {x,y,width:w,height:h}=rect;
    const corners=[[x,y],[x+w,y],[x+w,y+h],[x,y+h]];
    return poly.some(p=>p[0]>=x&&p[0]<=x+w&&p[1]>=y&&p[1]<=y+h)||
      strokeIntersectsPolygon({width:0,points:[...corners,corners[0]]},poly);
  }
  // Cut a polyline against the capsule swept by the eraser. The distance
  // to a line segment is convex along each straight piece of a stroke.
  function clipStroke(stroke,from,to,radius){
    const limit=(radius+stroke.width/2)**2, pts=stroke.points;
    if(!strokeHitsSweep(stroke,from,to,radius))return [pts];
    if(pts.length===1)return [];
    const fragments=[];let current=[];
    const emit=()=>{if(current.length)fragments.push(current);current=[]};
    const append=p=>{const last=current[current.length-1];if(!last||last[0]!==p[0]||last[1]!==p[1])current.push(p)};
    for(let i=1;i<pts.length;i++){
      const a=pts[i-1],b=pts[i],at=t=>[a[0]+(b[0]-a[0])*t,a[1]+(b[1]-a[1])*t];
      const f=t=>pointDistance2(at(t),from,to)-limit;
      if(segmentDistance2(a,b,from,to)>limit){append(a);append(b);continue}
      let lo=0,hi=1;
      for(let j=0;j<24;j++){const p=(2*lo+hi)/3,q=(lo+2*hi)/3;if(f(p)<f(q))hi=q;else lo=p}
      const mid=(lo+hi)/2;
      if(f(mid)>0&&f(0)>0&&f(1)>0){append(a);append(b);continue}
      let enter=0,exit=1;
      if(f(0)>0){
        lo=0;hi=mid;for(let j=0;j<25;j++){const t=(lo+hi)/2;if(f(t)>0)lo=t;else hi=t}enter=lo;
      }
      if(f(1)>0){
        lo=mid;hi=1;for(let j=0;j<25;j++){const t=(lo+hi)/2;if(f(t)>0)hi=t;else lo=t}exit=hi;
      }
      if(enter>0){append(a);append(at(enter))}
      emit();
      if(exit<1){append(at(exit));append(b)}
    }
    emit();return fragments.flatMap(points=>points.length<=6000?[points]:Array.from({length:Math.ceil((points.length-1)/5999)},(_,i)=>points.slice(i*5999,i*5999+6000)));
  }
  function snapPosition(bounds,others,threshold=5){
    const axes=['x','y'],lengths=['width','height'],next={x:bounds.x,y:bounds.y},guides={};
    for(let i=0;i<2;i++){
      const a=axes[i],len=lengths[i],positions=[bounds[a],bounds[a]+bounds[len]/2,bounds[a]+bounds[len]];
      let best=threshold+1;
      for(const other of others)for(const p of positions)for(const q of [other[a],other[a]+other[len]/2,other[a]+other[len]]){
        const d=q-p;if(Math.abs(d)<best&&Math.abs(d)<=threshold){best=Math.abs(d);next[a]=bounds[a]+d;guides[a]=q}
      }
    }
    return {...next,guides};
  }
  const isScreenClick=(a,b)=>Math.hypot(b.x-a.x,b.y-a.y)<5;
  // Compute a new selection from hits, keeping additive selection an explicit Shift gesture.
  function selectionAfterHit(current,hits,shift,click){
    const next={notes:new Set(current.notes),ink:new Set(current.ink)};
    const already=click&&(['notes','ink'].some(k=>[...hits[k]].some(id=>next[k].has(id))));
    if(!shift){next.notes.clear();next.ink.clear();if(already)return next}
    for(const k of ['notes','ink'])for(const id of hits[k]){
      if(shift&&next[k].has(id))next[k].delete(id);else next[k].add(id);
    }
    return next;
  }
  const brushWidth=(screenWidth,zoom)=>screenWidth/clampZoom(zoom);
  return {isScreenClick,selectionAfterHit,selectionRect,brushWidth,clampZoom, worldAt, screenAt, zoomAt, centerOn, pan, centerOf, fitZoom, freePlacement, strokeHitsSweep, strokeIntersectsRect,strokeBounds,extent,shapePoints,strokeIntersectsPolygon,rectIntersectsPolygon,clipStroke,snapPosition};
});
