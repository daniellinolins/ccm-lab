# Fase 9.3 — Fecho de entrega e release v1.0.0

Este pacote altera apenas documentação. Aplicar na instalação original, não no clone de validação. Preservar .env, documentos locais e volumes. Não precisa reconstruir imagens: docs/project é montado nos dois serviços. Atualizar /docs com Ctrl+F5.

## 1. Gate antes de publicar

- Confirmar o resultado da instalação isolada (setup, 47 embeddings, aceitação, RAG, agente e UI). O operador indicou conclusão da Fase 9.2; não há nesta revisão os logs pormenorizados. Se algum teste falhou, resolver antes do tag.
- Confirmar que os relatórios de avaliação da instância publicada correspondem à execução real, não a dados fabricados.
- Confirmar que /health no host de consulta indica mode=remote após acesso autorizado.
- Em janela privada, confirmar que os dois hostnames e as rotas /docs, /evaluation, /health e /api/v1/invoices estão protegidos por Access. Testar com identidade de avaliador distinta: não deve entrar no admin.
- Confirmar que o token remoto não permite escrita de negócio e que não há acesso externo à base de dados ou ao Ollama. A fila pode ser utilizada por avaliadores. Não enviar tokens administrativos. Se o Access não estiver verificado, não partilhar a URL.
- Não tornar o GitHub público automaticamente: rever o conteúdo e todo o histórico antes de qualquer mudança de visibilidade. Manter privado e convidar contas GitHub autorizadas é a opção recomendada.

No PowerShell da instalação original:

```powershell
docker compose --profile remote ps
docker compose exec -T api python tests/check_release_config.py --exposed-admin
docker compose --profile remote exec -T remote python tests/check_release_config.py
docker compose exec -T api python tests/acceptance_fase91.py
docker compose --profile remote exec -T remote python tests/acceptance_fase91.py
```

As verificações de configuração não validam o Cloudflare Access. Se o admin não estiver exposto, o teste local pode ser executado sem --exposed-admin.

## 2. Rever conteúdo Git e confirmar versão

```powershell
git status
git branch --show-current
git ls-files -ci --exclude-standard
git log --all --full-history -- .env docs/original exec.ps1
git log --all --name-only --format=
```

A primeira lista identifica ficheiros atualmente rastreados apesar de ignorados. A revisão do histórico deve incluir todos os nomes e conteúdos relevantes, recorrendo a um scanner de segredos se disponível; os comandos não certificam ausência de segredos. Se encontrar credenciais ou documentos indevidos, parar; revogar qualquer segredo exposto e avaliar a remediação do histórico, sem forçar push automaticamente. Não enviar credenciais ao assistente. Confirmar que a branch é main.

## 3. Commit e tag

```powershell
git add -- README.md CHANGELOG.md README_FASE9_3.md RELEASE_NOTES.md docs/project/01-requisitos.md docs/project/04-instalacao.md docs/project/07-testes.md docs/project/10-entrega.md docs/project/index.html
git diff --cached --stat
git diff --cached --check
git diff --cached
git commit -m "docs: close CCM Lab v1.0.0"
git push origin main
git status
git tag --list v1.0.0
git ls-remote --tags origin refs/tags/v1.0.0
```

Rever o diff antes do commit. Se existir tag local ou remoto, confirmar para qual commit aponta; não sobrescrever. Se nenhum existir e todos os gates estiverem aprovados:

```powershell
git tag -a v1.0.0 -m "CCM Lab - primeira versao de demonstracao"
git push origin v1.0.0
git show --no-patch v1.0.0
```

## 4. Criar GitHub Release

No repositório, abrir Releases e criar uma release associada ao tag existente v1.0.0. Título sugerido: CCM Lab v1.0.0 — Laboratório de conferência e IA generativa. Usar RELEASE_NOTES.md como descrição. Rever e publicar apenas após os gates. O GitHub disponibiliza o arquivo do código associado ao tag; não anexar a pasta de trabalho, .env, PDFs ou volumes.

URL esperada, após criação: https://github.com/daniellinolins/ccm-lab/releases/tag/v1.0.0.

## 5. Partilhar

Enviar ao avaliador a URL do repositório/release, o endereço de consulta https://ccm-lab.vohuprojects.com/ e, se útil, /docs. Conceder acesso GitHub e Cloudflare apenas às identidades autorizadas. Enviar o token remoto por canal separado, revogar/substituir depois da avaliação; não utilizar o token administrativo como credencial de demonstração. Informar que o modelo local pode demorar minutos e que os dados são fictícios. O ambiente administrativo deve permanecer local ou restrito ao responsável.

Não presumir que o avaliador consegue entrar apenas por receber o link: validar com uma conta de teste autorizada. A release/tag não altera a instância Docker em execução. O clone isolado pode continuar parado para libertar recursos.
