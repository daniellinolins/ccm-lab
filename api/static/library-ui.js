"use strict";
const lib={row:null,page:1,next:false,loaded:false,chunkPage:1,chunkNext:false,filters:{},form:false};
const states={uploaded:"Carregado",processed:"Processado",indexed:"Indexado",published:"Publicado",rejected:"Rejeitado"};
function ltoken(){return $((remote?"public":"operator")+"Token").value.trim();}
function lbuttons(){
 $("libraryPrev").disabled=!lib.loaded||lib.page<=1;$("libraryNext").disabled=!lib.loaded||!lib.next;
 $("chunkPrev").disabled=!lib.row||lib.chunkPage<=1;$("chunkNext").disabled=!lib.row||!lib.chunkNext;
}
function lrun(msg,fn){return run(msg,async()=>{try{await fn();}finally{setTimeout(lbuttons,0);}});}
function lhide(){lib.row=null;lib.chunkPage=1;lib.chunkNext=false;lib.form=false;$("libraryDetail").hidden=true;$("libraryForm").hidden=true;clear($("libraryActions"));clear($("libraryChunks"));}
function lreset(msg){lhide();lib.loaded=false;lib.page=1;lib.next=false;lib.filters={};empty($("libraryList"),msg);$("libraryPage").textContent="Página 1";lbuttons();}
async function llist(page=1,fresh=false){
 if(fresh)lib.filters={q:$("libraryQ").value.trim(),area:$("libraryArea").value};
 lib.loaded=false;lib.next=false;empty($("libraryList"),"A consultar…");
 const q=Object.entries(lib.filters).map(([k,v])=>k+"="+encodeURIComponent(v)).join("&");
 const data=await api("/library?page="+page+(q?"&"+q:""));
 lib.page=data.page;lib.next=data.has_next;lib.loaded=true;$("libraryPage").textContent="Página "+page+" · "+data.items.length+" versões";
 const e=box($("libraryList"));
 if(!data.items.length){empty(e,"Nenhum documento encontrado.");return;}
 e.append(table(["Documento","Versão","Área","Fonte / perfil","Vigência","Estado","Fragmentos / vetores","Ação"],data.items.map(r=>{
   const b=element("button","Ver versão","secondary");b.addEventListener("click",()=>lrun("A consultar versão",()=>ldetail(r.version_id)));
   return [r.document_id+" · "+r.title,r.version,r.area,r.source_type+" / "+r.access_role,(r.valid_from||"Desconhecida")+" → "+(r.valid_to||"—"),states[r.state]||r.state,r.chunks+" / "+r.embeddings,b];
 })));
}
function lsearch(){lhide();return lrun("A consultar biblioteca",()=>llist(1,true));}
function template(){return "# Manual de demonstração — Protocolo Aurora\n\nDOCUMENTO FICTÍCIO — Sem valor normativo.\n\n## §1 — Resposta de referência\nO código de confirmação fictício do Protocolo Aurora é AURORA-VERDE.\n\n## §2 — Procedimento simulado\nA conferência deste protocolo requer confirmação documental e revisão humana.\n";}
function lform(row=null){
 if(remote)return;
 lhide();lib.form=true;$("libraryForm").hidden=false;
 $("docId").value=row?.document_id||"LAB-UP-TOUR-"+Date.now().toString(36).toUpperCase();
 $("docTitle").value=row?.title||"Manual fictício — Protocolo Aurora";$("docArea").value=row?.area||"ALL";
 $("docVersion").value=row?"":"1.0";$("docFrom").value="";$("docTo").value="";$("docFile").value="";$("docText").value=template();$("docConfirm").checked=false;
 for(const k of ["docId","docTitle"])$(k).readOnly=!!row;$("docArea").disabled=!!row;
}
async function lupload(){
 if(remote||!$("docConfirm").checked)throw Error("Confirme que o conteúdo é fictício e autorizado.");
 const file=$("docFile").files[0];
 let bytes,name;
 if(file){if(file.size>524288)throw Error("Limite de 512 KiB.");bytes=new Uint8Array(await file.arrayBuffer());name=file.name;}
 else{bytes=new TextEncoder().encode($("docText").value);name="documento.md";}
 if(!bytes.length||bytes.length>524288)throw Error("Tamanho inválido.");
 let binary="";for(let i=0;i<bytes.length;i++)binary+=String.fromCharCode(bytes[i]);
 const data=await api("/library","operator","POST",{document_id:$("docId").value.trim(),title:$("docTitle").value.trim(),area:$("docArea").value,version:$("docVersion").value.trim(),valid_from:$("docFrom").value,valid_to:$("docTo").value||null,filename:name,content_base64:btoa(binary),confirm:true});
 lhide();await llist(1,true);await ldetail(data.version_id);
}
async function lchunks(page=1){
 const r=lib.row;
 lib.chunkNext=false;lib.chunkPage=1;$("chunkPage").textContent="Página 1";
 if(r.source_type!=="synthetic"||r.access_role!=="public_demo"||r.area==="TEST"){
  empty($("libraryChunks"),"Conteúdo restrito: fontes históricas e fontes de teste continuam acessíveis apenas pelo perfil analyst na CLI.");return;
 }
 if(!r.chunks){empty($("libraryChunks"),"Ainda não há fragmentos processados.");return;}
 const data=await api("/library/"+r.version_id+"/chunks?page="+page);
 lib.chunkPage=page;lib.chunkNext=data.has_next;$("chunkPage").textContent="Página "+page;
 const e=box($("libraryChunks"));
 e.append(table(["Fragmento","Página / secção","Texto extraído"],data.items.map(c=>[c.ordinal,c.page?"Página "+c.page:c.section,element("span",c.content,"chunk-text")])));
}
async function ldetail(id){
 lhide();const row=await api("/library/"+id);lib.row=row;$("libraryDetail").hidden=false;
 $("libraryDetailTitle").textContent=row.document_id+" · v"+row.version;
 const d=box($("libraryDetailData"));d.append(table(["Metadado","Valor"],[
  ["Título",row.title],["Área",row.area],["Fonte",row.source_type+" / "+row.access_role],["Estado",states[row.state]],["Vigência",(row.valid_from||"Desconhecida")+" → "+(row.valid_to||"—")],["SHA-256",row.sha256],["Fragmentos",row.chunks],["Embeddings",row.embeddings],["Páginas",row.page_count],["Origem",row.source_uri]
 ]));
 const actions=$("libraryActions");
 const action=(title,fn)=>{const b=element("button",title,"secondary");b.addEventListener("click",fn);actions.append(b);};
 if(!remote&&row.managed){
   const next={uploaded:["process","Processar e fragmentar"],processed:["index","Gerar embeddings"],indexed:["publish","Publicar versão"]}[row.state];
   if(next)action(next[1],()=>{if(next[0]==="publish"&&!window.confirm("Publicar esta versão para consultas autorizadas? A vigência anterior aberta poderá ser encerrada."))return;lrun(next[1],async()=>{await api("/library/"+id+"/"+next[0],"operator","POST",{confirm:true});await llist(lib.page);await ldetail(id);});});
   if(next)action("Rejeitar rascunho",()=>{if(window.confirm("Rejeitar sem excluir o histórico?"))lrun("A rejeitar",async()=>{await api("/library/"+id+"/reject","operator","POST",{confirm:true});await llist(lib.page);await ldetail(id);});});
   if(row.state==="published"||row.state==="rejected")action("Nova versão",()=>lform(row));
 }
 if(row.state==="published"&&row.source_type==="synthetic"&&row.access_role==="public_demo"&&row.area!=="TEST"){
   action("Consultar no RAG",()=>{changeTab("knowledge");$("ragDocument").value=row.document_id;$("scope").value=row.area;$("asOf").value=row.valid_from||$("asOf").value;$("ragQuestion").value="";});
 }
 await lchunks();
}
$("libraryNav").addEventListener("click",()=>{if(ltoken())lsearch();});
$("librarySearch").addEventListener("click",lsearch);
$("libraryNew").addEventListener("click",()=>lform());
$("docCancel").addEventListener("click",lhide);
$("docTemplate").addEventListener("click",()=>{$("docFile").value="";$("docText").value=template();});
$("docUpload").addEventListener("click",()=>lrun("A carregar documento",lupload));
$("libraryPrev").addEventListener("click",()=>{if(lib.loaded&&lib.page>1){lhide();lrun("A consultar",()=>llist(lib.page-1));}});
$("libraryNext").addEventListener("click",()=>{if(lib.loaded&&lib.next){lhide();lrun("A consultar",()=>llist(lib.page+1));}});
$("chunkPrev").addEventListener("click",()=>{if(lib.row&&lib.chunkPage>1)lrun("A consultar fragmentos",()=>lchunks(lib.chunkPage-1));});
$("chunkNext").addEventListener("click",()=>{if(lib.row&&lib.chunkNext)lrun("A consultar fragmentos",()=>lchunks(lib.chunkPage+1));});
["libraryQ","libraryArea"].forEach(k=>$(k).addEventListener("input",()=>lreset("Filtros alterados. Clique Pesquisar.")));
document.addEventListener("ccm-tokens-cleared",()=>lreset("Tokens limpos."));
["operatorToken","publicToken"].forEach(k=>$(k).addEventListener("input",()=>lreset("Token alterado. Clique Pesquisar.")));
lbuttons();
