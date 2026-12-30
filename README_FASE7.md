# CCM Lab — Fase 7: interface web local

Fase 6 aprovada: 12 unitários, 6 integração e 12 regressão da 5A.
A interface utiliza Flask para servir HTML/CSS/JavaScript na mesma origem
da API existente. Não há servidor frontend adicional, dependências JS,
migração ou mudanças no RAG, agente, cálculos, modelo ou workflow.

## Instalar

Extrair o pacote na raiz ccm-lab. Substituir api/app.py e api/Dockerfile.
A pasta api/static e os testes são novos. Mantém Compose, .env, documentos,
modelos e dados intactos.

```powershell
docker compose up -d --build api
docker compose ps
Invoke-RestMethod http://localhost:8097/health
docker compose exec -T api python tests/acceptance_fase7.py
```

Esperado: 6 testes de integração novos, sem LLM. O teste utiliza uma fatura
e a auditoria dos cenários já validados na Fase 6.

Abrir no navegador local:

    http://localhost:8097

Clicar em **Usar tokens de demo** no painel lateral, se mantiver os valores
de .env do laboratório. Se personalizados, inserir os três tokens manualmente
e clicar Atualizar lista/Consultar. Os tokens permanecem apenas nos campos
da página e não são gravados pela aplicação em storage, cookies ou URLs.
O token de aprovador não é usado para consultar nem para chamar agentes.
A ligação é local (127.0.0.1), não exponha na internet.

## Roteiro da entrevista

1. Conferência: consultar INV-DEMO-TEST-FAR27. Ver valores de 32,00,
   28,00 e 4,00 euros, razão DEMO-TETO, LAB-FAR v2.0 §2. Examinar JSON.
2. Conhecimento RAG: consultar o teto fictício do medicamento com data
   2026-12-10; mudar para 2027-01-12 e consultar novamente. A evidência
   deve indicar a versão e teto respetivos. O modelo pode abster-se.
3. Agente financeiro: reutilizar a fatura FAR27. A resposta inclui os
   valores calculados, o trace de get_invoice_results e get_invoice_policy,
   citações verificadas, modelo e JSON. A inferência em CPU pode demorar
   vários minutos; a interface apresenta o tempo decorrido e evita pedidos
   simultâneos desta página.
4. Revisão e guias: selecionar INV-DEMO-TEST-WF-KEEP para examinar uma
   contestação concluída, guia simulada e registo de auditoria.
5. Demonstração nova: em Conferência, editar o JSON com um ID único
   INV-DEMO-UI-..., receber e conferir o ciclo. Em Revisão e guias,
   abrir Registar nova contestação, selecionar linha, introduzir motivo
   e ID único. Ver que a guia fica bloqueada. Iniciar revisão. Escolher
   Manter resultado, preencher nota e assinalar confirmação; registar
   decisão com o token de aprovador. Confirmar o novo total, nota e
   checkbox da guia; autorizar guia simulada. A alternativa Revisão
   necessária mantém a guia bloqueada.
6. Ver a sequência de eventos na auditoria. As minutas são determinísticas
   e não enviadas; não há pagamentos reais.

## Limites e testes

A UI não altera os contratos anteriores. Foram adicionadas apenas três
consultas GET para listar faturas (até 100, seleção manual por ID disponível),
listar contestações e consultar auditoria (até 200 eventos por fatura).
CSP de mesma origem e renderização com textContent, sem HTML vindo dos
modelos ou dos dados. Os tokens são de laboratório, não autenticação real.
A UI não cria papéis reais, não tem login/gestão de sessão de produção,
não cancela uma inferência no servidor. As decisões são realizadas somente
pelas APIs que já validámos, e a verificação final é do backend.

Testes locais: sintaxe JS/Python, referências HTML e script de interações
com DOM/API simulados, sem dependências npm. Opcional no host se Node.js
já estiver instalado (não é necessário instalar para executar o laboratório):

    node tests/test_ui_mock.js

Não foi possível iniciar um navegador real neste ambiente: faltava o
executável Chromium. O mock não verifica a aparência visual. A integração
HTTP/PostgreSQL e o teste visual no navegador do operador ainda são
necessários. O mock não substitui os 6 testes HTTP acima.
