"use strict";
// Uses the existing shared API client, token scopes and busy/notice mechanism.
const md={
 areas:{title:"Áreas de prestação",hint:"Seis domínios fixos do laboratório; apenas a descrição pode ser editada.",keys:["code"],fields:[["code","Código"],["name","Descrição"]]},
 providers:{title:"Prestadores",hint:"Prestadores fictícios; associe uma ou mais áreas. Associações existentes são preservadas.",keys:["id"],fields:[["id","ID (DEMO-…)"],["name","Nome fictício"],["enabled","Ativo","boolean"],["areas","Áreas associadas","areas"]]},
 services:{title:"Catálogo de serviços",hint:"Novos serviços não criam regras financeiras automaticamente. Sem regra, a conferência exige revisão.",keys:["area_code","service_code"],fields:[["area_code","Área","area"],["service_code","Código (DEMO-…)"],["unit","Unidade"],["enabled","Ativo","boolean"]]},
 authorisations:{title:"Autorizações",hint:"Vincule prestador e serviço à mesma área e indique a vigência.",keys:["id"],fields:[["id","Referência (AUTH-DEMO-…)"],["area_code","Área","area"],["provider_id","Prestador","provider"],["service_code","Serviço","service"],["valid_from","Início de vigência","date"],["valid_to","Fim de vigência","date"],["enabled","Ativa","boolean"]]},
 cycles:{title:"Ciclos",hint:"Crie uma competência mensal aberta. Estados só podem ser alterados em ciclos sem faturas; o encerramento é definitivo.",keys:["id"],fields:[["id","Competência","month"],["status","Estado","status"]]}
};
const ms={entity:null,page:1,next:false,loaded:false,q:"",row:null,fields:{},generation:0};
function mpath(entity=ms.entity){return "/master/"+entity;}
function mkey(row){return md[ms.entity].keys.map(k=>row[k]).join("~");}
function mtoken(){return $((remote?"public":"operator")+"Token").value.trim();}
function mbuttons(){
 $("masterPrev").disabled=!ms.loaded||ms.page<=1;
 $("masterNext").disabled=!ms.loaded||!ms.next;
 $("masterNew").hidden=remote||ms.entity==="areas";
}
function mclose(){ms.generation++;ms.row=null;ms.fields={};$("masterEditor").hidden=true;clear($("masterFields"));}
function mreset(message){mclose();ms.loaded=false;ms.page=1;ms.next=false;ms.q="";empty($("masterOutput"),message);$("masterPage").textContent="Página 1";mbuttons();}
function mrun(message,fn){return run(message,async()=>{try{await fn();}finally{setTimeout(mbuttons,0);}});}
async function mlist(page=1,fresh=false){
 if(fresh)ms.q=$("masterQ").value.trim();
 ms.loaded=false;ms.next=false;
 empty($("masterOutput"),"A consultar…");
 const r=await api(mpath()+"?page="+page+"&q="+encodeURIComponent(ms.q));
 ms.page=r.page;ms.next=r.has_next;ms.loaded=true;
 $("masterPage").textContent="Página "+r.page+" · "+r.items.length+" registos";
 const e=box($("masterOutput"));if(!r.items.length){empty(e,"Nenhum registo encontrado.");return;}
 const fields=md[ms.entity].fields;
 const display=v=>Array.isArray(v)?v.join(", "):typeof v==="boolean"?(v?"Sim":"Não"):v;
 e.append(table([...fields.map(f=>f[1]),"Ação"],r.items.map(row=>{
   const b=element("button",remote?"Ver":"Editar","secondary");
   b.addEventListener("click",()=>mrun("A abrir registo",()=>medit(row)));
   return [...fields.map(f=>display(row[f[0]])),b];
 })));
}
function msearch(){mclose();return mrun("A consultar cadastros",()=>mlist(1,true));}
function mselect(entity,autoSearch=true){
 if(state.busy)return;
 ms.entity=entity;changeTab("master");$("masterTitle").textContent=md[entity].title;$("masterHint").textContent=md[entity].hint;
 $("masterMode").textContent=remote?"Somente consulta":"Cadastro";
 document.querySelectorAll(".master-nav").forEach(b=>{b.classList.toggle("active",b.dataset.entity===entity);if(b.dataset.entity===entity)b.setAttribute("aria-current","page");else b.removeAttribute("aria-current");});
 $("masterQ").value="";mreset("Introduza o token e clique Pesquisar.");
 if(autoSearch&&mtoken())msearch();
}
function mvalue(name){return ms.fields[name]?.value.trim()||"";}
async function moptions(input,list,kind,epoch){
 const queryText=input.value.trim(),area=mvalue("area_code");
 const entity={area:"areas",provider:"providers",service:"services"}[kind];
 if(kind!=="area"&&!area){list.replaceChildren();return;}
 const url=mpath(entity)+"?q="+encodeURIComponent(queryText)+(kind!=="area"?"&area="+encodeURIComponent(area)+"&enabled=true":"");
 try{
   const data=await api(url);
   if(ms.generation!==epoch||queryText!==input.value.trim()||kind!=="area"&&area!==mvalue("area_code"))return;
   list.replaceChildren(...data.items.map(r=>new Option(r.name||r.unit||r.code,r.code||r.id||r.service_code)));
 }catch(err){
   if(ms.generation===epoch){list.replaceChildren();notice("Autocomplete: "+err.message,"error");}
 }
}
async function medit(row){
 mclose();ms.row=row||null;const epoch=ms.generation,conf=md[ms.entity],e=$("masterFields");
 $("masterEditor").hidden=false;$("masterEditorTitle").textContent=row?"Registo: "+mkey(row):"Novo registo";
 $("masterEditorHint").textContent=remote?"Consulta; alterações indisponíveis.":row?"Identificadores são imutáveis.":"Utilize dados fictícios e os códigos sugeridos.";
 $("masterSave").hidden=remote;
 for(const [name,title,kind] of conf.fields){
   const wrap=element("div",null,"master-field"),l=element("label",title);l.htmlFor="md-"+name;wrap.append(l);
   if(kind==="areas"){
     const fieldset=element("fieldset");fieldset.append(element("legend","Selecione as áreas"));wrap.append(fieldset);
     const data=await api(mpath("areas"));
     if(ms.generation!==epoch)return;
     ms.fields[name]=[];
     for(const a of data.items){
       const checkbox=element("input");checkbox.type="checkbox";checkbox.value=a.code;checkbox.checked=!!row?.areas?.includes(a.code);
       const label=element("label",null,"check");label.append(checkbox,element("span",a.code+" — "+a.name));fieldset.append(label);
       ms.fields[name].push(checkbox);
     }
   }else{
     let input;
     if(kind==="boolean"||kind==="status"){
       input=element("select");
       const options=kind==="boolean"?[["true","Sim"],["false","Não"]]:[["open","Aberto"],["review","Em revisão"],["closed","Fechado"]];
       for(const [value,title] of options)input.append(new Option(title,value));
       input.value=String(row?.[name]??(kind==="boolean"?true:"open"));
     }else{
       input=element("input");input.type=["date","month"].includes(kind)?kind:"text";input.maxLength=120;
       input.value=row?.[name]??"";input.readOnly=!!row&&conf.keys.includes(name);
     }
     input.id="md-"+name;ms.fields[name]=input;wrap.append(input);
     if(["area","provider","service"].includes(kind)&&!input.readOnly&&!remote){
       const list=element("datalist");list.id="lookup-"+name;input.setAttribute("list",list.id);input.autocomplete="off";wrap.append(list);
       let timer;const fetchOptions=()=>{clearTimeout(timer);timer=setTimeout(()=>moptions(input,list,kind,epoch),200);};
       input.addEventListener("input",fetchOptions);input.addEventListener("focus",fetchOptions);
       if(kind==="area")input.addEventListener("change",()=>{for(const dep of ["provider_id","service_code"]){if(ms.fields[dep])ms.fields[dep].value="";}});
     }
   }
   e.append(wrap);
 }
 // Remote view has no submit action; use inert text rather than editable controls.
 if(remote){
   clear(e);e.append(table(["Campo","Valor"],conf.fields.map(([k,label])=>[label,Array.isArray(row[k])?row[k].join(", "):String(row[k]??"—")])));
 }
}
async function msave(){
 if(remote||!ms.entity)return;
 const data={};for(const [name,,kind] of md[ms.entity].fields){
   const field=ms.fields[name];
   data[name]=kind==="areas"?field.filter(x=>x.checked).map(x=>x.value):kind==="boolean"?field.value==="true":field.value.trim();
 }
 await api(mpath()+(ms.row?"/"+encodeURIComponent(mkey(ms.row)):""),"operator",ms.row?"PUT":"POST",data);
 mclose();await mlist(1,true);
}
document.querySelectorAll(".master-nav").forEach(b=>b.addEventListener("click",()=>mselect(b.dataset.entity)));
document.querySelectorAll(".nav").forEach(b=>b.addEventListener("click",()=>{document.querySelectorAll(".master-nav").forEach(n=>{n.classList.toggle("active",false);n.removeAttribute("aria-current");});mclose();}));
$("masterSearch").addEventListener("click",msearch);
$("masterNew").addEventListener("click",()=>{if(!remote&&ms.entity!=="areas")mrun("A preparar formulário",()=>medit(null));});
$("masterSave").addEventListener("click",()=>mrun("A guardar registo",msave));
$("masterCancel").addEventListener("click",mclose);
$("masterPrev").addEventListener("click",()=>mrun("A consultar cadastros",()=>mlist(ms.page-1)));
$("masterNext").addEventListener("click",()=>mrun("A consultar cadastros",()=>mlist(ms.page+1)));
$("masterQ").addEventListener("input",()=>mreset("Pesquisa alterada. Clique Pesquisar."));
document.addEventListener("ccm-tokens-cleared",()=>mreset("Tokens limpos."));
["operatorToken","publicToken"].forEach(k=>$(k).addEventListener("input",()=>mreset("Token alterado. Clique Pesquisar.")));
