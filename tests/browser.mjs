import {spawn,execFileSync} from "node:child_process";
import {createConnection} from "node:net";
import {mkdtempSync} from "node:fs";
import {tmpdir} from "node:os";
import {join,basename} from "node:path";
import {setTimeout as delay} from "node:timers/promises";
import assert from "node:assert/strict";

const width=Number(process.argv[2] || 0);
const edge=process.argv[3]==="edge";
const height=width===320?568:844;
const issues=new Set();
const host="127.0.0.1";
for(const port of [5173,8000,9327]) await new Promise((resolve,reject)=>{
  const s=createConnection({host,port});
  s.setTimeout(2000,()=>s.destroy(new Error("Port check timed out")));
  s.on("connect",()=>{s.destroy();reject(new Error("Occupied port "+port))});
  s.on("error",e=>e.code==="ECONNREFUSED"?resolve():reject(e));
});
console.log("Loopback ports clear");
const profile=mkdtempSync(join(tmpdir(),"forge-browser-"));
const server=spawn(".venv/Scripts/python.exe",["-B","tests/browser_server.py"],
  {windowsHide:true,stdio:["pipe","pipe","inherit"]});
let logs="",chrome,ws,sessionId,id=0;
server.stdout.on("data",chunk=>logs+=chunk);
async function until(fn,label){
  for(let i=0;i<150;i++){
    if(server.exitCode!==null || (!edge && chrome?.exitCode!=null)) throw Error("Fixture exited: "+label+" "+chrome?.exitCode);
    const v=await fn();
    if(v) return v;
    await delay(100);
  }
  throw Error("Timeout: "+label);
}
const pending=new Map();
function send(method,params={},session=sessionId){
  return new Promise((resolve,reject)=>{
    const key=++id;
    const timer=setTimeout(()=>reject(Error(method+" timed out")),6000);
    pending.set(key,m=>{clearTimeout(timer);m.error?reject(Error(m.error.message)):resolve(m.result)});
    ws.send(JSON.stringify({id:key,method,params,sessionId:session ?? undefined}));
  });
}
try{
  await until(()=>logs.includes("READY"),"API startup");
  chrome=spawn(edge?"C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe":"C:/Program Files/Google/Chrome/Application/chrome.exe",[
    "--user-data-dir="+profile,"--headless=new","--enable-automation","--no-first-run",
    "--disable-background-networking","--disable-sync","--disable-extensions","--disable-component-update",
    "--disable-default-apps","--no-default-browser-check","--disable-quic","--disable-domain-reliability",
    "--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1","--proxy-server=http://127.0.0.1:1",
    "--proxy-bypass-list=127.0.0.1","--remote-debugging-address=127.0.0.1","--remote-debugging-port=9327",
    "about:blank"],{windowsHide:true,stdio:edge?["ignore","ignore","pipe"]:"ignore"});
  chrome.stderr?.on("data",data=>{
    const error=String(data).match(/ERROR:[^\]]+\]/);
    if(error) console.error(error[0]);
  });
  const version=await until(()=>fetch("http://127.0.0.1:9327/json/version",{redirect:"error"})
    .then(r=>r.json()).catch(()=>null),edge?"Edge debugging":"Chrome debugging");
  assert.ok(version.webSocketDebuggerUrl.startsWith("ws://127.0.0.1:9327/"));
  ws=new WebSocket(version.webSocketDebuggerUrl);
  await until(()=>ws.readyState===1,"Chrome connection");
  ws.onmessage=({data})=>{
    const m=JSON.parse(data);
    pending.get(m.id)?.(m);pending.delete(m.id);
    if(m.method==="Runtime.exceptionThrown") console.error("Browser exception",m.params.exceptionDetails.text);
  };
  const args=(await send("Browser.getBrowserCommandLine")).arguments;
  assert.ok(args.some(arg=>arg.startsWith("--user-data-dir=") && arg.replaceAll('"',"").endsWith(basename(profile))));
  console.log((await send("Browser.getVersion")).product);
  const {targetId}=await send("Target.createTarget",{url:"about:blank"});
  sessionId=(await send("Target.attachToTarget",{targetId,flatten:true})).sessionId;
  await send("Runtime.enable");
  if(width){
    console.log(edge?"Edge":"Chrome",width,height);
    await send("Emulation.setDeviceMetricsOverride",{width,height,mobile:true,deviceScaleFactor:2});
    await send("Emulation.setTouchEmulationEnabled",{enabled:true});
  }
  await send("Page.navigate",{url:"http://127.0.0.1:5173/"});
  async function run(fn,...args){
    const result=await send("Runtime.evaluate",{expression:"("+fn+")(..."+JSON.stringify(args)+")",returnByValue:true});
    if(result.exceptionDetails) throw Error(result.exceptionDetails.text);
    return result.result.value;
  }
  const seen=t=>until(()=>run(t=>document.body?.innerText.includes(t),t),t);
  const has=s=>until(()=>run(s=>!!document.querySelector(s),s),s);
  async function audit(){
    if(!width) return;
    const errors=await run(w=>{
      const list=[];
      if(innerWidth!==w || document.documentElement.scrollWidth>w) list.push("page overflow");
      const sidebar=document.querySelector(".sidebar");
      if(sidebar && sidebar.offsetHeight>120 && !sidebar.querySelector('[aria-expanded="true"]')) list.push("header "+sidebar.offsetHeight);
      for(const el of document.querySelectorAll("a,button,input,textarea,select,.table-wrapper")){
        const r=el.getBoundingClientRect();
        if(!r.width) continue;
        if(r.left<0 || r.right>w+1) list.push("clipped "+el.tagName);
        if(el.matches(".table-wrapper")){
          if(el.scrollWidth>el.clientWidth+1) list.push("history scroll");
        }else if(r.height<44) list.push(el.tagName+" "+Math.round(r.height)+"px");
      }
      return list.map(x=>location.pathname+" "+x);
    },width);
    errors.forEach(x=>issues.add(x));
  }
  const click=async s=>{
    await has(s);
    if(!width) return run(s=>document.querySelector(s).click(),s);
    if((s.startsWith("nav")||s===".logout-button") && await run(()=>!!document.querySelector('.menu-toggle[aria-expanded="false"]'))) await click(".menu-toggle");
    await audit();
    const point=await run(s=>{
      const el=document.querySelector(s);
      el.scrollIntoView({block:"center"});
      const r=el.getBoundingClientRect(),x=r.x+r.width/2,y=r.y+r.height/2;
      return el.contains(document.elementFromPoint(x,y)) ? {x,y} : null;
    },s);
    assert.ok(point,"Unreachable "+s);
    await send("Input.dispatchTouchEvent",{type:"touchStart",touchPoints:[point]});
    await send("Input.dispatchTouchEvent",{type:"touchEnd",touchPoints:[]});
    await delay(100);
  };
  const fill=async(s,v)=>{
    await has(s);
    await run((s,v)=>{
      const el=document.querySelector(s);
      Object.getOwnPropertyDescriptor(Object.getPrototypeOf(el),"value").set.call(el,v);
      el.dispatchEvent(new Event("input",{bubbles:true}));
    },s,v);
  };
  const nav=p=>click('nav a[href="/'+p+'"]');
  const logout=()=>click(".logout-button");
  async function auth(name,register=false){
    if(register){await click('a[href="/register"]');await fill('[name=name]',name)}
    await fill('[name=email]',name+"@example.com");
    await fill('[name=password]',"Synthetic example 326!");
    await click("form button");
    if(register) await has(".success-message");
    else await seen((name==="manager"?"Admin":"Student")+" Dashboard");
  }
  await auth("manager",true);
  server.stdin.write("grant\n");
  await until(()=>logs.includes("GRANTED"),"grant");
  await auth("manager");
  await nav("jobs");
  await fill('[name=title]',"Test internship");
  await fill('[name=company]',"Example Labs");
  await click("form button");
  await seen("Test internship");
  console.log("Admin registered, promoted, signed in and published");
  await logout();
  await auth("learner",true);
  await auth("learner");
  assert.equal(await run(()=>!!document.querySelector('a[href="/analytics"]')),false);
  await fill(".search-box","Resume");
  assert.equal(await run(()=>document.querySelectorAll(".card").length),1);
  await click(".feature-button");
  await fill("textarea","Python and Git projects");
  await seen("2 of 5");
  const doc=execFileSync(".venv/Scripts/python.exe",["-B","tests/sample_docx.py"],{encoding:"utf8"}).trim();
  await run(b64=>{
    const file=new File([Uint8Array.from(atob(b64),c=>c.charCodeAt(0))],"example.docx");
    const transfer=new DataTransfer();
    transfer.items.add(file);
    const field=document.querySelector('input[type=file]');
    field.files=transfer.files;
    field.dispatchEvent(new Event("change",{bubbles:true}));
  },doc);
  await until(()=>run(()=>document.querySelector("textarea").value==="Python\nGit projects"),"DOCX import");
  await click('main a[href="/skill-analyzer"]');
  await has("[name=skills]");
  assert.equal(await run(()=>document.querySelector("[name=skills]").value),"git, python");
  await fill("[name=college]","Synthetic College");
  await click("form button");
  await seen("40.00%");
  await click('main a[href="/roadmap"]');
  await seen("Week 3");
  await seen("Portfolio exercise");
  await click("summary");
  await seen("confusion matrix");
  await click("article button");
  await seen("Completed");
  console.log("Student registered, logged in, searched, reviewed resume, saved assessment and practiced roadmap");
  await nav("interview");
  await fill("textarea","short");
  await click("form button");
  await seen("15 words.");
  await fill("textarea","We disagreed on scope so I ran a trial with synthetic data and we agreed on a smaller release.");
  await click("form button");
  await seen("Rule-based review");
  await seen("Conflict, Personal action, Resolution");
  await seen("What changed after the decision?");
  await fill('textarea[aria-label="technical answer"]',"I reproduced the failing input and traced it to a missing guard because a value was null. I fixed the guard.");
  await click("article:last-child form button");
  await seen("Describe a regression test");
  await fill('textarea[aria-label="technical answer"]',"I reproduced a timeout caused by repeated calls, replaced the loop with a batch request and added a regression test.");
  await click("article:last-child form button");
  await seen("All cues appeared");
  console.log("HR and technical feedback, revision and retry passed");
  await nav("coding");
  await click("summary");
  await seen("remainder of zero");
  await fill("textarea","4");
  await click("form button");
  await seen("Try again");
  await fill("textarea","6");
  await click("form button");
  await seen("Their sum is 6");
  await click("article button");
  await seen("Count unique letters");
  await run(()=>{
    const el=document.querySelector("main select");
    el.value="Hard";
    el.dispatchEvent(new Event("change",{bubbles:true}));
  });
  await seen("Binary search boundary");
  await fill("textarea","3");
  await click("form button");
  await seen("midpoint indices");
  await nav("jobs");
  await seen("Matches your target");
  assert.equal(await run(()=>!!document.querySelector("main form")),false);
  await click("article button");
  await seen("\u2713 Saved");
  await logout();
  await auth("learner");
  await nav("progress");
  await seen("Interviews 2/2 \u00b7 Coding 2/15 \u00b7 Saved openings 1");
  await seen("1 of 3 current gaps practiced");
  await has("tbody tr");
  await seen("40%");
  await audit();
  await nav("coding");
  await seen("2 of 15 solved");
  await seen("Count unique letters");
  await audit();
  console.log("Interview and coding validation, job matching/save, progress and report after re-login passed");
  await logout();
  await auth("manager");
  await nav("progress");
  await seen("Interviews 0/2");
  await seen("Assessment History");
  assert.equal(await run(()=>!!document.querySelector("tbody tr")),false);
  await nav("analytics");
  await seen("Exercises solved across students \u00b7 2");
  await seen("Saves 1");
  await seen("40%");
  await seen("deep learning \u00b7 1");
  await nav("jobs");
  await seen("Test internship");
  await click("article:last-child button:last-child");
  await seen("No open positions");
  await logout();
  await auth("learner");
  await nav("jobs");
  await seen("No open positions");
  await audit();
  assert.deepEqual([...issues],[]);
  console.log("Admin isolation and closure visible to student passed");
} finally {
  if(issues.size) console.log([...issues]);
  if(ws?.readyState===1 && sessionId) await send("Browser.close",{},null).catch(()=>{});
  ws?.close();
  chrome?.stderr?.destroy();
  if(chrome && !sessionId) chrome.kill();
  server.stdin.end("stop\n");
  for(let i=0;i<100 && (server.exitCode===null || (chrome && chrome.exitCode===null));i++) await delay(100);
  if(server.exitCode===null) server.kill();
  if(chrome && chrome.exitCode===null) chrome.kill();
  assert.equal(server.exitCode,0);
  assert.ok(logs.includes("STOPPED"));
  if(sessionId){
    if(!edge) assert.equal(chrome.exitCode,0);
    for(let attempt=0;attempt<50;attempt++){
      const closed=await new Promise(resolve=>{
        const socket=createConnection({host,port:9327});
        socket.on("error",e=>resolve(e.code==="ECONNREFUSED"));
        socket.on("connect",()=>{socket.destroy();resolve(false)});
      });
      if(closed) break;
      assert.ok(attempt<49,"Debug port remained open");
      await delay(100);
    }
  }
  console.log("Fixture and browser stopped");
}

