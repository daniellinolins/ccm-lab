"use strict";
const $=id=>document.getElementById(id);
let operations=[],selected=null,params=[],spec,mode="unknown";
function node(tag,text){const e=document.createElement(tag);if(text!==undefined)e.textContent=text;return e;}
function selectOperation(){
 selected=operations[Number($("operation").value)];
 $("parameters").replaceChildren();params=[];$("confirmWrite").checked=false;
 $("referenceResponse").textContent="—";$("referenceStatus").textContent="";
 if(!selected)return;
 const {method,path,op}=selected;
 $("roleHint").textContent="Token: "+(mode==="remote"&&op["x-lab-role"]!=="none"?"consulta":op["x-lab-role"])+" · "+op.summary;
 for(const p of op.parameters||[]){
   const label=node("label",p.name+" ("+p.in+")"),input=node("input");input.id="param-"+params.length;label.htmlFor=input.id;
   input.value=p.example??"";input.maxLength=120;params.push({p,input});$("parameters").append(label,input);
 }
 const body=op.requestBody?.content?.["application/json"];
 $("bodyWrap").hidden=!body;$("requestBody").value=body?JSON.stringify(body.example||{},null,2):"";
 $("confirmWrap").hidden=method==="GET";$("operationSpec").textContent=JSON.stringify(op,null,2);$("executeRequest").disabled=false;
}
async function request(){
 if(!selected)return;
 const {method,op}=selected;let path=selected.path,query=[];
 if(method!=="GET"&&!$("confirmWrite").checked){$("referenceStatus").textContent="Confirme a operação.";return;}
 const token=$("referenceToken").value.trim();
 if(op["x-lab-role"]!=="none"&&!token){$("referenceStatus").textContent="Introduza o token.";return;}
 for(const {p,input} of params){
   const value=input.value.trim();
   if(p.in==="path"){if(!value||value==="."||value===".."||value.includes("/")){$("referenceStatus").textContent="Parâmetro de rota inválido: "+p.name;return;}path=path.replace("{"+p.name+"}",encodeURIComponent(value));}
   else if(value)query.push(encodeURIComponent(p.name)+"="+encodeURIComponent(value));
 }
 if(query.length)path+="?"+query.join("&");
 const opts={method,headers:{"Accept":"application/json"}};
 if(token&&op["x-lab-role"]!=="none")opts.headers.Authorization="Bearer "+token;
 if(op.requestBody){try{opts.body=JSON.stringify(JSON.parse($("requestBody").value));}catch{$("referenceStatus").textContent="JSON inválido.";return;}opts.headers["Content-Type"]="application/json";}
 $("executeRequest").disabled=true;$("operation").disabled=true;$("clearReference").disabled=true;$("referenceStatus").textContent="A executar "+method+" "+path+"…";$("referenceResponse").textContent="—";
 try{const r=await fetch(path,opts);const body=await r.text();$("referenceStatus").textContent="HTTP "+r.status+" · "+method+" "+path;try{$("referenceResponse").textContent=JSON.stringify(JSON.parse(body),null,2);}catch{$("referenceResponse").textContent=body;}}
 catch(e){$("referenceStatus").textContent="Falha no pedido; não reenvie automaticamente.";}
 finally{$("executeRequest").disabled=false;$("operation").disabled=false;$("clearReference").disabled=false;$("confirmWrite").checked=false;}
}
$("operation").addEventListener("change",selectOperation);
$("executeRequest").addEventListener("click",request);
$("clearReference").addEventListener("click",()=>{$("referenceToken").value="";$("referenceResponse").textContent="—";$("referenceStatus").textContent="";});
(async()=>{
 try{
   const [s,h]=await Promise.all([fetch("/openapi.json"),fetch("/health")]);if(!s.ok||!h.ok)throw Error();
   spec=await s.json();mode=(await h.json()).mode;if(!["local","remote"].includes(mode))throw Error();
   for(const [path,methods] of Object.entries(spec.paths))for(const [verb,op] of Object.entries(methods)){
     if(mode==="remote"&&!op["x-remote"])continue;
     operations.push({path,method:verb.toUpperCase(),op});
   }
   $("referenceMode").textContent=mode==="remote"?"Consulta remota e tarefas de IA autorizadas.":"Administração local: operações conforme token.";
   $("operation").replaceChildren(...operations.map((x,i)=>new Option(x.method+" "+x.path,String(i))));selectOperation();
 }catch{$("referenceMode").textContent="Não foi possível carregar o contrato ou verificar o ambiente.";}
})();
