"use strict";
const $ = id => document.getElementById(id);
const remote = !!$("remoteMode");
const state = {tab:"conference", busy:false, invoice:null, guide:null, dispute:null, timer:null,catalogPage:1,catalogNext:false,catalogLoaded:false,catalogFilters:{}};
const labels = {
  validated:"Validada", received:"Recebida", pending:"Pendente", manual_review:"Revisão manual",
  grounded:"Fundamentada", insufficient:"Evidência insuficiente", conflict:"Fontes divergentes", denied:"Negado",
  ready:"Elegível", blocked:"Bloqueada", issued:"Emitida (simulada)", open:"Aberta", review:"Em revisão", closed:"Concluída",
  maintain_result:"Manter resultado", review_required:"Revisão necessária",
  invoice_not_fully_validated:"Fatura não totalmente validada", dispute_requires_review:"Contestação exige revisão",
  cycle_closed:"Ciclo fechado", result_already_in_guide:"Resultado já associado a uma guia", guide_already_issued:"Guia já emitida; nova contestação requer fluxo de reversão fora do laboratório"
};
const demo = {id:"INV-DEMO-UI-001",provider_id:"DEMO-FAR-01",area_code:"FAR",cycle_id:"2027-01",channel:"api",
  lines:[{id:"L1",service_code:"DEMO-MED-01",service_date:"2027-01-12",authorisation_ref:"AUTH-DEMO-FAR-2027",support_ref:"DOC-DEMO-UI",quantity:2,claimed_unit_cents:1600}]};
const money = v => typeof v==="number" ? new Intl.NumberFormat("pt-PT",{style:"currency",currency:"EUR"}).format(v/100) : "—";
const label = v => labels[v] || v || "—";
const id = () => $("invoiceId").value.trim();
const path = () => "/invoices/"+encodeURIComponent(id());
const dpath = () => "/disputes/"+encodeURIComponent(state.dispute.id);
function element(tag,text,cls){const e=document.createElement(tag);if(text!==undefined&&text!==null)e.textContent=String(text);if(cls)e.className=cls;return e;}
function clear(e){e.replaceChildren();}
function box(e){clear(e);e.className="";return e;}
function empty(e,msg){clear(e);e.className="empty compact";e.textContent=msg;}
function pill(value){
  const good=["validated","grounded","ready","issued","closed","ok"], bad=["denied","blocked"], warn=["manual_review","pending","insufficient","conflict","review","open"];
  return element("span",label(value),"pill "+(good.includes(value)?"good":bad.includes(value)?"bad":warn.includes(value)?"warn":"neutral"));
}
function table(headers,rows){
  const wrap=element("div",null,"table-wrap"), t=element("table"), head=element("thead"), hr=element("tr");
  headers.forEach(x=>{const h=element("th",x);h.scope="col";hr.append(h);});head.append(hr);t.append(head);
  const body=element("tbody");rows.forEach(row=>{const tr=element("tr");row.forEach(x=>{const td=element("td");if(x instanceof Node)td.append(x);else td.textContent=x===null||x===undefined?"—":String(x);tr.append(td);});body.append(tr);});t.append(body);wrap.append(t);return wrap;
}
function raw(data){const d=element("details",null,"raw");d.append(element("summary","Resposta JSON"),element("pre",JSON.stringify(data,null,2)));return d;}
function metrics(totals){const e=element("div",null,"metrics");[["Reclamado",totals.claimed_cents],["Apurado",totals.approved_cents],["Diferença",totals.difference_cents]].forEach(([name,v])=>{const m=element("div",null,"metric");m.append(element("small",name),element("strong",money(v)));e.append(m);});return e;}
function notice(msg,style=""){const e=$("notice");e.hidden=false;e.className="notice"+(style?" "+style:"");e.textContent=msg;}
function resetNotice(){$("notice").hidden=true;}
function syncButtons(){
  if(state.busy)return;
  const valid=state.invoice?.invoice?.id===id();
  const review=valid&&state.dispute?.invoice_id===id()&&state.dispute?.status==="open";
  const decide=valid&&state.dispute?.invoice_id===id()&&state.dispute?.status==="review";
  $("reviewDispute").disabled=!review;
  $("decideDispute").disabled=!(decide&&$("decisionConfirm").checked&&$("decisionNote").value.trim());
  $("approveGuide").disabled=!(valid&&state.guide?.status==="ready"&&$("guideConfirm").checked&&$("guideNote").value.trim());
  $("openDispute").disabled=!(valid&&$("disputeLine").value&&state.guide?.status!=="issued");
  $("loadDispute").disabled=!(valid&&$("disputeList").value);
  $("prevCatalog").disabled=!state.catalogLoaded||state.catalogPage<=1;
  $("nextCatalog").disabled=!state.catalogLoaded||!state.catalogNext;
  if(typeof tourSync==="function")tourSync();
}
async function run(message,fn){
  if(state.busy)return;
  state.busy=true;document.querySelectorAll("button,input,select,textarea").forEach(e=>e.disabled=true);
  const started=Date.now();notice(message+" — 0 s");
  state.timer=setInterval(()=>notice(message+" — "+Math.floor((Date.now()-started)/1000)+" s"),1000);
  try{await fn();notice("Concluído em "+((Date.now()-started)/1000).toFixed(1)+" s.","success");}
  catch(err){notice(err.message||String(err),"error");if(state.tab==="knowledge"&&$("ragOutput").textContent.startsWith("Aguarda"))empty($("ragOutput"),"Pedido não concluído.");if(state.tab==="agent"&&$("agentOutput").textContent.startsWith("Aguarda"))empty($("agentOutput"),"Pedido não concluído.");}
  finally{clearInterval(state.timer);state.busy=false;document.querySelectorAll("button,input,select,textarea").forEach(e=>e.disabled=false);syncButtons();}
}
async function api(endpoint,role="operator",method="GET",body){
  const token=$((remote?"public":role)+"Token").value.trim();
  if(!token&&remote)throw new Error("Preencha o token de consulta.");
  if(!token)throw new Error("Preencha o token de "+({operator:"operador",public:"público",approver:"aprovador"}[role])+".");
  const opts={method,headers:{"Authorization":"Bearer "+token,"Accept":"application/json"}};
  if(body!==undefined){opts.headers["Content-Type"]="application/json";opts.body=JSON.stringify(body);}
  const res=await fetch("/api/v1"+endpoint,opts);let data;
  try{data=await res.json();}catch{throw new Error("Resposta não JSON (HTTP "+res.status+").");}
  if(!res.ok){
    if(res.status===401)throw new Error("HTTP 401 — token inválido ou não autorizado.");
    if(res.status===429)throw new Error("Fila ocupada ou limite de pedidos atingido. Aguarde antes de tentar novamente.");
    throw new Error("HTTP "+res.status+" — "+label(data.error||data.reason||"Pedido não concluído"));
  }
  return data;
}
async function health(){
  try{const r=await fetch("/health");const data=await r.json();$("health").textContent=r.ok?"API operacional · pgvector "+data.pgvector:"API não disponível";$("health").className="pill "+(r.ok?"good":"bad");}
  catch{$("health").textContent="API indisponível";$("health").className="pill bad";}
}
function changeTab(tab){
  state.tab=tab;document.querySelectorAll(".view").forEach(e=>e.hidden=e.id!==tab);
  document.querySelectorAll(".nav").forEach(e=>{e.classList.toggle("active",e.dataset.tab===tab);if(e.dataset.tab===tab)e.setAttribute("aria-current","page");else e.removeAttribute("aria-current");});
  $("invoiceToolbar").hidden=["knowledge","catalog","master","library"].includes(tab);resetNotice();syncButtons();
}
function resetWorkflow(){
  state.guide=null;state.dispute=null;
  $("guideTotal").value="";$("guideConfirm").checked=false;$("decisionConfirm").checked=false;
  $("guideNote").value="";$("decisionNote").value="";
  $("disputeList").replaceChildren(new Option("—",""));$("disputeLine").replaceChildren(new Option("—",""));
  empty($("guideResult"),"Consulte a fatura para verificar a elegibilidade.");
  empty($("disputeResult"),"Nenhuma contestação consultada.");empty($("auditResult"),"Selecione uma fatura.");
  $("workflowRaw").textContent="—";
}
function resetInvoice(){
  state.invoice=null;empty($("invoiceSummary"),"Selecione uma fatura e clique Consultar.");
  clear($("invoiceLines"));$("invoiceRaw").textContent="—";$("invoiceState").textContent="Sem consulta";$("invoiceState").className="pill neutral";
  empty($("agentOutput"),"Consulte o agente para observar as ferramentas executadas.");
  resetWorkflow();
}
async function loadList(){
  const rows=await api("/invoices");const select=$("invoiceList");select.replaceChildren(new Option("Até 100 faturas — selecionar",""));
  rows.forEach(r=>select.append(new Option(r.id+" · "+r.cycle_id,r.id)));
  if(rows.some(r=>r.id===id()))select.value=id();
}
const catalogFields={q:"filterQ",area:"filterArea",cycle:"filterCycle",status:"filterStatus",dispute:"filterDispute",guide:"filterGuide"};
function invalidateCatalog(message="Filtros alterados. Clique Pesquisar."){
  state.catalogLoaded=false;state.catalogPage=1;state.catalogNext=false;state.catalogFilters={};
  empty($("catalogOutput"),message);$("catalogPage").textContent="Página 1";syncButtons();
}
async function loadCatalog(page=1, fresh=false){
  if(fresh){
    state.catalogFilters=Object.fromEntries(Object.entries(catalogFields).map(([k,v])=>[k,$(v).value.trim()]).filter(([,v])=>v));
  }
  const filters=Object.entries(state.catalogFilters).map(([k,v])=>encodeURIComponent(k)+"="+encodeURIComponent(v));
  filters.push("page="+page);
  state.catalogLoaded=false;state.catalogNext=false;
  empty($("catalogOutput"),"A consultar faturas…");
  try{
    const data=await api("/invoices/catalog?"+filters.join("&"));
    state.catalogLoaded=true;state.catalogPage=data.page;state.catalogNext=data.has_next;
    $("catalogPage").textContent="Página "+data.page+" · "+data.items.length+" faturas";
    const e=box($("catalogOutput"));
    if(!data.items.length){empty(e,"Nenhuma fatura corresponde aos filtros.");return;}
    const action=(item,tab,name)=>{
      const b=element("button",name,"secondary");
      b.addEventListener("click",()=>run("A consultar fatura",async()=>{
        $("invoiceId").value=item.id;changeTab(tab);await loadInvoice();
      }));
      return b;
    };
    e.append(table(["Fatura","Prestador","Área","Ciclo","Estado","Contestações","Guia","Ações"],
      data.items.map(item=>{
        const actions=element("div",null,"catalog-actions");
        actions.append(action(item,"conference","Consultar"),action(item,"workflow","Workflow"));
        const dispute=element("span",item.dispute_count===0?"Sem contestação":
          item.active_dispute_count>0?item.dispute_count+" · "+item.active_dispute_count+" ativa(s)":
          item.dispute_count+" · concluída(s)","pill "+(item.active_dispute_count>0?"warn":"neutral"));
        const guide=element("span",item.guide_issued?"Emitida":"Não emitida","pill "+(item.guide_issued?"good":"neutral"));
        return [item.id,item.provider_id,item.area_code,item.cycle_id,pill(item.status),dispute,guide,actions];
      })));
  }catch(err){
    invalidateCatalog("Não foi possível consultar a lista. Verifique o token e tente novamente.");
    throw err;
  }
}
function catalogSearch(){return run("A pesquisar faturas",()=>loadCatalog(1,true));}
function renderInvoice(data){
  state.invoice=data;const inv=data.invoice;const e=box($("invoiceSummary"));
  e.append(element("div",inv.id+"  ·  "+inv.area_code+"  ·  "+inv.provider_id+"  ·  "+inv.cycle_id,"summary-head"),metrics(data.totals));
  const status=pill(inv.status);$("invoiceState").replaceWith(Object.assign(status,{id:"invoiceState"}));
  const lineRows=data.lines.map(l=>[l.line_id,l.service_code,l.quantity,money(l.claimed_cents),money(l.approved_cents),pill(l.status),l.reason_code||"—",l.rule?l.rule.document_id+" v"+l.rule.version+" · "+l.rule.section_ref:"—"]);
  const lines=box($("invoiceLines"));lines.append(element("h2","Linhas conferidas"),table(["Linha","Serviço","Qtd.","Reclamado","Apurado","Estado","Motivo","Regra"],lineRows));
  $("invoiceRaw").textContent=JSON.stringify(data,null,2);$("cycleId").value=inv.cycle_id;
  $("disputeLine").replaceChildren(new Option("Selecionar linha",""));
  data.lines.filter(l=>l.result_id!==null&&l.result_id!==undefined).forEach(l=>$("disputeLine").append(new Option(l.line_id+" · "+l.service_code,l.line_id)));
  if($("disputeLine").options.length===2)$("disputeLine").selectedIndex=1;
  $("disputeId").value=("DSP-DEMO-UI-"+inv.id.replace(/^INV-DEMO-/,"")+"-"+($("disputeLine").value||"L1")).slice(0,80);
}
async function loadInvoice(){
  if(!id())throw new Error("Informe o identificador da fatura.");
  resetInvoice();const data=await api(path()+"/results");renderInvoice(data);
  if(state.tab==="workflow")await loadWorkflow();
}
async function asyncAsk(kind,role,body,target){
  const job=await api("/jobs/"+kind,role,"POST",body);
  if(!job.id)throw new Error("Resposta de tarefa inválida.");
  const jobId=job.id, deadline=Date.now()+65*60*1000;
  let current=job;
  const states={queued:"Na fila — aguarda worker",running:"Em processamento — inferência e validação",succeeded:"Concluída",failed:"Falhou"};
  while(true){
    empty(target,(states[current.status]||"Estado desconhecido")+" · tarefa "+jobId);
    if(current.status==="succeeded")return current.result;
    if(current.status==="failed")throw new Error("Tarefa "+jobId+" falhou: "+current.error_code);
    if(!["queued","running"].includes(current.status))throw new Error("Estado de tarefa inválido.");
    if(Date.now()>deadline)throw new Error("Tempo de consulta excedido. ID da tarefa: "+jobId);
    await new Promise(resolve=>setTimeout(resolve,3000));
    try{current=await api("/jobs/"+encodeURIComponent(jobId),role);}
    catch(err){throw new Error(err.message+" · tarefa "+jobId+" (não reenviada automaticamente)");}
  }
}
function responseView(data,target,isAgent){
  const e=box(target), p=element("section",null,"panel"), h=element("div",null,"response-head");h.append(element("h2","Resposta"),pill(data.status));p.append(h,element("p",data.answer||"Sem resposta.","answer"));
  if(data.reason)p.append(element("div","Motivo: "+data.reason,"metadata"));
  if(data.model)p.append(element("div","Modelo: "+data.model.name+" · Prompt: "+(data.prompt_version||"—"),"metadata"));
  if(data.requires_human_review)p.append(element("div","Requer revisão humana","metadata"));e.append(p);
  if(isAgent&&data.facts){const f=element("section",null,"panel");f.append(element("h2","Valores calculados pela API"),metrics(data.facts.totals));e.append(f);}
  if(isAgent){const t=element("section",null,"panel");t.append(element("h2","Tool Calling — execução real"));const trace=data.tool_trace||[];if(trace.length)t.append(table(["Ferramenta","Argumentos","Estado"],trace.map(c=>[c.name,JSON.stringify(c.arguments),c.status])));else t.append(element("p","Nenhuma ferramenta executada."));e.append(t);}
  if((data.citations||[]).length){const c=element("section",null,"panel");c.append(element("h2","Evidências verificadas"));data.citations.forEach(v=>{const item=element("article",null,"citation");item.append(element("div",v.document_id+" v"+v.version+" · "+(v.section||("Página "+v.page))+" · chunk "+v.chunk_id,"source-title"),element("div",v.source_uri,"source"),element("p",v.quote));c.append(item);});e.append(c);}
  if((data.retrieved||[]).length){const rr=element("section",null,"panel");rr.append(element("h2","Recuperação semântica"),table(["Chunk","Documento","Versão","Score"],data.retrieved.map(v=>[v.chunk_id,v.document_id,v.version,typeof v.score==="number"?v.score.toFixed(4):"—"])));e.append(rr);}
  e.append(raw(data));
}
function renderGuide(data){
  state.guide=data;const e=box($("guideResult"));e.append(pill(data.status));
  if(data.status==="issued"){
    e.append(element("h3",money(data.guide.total_cents)),element("p",data.guide.id),element("p","Nota: "+data.guide.approval_note),element("p","Resultados: "+data.guide.result_ids.join(", ")));
  }else if(data.status==="ready"){e.append(element("h3",money(data.total_cents)),element("p","Aguarda aprovação humana explícita."));}
  else e.append(element("p",label(data.reason)));
  $("guideTotal").value=data.status==="ready"?String(data.total_cents):"";$("guideConfirm").checked=false;
}
function renderDispute(data){
  if(state.dispute?.id!==data.dispute.id)$("decisionNote").value="";
  state.dispute=data.dispute;const d=state.dispute,e=box($("disputeResult"));const head=element("div",null,"status-row");head.append(element("strong",d.id),pill(d.status));e.append(head,element("p","Linha: "+d.line_id+" · "+d.reason),element("div",d.draft||"Sem minuta.","draft"));
  if(d.human_decision)e.append(element("p","Decisão: "+label(d.human_decision)),element("p",d.decision_note));
  $("decisionConfirm").checked=false;
}
async function loadWorkflow(){
  const current=id();
  if(state.invoice?.invoice?.id!==current){const data=await api(path()+"/results");renderInvoice(data);}
  const [g,disputes,audit]=await Promise.all([api(path()+"/guide"),api(path()+"/disputes"),api(path()+"/audit")]);
  renderGuide(g);
  const old=state.dispute?.id;const list=$("disputeList");list.replaceChildren(new Option("Selecionar contestação",""));
  disputes.forEach(d=>list.append(new Option(d.id+" · "+label(d.status),d.id)));
  if(disputes.length){list.value=disputes.some(d=>d.id===old)?old:disputes[0].id;renderDispute(await api("/disputes/"+encodeURIComponent(list.value)));}
  else{state.dispute=null;empty($("disputeResult"),"Nenhuma contestação registada.");}
  const a=box($("auditResult"));
  if(audit.length)a.append(table(["Data","Perfil","Ação","Entidade"],audit.map(v=>[v.created_at,v.actor,v.action,v.entity_id])));else empty(a,"Nenhum evento encontrado.");
  $("workflowRaw").textContent=JSON.stringify({guide:g,disputes,audit},null,2);
}
document.querySelectorAll(".nav").forEach(b=>b.addEventListener("click",()=>{changeTab(b.dataset.tab);if(b.dataset.tab==="catalog"&&$((remote?"public":"operator")+"Token").value.trim())catalogSearch();if(b.dataset.tab==="workflow"&&$((remote?"public":"operator")+"Token").value.trim()&&id())run("A consultar workflow",loadWorkflow);}));
$("demoTokens").addEventListener("click",()=>{if(remote)return; $("publicToken").value="ccm-lab-local-demo";$("operatorToken").value="ccm-lab-operator-demo";$("approverToken").value="ccm-lab-approver-demo";run("A consultar faturas",async()=>{await loadList();await loadInvoice();});});
$("clearTokens").addEventListener("click",()=>{["publicToken","operatorToken","approverToken"].forEach(k=>$(k).value="");$("invoiceList").replaceChildren(new Option("Carregar lista",""));resetInvoice();invalidateCatalog("Tokens limpos. Introduza o token para consultar.");if(typeof document.dispatchEvent==="function")document.dispatchEvent(new Event("ccm-tokens-cleared"));empty($("ragOutput"),"Tokens limpos.");empty($("cycleResult"),"Tokens limpos.");notice("Tokens limpos da memória da página.","success");syncButtons();});
$("searchCatalog").addEventListener("click",catalogSearch);
$("clearCatalog").addEventListener("click",()=>{Object.values(catalogFields).forEach(k=>$(k).value="");return catalogSearch();});
$("prevCatalog").addEventListener("click",()=>run("A pesquisar faturas",()=>loadCatalog(state.catalogPage-1)));
$("nextCatalog").addEventListener("click",()=>run("A pesquisar faturas",()=>loadCatalog(state.catalogPage+1)));
Object.values(catalogFields).forEach(k=>$(k).addEventListener("input",()=>invalidateCatalog()));
["operatorToken","publicToken"].forEach(k=>$(k).addEventListener("input",()=>invalidateCatalog("Token alterado. Clique Pesquisar.")));
$("reloadList").addEventListener("click",()=>run("A listar faturas",loadList));
$("invoiceList").addEventListener("change",()=>{if($("invoiceList").value){$("invoiceId").value=$("invoiceList").value;run("A consultar fatura",loadInvoice);}});
$("invoiceId").addEventListener("input",()=>{resetInvoice();syncButtons();});
$("loadInvoice").addEventListener("click",()=>run("A consultar fatura",loadInvoice));
function resetPayload(){$("invoicePayload").value=JSON.stringify(demo,null,2);}
$("resetPayload").addEventListener("click",resetPayload);
$("receiveInvoice").addEventListener("click",()=>run("A receber fatura",async()=>{let body;try{body=JSON.parse($("invoicePayload").value);}catch{throw new Error("JSON inválido.");}const result=await api("/invoices","operator","POST",body);$("invoiceId").value=result.invoice_id;await loadList();await loadInvoice();}));
$("conferCycle").addEventListener("click",()=>run("A conferir ciclo",async()=>{const c=$("cycleId").value;if(!c)throw new Error("Selecione a competência.");const r=await api("/cycles/"+encodeURIComponent(c)+"/conference","operator","POST");const e=box($("cycleResult"));e.append(element("h3",r.processed_lines+" linhas processadas"),element("p",r.processed_invoices+" faturas processadas · "+r.cycle_id));if(state.invoice?.invoice?.id===id()){const data=await api(path()+"/results");renderInvoice(data);}}));
$("rag2026").addEventListener("click",()=>{$("asOf").value="2026-12-10";});
$("rag2027").addEventListener("click",()=>{$("asOf").value="2027-01-12";});
$("askRag").addEventListener("click",()=>run("O modelo está a gerar a resposta RAG",async()=>{const question=$("ragQuestion").value.trim(),as_of=$("asOf").value;if(!question||!as_of)throw new Error("Informe a pergunta e a data.");empty($("ragOutput"),"Aguarda resposta do modelo…");const payload={question,scope:$("scope").value,source:"synthetic",as_of,top_k:5};const doc=$("ragDocument").value.trim();if(doc)payload.document_id=doc;const r=await asyncAsk("knowledge","public",payload,$("ragOutput"));responseView(r,$("ragOutput"),false);}));
$("askAgent").addEventListener("click",()=>run("O agente está a consultar ferramentas e gerar a resposta",async()=>{const question=$("agentQuestion").value.trim();if(!id()||!question)throw new Error("Informe a fatura e a pergunta.");empty($("agentOutput"),"Aguarda resposta do modelo…");const r=await asyncAsk("agent","operator",{invoice_id:id(),question},$("agentOutput"));responseView(r,$("agentOutput"),true);}));
$("refreshWorkflow").addEventListener("click",()=>run("A atualizar workflow",loadWorkflow));
$("loadDispute").addEventListener("click",()=>run("A consultar contestação",async()=>renderDispute(await api("/disputes/"+encodeURIComponent($("disputeList").value)))));
$("disputeList").addEventListener("change",()=>{state.dispute=null;empty($("disputeResult"),"Clique Consultar contestação.");syncButtons();});
$("disputeLine").addEventListener("change",()=>{if(id())$("disputeId").value=("DSP-DEMO-UI-"+id().replace(/^INV-DEMO-/,"")+"-"+$("disputeLine").value).slice(0,80);syncButtons();});
$("openDispute").addEventListener("click",()=>run("A registar contestação",async()=>{const r=await api(path()+"/disputes","operator","POST",{id:$("disputeId").value.trim(),line_id:$("disputeLine").value,reason:$("disputeReason").value.trim()});state.dispute=r.dispute;await loadWorkflow();}));
$("reviewDispute").addEventListener("click",()=>run("A iniciar revisão",async()=>{await api(dpath()+"/review","operator","POST");await loadWorkflow();}));
$("decideDispute").addEventListener("click",()=>run("A registar decisão humana",async()=>{if(!$("decisionConfirm").checked)throw new Error("Confirmação necessária.");await api(dpath()+"/decision","approver","POST",{confirm:true,note:$("decisionNote").value.trim(),decision:$("decision").value});await loadWorkflow();}));
$("approveGuide").addEventListener("click",()=>run("A aprovar guia simulada",async()=>{if(!$("guideConfirm").checked||state.guide?.status!=="ready")throw new Error("Guia não elegível ou confirmação em falta.");await api(path()+"/guide/approve","approver","POST",{confirm:true,expected_total_cents:state.guide.total_cents,note:$("guideNote").value.trim()});await loadWorkflow();}));
["guideConfirm","guideNote","decisionConfirm","decisionNote"].forEach(k=>$(k).addEventListener("input",syncButtons));
resetPayload();syncButtons();health();
