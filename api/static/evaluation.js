"use strict";
const pct = n => Number.isFinite(n) ? (100*n).toFixed(1)+"%" : "—";
const secs = n => Number.isFinite(n) ? n.toFixed(2)+" s" : "—";
const ratio = o => o && o.total ? pct(o.passed/o.total)+" ("+o.passed+"/"+o.total+")" : "N/A";
function el(tag, value, cls) {
  const node=document.createElement(tag);
  if(value!==undefined) node.textContent=String(value);
  if(cls) node.className=cls;
  return node;
}
function table(container, headers, rows) {
  const wrapper=el("div",undefined,"table-wrap"), t=el("table"), head=el("thead"), tr=el("tr");
  for(const name of headers) {const th=el("th",name); th.scope="col"; tr.append(th);}
  head.append(tr);t.append(head);
  const body=el("tbody");
  for(const values of rows) {const row=el("tr"); for(const v of values) row.append(el("td",v));body.append(row);}
  t.append(body);wrapper.append(t);container.append(wrapper);
}
function meta(container, report) {
  container.append(el("p","Execução: "+report.generated_at+" · dataset v"+report.dataset_version+" · SHA-256 "+report.dataset_sha256,"metadata"));
}
// Native HTML meter charts: no third-party JS, no inline CSS, no fabricated values.
function bar(label,value,max,formatted,variant){
  const r=el("div",undefined,"chart-row");
  const name=el("span",label,"chart-label");
  const m=el("meter",undefined,"chart-meter "+variant);
  m.min=0;m.max=max;m.value=value;m.setAttribute("aria-label",label+" — "+formatted);
  r.append(name,m,el("span",formatted,"chart-number"));
  return r;
}
function chart(title,description){
  const card=el("section",undefined,"chart-card");
  card.append(el("h3",title),el("p",description,"metadata"));
  return card;
}
function retrievalCharts(container,report){
  const m=report.metrics,k=report.top_k;
  const card=chart("Qualidade por método","Escala fixa de 0 a 100% (MRR apresentado em percentagem).");
  const names={recall:"Recall@"+k,precision:"Precision@"+k,mrr:"MRR@"+k};
  for(const [key,name] of Object.entries(names)){
    card.append(el("h4",name));
    for(const [method,label] of [["keyword","Textual"],["semantic","Semântico"]]){
      if(Number.isFinite(m[method][key]))card.append(bar(label,m[method][key],1,pct(m[method][key]),method));
    }
  }
  const time=chart("Latência média de recuperação","Escala relativa ao método mais lento; inclui a codificação da consulta semântica.");
  const max=Math.max(m.keyword.seconds,m.semantic.seconds,0.001);
  for(const [method,label] of [["keyword","Textual"],["semantic","Semântico"]]){
    time.append(bar(label,m[method].seconds,max,(m[method].seconds*1000).toFixed(2)+" ms",method));
  }
  const grid=el("div",undefined,"evaluation-charts");grid.append(card,time);container.append(grid);
}
function liveCharts(container,report,names){
  const summary=chart("Critérios automáticos","Cada barra apresenta os casos aprovados sobre os casos aplicáveis.");
  for(const [key,label] of Object.entries(names)){
    const metric=report.metrics[key];
    if(metric&&metric.total>0)summary.append(bar(label,metric.passed,metric.total,ratio(metric),metric.passed===metric.total?"pass":"partial"));
    else summary.append(el("p",label+": N/A","metadata"));
  }
  const time=chart("Latência por cenário","Segundos de processamento local, sem espera na fila.");
  const max=Math.max(0.001,...report.cases.map(c=>c.seconds));
  for(const c of report.cases)time.append(bar(c.id,c.seconds,max,secs(c.seconds),c.passed?"pass":"partial"));
  const grid=el("div",undefined,"evaluation-charts");grid.append(summary,time);container.append(grid);
}
async function load(stage) {
  const container=document.getElementById(stage);
  try {
    const response=await fetch("/evaluation/report/"+stage,{cache:"no-store"});
    if(response.status===404){container.textContent="Ainda não executado.";return null;}
    if(!response.ok) throw Error("HTTP "+response.status);
    const report=await response.json();
    if(report.schema!==1 || report.stage!==stage) throw Error("Invalid report");
    container.replaceChildren();meta(container,report);
    if(stage==="retrieval"){
      container.append(el("p","Modelo: "+report.embedding_model+" · K="+report.top_k,"metadata"));
      const m=report.metrics;
      retrievalCharts(container,report);
      table(container,["Método","Recall@K","Precision@K","MRR@K","Tempo médio"],
        ["keyword","semantic"].map(k=>[k==="keyword"?"Textual":"Semântico",pct(m[k].recall),pct(m[k].precision),m[k].mrr.toFixed(3),secs(m[k].seconds)]));
      table(container,["Caso","Recall textual","Recall semântico","MRR textual","MRR semântico"],
        report.cases.map(r=>[r.id,pct(r.keyword.recall),pct(r.semantic.recall),r.keyword.mrr.toFixed(3),r.semantic.mrr.toFixed(3)]));
    }else{
      const names={automatic_pass:"Aderência automática",status:"Estado esperado",abstention:"Abstenção correta",citation_matches:"Referências correspondentes",citation_coverage:"Cobertura das referências",tools:"Tool Calling",facts:"Valores determinísticos"};
      container.append(el("p","Modelo: "+(report.model?report.model.name+" · "+report.model.digest:"não identificado")+" · tempo médio "+secs(report.metrics.mean_seconds),"metadata"));
      liveCharts(container,report,names);
      table(container,["Métrica","Resultado"],Object.entries(names).map(([k,v])=>[v,ratio(report.metrics[k])]));
      table(container,["Caso","Esperado","Obtido","Resultado","Critérios não cumpridos","Tempo","Prompt"],
        report.cases.map(r=>[r.id,r.expected,r.status,r.passed?"PASS":"FAIL",Object.entries(r.checks).filter(x=>!x[1]).map(x=>x[0]).join(", ")||"—",secs(r.seconds),r.prompt_version||"—"]));
    }
    return report;
  }catch(e){container.textContent="Não foi possível carregar o relatório. Consulte o operador.";return null;}
}
Promise.all([load("retrieval"),load("live")]).then(([a,b])=>{
  if(a&&b&&a.dataset_sha256!==b.dataset_sha256) document.getElementById("compatibility").textContent="Atenção: os dois relatórios foram gerados com versões diferentes do dataset. Execute novamente antes de comparar.";
});
