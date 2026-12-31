# CCM Lab v1.0.0 — Laboratório de conferência e IA generativa

Primeira versão de entrega do protótipo independente de Daniel Lino Lins.

## Funcionalidades
- API REST, OpenAPI, interface web, cadastros e autocomplete.
- Conferência financeira determinística, valores em cêntimos, contestação, aprovação humana e guia simulada.
- Ingestão documental, RAG com fontes versionadas e agente com Tool Calling, citações, abstenção e proteção de acesso.
- Biblioteca documental com upload, processamento, indexação e publicação de versões.
- Fila assíncrona, modo remoto de consulta, roteiro guiado, documentação técnica e avaliação quantitativa.
- Instalação Docker Compose com corpus sintético independente, sem PDFs históricos.

## Evidências
Na avaliação reportada da Fase 8: Recall@3 semântico 1,000; MRR@3 0,786; Precision@3 0,381; 6/6 casos integrados aprovados pelos critérios automáticos. Amostra pequena e específica; latência média integrada 178,85 s em CPU no ambiente testado. A execução não certifica qualidade de produção.

## Instalação
Consultar README.md e docs/project/04-instalacao.md. Usar apenas dados fictícios. Para uma instalação existente, preservar .env e volumes. Esta etapa de fecho não contém migrações ou alterações de runtime.

## Limites
Protótipo não institucional, sem pagamentos reais, sem integração operacional com o SNS e sem decisões autónomas pela IA. O acesso remoto depende das autorizações do responsável. Não inclui documentos históricos, credenciais, dados operacionais reais nem pesos de modelos.
