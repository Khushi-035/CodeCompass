# CodeCompass

**An AI codebase intelligence studio for understanding, searching, and changing software repositories.**

![License: MIT](https://img.shields.io/badge/license-MIT-blue)
![Next.js](https://img.shields.io/badge/Next.js-16-black)
![FastAPI](https://img.shields.io/badge/FastAPI-Python%203.11-009688)
![LangGraph](https://img.shields.io/badge/LangGraph-agent%20workflow-orange)
![Local-first](https://img.shields.io/badge/runs-100%25%20local%20via%20Ollama-success)

> Point it at a Git repo, ask questions in plain English, and get answers grounded in the actual code, with file references. Then plan a change and review the AI's patch before it touches your code. Everything runs locally; no code leaves your machine.

CodeCompass indexes a repository, retrieves relevant code for a question, and streams a grounded answer. It also provides an engineering workspace for browsing files, planning work, and reviewing AI proposed patches.

## What it does

- **Repository indexing:** clones or connects a Git repository, parses source files into searchable chunks, and tracks indexing jobs and snapshots.
- **Hybrid code search:** combines keyword search with vector similarity, then fuses the rankings to find relevant code.
- **Grounded code chat:** uses repository context to answer questions about architecture, behavior, and implementation.
- **Engineering workspace:** brings chat, file browsing, search, plans, and patch review together in one interface.
- **Patch review:** lets a developer inspect and validate a proposed change before applying it.
- **Accounts and administration:** includes JWT authentication, user roles, and an admin dashboard.

## How a question reaches the code

```mermaid
flowchart LR
  A[Add a Git repository] --> B[Index files]
  B --> C[Parse and chunk code]
  C --> D[Store metadata in PostgreSQL]
  C --> E[Store embeddings in Qdrant]
  F[Ask a question] --> G[Keyword and vector retrieval]
  D --> G
  E --> G
  G --> H[LangGraph reasoning workflow]
  H --> I[Ollama response with code context]
```

## Technology

| Area | Stack |
| --- | --- |
| Web app | Next.js, React, TypeScript, Tailwind CSS |
| API | FastAPI, Pydantic, SQLAlchemy |
| AI workflow | LangGraph, Ollama |
| Code retrieval | Tree-sitter, keyword search, embeddings, Qdrant |
| Persistence and jobs | PostgreSQL with pgvector, Redis, RQ worker |
| Local runtime | Docker Compose |

## Quick start

With Docker and `make` installed (macOS, Linux, or WSL/Git Bash on Windows):

```bash
make setup    # create .env files, then set JWT_SECRET_KEY (32+ chars) in backend/.env
make up       # build and start the whole stack
make models   # one-time Ollama model download
```

Then open <http://localhost:3000>. Run `make help` to see every command (`logs`, `stop`, `test`, `lint`, ...).

## Run locally on Windows

Install Docker Desktop and start it. Node and Python are not needed on the host when using the Compose setup.

1. Create the local environment files once:

   ```powershell
   Copy-Item backend/.env.example backend/.env
   Copy-Item frontend/.env.example frontend/.env
   ```

   In `backend/.env`, set a private `JWT_SECRET_KEY` with at least 32 characters. The files are git-ignored and should stay private.

2. Build and start the app and its services. This runs the optimized Next.js frontend in its production server mode:

   ```powershell
   docker compose -f infra/compose.yaml --profile prod up --build -d
   ```

3. Download the configured local AI models (one-time downloads):

   ```powershell
   docker exec codecompass-ollama ollama pull llama3.2:3b
   docker exec codecompass-ollama ollama pull mxbai-embed-large:latest
   ```

4. Open the app and create a developer account:

   - Project overview: <http://localhost:3000>
   - Web app: <http://localhost:3000/login>
   - API docs: <http://localhost:8000/docs>
   - API health: <http://localhost:8000/health>

   Register at `/register`, add a Git repository from the dashboard, wait for indexing to finish, and open Studio to ask a code question.

To inspect services, run `docker compose -f infra/compose.yaml --profile prod ps`. To stop the app while keeping its data, run `docker compose -f infra/compose.yaml --profile prod stop`.

### Index a local checkout on Windows

The API and worker containers need the same host folder mounted into Docker. Set the folder before starting the stack (use forward slashes in the Windows path):

```powershell
$env:LOCAL_REPOSITORY_ROOT = "C:/Users/your-name/Downloads/ToDo-main"
docker compose -f infra/compose.yaml --profile prod up --build -d
```

In the app, add the repository with local path `/workspace/repos`. The mount is read-only, so indexing reads the checkout without modifying it. If you stop and remove the containers, set `LOCAL_REPOSITORY_ROOT` again before starting them. Compose volumes for PostgreSQL, Redis, Qdrant, and Ollama are preserved by `down`; avoid `down -v` unless you intend to delete their data and downloaded models.

After changing frontend source files, rebuild the frontend with `docker compose -f infra/compose.yaml --profile prod up --build -d frontend`. The first build and the one-time model downloads take longer; subsequent starts use the cached images and model data.

## Project layout

```text
backend/app/api/v1/       HTTP routes (one router per area; repositories/routes/ split by concern)
backend/app/services/     Indexing, repositories, retrieval, and patch services
backend/app/graph/        LangGraph query workflow
backend/app/rag/          Chunking, embeddings, and retrieval
frontend/src/app/         Next.js routes and layouts
frontend/src/features/    Dashboard, repositories, chat, and Studio UI
infra/                    Dockerfiles and local Compose setup
docs/                     Architecture, API, workflow, deployment, and testing guides
```

## Design decisions

- **Hybrid retrieval with Reciprocal Rank Fusion.** Keyword search finds exact identifiers and vector search finds meaning. Their rankings are fused with RRF, then re-scored with lexical overlap, docs and patch boosts, so neither signal dominates.
- **Tree-sitter chunking.** Code is split along syntax boundaries (functions, classes) instead of fixed token windows, so retrieved chunks are meaningful units.
- **LangGraph for the query pipeline.** Planning, retrieval, reasoning, tool execution, and answering are separate graph nodes, which makes each step testable and traceable.
- **Local-first with Ollama.** Chat and embeddings run on your machine, so code is never sent to a third party. The model router and embedding provider are abstractions, so other backends can be added.
- **Human-in-the-loop patching.** AI changes are stored as patch drafts, validated in a sandbox, checked for conflicts, and only applied after review. Snapshots make changes restorable.
- **Async indexing via a queue.** Indexing runs in an RQ worker so the API stays responsive, with progress tracking, incremental re-indexing from git diffs, and retries.

**Known limitations:** quality depends on the local model size (a 3B model is fast but limited); indexing very large monorepos is slow on CPU; the project targets single-team self-hosting rather than multi-tenant SaaS.

## Screenshots

<img width="2562" height="1440" alt="Screenshot 2026-12-08 193436" src="https://github.com/user-attachments/assets/f9947bb8-2a38-4fd4-8d9b-2e6793a43d53" />



## Demo walkthrough

1. Register and sign in.
2. Add a public Git repository you have permission to use.
3. Start indexing and inspect its job progress.
4. Open Studio and ask a question about a specific subsystem.
5. Inspect the retrieved files and answer, then try a plan or proposed patch.

## Development notes

- Ollama model files are separate from the Ollama container image and must be pulled once.
- The default embedding model produces 1024-dimensional vectors. If you change it, update `VECTOR_DIM` in `backend/.env` to match.
- The full test scope and commands are documented in [docs/testing.md](docs/testing.md).
- Architecture and service details are in [docs/architecture.md](docs/architecture.md), [docs/backend.md](docs/backend.md), and [docs/frontend.md](docs/frontend.md).
- Before a public deployment, use strong secrets, configure HTTPS and allowed origins, and review the deployment guide.

## Contributing and license

See [CONTRIBUTING.md](CONTRIBUTING.md) for setup and PR guidelines. Released under the [MIT License](LICENSE).
