"""Non-disclosing local/remote deployment checks, run inside API container.
Does not read or print secrets, except to check environment values in memory.
"""
import argparse, os, sys
DEFAULTS={"ccm-lab-local-demo","ccm-lab-operator-demo","ccm-lab-approver-demo"}
def checks(env, exposed_admin=False):
    mode=env.get("LAB_MODE","local")
    findings=[]
    def add(ok,name):findings.append((bool(ok),name))
    add(mode in {"local","remote"},"LAB_MODE reconhecido")
    if mode=="remote":
        t=env.get("LAB_REMOTE_TOKEN","");p=env.get("DB_PASSWORD","")
        add(env.get("DB_USER")=="ccm_remote","Conta PostgreSQL remota dedicada")
        add(len(t)>=32 and t.isascii() and t==t.strip() and t not in DEFAULTS,"Token remoto com comprimento adequado")
        add(len(p)>=24 and p!=t,"Senha PostgreSQL remota distinta (mínimo recomendado: 24 caracteres)")
        add(not any(env.get(k) for k in ("LAB_API_TOKEN","LAB_OPERATOR_TOKEN","LAB_APPROVER_TOKEN")),"Sem tokens administrativos no container remoto")
    elif mode=="local":
        vals=[env.get(k,"") for k in ("LAB_API_TOKEN","LAB_OPERATOR_TOKEN","LAB_APPROVER_TOKEN")]
        add(all(vals) and len(set(vals))==3,"Três tokens administrativos explícitos e distintos")
        if exposed_admin:
            add(all(len(t)>=32 and t.isascii() and t==t.strip() and t not in DEFAULTS for t in vals),"Tokens administrativos fortes (mínimo recomendado: 32 caracteres)")
        else:
            findings.append((True,"Modo local: não comprova proteção de nenhum hostname público"))
    return findings
def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exposed-admin",action="store_true",help="Require stronger tokens if admin is published via tunnel")
    args=parser.parse_args()
    outcomes=checks(os.environ,args.exposed_admin)
    for ok,name in outcomes:print(("OK" if ok else "REVER")+" — "+name)
    print("Sem valores de credenciais. O comprimento não demonstra aleatoriedade; valide Cloudflare Access separadamente.")
    return 0 if all(ok for ok,_ in outcomes) else 1
if __name__=="__main__":sys.exit(main())
