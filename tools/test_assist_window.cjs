const test=require('node:test'), assert=require('node:assert/strict');
const guard=require('../softsystem97/public/js/ss97_assist_window.js');
function simulate(){
  const timers=new Map(),events={},url=[],win={location:{replace:x=>url.push(x)},close(){this.closed=true}};
  const data={console:'https://ss97.test:8443/',local_consent_required:true,ticket:'T',remaining_seconds:100};
  const host={open:()=>win,setTimeout:(fn,ms)=>{timers.set(fn,ms);return fn},clearTimeout:fn=>timers.delete(fn),addEventListener:(k,fn)=>events[k]=fn};
  let verify=async()=>data;
  const g=guard(host,()=>verify(),()=>{});
  return {g,data,url,win,events,host,set:v=>verify=v,start:()=>g.open({session_id:'s',ticket_name:'T'}),tick:ms=>{const f=[...timers].find(([fn,t])=>t===ms)[0];timers.delete(f);return f()}};
}
test('consent withdrawn',async()=>{const v=simulate();await v.start();v.set(async()=>{throw Error()});await v.tick(5000);assert.ok(v.win.closed);assert.equal(v.url.length,1)});
test('blocked pop-up',async()=>{const v=simulate();v.host.open=()=>null;await v.start();assert.ok(!v.g.running())});
test('timeout',async()=>{const v=simulate();v.set(()=>new Promise(()=>{}));v.start();v.tick(7000);assert.ok(v.win.closed)});
test('expiry',async()=>{const v=simulate();v.data.remaining_seconds=1;await v.start();v.tick(1000);assert.ok(v.win.closed)});
test('pagehide',async()=>{const v=simulate();await v.start();v.events.pagehide();assert.ok(v.win.closed)});
test('lease refreshed',async()=>{const v=simulate();await v.start();await v.tick(5000);assert.equal(v.url.length,1);v.g.stop();assert.ok(v.win.closed)});
test('wrong ticket',async()=>{const v=simulate();v.data.ticket='X';await v.start();assert.equal(v.url.length,0);assert.ok(v.win.closed)});
test('late response after stop',async()=>{const v=simulate();const p=v.start();v.g.stop();await p;assert.equal(v.url.length,0)});
