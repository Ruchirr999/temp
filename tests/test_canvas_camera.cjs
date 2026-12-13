const test = require('node:test');
const assert = require('node:assert/strict');
const camera = require('../lecture_planner/web/canvas-camera.js');

test('first note is centered for old and negative coordinates', () => {
  const size = {width: 1100, height: 720};
  for (const bounds of [{x:0,y:0,width:640,height:280},{x:-800,y:-300,width:460,height:320}]) {
    const center = camera.centerOf(bounds);
    const view = camera.centerOn(center, size, camera.fitZoom(bounds,size));
    assert.deepEqual(camera.screenAt(view,center), {x:550,y:360});
  }
});
test('camera can pan arbitrarily in both axes and round-trip world points', () => {
  const view = camera.pan({x:0,y:0,zoom:1}, 1000000, -2000000);
  const world = {x:-1000123,y:2000456};
  assert.deepEqual(camera.worldAt(view,camera.screenAt(view,world)),world);
});
test('zoom keeps the world point beneath pointer fixed at every scale', () => {
  const view = {x:450,y:-820,zoom:1.3}, anchor = {x:400,y:300};
  const before = camera.worldAt(view,anchor);
  for(const zoom of [.01,.5,2,10]) {
    const actual = camera.worldAt(camera.zoomAt(view,zoom,anchor),anchor);
    assert.ok(Math.abs(actual.x-before.x)<1e-9 && Math.abs(actual.y-before.y)<1e-9);
  }
});
test('mobile viewport reduces first-note zoom and limits it to supported range', () => {
  assert.equal(camera.fitZoom({width:640,height:280},{width:376,height:720}),.5);
  assert.equal(camera.fitZoom({width:1e7,height:1e7},{width:376,height:720}),.05);
});
test('personal notes start centered and avoid covering existing notes', () => {
  const point={x:0,y:0};
  const initial=camera.freePlacement(point,460,320,[]);
  assert.deepEqual(camera.centerOf(initial),point);
  const next=camera.freePlacement(point,460,320,[initial]);
  assert.ok(next.y+next.height+24<=initial.y||initial.y+initial.height+24<=next.y||
    next.x+next.width+24<=initial.x||initial.x+initial.width+24<=next.x);
});
test('marquee selects strokes that cross the rectangle including thick lines and negative world coordinates',()=>{
  const stroke={width:4,points:[[-100,0],[100,0]]};
  assert.equal(camera.strokeIntersectsRect(stroke,{x:-5,y:-5,width:10,height:10}),true);
  assert.equal(camera.strokeIntersectsRect(stroke,{x:-5,y:1,width:10,height:10}),true);
  assert.equal(camera.strokeIntersectsRect(stroke,{x:-5,y:20,width:10,height:10}),false);
});
test('stroke eraser sweeps continuously across fast moves and detects clicks near thick ink',()=>{
  const stroke={width:6,points:[[0,-100],[0,100]]};
  assert.equal(camera.strokeHitsSweep(stroke,[-50,0],[50,0],2),true);
  assert.equal(camera.strokeHitsSweep(stroke,[8,0],[8,0],6),true);
  assert.equal(camera.strokeHitsSweep(stroke,[20,0],[20,0],6),false);
  assert.equal(camera.strokeHitsSweep({width:2,points:[[0,0]]},[-4,0],[4,0],1),true);
});
test('new brush strokes have the requested screen thickness at every zoom',()=>{
  for(const zoom of [.05,.25,.5,1,2,3]){
    assert.ok(Math.abs(camera.brushWidth(3,zoom)*zoom-3)<1e-8);
    const view={x:-250,y:312,zoom},world={x:-19.2,y:100.7};
    const screen=camera.screenAt(view,world),point=camera.worldAt(view,screen);
    assert.ok(Math.abs(point.x-world.x)<1e-8&&Math.abs(point.y-world.y)<1e-8);
  }
});
test('partial eraser cuts a crossing stroke into two independent fragments',()=>{
  const stroke={width:2,points:[[-30,0],[30,0]]};
  const fragments=camera.clipStroke(stroke,[0,-10],[0,10],4);
  assert.equal(fragments.length,2);
  assert.ok(fragments[0].at(-1)[0]<-4.99);
  assert.ok(fragments[1][0][0]>4.99);
  assert.equal(camera.clipStroke(stroke,[100,0],[100,0],2).length,1);
});
test('lasso includes a crossing stroke and a card containing the polygon',()=>{
  const poly=[[-5,-5],[5,-5],[5,5],[-5,5]];
  assert.equal(camera.strokeIntersectsPolygon({width:1,points:[[-10,0],[10,0]]},poly),true);
  assert.equal(camera.rectIntersectsPolygon({x:-20,y:-20,width:40,height:40},poly),true);
  assert.equal(camera.rectIntersectsPolygon({x:30,y:30,width:40,height:40},poly),false);
});
test('fit all and snapping handle negative positions',()=>{
  const b=camera.extent([{x:-100,y:20,width:50,height:100},{x:900,y:-250,width:100,height:40}]);
  assert.deepEqual(b,{x:-100,y:-250,width:1100,height:370});
  const snapped=camera.snapPosition({x:3,y:100,width:100,height:100},[{x:0,y:10,width:40,height:40}],6);
  assert.equal(snapped.x,0);
  assert.deepEqual(camera.shapePoints('rect',[0,0],[10,8]),[[0,0],[10,0],[10,8],[0,8],[0,0]]);
});

test('screen-space marquee maps to the same world rectangle across zoom levels', () => {
  const a={x:-200,y:90}, b={x:45,y:160};
  for (const zoom of [.05,.25,1,2,3]){
    const view={x:310,y:210,zoom};
    const start=camera.worldAt(view,camera.screenAt(view,a));
    const end=camera.worldAt(view,camera.screenAt(view,b));
    const rect=camera.selectionRect(start,end);
    assert.ok(Math.abs(rect.x-a.x)<1e-8);
    assert.ok(Math.abs(rect.y-a.y)<1e-8);
    assert.ok(Math.abs(rect.width-245)<1e-8);
    assert.ok(camera.strokeIntersectsRect({width:2,points:[[-300,100],[100,100]]},rect));
    assert.deepEqual(camera.selectionRect(end,start),rect);
  }
});

test('arrowheads remain visibly consistent at different drawing scales', () => {
  for(const zoom of [.05,.25,1,2,3]){
    const points=camera.shapePoints('arrow',[0,0],[180/zoom,0],zoom);
    assert.equal(points[1][0],180/zoom);
    assert.ok(Math.abs(Math.hypot(points[2][0]-points[1][0],points[2][1]-points[1][1])*zoom-24)<1e-8);
  }
});

test('ordinary clicks replace or clear selection, while shift toggles individual notes and ink', () => {
  const current={notes:new Set(['a','b']),ink:new Set(['s'])};
  const empty={notes:new Set(),ink:new Set()};
  assert.deepEqual(camera.selectionAfterHit(current,empty,false,true),empty);
  assert.deepEqual(camera.selectionAfterHit(current,{notes:new Set(['a']),ink:new Set()},false,true),empty);
  assert.deepEqual(camera.selectionAfterHit(current,{notes:new Set(['c']),ink:new Set()},false,true),{notes:new Set(['c']),ink:new Set()});
  assert.deepEqual(camera.selectionAfterHit(current,{notes:new Set(['a']),ink:new Set(['t'])},true,true),{notes:new Set(['b']),ink:new Set(['s','t'])});
  assert.deepEqual(camera.selectionAfterHit(current,{notes:new Set(['a']),ink:new Set()},false,false),{notes:new Set(['a']),ink:new Set()});
  assert.equal(current.notes.size,2);
});

test('pointer click threshold is measured in screen pixels, ignoring tiny jitter', () => {
  assert.equal(camera.isScreenClick({x:100,y:100},{x:102,y:103}),true);
  assert.equal(camera.isScreenClick({x:100,y:100},{x:104,y:103}),false);
});
