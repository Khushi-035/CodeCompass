# CodeCompass documentation

Start with the root [README](../README.md) for the product overview, local setup, and demo walkthrough.

## Guides

- [Architecture](architecture.md): application layers, retrieval, indexing, and data model.
- [Backend](backend.md): API routes, services, configuration, and operations.
- [Frontend](frontend.md): routes, user flows, API proxy, and state management.
- [Workflow](flow.md): indexing, chat, patch review, and repository workflows.
- [Deployment](deployment.md): deployment configuration and production considerations.
- [Testing](testing.md): backend, frontend, and integration test commands.
- [Postman collection](postman_collection.json): API request examples.

## First-time setup

Follow the Docker Compose steps in the root README. The local stack includes PostgreSQL, Redis, Qdrant, Ollama, the API, an indexing worker, and the Next.js frontend. Pull the configured Ollama chat and embedding models before using chat or indexing.
