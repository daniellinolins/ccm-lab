"use strict";
const fs=require("fs"),vm=require("vm"),assert=require("assert"),path=require("path");
class Node{
 constructor(tag){this.tag=tag;this.children=[];this._text="";}
 set textContent(s){this._text=String(s);this.children=[];}
 get textContent(){return this._text+this.children.map(n=>n.textContent).join("");}
 append(...nodes){this.children.push(...nodes);}
 replaceChildren(...nodes){this._text="";this.children=nodes;}
 setAttribute(k,v){this[k]=v;}
}
const names=["automatic_pass","status","abstention","citation_matches","citation_coverage","tools","facts"];
const retrieval={schema:1,stage:"retrieval",dataset_sha256:"test",dataset_version:"test",generated_at:"test",embedding_model:"mock",top_k:3,
 metrics:{keyword:{recall:0,precision:0,mrr:0,seconds:.01},semantic:{recall:.75,precision:.33,mrr:.5,seconds:.02}},
 cases:[{id:"R01",keyword:{recall:0,mrr:0},semantic:{recall:.75,mrr:.5}}]};
const live={schema:1,stage:"live",dataset_sha256:"test",dataset_version:"test",generated_at:"test",model:{name:"mock",digest:"mock"},
 metrics:{...Object.fromEntries(names.map(k=>[k,{passed:1,total:2}])),mean_seconds:2},
 cases:[{id:"A01",expected:"grounded",status:"insufficient",passed:false,checks:{tools:false},seconds:2,prompt_version:"test"}]};
async function scenario(reports){
 const nodes=Object.fromEntries(["retrieval","live","compatibility"].map(k=>[k,new Node("div")]));
 const document={createElement:t=>new Node(t),getElementById:k=>nodes[k]};
 const fetch=async url=>{const report=reports[url.split("/").pop()];return report?{ok:true,status:200,json:async()=>report}:{ok:false,status:404};};
 const ctx=vm.createContext({document,fetch});
 vm.runInContext(fs.readFileSync(path.resolve(__dirname,"../api/static/evaluation.js"),"utf8"),ctx);
 await new Promise(r=>setImmediate(r));return nodes;
}
function all(node,tag){return [...(node.tag===tag?[node]:[]),...node.children.flatMap(n=>all(n,tag))];}
(async()=>{
 const n=await scenario({retrieval,live});
 const r=all(n.retrieval,"meter"),l=all(n.live,"meter");
 assert.equal(r.length,8);assert.equal(l.length,8);
 assert(r.some(m=>m.value===.75&&m.max===1));
 assert(l.some(m=>m.value===1&&m.max===2&&m.className.includes("partial")));
 assert(n.live.textContent.includes("FAIL"));
 const missing=await scenario({retrieval});
 assert.equal(missing.live.textContent,"Ainda não executado.");
 assert.equal(all(missing.live,"meter").length,0);
 const mismatch=await scenario({retrieval,live:{...live,dataset_sha256:"other"}});
 assert(mismatch.compatibility.textContent.includes("versões diferentes"));
 console.log("PASS: charts from reports, non-perfect results, missing reports and dataset mismatch");
})().catch(err=>{console.error(err);process.exitCode=1;});
