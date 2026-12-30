# Fase 8.1C — Biblioteca documental e ciclo de publicação

Esta entrega incremental pressupõe a Fase 8.1B. Não altera cálculos financeiros, regras de pagamento, documentos iniciais, .env nem volumes. Todas as novas fontes são expressamente fictícias e autorizadas.

## 1. Atualizar (PowerShell na raiz)
Extraia o ZIP sobre a pasta ccm-lab mantendo a estrutura e substituindo os ficheiros presentes. Execute:

```powershell
docker compose exec -T db psql -X -U ccm_lab -d ccm_lab -v ON_ERROR_STOP=1 -f /migrations/009_document_library.sql
docker compose --profile remote up -d --build api worker remote
docker compose --profile remote ps
```

Não use down -v. Sem perfil remoto, basta docker compose up -d --build api worker.
Para instalações novas, scripts/setup.ps1 aplica a migração automaticamente. O papel ccm_remote existente recebe SELECT apenas nas novas views públicas. Para configurar um novo papel, siga README_FASE7_2B.md.

## 2. Testes
```powershell
docker compose exec -T api python tests/test_library.py
docker compose exec -T api python tests/test_rag.py
docker compose exec -T api python tests/test_jobs.py
docker compose exec -T api python tests/acceptance_fase81c.py
docker compose --profile remote exec -T remote python tests/acceptance_fase81c.py
```

A aceitação local cria um documento fictício com ID aleatório e três versões (duas publicadas, uma rejeitada); não remove nada. Usa o E5 local, mas não chama o LLM. A aceitação remota não escreve (um teste skipped). Os testes antigos de corpus foram ajustados para distinguir os documentos originais dos adicionados.

## 3. Cenário guiado manual — usar localhost:8097
1. Coloque o token de operador e o token público. Abra Biblioteca documental. Pesquise LAB-FAR; liste versões, datas, hash, número de fragmentos e embeddings. Fontes HIST são inventariadas, mas conteúdo histórico/analyst não é mostrado pela UI.
2. Clique Novo documento. Mantenha o título e modelo fictício do Protocolo Aurora. Área ALL, versão 1.0, vigência 2028-01-01, fim vazio. Anote o ID LAB-UP gerado. Confirme a declaração de conteúdo fictício. Carregue o texto do formulário ou escolha ficheiro .md, .txt (UTF-8) ou .pdf textual.
3. Veja Carregado (0 fragmentos); clique Processar e fragmentar. Veja Processado e os fragmentos extraídos. Clique Gerar embeddings. Veja Indexado e contagens iguais. Enquanto não for Publicado, não entra no RAG.
4. Clique Publicar versão, confirme. A versão fica disponível em consultas autorizadas e na biblioteca remota somente de leitura.
5. Clique Consultar no RAG; confirme o ID, área ALL e data 2028-06-01. Pergunte: "Qual é o código de confirmação fictício do Protocolo Aurora?" Aguarde o job. Espera-se AURORA-VERDE e citação da v1.0. O LLM pode abster-se se a validação de evidência falhar.
6. Volte à biblioteca, filtre pelo ID anotado, abra a versão e clique Nova versão. Utilize a versão 2.0 com início 2029-01-01, fim vazio e altere no texto AURORA-VERDE para AURORA-AZUL. Carregue, processe, indexe e publique. A v1.0 fica com fim em 2028-12-31.
7. Teste o RAG no mesmo ID com data 2028-06-01 e depois 2029-06-01. A recuperação deve encontrar apenas a respetiva versão; verifique as citações e o código retornado.
8. No remoto 8099 (ou ccm-lab.vohuprojects.com), use o token dedicado para ver as duas versões publicadas e fazer perguntas. Criação e transições são proibidas no servidor remoto, inclusive via API.
9. Opcional: no admin crie uma nova versão e rejeite-a. O histórico é preservado sem disponibilizar o texto para RAG. Não há DELETE.

## 4. Conceitos e limites
- Upload persistido em PostgreSQL como bytes originais e SHA-256; metadados e vigência em document_version.
- Processamento = extração/normalização do texto e chunking; PDF preserva página; Markdown preserva secção.
- Indexação = inferência do modelo E5 para criar vetores de 384 dimensões. Não é treino/fine-tuning do LLM.
- Publicação = validação dos hashes dos embeddings e transição explícita; fecha a vigência anterior aberta, de forma transacional. Datas fechadas sobrepostas são rejeitadas. A versão anterior não se perde.
- Retrieval = seleção autorizada por data, área, perfil, fonte, publicação e opcionalmente ID do documento. RAG recupera texto e usa Qwen para responder com evidência, ou abster-se.
- O catálogo de regras financeiras continua determinístico e separado. A nova documentação não cria regras financeiras.
- Limites didáticos: 512 KiB, 25 páginas de PDF, 65 mil caracteres e 60 fragmentos. PDF requer texto extraível, sem OCR; sem antivírus/sandbox de PDF, use apenas ficheiros confiáveis fictícios. A visualização mostra texto extraído, não renderiza nem oferece os bytes originais para download.
- Operações de ingestão são síncronas e locais para simplificar; use localhost em vez do túnel, pois a extração/indexação pode demorar. RAG mantém a fila assíncrona.
- Os PDFs históricos que forneceu foram indexados anteriormente com perfil analyst (se executou ingestão full), mas não são fontes do RAG público/sintético. Os manuais LAB são fictícios. Novos uploads publicados são visíveis a quem tiver token remoto; não coloque dados reais, pessoais ou documentos não autorizados.
- A avaliação de fase 8 mede o corpus de referência existente; se adicionar novos documentos na mesma área/data do benchmark, os resultados podem mudar. O cenário acima usa ALL e datas futuras com ID explícito.

## 5. API e base de dados
Explorador /api-reference; GET /api/v1/library?q=... (paginado), GET /api/v1/library/{version_id}, GET /api/v1/library/{version_id}/chunks, POST /api/v1/library e POST /api/v1/library/{version_id}/{action}. O upload usa JSON Base64 no corpo e confirmação explícita, não multipart. As ações process, index, publish e reject requerem confirm=true. Consulta RAG recebe document_id opcional.
```powershell
docker compose exec -T db psql -X -U ccm_lab -d ccm_lab -c "SELECT document_id, version, state, valid_from, valid_to, chunks, embeddings FROM library_inventory ORDER BY document_id, valid_from;"
```

## 6. Git após validar
```powershell
git status
git add .
git commit -m "feat: biblioteca documental, ingestao e versionamento RAG (fase 8.1C)"
git push
```
Confirme que .env, PDFs históricos e tokens não entram no Git. Documentos carregados no banco não são enviados com o código Git.
