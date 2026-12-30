"use strict";
const fs=require("fs"),vm=require("vm"),assert=require("assert"),path=require("path");
const remote=process.argv.includes("--remote");
class N{
 constructor(tag,text=""){this.tag=tag;this.text=text;this.children=[];this.value="";this.dataset={};this.classList={toggle(){}};}
 get textContent(){return this.text+this.children.map(n=>n.textContent).join("");}
 set textContent(v){this.text=String(v);this.children=[];}
 append(...nodes){this.children.push(...nodes);}
 replaceChildren(...nodes){this.text="";this.children=nodes;}
 setAttribute(k,v){this[k]=v;} removeAttribute(){}
 addEventListener(k,v){this[k]=v;}
}
const root=path.resolve(__dirname,"../api/static"),html=fs.readFileSync(root+"/"+(remote?"remote":"index")+".html","utf8");
const nodes={};for(const m of html.matchAll(/<([a-z][a-z0-9]*)\b[^>]*\bid="([^"]+)"/g))nodes[m[2]]=new N(m[1]);
const nav=["areas","providers","services","authorisations","cycles"].map(x=>{const n=new N("button");n.dataset.entity=x;return n;});
const document={querySelectorAll:s=>s===".master-nav"?nav:[],addEventListener(){}};
const areas=[{code:"FAR",name:"Farmácias"},{code:"MCDT",name:"MCDT"}];
const providers=[{id:"DEMO-TEST",name:"Demo",enabled:true,areas:["FAR"]}];
let calls=[];
async function api(url,role="operator",method="GET",body){calls.push({url,method,body});assert(!remote||method==="GET");
 if(method==="POST"){providers.push(body);return body;}
 if(method==="PUT"){providers[0]=body;return body;}
 return {items:url.startsWith("/master/areas")?areas:providers,page:1,has_next:false};
}
const ctx=vm.createContext({document,remote,state:{busy:false},$:k=>nodes[k],api,element:(tag,text)=>new N(tag,text||""),
 clear:e=>e.replaceChildren(),empty:(e,msg)=>e.textContent=msg,box:e=>{e.replaceChildren();return e;},
 table:(h,rows)=>{const e=new N("table");for(const row of rows){const r=new N("tr");for(const v of row)r.append(v instanceof N?v:new N("td",String(v)));e.append(r);}return e;},
 changeTab:()=>{},run:async(msg,fn)=>fn(),notice:()=>{},Option:class extends N{constructor(label,value){super("option",label);this.value=value;}},
 setTimeout,clearTimeout,console});
vm.runInContext(fs.readFileSync(root+"/master-ui.js","utf8"),ctx);
(async()=>{
 await vm.runInContext('ms.entity="providers"; mlist(1,true)',ctx);
 assert(nodes.masterOutput.textContent.includes("DEMO-TEST"));
 await vm.runInContext('medit({id:"DEMO-TEST",name:"Demo",enabled:true,areas:["FAR"]})',ctx);
 if(remote){assert(nodes.masterSave.hidden);assert(nodes.masterFields.textContent.includes("DEMO-TEST"));assert(calls.every(c=>c.method==="GET"));}
 else{
  await vm.runInContext('ms.fields.name.value="Alterado"; msave()',ctx);
  assert(calls.some(c=>c.method==="PUT"&&c.body.name==="Alterado"));
  await vm.runInContext('medit(null)',ctx);
  await vm.runInContext('ms.fields.id.value="DEMO-NEW";ms.fields.name.value="Novo";ms.fields.enabled.value="true";ms.fields.areas[0].checked=true;msave()',ctx);
  assert(calls.some(c=>c.method==="POST"&&c.body.id==="DEMO-NEW"&&c.body.areas[0]==="FAR"));
 }
 console.log("PASS: master list, forms and "+(remote?"read-only remote":"create/update"));
})().catch(e=>{console.error(e);process.exitCode=1;});
