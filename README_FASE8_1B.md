# Fase 8.1B — Dados mestres e referência da API
Atualização incremental para 8.1A. Inclui migração aditiva 008, não modifica documentos, embeddings, relatórios existentes nem regras executáveis. Não apague volumes ou .env. Não edite os cadastros seed usados nos testes: crie novos registos fictícios.

## Instalar no projeto existente
Aguarde a conclusão dos jobs da IA e evite concorrência de operações durante a atualização. Extraia o ZIP na raiz.
```powershell
docker compose exec -T db psql -X -U ccm_lab -d ccm_lab -v ON_ERROR_STOP=1 -f /migrations/008_master_data.sql
docker compose --profile remote up -d --build api worker remote
docker compose --profile remote ps
docker compose exec -T api python tests/test_master.py
docker compose exec -T api python tests/acceptance_fase81b.py
docker compose --profile remote exec -T remote python tests/acceptance_fase81b.py
docker compose exec -T api python tests/acceptance_fase1.py
docker compose exec -T api python tests/acceptance_fase5a.py
docker compose --profile remote exec -T remote python tests/acceptance_fase81a.py
```
Resultados esperados: 7 unitários; 5 de aceitação local, 3 de aceitação remota (2 skips esperados por serem testes de escrita); regressões 8, 12 e 6. **Os testes locais de aceitação criam novos dados fictícios exclusivos** e desativam os cadastros de teste, sem apagar registos. O teste de regressão 5A usa os cenários anteriores de faturação. Não executa Ollama. A migração pode ser repetida. Em clone novo setup.ps1 já a aplica.

Opcional, se Node estiver instalado:
```powershell
node tests/test_master_ui.js
node tests/test_master_ui.js --remote
node tests/test_ui_mock.js
node tests/test_ui_mock.js --remote
```

## Cenário manual
1. Ambiente administrativo, token de operador. Abra Dados mestres > Áreas. Consulte os seis domínios. Não altere códigos.
2. Prestadores > Novo registo: DEMO-TOUR-01, nome Prestador fictício Tour, ativo, área FAR. Guarde. Pesquise pelo ID e edite o nome.
3. Catálogo de serviços > Novo registo: área FAR (autocomplete), código DEMO-TOUR-SRV, unidade sessão, ativo. Guarde.
4. Autorizações > Novo registo: AUTH-DEMO-TOUR-01, área FAR, prestador DEMO-TOUR-01 e serviço DEMO-TOUR-SRV (autocomplete filtrado), vigência 2027-01-01 a 2027-01-31, ativa. Guarde.
5. Ciclos > Novo registo: competência 2031-02, estado aberto. Pode alterar estado quando vazio; fechar é definitivo. Use outra competência se já existir.
6. Verifique a referência da API, selecione GET /api/v1/master/authorisations, filtre por area FAR e q AUTH-DEMO-TOUR-01, informe o token de operador e execute. Confirme HTTP 200.
7. Ambiente remoto: utilize o token de consulta, pesquise os novos cadastros. Não há Novo registo/Guardar. O teste HTTP confirma POST/PUT bloqueados.
8. Teste desativar uma autorização ou serviço apenas do Tour. Não altere seed nem regras da Fase 8.

## Limites intencionais
- Seis áreas fixas (edição de descrição), porque motor de conferência, health checks e escopos do RAG dependem destes domínios. Não há delete físico.
- Serviço novo não tem policy_rule automaticamente; conferência fica em revisão manual. Desativar serviço impede novas faturas, sem recalcular as já recebidas. Desativar autorização afeta a validação de linhas pendentes.
- Ciclos com faturas não podem ter estado alterado neste CRUD. Autorizações já referidas por fatura não podem alterar vínculos/vigência; criar nova autorização em vez disso. Associações do prestador só podem ser acrescentadas.
- OpenAPI 3.0.3 com explorador interativo nativo (não Swagger UI original). A especificação pode ser importada no Swagger UI. Não há dependência/CDN adicional.
- O formulário de faturação completo, biblioteca documental, upload e tour assistido ficam nas próximas fases. O cadastro de faturas existente continua pelo JSON.

## Git
```bash
git status
git add .
git diff --cached --stat
git commit -m "feat: add master data forms and OpenAPI explorer"
git push
```
Não publique .env, PDFs ou relatórios locais.
