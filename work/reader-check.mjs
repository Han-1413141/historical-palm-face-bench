// 在本机执行当前版本的读本事件。使用最小文档对象，不启动浏览器、下载器或网络请求。
import fs from 'node:fs';
import path from 'node:path';
import vm from 'node:vm';
import assert from 'node:assert/strict';

const root = process.cwd();
const version = fs.readFileSync("VERSION", "utf8").trim();
const report = path.join(root, "reports", version);
const page = fs.readFileSync(path.join(report, "逐题查阅.html"), "utf8");
const payload = page.match(/<script[^>]*id="payload"[^>]*>([\s\S]*?)<\/script>/)[1];
const program = page.match(/<script>\s*("use strict";[\s\S]*?)<\/script>/)[1];
const data = JSON.parse(payload);
assert.equal(data.version, version);
let paths = new Set();
for (const q of data.questions) {
  for (const link of q.images || []) {
    const absolute = path.resolve(report, link);
    assert.ok(absolute.startsWith(path.join(root, "papers") + path.sep));
    assert.ok(fs.statSync(absolute).size > 0);
    paths.add(absolute);
  }
  for (const ref of q.meta.refs) assert.ok(data.sources[ref.source_id]);
}
function element(type) {
  return {
    type, children:[], value:"", textContent:"", dataset:{}, scrollIntoView(){},
    setAttribute(k,v){this[k]=v;}, appendChild(el){this.children.push(el);},
    replaceChildren(){this.children=[];this.value="";}
  };
}
const nodes = Object.fromEntries([...page.matchAll(/ id="([a-z]+)"/g)].map(m=>[m[1],element(m[1])]));
nodes.payload.textContent=payload;
const document = {getElementById:id=>nodes[id],createElement:element,createTextNode:x=>({textContent:x})};
vm.runInNewContext(program,{document}, {timeout:5000});
for(const button of nodes.tabs.children){
  const section = button.dataset.track;
  button.onclick();
  let n = nodes.cards.children.length;
  let steps = 0;
  while (!nodes.next.disabled) {
    assert.ok(steps++ < data.questions.length);
    nodes.next.onclick();
    n += nodes.cards.children.length;
  }
  assert.equal(n, data.groups[section][1]);
  if(steps)nodes.back.onclick();
  console.log(section,n);
}
function select(section,field,term) {
  nodes.tabs.children.find(t=>t.dataset.track===section).onclick();
  nodes[field].value = term;
  nodes[field].oninput();
}
select("cases","search","董恂");
assert.ok(nodes.cards.children.length);
select("cases","target","published_reading");
assert.equal(nodes.cards.children.length,data.questions.filter(q=>q.meta.task==="published_reading").length);
select("cases","search","_ABSENT_773819_");
assert.equal(nodes.cards.children.length,0);
for(const term of ["痣相","手相","骨相","面相","神色"]){
  select("knowledge","topic",term);
  const total = data.questions.filter(q=>q.track==="knowledge"&&q.meta.tags.includes(term)).length;
  assert.ok(total>0 && nodes.count.textContent.startsWith(total+" 题"));
}
console.log(version, "读本事件、筛选及题图路径通过", paths.size);
