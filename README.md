# RecESSys

RecSys baseado em ElasticSearch.

## Arquitetura

Resultados de modelos → Postgres → Elasticsearch → API FastAPI

## Visão geral
- `compose.yaml` orquestra Postgres, Elasticsearch e a API FastAPI.
- `src/app` contém configuração, cliente ES, schemas e rotas básicas.
- `scripts/` reservado para ingestão Postgres → Elasticsearch.
- `data/` reservado para artefatos locais (datasets/exports).

## Requisitos
- Docker e Docker Compose
- Poetry (para gerenciar dependências e rodar localmente)
- Python 3.11+ (opcional, para usar Poetry fora de contêiner)

## Como rodar com Docker Compose
1. Crie seu `.env` a partir de `.env.example`.
2. (Opcional) Instale dependências localmente para scripts/linters:
	```bash
	poetry install --no-interaction --with dev
	```
3. Suba a stack:
	```bash
	docker-compose up --build
	```
4. API disponível em `http://localhost:8000` com rotas `/health` e `/search?query=...`.

## Próximos passos
- Implementar ingestão real do Postgres para o Elasticsearch.
- Definir mapeamento do índice no Elasticsearch conforme os campos das recomendações.
- Adicionar testes para a API e para o pipeline de ingestão.
