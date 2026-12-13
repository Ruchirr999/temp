const {test}=require('node:test');
const assert=require('node:assert/strict');
const {rich}=require('../lecture_planner/web/study-text.js');
test('code blocks preserve whitespace and escape HTML while leaving math outside',()=>{
  const html=rich('**Code**\n```python\n  x = "$foo"\n  print("<script>")\n```\n$y=2$');
  assert.match(html,/<b>Code<\/b>/);
  assert.match(html,/<pre class="study-code">/);
  assert.match(html,/  x = &quot;\$foo&quot;\n  print/);
  assert.match(html,/&lt;script&gt;/);
  assert.doesNotMatch(html,/<script>/);
  assert.match(html,/\$y=2\$/);
});
test('inline code is escaped and not interpreted as markdown',()=>{
  assert.match(rich('Use `*ptr < 3`.'),/<code>\*ptr &lt; 3<\/code>/);
});
