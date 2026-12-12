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
  assert.equal(camera.fitZoom({width:1e7,height:1e7},{width:376,height:720}),.25);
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
