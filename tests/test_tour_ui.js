"use strict";
// Browser-free tests of the new route controller with existing API/UI contract doubles.
const fs=require("fs"),vm=require("vm"),assert=require("assert"),path=require("path");
const remote=process.argv.includes("--remote");
class N{
 constructor(tag,text=""){this.tag=tag;this.text=text;this.children=[];this.value="";this.dataset={};this.checked=false;this.classList={toggle(){}};}
 get textContent(){return this.text+this.children.map(n=>n.textContent).join("");}
 set textContent(v){this.text=String(v);this.children=[];}
 append(...nodes){this.children.push(...nodes);}
 replaceChildren(...nodes){this.text="";this.children=nodes;}
 setAttribute(k,v){this[k]=v;} removeAttribute(){}
 addEventListener(k,v){this[k]=v;}
 focus(){this.focused=true;}
}
const root=path.resolve(__dirname,"../api/static"),html=fs.readFileSync(root+"/"+(remote?"remote":"index")+".html","utf8");
const nodes={};for(const m of html.matchAll(/<([a-z][a-z0-9]*)\b[^>]*\bid="([^"]+)"[^>]*>/g)){
 const n=nodes[m[2]]=new N(m[1]);n.value=m[0].match(/\bvalue="([^"]*)"/)?.[1]||"";
}
const eventHandlers={},tokens=new N("details"),calls=[],state={busy:false},ms={fields:{}};
let currentTab="",masterEntity,rows=[],publicDocs=[],detail=null,submitted=[];
const document={querySelectorAll:()=>[],querySelector:s=>tokens,addEventListener:(k,fn)=>eventHandlers[k]=fn};
function $ (k){assert(nodes[k],k);return nodes[k];}
function fill(fields){ms.fields=Object.fromEntries(fields.map(k=>[k,new N("input")]));if(fields.includes("areas"))ms.fields.areas=[Object.assign(new N("input"),{value:"FAR"}),Object.assign(new N("input"),{value:"MCDT"})];}
const sandbox={document,remote,state,ms,$,window:{confirm:()=>true},element:(tag,t)=>new N(tag,t||""),clear:e=>e.replaceChildren(),empty:(e,msg)=>e.textContent=msg,
 changeTab:t=>currentTab=t,mclose(){},lhide(){detail=null;},syncButtons(){},resetInvoice(){},notice(){},
 mselect:(ent,auto)=>{assert.equal(auto,false);masterEntity=ent;currentTab="master";},mpath:ent=>"/master/"+ent,
 mrun:async(_m,fn)=>fn(),lrun:async(_m,fn)=>fn(),run:async(_m,fn)=>fn(),
 mlist:async()=>{},llist:async()=>{},api:async(url,role="operator",method="GET")=>{
  calls.push({url,method});assert.equal(method,"GET","Tour must never POST");
  return {items:url.startsWith("/library")?publicDocs:rows};
 },
 medit:async row=>{assert(!remote);submitted.push(row);fill(masterEntity==="providers"?["id","name","enabled","areas"]:masterEntity==="authorisations"?["id","area_code","provider_id","service_code","valid_from","valid_to","enabled"]:["id","status"]);},
 lform:row=>{assert(!remote);detail=row||null;$("docConfirm").checked=false;},
 ldetail:async id=>{detail=id;},
 template:()=>"DOCUMENTO FICTÍCIO\nAURORA-VERDE",
 loadInvoice:async()=>{calls.push({url:"/invoices/"+$("invoiceId").value,method:"GET"});},
 catalogFields:{dispute:"filterDispute",q:"filterQ"},catalogSearch:async()=>{calls.push({url:"/invoices/catalog",method:"GET"});},
 console};
const ctx=vm.createContext(sandbox);vm.runInContext(fs.readFileSync(root+"/tour-ui.js","utf8"),ctx);
const ev=code=>vm.runInContext(code,ctx);
const click=id=>$(id).click();
(async()=>{
 assert(html.includes('src="/static/tour-ui.js"'));
 assert.equal(ev("tourState.active"),false);
 click("tourStart");assert.equal(ev("tourState.active"),true);
 const steps=ev("tourSteps()");assert.equal(steps.length,remote?9:15);
 click("tourMark");assert.equal($("tourProgress").value,1);
 click("tourMark");assert.equal($("tourProgress").value,0);
 assert($("tourPrev").disabled);click("tourNext");assert.equal(ev("tourState.step"),1);
 const first=ev("tourSteps()[0].actions[0][1]");first();assert(tokens.open&&$("publicToken").focused);
 // All stage labels and controls render, with no side effects until user clicks.
 for(let i=0;i<steps.length;i++){ev("tourMove("+i+")");assert($("tourTitle").textContent.length>0);}
 assert($("tourNext").disabled);
 if(remote){
  assert($("tourContextDetails").hidden);
  assert(!steps.some(s=>s.title.includes("Cadastrar")||s.title.includes("Publicar documento")));
  for(const s of steps)for(const [,action] of s.actions)if(typeof action==="function")await action();
  assert.equal(submitted.length,0);
  assert(calls.every(r=>r.method==="GET"));
  assert.equal($("ragDocument").value,"LAB-FAR");assert.equal($("asOf").value,"2027-01-12");
 }else{
  const c=ev("tourState.ctx");
  assert(c.provider.startsWith("DEMO-TOUR-"));assert(c.document.startsWith("LAB-UP-TOUR-"));
  await steps[1].actions[0][1]();assert.equal(ms.fields.id.value,c.provider);assert(ms.fields.areas[0].checked);
  rows=[{id:c.provider}];await steps[1].actions[0][1]();assert.equal(submitted.at(-1).id,c.provider);
  rows=[];await steps[2].actions[0][1]();assert.equal(ms.fields.provider_id.value,c.provider);assert.equal(ms.fields.id.value,c.auth);
  await steps[3].actions[0][1]();assert.equal(ms.fields.id.value,"2028-07");
  await steps[4].actions[0][1]();assert.equal($("docId").value,c.document);assert.equal($("docVersion").value,"1.0");assert.equal($("docConfirm").checked,false);
  await assert.rejects(steps[5].actions[0][1](),/ainda não carregada/);
  publicDocs=[{document_id:c.document,version:"1.0",version_id:2,state:"published"}];await steps[5].actions[0][1]();assert.equal(detail,2);
  await steps[8].actions[0][1]();assert.equal($("ragDocument").value,c.document);assert.equal($("asOf").value,"2028-06-01");
  await steps[9].actions[0][1]();assert.equal($("docVersion").value,"2.0");assert($("docText").value.includes("AURORA-AZUL"));
  await steps[10].actions[1][1]();assert.equal($("asOf").value,"2029-06-01");
  steps[11].actions[0][1]();const invoice=JSON.parse($("invoicePayload").value);
  assert.equal(invoice.id,c.invoice);assert.equal(invoice.provider_id,c.provider);assert.equal(invoice.lines[0].authorisation_ref,c.auth);assert.equal(invoice.lines[0].service_date,c.day);
  await steps[12].actions[0][1]();assert.equal($("invoiceId").value,c.invoice);assert.equal(currentTab,"agent");
  await steps[13].actions[0][1]();assert.equal(currentTab,"workflow");
  assert(calls.every(r=>r.method==="GET"));
 }
 state.busy=true;const old=ev("tourState.step");ev("tourMove(0)");assert.equal(ev("tourState.step"),old);state.busy=false;
 click("tourStop");assert.equal(ev("tourState.active"),false);assert($("tourPanel").hidden);
 click("tourStart");eventHandlers["ccm-tokens-cleared"]();assert(!ev("tourState.active"));
 console.log("PASS: "+(remote?"remote read-only route (9 steps)":"local linked route (15 steps)")+", navigation, progress, prefill, no implicit writes, token clear");
})().catch(err=>{console.error(err);process.exitCode=1;});
