# Fase 9.1A — Tokens introduzidos manualmente

Remove o botão "Usar tokens de demo" e o respetivo preenchimento automático.
O utilizador deve introduzir os tokens efetivos do .env nos campos correspondentes.
O modo remoto continua a aceitar exclusivamente o token remoto dedicado.

## Aplicação

Extrair o pacote na raiz do projeto, substituindo os ficheiros existentes.
Não alterar .env, não executar migrações e não remover volumes.

```powershell
docker compose --profile remote up -d --build api remote
docker compose exec -T api python tests/acceptance_fase91.py
docker compose --profile remote exec -T remote python tests/acceptance_fase91.py
```

Atualizar o navegador com Ctrl+F5, introduzir os tokens (sem prefixo Bearer)
e consultar uma fatura. O botão de limpeza dos tokens continua disponível.
Não enviar tokens administrativos para avaliadores nem publicá-los no Git.

## Validação

Testes Node.js de interface, roteiro, cadastros e avaliação executados em
ambiente simulado. Os testes HTTP acima devem ser executados no Docker local.
