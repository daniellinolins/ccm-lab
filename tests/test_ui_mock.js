const fs=require("fs"),vm=require("vm"),assert=require("assert");
const root=require("path").resolve(__dirname,"../api/static");
const remote=process.argv.includes("--remote");
const html=fs.readFileSync(root+(remote?"/remote.html":"/index.html"),"utf8");
const nodes=new Map(), listeners=new Map();
class N{
 constructor(tag,text=""){this.tag=tag;this._text=text;this.children=[];this.value="";this.checked=false;this.disabled=false;this.hidden=false;this.dataset={};this.className="";this.classList={toggle:()=>{}};}
 get textContent(){return this._text+this.children.map(c=>c.textContent).join("");}
 set textContent(v){this._text=String(v);this.children=[];}
 append(...els){this.children.push(...els);}
 replaceChildren(...els){this._text="";this.children=els;if(this.tag==="select")this.value=els[0]?.value||"";}
 get options(){return this.children;}
 set selectedIndex(n){this.value=this.children[n]?.value||"";}
 replaceWith(other){nodes.set(other.id,other);}
 setAttribute(){} removeAttribute(){}
 addEventListener(name,fn){this[name]=fn;}
}
class O extends N{constructor(text,value){super("option",text);this.value=value;}}
for(const match of html.matchAll(/<([a-z]+)\b[^>]*\bid="([^"]+)"[^>]*>/g)){const [,tag,id]=match;const n=new N(tag);n.id=id;n.value=match[0].match(/\bvalue="([^"]*)"/)?.[1]||"";nodes.set(id,n);}
for(const [id,value] of Object.entries({scope:"FAR",decision:"maintain_result",ragQuestion:"Qual o teto fictício do medicamento?",agentQuestion:"Explique a diferença entre o valor reclamado e o apurado.",disputeReason:"Revisão do teto fictício"}))nodes.get(id).value=value;
const nav=["conference","catalog","knowledge","agent","workflow"].map(tab=>{const n=new N("button");n.dataset.tab=tab;return n;});
const document={getElementById:id=>nodes.get(id),createElement:tag=>new N(tag),querySelectorAll:s=>s===".nav"?nav:s===".view"?nav.map(n=>nodes.get(n.dataset.tab)):[...nodes.values(),...nav].filter(n=>["button","input","select","textarea"].includes(n.tag))};
const invoice={id:"INV-DEMO-TEST-FAR27",cycle_id:"2027-01",area_code:"FAR",provider_id:"DEMO-FAR-01",status:"validated"};
const facts={invoice,lines:[{line_id:"L1",service_code:"DEMO-MED-01",quantity:2,claimed_cents:3200,approved_cents:2800,status:"validated",reason_code:"DEMO-TETO",result_id:3,rule:{document_id:"LAB-FAR",version:"2.0",section_ref:"§2"}}],totals:{claimed_cents:3200,approved_cents:2800,difference_cents:400}};
let dispute=null,guide=null,requests=[], jobs=new Map();
async function fetch(url,opts={}){
 const post=opts.method==="POST",auth=opts.headers?.Authorization,body=opts.body?JSON.parse(opts.body):null;requests.push({url,auth,body});let data,status=200;
 if(url==="/health")data={pgvector:"0.8.0"};
 else if(url==="/api/v1/invoices"&&!post)data=[invoice];
 else if(url.startsWith("/api/v1/invoices/catalog?")&&!post){const page=Number(url.match(/page=(\d+)/)?.[1]||1);data={page,page_size:25,has_next:page===1,items:page===1?[{...invoice,dispute_count:1,active_dispute_count:1,guide_issued:false}]:[{...invoice,dispute_count:0,active_dispute_count:0,guide_issued:true}]};}
 else if(url.endsWith("/results"))data=facts;
 else if(url.endsWith("/guide"))data=guide?{status:"issued",guide}:dispute&&dispute.status!=="closed"?{status:"blocked",reason:"dispute_requires_review"}:{status:"ready",total_cents:2800};
 else if(url.endsWith("/audit"))data=[{actor:"lab_operator",action:"invoice.conferred",entity_id:invoice.id,created_at:"2027-01-12"}];
 else if(url.endsWith("/jobs/knowledge")&&post){assert.equal(auth,remote?"Bearer remote-test-token":"Bearer test-public-custom");jobs.set("rag",{status:"succeeded",result:{status:"grounded",answer:"Teto fictício",citations:[],retrieved:[]}});data={id:"rag",status:"queued"};status=202;}
 else if(url.endsWith("/jobs/agent")&&post){assert.equal(auth,remote?"Bearer remote-test-token":"Bearer test-operator-custom");jobs.set("agent",{status:"succeeded",result:{status:"grounded",answer:"Teto fictício",facts,tool_trace:[{name:"get_invoice_policy",arguments:{invoice_id:invoice.id},status:"executed"}]}});data={id:"agent",status:"queued"};status=202;}
 else if(url.includes("/jobs/")&&!post){data=jobs.get(url.split("/").pop());assert(data);}
 else if(url.endsWith("/disputes")&&post){dispute={id:body.id,invoice_id:invoice.id,line_id:"L1",status:"open",reason:body.reason,draft:"MINUTA FICTÍCIA"};data={dispute};}
 else if(url.endsWith("/disputes"))data=dispute?[dispute]:[];
 else if(url.endsWith("/review")){dispute.status="review";data={dispute};}
 else if(url.endsWith("/decision")){assert.equal(auth,"Bearer test-approver-custom");assert.equal(body.confirm,true);dispute.status="closed";dispute.human_decision=body.decision;data={dispute};}
 else if(url.endsWith("/approve")){assert.equal(auth,"Bearer test-approver-custom");assert.deepEqual(body,{confirm:true,expected_total_cents:2800,note:"Aprovacao"});guide={id:"GUIDE-DEMO",total_cents:2800,approval_note:body.note,result_ids:[3]};data={guide};}
 else if(url.includes("/disputes/"))data={dispute};
 else throw Error("unexpected "+url);
 return {ok:status>=200&&status<300,status,json:async()=>JSON.parse(JSON.stringify(data))};
}
const ctx=vm.createContext({document,Node:N,Option:O,fetch,Intl,setInterval,clearInterval,setTimeout:(fn)=>setTimeout(fn,0),console});
vm.runInContext(fs.readFileSync(root+"/app.js","utf8"),ctx);
const n=id=>nodes.get(id);const click=async id=>{assert(!n(id).disabled,id+" disabled");await n(id).click();for(let i=0;i<100&&n("loadInvoice").disabled;i++)await new Promise(r=>setTimeout(r,5));assert(!n("notice").className.includes("error"),n("notice").textContent);};
const tab=async id=>{nav.find(x=>x.dataset.tab===id).click();for(let i=0;i<100&&n("loadInvoice").disabled;i++)await new Promise(r=>setTimeout(r,5));};
(async()=>{
 assert(!nodes.has("demoTokens"));
 n("publicToken").value=remote?"remote-test-token":"test-public-custom";
 if(!remote){n("operatorToken").value="test-operator-custom";n("approverToken").value="test-approver-custom";}
 await click("reloadList");await click("loadInvoice");assert.equal(n("invoiceState").textContent,"Validada");
 await tab("catalog");assert(n("invoiceToolbar").hidden);
 assert(n("catalogOutput").textContent.includes("1 ativa(s)"));
 await click("nextCatalog");assert(n("catalogOutput").textContent.includes("Emitida"));assert(n("nextCatalog").disabled);
 n("filterDispute").value="active";n("filterDispute").input();assert(n("prevCatalog").disabled);
 await click("searchCatalog");assert(requests.some(r=>r.url.includes("dispute=active&page=1")));
 // Catalog action is a real row button, which loads the selected invoice's workflow.
 function findButton(e,title){if(e.tag==="button"&&e.textContent===title)return e;for(const c of e.children){const found=findButton(c,title);if(found)return found;}}
 const workflow=findButton(n("catalogOutput"),"Workflow");assert(workflow);await workflow.click();
 for(let i=0;i<100&&n("loadInvoice").disabled;i++)await new Promise(r=>setTimeout(r,5));
 assert.equal(n("invoiceId").value,invoice.id);assert.equal(n("guideTotal").value,"2800");
 await tab("knowledge");await click("askRag");assert(n("ragOutput").textContent.includes("Fundamentada"));
 await tab("agent");await click("askAgent");assert(n("agentOutput").textContent.includes("get_invoice_policy"));
 await tab("workflow");assert.equal(n("guideTotal").value,"2800");assert(n("approveGuide").disabled);
 assert.equal(n("publicToken").value,remote?"remote-test-token":"test-public-custom");
 if(!remote){assert.equal(n("operatorToken").value,"test-operator-custom");assert.equal(n("approverToken").value,"test-approver-custom");}
 if(remote){assert(html.includes("remote-mode")&&html.includes("local-only"));assert(requests.filter(r=>r.url.startsWith("/api/v1/")).every(r=>r.auth==="Bearer remote-test-token"));console.log("PASS: remote read-only UI + async polling token");return;}
 await click("openDispute");assert(n("guideResult").textContent.includes("Bloqueada"));await click("reviewDispute");assert(n("decideDispute").disabled);
 n("decisionNote").value="Revisao";n("decisionConfirm").checked=true;n("decisionConfirm").input();await click("decideDispute");
 assert.equal(n("guideTotal").value,"2800");n("guideNote").value="Aprovacao";n("guideConfirm").checked=true;n("guideConfirm").input();await click("approveGuide");assert(n("guideResult").textContent.includes("Emitida"));assert(n("approveGuide").disabled);assert(n("openDispute").disabled);
 await click("clearTokens");assert.equal(n("operatorToken").value,"");assert(n("approveGuide").disabled);
 console.log("PASS: mock DOM interactions, RAG, agent, dispute, explicit approval, token clearing");
})().catch(err=>{console.error(err);process.exitCode=1;});
