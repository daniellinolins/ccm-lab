# Fase 7.1A — Primeiro commit e GitHub

Este pacote não muda o código da API, os containers, a configuração .env
ou a base de dados. Extrair na raiz ccm-lab. O README.md substitui o
README inicial da Fase 0, preservado em README_FASE0.md.

## 1. Criar repositório vazio no GitHub

Em https://github.com/new escolher nome ccm-lab, visibilidade Private
(inicialmente), sem README, .gitignore ou licença gerados pelo GitHub.
Copiar URL HTTPS do repositório. Não publicar nem convidar avaliadores
antes de concluir as verificações e a instalação reproduzível.

## 2. Preparar Git local (PowerShell)

```powershell
Set-Location 'D:\SSD_DEV\windows\projects\ccm-lab'
git --version
Test-Path .git
git rev-parse --show-toplevel
```

Se não existir .git e rev-parse indicar não ser um repositório:
```powershell
git init -b main
```
Se já existir Git nesta pasta ou num diretório pai, parar para verificar
a raiz, branch e histórico; não reinicializar ou forçar push.

Se for preciso configurar a identidade:
```powershell
git config user.name "Daniel Lino Lins"
git config user.email "SEU_EMAIL_VERIFICADO_OU_NOREPLY_DO_GITHUB"
```

## 3. Rever antes de preparar o commit

```powershell
git check-ignore -v -- .env docs/original/probe.pdf
git status --short --untracked-files=all
git add -n -- .gitignore .gitattributes .env.example README.md README_GIT.md CHANGELOG.md 'README_FASE*.md' api db docs examples tests
```

A simulação não modifica o índice. Confirmar que não aparecem credenciais,
documentos originais, dumps, backups, logs, certificados, dados reais
ou ficheiros locais. Rever também o conteúdo dos ficheiros permitidos.
As exclusões não eliminam ficheiros locais nem removem ficheiros já
rastreados. Um .gitignore não é um scanner de segredos.

Quando estiver correto:
```powershell
git add -- .gitignore .gitattributes .env.example README.md README_GIT.md CHANGELOG.md 'README_FASE*.md' api db docs examples tests
git diff --cached --name-only
git diff --cached --stat
git diff --cached --check
```

Rever o conteúdo com git diff --cached (não partilhar eventuais segredos).
Se aparecer qualquer ficheiro indevido, não fazer commit ou push; remover
do índice antes de prosseguir. Os caminhos acima devem existir na pasta
conforme as fases entregues.

## 4. Primeiro commit

```powershell
git commit -m "chore: consolidate CCM Lab through phase 7"
git status
```

## 5. Associar GitHub e publicar

Verificar git remote -v; se não houver origin:
```powershell
git remote add origin https://github.com/SEU-USUARIO/ccm-lab.git
git remote -v
git push -u origin main
```

Substituir SEU-USUARIO pelo teu utilizador real. A autenticação HTTPS pode
abrir o navegador através do Git Credential Manager. Não inserir password
ou token na URL nem enviar credenciais ao assistente. Caso já exista um
origin diferente ou ocorra erro de histórico/divergência, parar e enviar
somente a mensagem de erro sem dados sensíveis; nunca usar --force.

## 6. Próximas atualizações

Depois de extrair a próxima entrega na pasta existente:
```powershell
git status
git diff
# adicionar explicitamente somente os ficheiros novos/alterados revisados
git add -- CAMINHOS_REVISADOS
git diff --cached --stat
git commit -m "docs: add project documentation"
git push
```

git status / git diff não mostram o conteúdo dos ficheiros ainda não
rastreados; rever esses ficheiros separadamente antes de os adicionar.
A Fase 7.1B inclui o perfil sintético e scripts de instalação; siga docs/project/04-instalacao.md. Mantenha o repositório privado até validar o clone limpo e rever credenciais, conteúdo e permissões.
