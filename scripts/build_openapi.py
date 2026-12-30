"""Generate OpenAPI 3.0.3 for actual routes. No external dependencies."""
import json,base64
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
S={"type":"string"}; I={"type":"integer"}; B={"type":"boolean"}
DATE={"type":"string","format":"date"}; MONTH={"type":"string","pattern":"^[0-9]{4}-(0[1-9]|1[0-2])$"}
AREAS={"type":"string","enum":["FAR","MCDT","CRD","TER","DIA","CCI"]}
def obj(props,required=None):
 return {"type":"object","properties":props,"required":list(props) if required is None else required,"additionalProperties":False}
def arr(s):return {"type":"array","items":s}
def en(*values):return {"type":"string","enum":list(values)}
def ref(name):return {"$ref":"#/components/schemas/"+name}
schemas={
 "Area":obj({"code":AREAS,"name":S}),
 "Provider":obj({"id":S,"name":S,"enabled":B,"areas":arr(AREAS)}),
 "Service":obj({"area_code":AREAS,"service_code":S,"unit":S,"enabled":B}),
 "Authorisation":obj({"id":S,"provider_id":S,"area_code":AREAS,"service_code":S,"valid_from":DATE,"valid_to":DATE,"enabled":B}),
 "Cycle":obj({"id":MONTH,"status":en("open","review","closed")}),
 "CycleRead":obj({"id":MONTH,"status":en("open","review","closed"),"service_month":DATE}),
 "Invoice":obj({"id":S,"provider_id":S,"area_code":AREAS,"cycle_id":MONTH,"channel":en("api","portal","scan"),"lines":arr(obj({"id":S,"service_code":S,"service_date":DATE,"quantity":I,"claimed_unit_cents":I,"authorisation_ref":S,"support_ref":S},["id","service_code","service_date","quantity","claimed_unit_cents"]))}),
 "Knowledge":obj({"question":S,"scope":en("FAR","MCDT","CRD","TER","DIA","CCI","ALL"),"source":en("synthetic"),"as_of":DATE,"top_k":I,"include_common":B,"document_id":S},["question","scope","as_of"]),
 "LibraryUpload":obj({"document_id":S,"title":S,"area":en("FAR","MCDT","CRD","TER","DIA","CCI","ALL"),"version":S,"valid_from":DATE,"valid_to":dict(DATE,nullable=True),"filename":S,"content_base64":{"type":"string","format":"byte"},"confirm":B}),
 "Agent":obj({"invoice_id":S,"question":S}),
 "Dispute":obj({"id":S,"line_id":S,"reason":S}),
 "Decision":obj({"confirm":B,"decision":en("maintain_result","review_required"),"note":S}),
 "Approval":obj({"confirm":B,"expected_total_cents":I,"note":S}),
 "Error":obj({"error":S}),
}
paths={}
def param(name,where="query",schema=S,example=None):
 p={"name":name,"in":where,"required":where=="path","schema":schema}
 if example is not None:p["example"]=example
 return p
def add(path,method,title,role,remote=False,params=(),body=None,example=None,response=None,success=("200",)):
 op={"summary":title,"x-lab-role":role,"x-remote":remote,"security": [{"bearerAuth":[]}] if role!="none" else [],
     "parameters":list(params),"responses":{c:{"description":"Resultado HTTP "+c,**({"content":{"application/json":{"schema":response}}} if response else {})} for c in success}}
 for c,desc in [("400","Pedido inválido"),("401","Token inválido"),("403","Não autorizado"),("404","Não encontrado"),("409","Conflito de estado"),("429","Limite de IA"),("503","Serviço indisponível")]:
  op["responses"][c]={"description":desc}
 if body:
  op["requestBody"]={"required":True,"content":{"application/json":{"schema":body,**({"example":example} if example else {})}}}
 paths.setdefault(path,{})[method]=op
prefix="/api/v1"
add("/health","get","Saúde","none",True)
entities=[("areas","Area","FAR",{"code":"FAR","name":"Farmácias"}),("providers","Provider","DEMO-FAR-01",{"id":"DEMO-EXEMPLO-01","name":"Prestador fictício","enabled":True,"areas":["FAR"]}),("services","Service","FAR~DEMO-MED-01",{"area_code":"FAR","service_code":"DEMO-EXEMPLO-01","unit":"unidade","enabled":True}),("authorisations","Authorisation","AUTH-DEMO-FAR-2027",{"id":"AUTH-DEMO-EXEMPLO","provider_id":"DEMO-FAR-01","area_code":"FAR","service_code":"DEMO-MED-01","valid_from":"2027-01-01","valid_to":"2027-01-31","enabled":True}),("cycles","Cycle","2027-01",{"id":"2030-01","status":"open"})]
for entity,schema,key,example in entities:
 path=prefix+"/master/"+entity
 params=[param("q"),param("page",schema=I,example=1)]
 if entity in ("providers","services","authorisations"):params.extend([param("area",schema=AREAS),param("enabled",schema=en("true","false"))])
 if entity=="authorisations":params.append(param("provider"))
 read=ref("CycleRead" if entity=="cycles" else schema)
 add(path,"get","Listar "+entity,"operator",True,params,response=obj({"items":arr(read),"page":I,"page_size":I,"has_next":B}))
 if entity!="areas":add(path,"post","Criar "+entity,"operator",body=ref(schema),example=example,response=read,success=("201",))
 pp=[param("key","path",example=key)]
 add(path+"/{key}","get","Consultar "+entity,"operator",True,pp,response=read)
 add(path+"/{key}","put","Alterar "+entity,"operator",params=pp,body=ref(schema),example=example,response=read)
def p(name,example):return [param(name,"path",example=example)]
inv=p("invoice_id","INV-DEMO-TEST-FAR27")
add(prefix+"/areas","get","Áreas existentes","public",True)
add(prefix+"/areas/{code}/services","get","Serviços por área","public",True,p("code","FAR"))
add(prefix+"/providers/{provider_id}","get","Prestador por ID","public",True,p("provider_id","DEMO-FAR-01"))
add(prefix+"/authorisations/{ref}","get","Autorização por ID","public",True,p("ref","AUTH-DEMO-FAR-2027"))
add(prefix+"/invoices","get","Listagem anterior de faturas","operator",True)
add(prefix+"/invoices/catalog","get","Catálogo filtrado de faturas","operator",True,[param(x) for x in ("q","area","cycle","status","dispute","guide","page")])
add(prefix+"/invoices","post","Receber fatura fictícia","operator",body=ref("Invoice"),example={"id":"INV-DEMO-EXPLORER","provider_id":"DEMO-FAR-01","area_code":"FAR","cycle_id":"2027-01","channel":"api","lines":[{"id":"L1","service_code":"DEMO-MED-01","service_date":"2027-01-12","quantity":2,"claimed_unit_cents":1600,"authorisation_ref":"AUTH-DEMO-FAR-2027","support_ref":"DOC-DEMO-EXPLORER"}]},success=("200","201"))
add(prefix+"/cycles/{cycle_id}/conference","post","Conferir ciclo","operator",params=p("cycle_id","2027-01"))
for suffix,title in [("results","Resultado da fatura"),("guide","Situação da guia"),("disputes","Contestações da fatura"),("audit","Auditoria da fatura")]:
 add(prefix+"/invoices/{invoice_id}/"+suffix,"get",title,"operator",True,inv)
add(prefix+"/invoices/{invoice_id}/disputes","post","Abrir contestação","operator",params=inv,body=ref("Dispute"),example={"id":"DSP-DEMO-EXPLORER","line_id":"L1","reason":"Motivo fictício"},success=("200","201"))
add(prefix+"/invoices/{invoice_id}/guide/approve","post","Aprovar guia simulada","approver",params=inv,body=ref("Approval"),example={"confirm":True,"expected_total_cents":2800,"note":"Aprovação fictícia"},success=("200","201"))
dp=p("dispute_id","DSP-DEMO-EXPLORER")
add(prefix+"/disputes/{dispute_id}","get","Consultar contestação","operator",True,dp)
add(prefix+"/disputes/{dispute_id}/review","post","Iniciar revisão","operator",params=dp)
add(prefix+"/disputes/{dispute_id}/decision","post","Decisão humana","approver",params=dp,body=ref("Decision"),example={"confirm":True,"decision":"maintain_result","note":"Revisão fictícia"})
library=prefix+"/library"
lp=p("version_id","1")
add(library,"get","Listar biblioteca documental","operator",True,[param("q"),param("area"),param("page",schema=I)])
add(library,"post","Carregar documento fictício","operator",body=ref("LibraryUpload"),example={"document_id":"LAB-UP-EXPLORER","title":"Protocolo Aurora","area":"ALL","version":"1.0","valid_from":"2028-01-01","valid_to":None,"filename":"aurora.md","content_base64":base64.b64encode("DOCUMENTO FICTÍCIO\n\n## Regra experimental\nCódigo fictício AURORA-VERDE.".encode()).decode(),"confirm":True},success=("201",))
add(library+"/{version_id}","get","Consultar versão","operator",True,lp)
add(library+"/{version_id}/chunks","get","Visualizar fragmentos autorizados","operator",True,lp+[param("page",schema=I)])
add(library+"/{version_id}/{action}","post","Processar, indexar, publicar ou rejeitar versão gerida","operator",params=lp+[param("action","path",en("process","index","publish","reject"),"process")],body=obj({"confirm":B}),example={"confirm":True})
knowledge={"question":"Qual o teto fictício do medicamento?","scope":"FAR","as_of":"2027-01-12"}
agent={"invoice_id":"INV-DEMO-TEST-FAR27","question":"Explique a regra aplicada."}
for name,role,schema,example in [("knowledge","public","Knowledge",knowledge),("agent","operator","Agent",agent)]:
 add(prefix+"/jobs/"+name,"post","Enviar tarefa "+name,role,True,body=ref(schema),example=example,success=("202",))
 add(prefix+"/"+name+"/ask","post","Consulta síncrona "+name,role,body=ref(schema),example=example)
add(prefix+"/jobs/{job_id}","get","Consultar tarefa (mesmo token da submissão)","job",True,p("job_id","UUID-da-tarefa"))
spec={"openapi":"3.0.3","info":{"title":"CCM Lab API","version":"0.8.1c","description":"Laboratório fictício. Em remote, apenas operações x-remote=true e token de consulta."},"servers":[{"url":"/"}],"paths":paths,"components":{"securitySchemes":{"bearerAuth":{"type":"http","scheme":"bearer"}},"schemas":schemas}}
(ROOT/"api/static/openapi.json").write_text(json.dumps(spec,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
