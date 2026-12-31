"use strict";
// Guided navigation only. No writes or LLM calls originate from the tour.
const tourState={active:false,step:0,explored:new Set(),ctx:null};
const tourCodeQuestion="Qual é o código de confirmação fictício do Protocolo Aurora?";
const tourCapQuestion="Qual o teto fictício do medicamento?";
const tourAgentQuestion="Explique a diferença entre o valor reclamado e o apurado, indicando a regra aplicada.";
function tourContext(cycle,tag){
 return {cycle,day:cycle+"-12",provider:"DEMO-TOUR-"+tag,auth:"AUTH-DEMO-TOUR-"+tag,document:"LAB-UP-TOUR-"+tag,invoice:"INV-DEMO-TOUR-"+tag,service:"DEMO-MED-01",tag};
}
function tourInvoice(c){
 return {id:c.invoice,provider_id:c.provider,area_code:"FAR",cycle_id:c.cycle,channel:"api",lines:[{id:"L1",service_code:c.service,service_date:c.day,authorisation_ref:c.auth,support_ref:"DOC-DEMO-TOUR-"+c.tag,quantity:2,claimed_unit_cents:1600}]};
}
function tourTab(tab){
 if(state.busy)return false;
 changeTab(tab);
 document.querySelectorAll(".master-nav").forEach(n=>{n.classList.toggle("active",false);n.removeAttribute("aria-current");});
 mclose();
 return true;
}
function tourAccess(){
 document.querySelector(".tokens").open=true;
 $("publicToken").focus();
}
function tourMaster(entity,key="",values=null){
 if(state.busy)return;
 mselect(entity,false);
 $("masterQ").value=key;
 return mrun("A preparar cadastro",async()=>{
  await mlist(1,true);
  if(remote||!values)return;
  // Search exact ID before preparing a form: never overwrite existing registrations.
  const data=await api(mpath(entity)+"?q="+encodeURIComponent(key));
  const existing=data.items.find(r=>r.id===key);
  if(existing){await medit(existing);notice("Registo existente. Confirme os dados; não é necessário criar outro.");return;}
  await medit(null);
  for(const [k,v] of Object.entries(values)){
   if(k==="areas")ms.fields.areas.forEach(f=>f.checked=v.includes(f.value));
   else if(ms.fields[k])ms.fields[k].value=String(v);
  }
 });
}
function tourLibrarySearch(doc){
 if(!tourTab("library"))return;
 lhide();$("libraryQ").value=doc;$("libraryArea").value="";
 return lrun("A consultar biblioteca",()=>llist(1,true));
}
function tourDocument(version,prepare=false){
 if(!tourTab("library"))return;
 const c=tourState.ctx;lhide();$("libraryQ").value=c.document;$("libraryArea").value="";
 return lrun("A preparar versão documental",async()=>{
  await llist(1,true);
  const items=(await api("/library?q="+encodeURIComponent(c.document))).items.filter(r=>r.document_id===c.document);
  const existing=items.find(r=>r.version===version);
  if(existing){await ldetail(existing.version_id);return;}
  if(!prepare)throw Error("Versão ainda não carregada. Volte à etapa de upload.");
  if(version==="2.0"){
   const previous=items.find(r=>r.version==="1.0"&&r.state==="published");
   if(!previous)throw Error("Publique a versão 1.0 antes de preparar a nova versão.");
   lform(previous);
  }else{
   lform();$("docId").value=c.document;$("docTitle").value="Manual fictício — Protocolo Aurora "+c.tag;
  }
  $("docArea").value="ALL";$("docVersion").value=version;$("docFrom").value=version==="1.0"?"2028-01-01":"2029-01-01";
  $("docText").value=template().replace("AURORA-VERDE",version==="1.0"?"AURORA-VERDE":"AURORA-AZUL");
  // The existing form still requires the user's confirmation and upload click.
 });
}
function tourRag(doc,scope,day,question){
 if(!tourTab("knowledge"))return;
 $("ragDocument").value=doc;$("scope").value=scope;$("asOf").value=day;$("ragQuestion").value=question;
 empty($("ragOutput"),"Pergunta preparada. Clique Consultar documentação para executar uma nova tarefa.");
}
function tourInvoiceForm(){
 if(remote||!tourTab("conference"))return;
 const c=tourState.ctx;
 $("invoiceId").value=c.invoice;resetInvoice();syncButtons();
 $("invoicePayload").value=JSON.stringify(tourInvoice(c),null,2);$("cycleId").value=c.cycle;
}
function tourInvoiceView(tab,invoice){
 if(!tourTab(tab))return;
 $("invoiceId").value=invoice;resetInvoice();syncButtons();
 if(tab==="agent")$("agentQuestion").value=tourAgentQuestion;
 return run("A consultar fatura do cenário",loadInvoice);
}
function tourCatalog(){
 if(!tourTab("catalog"))return;
 Object.values(catalogFields).forEach(k=>$(k).value="");
 $("filterDispute").value="any";
 return catalogSearch();
}
const tourStep=(title,concept,instructions,expected,actions)=>({title,concept,instructions,expected,actions});
function tourLocal(c){
 return [
  tourStep("Preparar acesso","RBAC — separação entre consulta pública, operação e aprovação.",
   ["Introduza os três tokens correspondentes à configuração .env. O botão de tokens de demo só funciona se forem os valores padrão.","O roteiro não guarda tokens nem executa ações de escrita por si. Use exclusivamente dados fictícios."],
   "API operacional e acesso aos perfis. Em localhost pode executar o ciclo completo.",[["Abrir acesso",tourAccess]]),
  tourStep("Cadastrar prestador","Modelo relacional — um prestador pode estar associado a uma ou mais áreas.",
   ["Abra o formulário preenchido para o novo prestador "+c.provider+".","Confirme a associação FAR e o estado ativo. Clique Guardar. Se já existir, apenas confira os dados.","O catálogo DEMO-MED-01 já possui uma regra financeira; não criamos outra regra."],
   "Prestador ativo associado a FAR.",[["Preparar prestador",()=>tourMaster("providers",c.provider,{id:c.provider,name:"Prestador fictício Tour "+c.tag,enabled:true,areas:["FAR"]})],["Ver catálogo FAR",()=>tourMaster("services",c.service)]]),
  tourStep("Cadastrar autorização","Integridade referencial e vigência — uma autorização liga prestador, serviço e área.",
   ["Prepare a autorização "+c.auth+". Verifique os campos de autocomplete.","Confirme que o prestador criado anteriormente e o serviço DEMO-MED-01 pertencem a FAR.","Guarde a autorização, válida de "+c.cycle+"-01 até "+c.cycle+"-28."],
   "Autorização ativa cobrindo "+c.day+".",[["Preparar autorização",()=>tourMaster("authorisations",c.auth,{id:c.auth,area_code:"FAR",provider_id:c.provider,service_code:c.service,valid_from:c.cycle+"-01",valid_to:c.cycle+"-28",enabled:true})]]),
  tourStep("Preparar ciclo","Competência mensal e controlo de estado — a receção e conferência exigem um ciclo aberto.",
   ["Abra o ciclo "+c.cycle+". Se não existir, o assistente prepara o formulário; clique Guardar.","Se já existir aberto, pode reutilizá-lo. Se estiver fechado ou em revisão, saia e inicie outro roteiro com uma competência aberta ou ainda inexistente."],
   "Ciclo "+c.cycle+" em estado open. A conferência processará todas as linhas pendentes desse ciclo.",[["Preparar ciclo",()=>tourMaster("cycles",c.cycle,{id:c.cycle,status:"open"})]]),
  tourStep("Carregar documento v1","Ingestion — guardar o conteúdo original, metadados, hash e validade da versão.",
   ["Prepare o modelo fictício do Protocolo Aurora. Pode editar o Markdown ou enviar um ficheiro autorizado com o marcador DOCUMENTO FICTÍCIO.","Para o roteiro, mantenha o código AURORA-VERDE, área ALL, versão 1.0 e vigência 2028-01-01.","Confirme a declaração de conteúdo fictício e clique Carregar rascunho."],
   "Estado Carregado; ainda sem fragmentos e indisponível para recuperação.",[["Preparar documento v1",()=>tourDocument("1.0",true)]]),
  tourStep("Processar documento","Extração e chunking — fragmentos preservam secção ou página, para referência posterior.",
   ["Abra a versão 1.0 e clique Processar e fragmentar.","Observe o texto extraído, a secção, os fragmentos e a respetiva identificação."],
   "Estado Processado; contagem de fragmentos superior a zero.",[["Abrir versão 1.0",()=>tourDocument("1.0")]]),
  tourStep("Gerar embeddings","Vectorização — o E5 transforma cada fragmento num vetor de 384 dimensões. Não é treino do LLM.",
   ["Abra a versão 1.0 e clique Gerar embeddings.","Aguarde a indexação. Compare as contagens de fragmentos e vetores."],
   "Estado Indexado e tantos embeddings quanto fragmentos. Ainda não utilizável no RAG.",[["Abrir versão 1.0",()=>tourDocument("1.0")]]),
  tourStep("Publicar documento","Publicação controlada — só versões publicadas e autorizadas entram no retrieval.",
   ["Abra a versão indexada e clique Publicar versão. Leia e confirme a publicação.","Confira o estado e a vigência. O conteúdo publicado pode ser consultado no ambiente remoto autorizado."],
   "Estado Publicado. O documento está disponível ao perfil público na data de vigência.",[["Abrir versão 1.0",()=>tourDocument("1.0")]]),
  tourStep("Consultar conhecimento (RAG)","Retrieval-Augmented Generation — recuperar contexto relevante por similaridade e filtros; gerar e validar a resposta.",
   ["Prepare a pergunta com ID específico, área ALL e data 2028-06-01.","Clique Consultar documentação. Aguarde a tarefa assíncrona e inspecione o score, os chunks, a citação e a versão."],
   "AURORA-VERDE, v1.0, se a resposta for fundamentada. Uma abstenção deve ser mostrada como tal.",[["Preparar consulta v1",()=>tourRag(c.document,"ALL","2028-06-01",tourCodeQuestion)]]),
  tourStep("Criar versão 2.0","Versionamento temporal — o conhecimento muda sem apagar o histórico.",
   ["Prepare a versão 2.0, mantendo o mesmo ID, título e área. O modelo troca AURORA-VERDE por AURORA-AZUL.","Carregue, processe, gere embeddings e publique, usando os mesmos controlos.","Confira que a validade anterior aberta termina em 2028-12-31 e a v2 começa em 2029-01-01."],
   "Duas versões publicadas com intervalos não sobrepostos; a v1 continua recuperável em 2028.",[["Preparar / abrir versão 2.0",()=>tourDocument("2.0",true)],["Ver histórico",()=>tourLibrarySearch(c.document)]]),
  tourStep("Comparar vigências","Temporal retrieval — a data de referência determina a versão elegível, não simplesmente a versão mais recente.",
   ["Execute a consulta v1, observe a resposta e a citação. Depois use o segundo botão e execute a mesma pergunta em 2029.","Compare as versões recuperadas, mesmo se o modelo se abstiver. O botão só prepara a pergunta; não a executa."],
   "2028: AURORA-VERDE (v1.0). 2029: AURORA-AZUL (v2.0), se ambas as respostas forem fundamentadas.",[["Preparar consulta 2028",()=>tourRag(c.document,"ALL","2028-06-01",tourCodeQuestion)],["Preparar consulta 2029",()=>tourRag(c.document,"ALL","2029-06-01",tourCodeQuestion)]]),
  tourStep("Receber e conferir fatura","Integração REST e processamento determinístico — o LLM não calcula montantes.",
   ["Prepare o JSON com o prestador, a autorização e o ciclo criados. Confira os IDs antes de clicar Receber fatura.","Clique Executar conferência apenas se pretender processar todas as linhas pendentes da competência "+c.cycle+".","Observe valor reclamado, apurado, diferença, motivo e regra aplicada."],
   "32,00 € reclamados, 28,00 € apurados e 4,00 € de diferença (DEMO-TETO), se os cadastros estiverem corretos e a regra inicial intacta.",[["Preparar fatura",tourInvoiceForm],["Consultar fatura já criada",()=>tourInvoiceView("conference",c.invoice)]]),
  tourStep("Explicar com o agente","Tool Calling — o modelo solicita ferramentas autorizadas; a API devolve factos e evidência documental.",
   ["Abra a mesma fatura e clique Consultar agente. Aguarde a resposta.","Observe get_invoice_results e get_invoice_policy no trace. Compare os valores calculados pela API e a citação.","O documento Aurora é um exercício de RAG, não uma regra de remuneração; o agente financeiro deve citar LAB-FAR."],
   "Resposta fundamentada quando verificada; caso contrário insuficiente. Nenhuma mutação pela IA.",[["Abrir agente da fatura",()=>tourInvoiceView("agent",c.invoice)]]),
  tourStep("Contestar e emitir guia simulada","Human-in-the-loop — segregação de funções, auditoria, aprovação explícita e idempotência.",
   ["Abra o workflow da fatura. Registe uma contestação fictícia da linha L1, se ainda não existir; inicie revisão.","Com o perfil aprovador, decida conscientemente se mantém o resultado; informe nota e confirme. Uma decisão de revisão necessária bloqueia a guia.","Se a guia estiver elegível, confira o valor, informe nota e confirme a emissão simulada. Observe a auditoria."],
   "Decisão humana registada; guia só emitida se elegível. Nenhum pagamento real.",[["Abrir workflow",()=>tourInvoiceView("workflow",c.invoice)]]),
  tourStep("Avaliar e documentar","Avaliação — precision, recall, MRR, qualidade de citações, abstenção e latência.",
   ["Abra a página de avaliação e compare pesquisa textual e semântica; leia os cenários do benchmark.","Abra a documentação e a referência OpenAPI. Relacione o que executou com o modelo de dados, a arquitetura e as APIs."],
   "Relatórios de referência, com data e corpus próprios; não são uma avaliação automática dos documentos acabados de carregar.",[["Avaliação da IA","/evaluation"],["Documentação","/docs"],["Referência OpenAPI","/api-reference"]])
 ];
}
function tourRemote(){
 const invoice="INV-DEMO-TEST-FAR27";
 return [
  tourStep("Preparar acesso","RBAC — perfil remoto restrito a consultas e tarefas de IA autorizadas.",
   ["Introduza o token de consulta fornecido pelo responsável.","Não serão efetuados cadastros, uploads, publicação, conferência ou aprovações neste ambiente."],
   "API operacional e token válido. Para executar escritas, utilize apenas o ambiente administrativo autorizado.",[["Abrir acesso",tourAccess]]),
  tourStep("Explorar dados mestres","Modelo relacional — áreas, prestadores, serviços, autorizações e ciclos.",
   ["Consulte o prestador DEMO-FAR-01, o serviço DEMO-MED-01 e sua autorização AUTH-DEMO-FAR-2027.","Observe as relações e a vigência. Os formulários neste ambiente servem apenas para visualizar."],
   "Cadastros iniciais disponíveis para consulta.",[["Prestador",()=>tourMaster("providers","DEMO-FAR-01")],["Serviço",()=>tourMaster("services","DEMO-MED-01")],["Autorização",()=>tourMaster("authorisations","AUTH-DEMO-FAR-2027")]]),
  tourStep("Explorar biblioteca e pipeline","Ingestion, chunking, embeddings e publicação — a interface mostra os artefactos do processamento.",
   ["Pesquise LAB-FAR e clique Ver versão para inspecionar hash, vigência, contagens e fragmentos.","Observe que apenas fontes sintéticas publicadas são listadas. Documentos originais históricos e rascunhos estão excluídos.","O processamento e geração de embeddings são realizados no ambiente administrativo, não aqui."],
   "Versões publicadas, fragmentos e vetores disponíveis para consulta.",[["Abrir biblioteca",()=>tourLibrarySearch("LAB-FAR")]]),
  tourStep("Consultar conhecimento (RAG)","Retrieval-Augmented Generation — evidências documentais verificadas e abstenção quando necessário.",
   ["Prepare a pergunta para LAB-FAR e clique Consultar documentação.","Aguarde a tarefa assíncrona. Inspecione citações, score e versão. A inferência local pode demorar minutos."],
   "Teto fictício 1400 cêntimos na versão 2.0, se a resposta for fundamentada.",[["Preparar consulta 2027",()=>tourRag("LAB-FAR","FAR","2027-01-12",tourCapQuestion)]]),
  tourStep("Comparar versões","Temporal retrieval — mesma pergunta, datas diferentes e versões distintas.",
   ["Execute as duas consultas separadamente: uma em 2026 e outra em 2027.","Compare os documentos e as versões nas citações ou na recuperação."],
   "2026: 1200 cêntimos/v1.0; 2027: 1400 cêntimos/v2.0, se fundamentadas.",[["Preparar consulta 2026",()=>tourRag("LAB-FAR","FAR","2026-12-10",tourCapQuestion)],["Preparar consulta 2027",()=>tourRag("LAB-FAR","FAR","2027-01-12",tourCapQuestion)]]),
  tourStep("Consultar conferência","Motor determinístico — regras financeiras explícitas, valores em cêntimos e resultado auditável.",
   ["Consulte a fatura inicial já conferida. Compare os valores e a regra.","Esta operação é somente leitura."],
   "32,00 € reclamados, 28,00 € apurados e 4,00 € de diferença no cenário inicial.",[["Abrir fatura",()=>tourInvoiceView("conference",invoice)]]),
  tourStep("Consultar agente","Tool Calling — ferramentas autorizadas consultam resultados e evidência, sem mutação.",
   ["Abra a fatura de demonstração e clique Consultar agente.","Observe o trace, dados da API, citações e eventual abstenção."],
   "Explicação fundamentada ou abstenção explícita; nenhum pagamento ou alteração.",[["Abrir agente",()=>tourInvoiceView("agent",invoice)]]),
  tourStep("Explorar revisão e auditoria","Human-in-the-loop — a IA não decide contestações nem aprova guias.",
   ["Abra o catálogo filtrado por faturas com contestação. Escolha Workflow numa linha existente.","Observe a decisão, situação da guia e registos de auditoria. Se não houver resultados, consulte o workflow da fatura inicial e observe a situação atual."],
   "Apenas consulta de estados e decisões previamente registadas.",[["Faturas com contestação",tourCatalog],["Workflow da fatura inicial",()=>tourInvoiceView("workflow",invoice)]]),
  tourStep("Avaliar e documentar","Avaliação e rastreabilidade — métricas de retrieval, qualidade de respostas e cobertura de evidências.",
   ["Consulte os relatórios existentes e a documentação técnica. Observe a data e o corpus do benchmark.","Explore a referência OpenAPI; as escritas estão bloqueadas no ambiente remoto."],
   "Compreensão das limitações e do processo completo.",[["Avaliação da IA","/evaluation"],["Documentação","/docs"],["Referência OpenAPI","/api-reference"]])
 ];
}
function tourSteps(){return remote?tourRemote():tourLocal(tourState.ctx);}
function tourSync(){
 if(!tourState.active||state.busy)return;
 const count=tourSteps().length;
 $("tourPrev").disabled=tourState.step===0;
 $("tourNext").disabled=tourState.step===count-1;
}
function tourRender(){
 if(!tourState.active)return;
 const steps=tourSteps(),s=steps[tourState.step],count=steps.length,explored=tourState.explored;
 $("tourPosition").textContent="Etapa "+(tourState.step+1)+" de "+count;
 $("tourTitle").textContent=s.title;$("tourConcept").textContent=s.concept;
 $("tourDone").textContent=explored.has(tourState.step)?"Explorada":"Por explorar";
 $("tourDone").className="pill "+(explored.has(tourState.step)?"good":"neutral");
 $("tourInstructions").replaceChildren(...s.instructions.map(x=>element("li",x)));
 $("tourExpected").textContent="Observe: "+s.expected;
 const controls=$("tourActions");clear(controls);
 for(const [name,fn] of s.actions){
  if(typeof fn==="string"){
   const a=element("a",name,"tour-resource");a.href=fn;a.target="_blank";a.rel="noopener noreferrer";controls.append(a);
  }else{
   const b=element("button",name,"secondary");
   b.addEventListener("click",()=>{if(!state.busy&&tourState.active)fn();});controls.append(b);
  }
 }
 $("tourContextDetails").hidden=remote;
 const ctx=$("tourContext");clear(ctx);
 if(!remote)for(const [k,v] of [["Prestador",tourState.ctx.provider],["Autorização",tourState.ctx.auth],["Competência",tourState.ctx.cycle],["Documento",tourState.ctx.document],["Fatura",tourState.ctx.invoice]]){
  ctx.append(element("dt",k),element("dd",v));
 }
 const list=$("tourSteps");clear(list);
 steps.forEach((stage,i)=>{
  const li=element("li"),b=element("button",(explored.has(i)?"✓ ":"")+(i+1)+". "+stage.title,"tour-step"+(explored.has(i)?" tour-explored":""));
  if(i===tourState.step)b.setAttribute("aria-current","step");
  b.addEventListener("click",()=>tourMove(i));li.append(b);list.append(li);
 });
 $("tourProgress").max=count;$("tourProgress").value=explored.size;
 $("tourProgressText").textContent=explored.size+" de "+count+" exploradas"+(explored.size===count?" · Roteiro concluído":"");
 $("tourMark").textContent=explored.has(tourState.step)?"Desmarcar etapa":"Marcar como explorada";
 tourSync();
}
function tourMove(i){
 if(!tourState.active||state.busy||i<0||i>=tourSteps().length)return;
 tourState.step=i;tourRender();$("tourPanel").scrollIntoView?.({block:"start",behavior:"smooth"});
}
function tourStart(){
 if(state.busy||tourState.active)return;
 const cycle=$("tourCycle").value;
 if(!remote&&(!/^20[2-9][0-9]-(0[1-9]|1[0-2])$/.test(cycle)||cycle<"2027-01")){
  notice("Escolha uma competência entre 2027-01 e 2099-12.","error");return;
 }
 const tag=(Date.now().toString(36)+Math.random().toString(36).slice(2,7)).toUpperCase();
 tourState.ctx=remote?null:tourContext(cycle,tag);
 tourState.step=0;tourState.explored.clear();tourState.active=true;
 $("tourSetup").hidden=true;$("tourSidebarActive").hidden=false;$("tourPanel").hidden=false;
 tourRender();$("tourPanel").scrollIntoView?.({block:"start",behavior:"smooth"});
}
function tourStop(force=false){
 if(!tourState.active||state.busy&&!force)return;
 if(!force&&!window.confirm("Sair do roteiro e perder o progresso desta página? Os dados já guardados não serão eliminados."))return;
 tourState.active=false;tourState.step=0;tourState.ctx=null;tourState.explored.clear();
 $("tourSetup").hidden=false;$("tourSidebarActive").hidden=true;$("tourPanel").hidden=true;
 clear($("tourContext"));clear($("tourSteps"));clear($("tourActions"));$("tourProgress").value=0;
}
$("tourMode").textContent=remote?"Percurso de consulta para avaliadores.":"Percurso completo com dados fictícios.";
$("tourStart").addEventListener("click",tourStart);
$("tourStop").addEventListener("click",()=>tourStop());
$("tourPrev").addEventListener("click",()=>tourMove(tourState.step-1));
$("tourNext").addEventListener("click",()=>tourMove(tourState.step+1));
$("tourMark").addEventListener("click",()=>{
 if(!tourState.active||state.busy)return;
 if(tourState.explored.has(tourState.step))tourState.explored.delete(tourState.step);
 else tourState.explored.add(tourState.step);
 tourRender();
});
document.addEventListener("ccm-tokens-cleared",()=>tourStop(true));
