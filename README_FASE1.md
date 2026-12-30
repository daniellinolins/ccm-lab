# CCM Lab — Fase 1: Infraestrutura e API básica

Projeto independente de aprendizagem. Não é um produto da SPMS. Não contém dados pessoais nem regras de negócio reais. Os dados e autorizações presentes nas APIs são exemplos fictícios.

## 1. Instalação incremental (Windows / PowerShell)

Extraia o ZIP diretamente na pasta já existente ccm-lab. Não crie uma nova subpasta. A entrega acrescenta ficheiros e não substitui schema.sql, catalogo_demo.csv, os 11 Markdown, o manifesto, os PDFs originais, contratos.md ou aceitacao.md.

Na raiz do projeto:

```powershell
Copy-Item .env.example .env
docker compose config --quiet
docker compose up -d --build
docker compose ps
```

A primeira execução descarrega as imagens e instala dependências. Espere ambos os serviços ficarem healthy. Se houver erro, consulte:

```powershell
docker compose logs --tail 100 db api
```

A API está acessível apenas no localhost, porta 8097. O PostgreSQL está na rede interna do Compose; não expõe porta no host.

## 2. Verificação manual

```powershell
Invoke-RestMethod http://localhost:8097/health
$headers = @{ Authorization = 'Bearer ccm-lab-local-demo' }
Invoke-RestMethod http://localhost:8097/api/v1/areas -Headers $headers
Invoke-RestMethod http://localhost:8097/api/v1/areas/FAR/services -Headers $headers
Invoke-RestMethod http://localhost:8097/api/v1/providers/DEMO-FAR-01 -Headers $headers
Invoke-RestMethod http://localhost:8097/api/v1/authorisations/AUTH-DEMO-1 -Headers $headers
```

O health deve devolver status ok, database ccm_lab, pgvector com a versão instalada e areas igual a 6.

## 3. Testes automatizados

```powershell
docker compose exec -T api python tests/acceptance_fase1.py
```

Resultado esperado: Ran 8 tests; OK. Testa ligação ao PostgreSQL e extensão vector, áreas, catálogo, prestador, autorização, erros 404, 401 sem token e tratamento de entrada com apóstrofo por SQL parametrizado.

Verifique também SQL diretamente:

```powershell
docker compose exec -T db psql -U ccm_lab -d ccm_lab -c "SELECT * FROM area ORDER BY code;"
docker compose exec -T db psql -U ccm_lab -d ccm_lab -c "SELECT extname, extversion FROM pg_extension WHERE extname='vector';"
```

## 4. Conceitos

- Docker Compose: define serviços, rede interna, dependências e volumes.
- PostgreSQL: modelo relacional, PK/FK, transações e persistência.
- pgvector: extensão habilitada; nenhum embedding é criado nesta fase.
- API REST: contratos HTTP, JSON, status codes, parâmetros e isolamento entre camadas.
- SQL parametrizado: separa dados de comandos SQL.
- Health check: diferencia serviço em execução de serviço pronto para responder.
- Readiness: a API espera que o banco termine a inicialização.
- Testes de integração: validam a API real conectada ao banco.
- Token: controle de acesso binário ao laboratório, não autenticação individual nem RBAC. Os valores do .env.example são apenas locais e não devem ser usados em produção.

## 5. Persistência e cuidados

Scripts 00-extension.sql, schema.sql e 02-seed.sql são executados na primeira inicialização de um volume vazio. O catálogo CSV fornece as seis áreas. Os tetos do CSV não são aplicados nesta fase.

Para parar sem remover dados: docker compose stop.
Para iniciar novamente: docker compose up -d.
Para remover containers mantendo os dados: docker compose down.

Não execute docker compose down -v sem intenção de apagar todos os dados deste laboratório. Não há migrações incrementais nesta fase; serão introduzidas antes das alterações de esquema.

## 6. Limites e próximos passos

Apenas GET /health e quatro rotas de leitura estão implementadas. Não há receção de faturas, regras financeiras, ingestão, IA, RBAC, guia de pagamentos nem agentes. Os 20 testes de domínio da Fase 0 continuam pendentes de implementação. Os PDFs permanecem nos ficheiros originais, não são enviados a nenhum serviço.

A próxima entrega, após a aprovação da Fase 1, será ingestão e chunking de PDF e Markdown, com metadados e proveniência. Ainda não será necessário contratar ou configurar um LLM.

Validação na entrega: sintaxe Python, estrutura YAML e composição do ZIP verificadas. Execução real de containers/testes depende do Docker do utilizador.
