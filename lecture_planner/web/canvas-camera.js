// Pure affine camera geometry. World coordinates are independent of the viewport.
(function(root, factory) {
  const api = factory();
  if (typeof module === 'object' && module.exports) module.exports = api;
  else root.CanvasCamera = api;
})(typeof globalThis !== 'undefined' ? globalThis : this, function() {
  const clampZoom = z => Math.max(.25, Math.min(3, z));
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
  return {clampZoom, worldAt, screenAt, zoomAt, centerOn, pan, centerOf, fitZoom, freePlacement};
});
