# CCM Lab — Fase 4A: correção de timeout e abstenção

Aplica-se à Fase 4 já instalada. O log do utilizador confirmou:
- probe Ollama OK;
- consulta FAR 2027: grounded, 1400 cêntimos, LAB-FAR v2.0 §2;
- consulta FAR 2026: grounded, 1200 cêntimos, LAB-FAR v1.0 §2;
- consulta Júpiter: o modelo classificou a ausência de evidência como grounded,
  citando fragmentos irrelevantes (falha de qualidade);
- consulta TEST: timeout na comunicação com Ollama;
- solicitação pública histórica: denied (comportamento correto);
- primeira execução API: llm_unavailable; segunda execução: grounded correto.

Não há prova nos logs de que o modelo tenha ficado sem memória. É necessário
observar o runtime se a falha persistir. O timeout de 300s era a configuração
anterior. Não mudar embeddings, modelos, base ou documentos.

## Instalação

Descompacte CCM-Lab-Fase4A.zip na raiz ccm-lab com substituição dos ficheiros:
docker-compose.yml, api/Dockerfile, api/app.py, api/rag.py,
tests/test_rag.py, tests/acceptance_fase4.py. README_FASE4A.md é novo.

```powershell
docker compose config --quiet
docker compose up -d --build
docker compose ps
```

Não execute down -v. Não precisa voltar a baixar o modelo, executar migrações,
reingerir documentos ou criar embeddings. O volume de cada container é preservado.

## Mudanças de configuração

- LLM_TIMEOUT 300 -> 600s por chamada HTTP.
- Gunicorn 660 -> 1320s; teste HTTP também 1320s para acomodar a segunda
  tentativa após uma saída inválida. Não há retentativa automática de timeout.
- num_predict 900 -> 512 tokens, contexto 8192 -> 6144, keep_alive 2m -> 5m.
- Prompt exige 1 a 3 citações curtas, 15..250 caracteres, resposta breve.
- Cabeçalhos de fontes sintéticas não são enviados ao LLM; continuam no
  ranking recuperado e o campo context_chunk_ids identifica os trechos enviados.
- Quando o modelo rotula uma alegação de ausência documental como grounded,
  a heurística conservadora converte em insufficient e descarta as citações.
  Não se usa um limiar de similaridade arbitrário nem se codifica uma resposta
  para Júpiter ou para os prazos fictícios de 7/12 dias.
- Em caso de erro, o log identifica endpoint, tempo decorrido e limite de espera.
  Diagnóstico opcional imprime contagens/duração da inferência, sem o prompt.

## 1. Retestar B (ausência de evidência)

```powershell
docker compose exec -T api python rag.py --query "Qual o nome do satelite ficticio de Jupiter nesta documentacao?" --scope FAR --as-of 2027-01-12
```
Esperado: insufficient, citations []. reason pode ser model_abstained,
absence_claim_guard ou citation_validation_failed.

## 2. Retestar C (conflito)

```powershell
docker compose exec -T -e LLM_DIAGNOSTICS=1 api python rag.py --query "Qual o prazo ficticio de contestacao? As fontes divergem?" --scope TEST --role analyst --as-of 2027-01-12
```

Esperado: conflict, resposta 7 e 12 dias, ambas fontes LAB-CONFLITO-A e LAB-CONFLITO-B.
Não se transforma uma falha de conflito em sucesso. Confirme se aparecem os
dois IDs nos resultados, se o tempo é aceitável e se as citações são efetivas.
Durações do Ollama são em nanossegundos (divida por 1e9 para segundos).

## 3. Regressão e aceitação

```powershell
docker compose exec -T api python tests/test_rag.py
docker compose exec -T api python tests/acceptance_fase4.py
```

Esperado: 15 testes unitários (4 novos sobre o incidente e contexto) e 7 de
aceitação. Todos os critérios de aceitação anteriores foram preservados.
Total previsto com os 36 dos grupos anteriores: 58. O tempo de execução dos
testes reais dependerá do hardware.

Se reutilizar o exec.ps1 para o exemplo HTTP, altere TimeoutSec 650 para 1320.

## Diagnóstico se C falhar novamente

Não apague volumes. Envie o resultado do comando C e estes comandos:

```powershell
docker compose logs --tail 100 llm api
docker stats --no-stream ccm-lab-llm-1 ccm-lab-api-1
docker compose exec -T llm ollama ps
docker compose exec -T api python retrieval.py --query "Qual o prazo ficticio de contestacao? As fontes divergem?" --scope TEST --role analyst --as-of 2027-01-12 --mode semantic --top-k 4
```

Isto separa retrieval de inferência e permite investigar gargalos/erro, incluindo
uso de memória, contexto e duração. Se o LLM voltar a responder depois de um
timeout, isso não prova a causa específica. Se estiver bloqueado, podemos
reiniciar somente o llm posteriormente sem apagar o modelo.

## Limites e validação

15 testes unitários, sintaxe, YAML e integridade do pacote foram validados.
Os testes de inferência real precisam ser executados no Windows. A regra de
abstenção é uma heurística em português, não um verificador geral de relevância
ou entailment; pode abstê-lo de alguma resposta negativa legítima. Preserva
a regra documentada "autorização não encontrada" em teste separado. Nenhuma
heurística permite que uma citação verdadeira sustente automaticamente toda
afirmação gerada. O modelo ainda precisa identificar o conflito real e a aceitação
confirma se o fez. Não considerar a Fase 4 aprovada até o teste real passar.
