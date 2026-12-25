# Supervisor/Worker Architecture ADR

- **Date:** Nov 8, 2026
- **Status:** Accepted for staged implementation

## Context

Nogic currently classifies requests with keyword rules and sends supported law
and plant requests through the existing retrieval paths. V1.3 introduces
specialized local workers behind a Supervisor so that task classification and
future specialized work can use small, purpose-fit models without making any
worker mandatory for ordinary use. This ADR records the target architecture;
the current implementation adds only Router intent classification and does not
change response generation or dispatch the other workers.

## Decision

### Roles

| Role | Responsibility | Default model |
|---|---|---|
| Router | Classify requests as `LAW`, `PLANT`, `SITE`, or `GENERAL`. | `qwen2.5:1.5b` |
| Librarian | Embeddings and memory retrieval. | `nomic-embed-text` |
| Architect | Structured-data and document/code tasks. | `qwen2.5-coder:1.5b` |
| Judge | Rerank candidate retrieval results. | `ms-marco-MiniLM-L6-v2` |
| Scout | Vision and image understanding. | `moondream2` |
| Scribe | Speech-to-text transcription. | `faster-whisper` |
| Supervisor | Coordinate the user-selected primary model and workers. | User selected |

The Supervisor remains responsible for the user-facing answer. Workers provide
bounded specialist results; they do not independently write to the user's data
or bypass existing approval and provenance requirements.

### Transport and locality

Rust and Python communicate exclusively over the existing **stdio JSON-RPC**
sidecar channel. Nogic must not add an HTTP server, listening socket, or open
port for worker communication. Worker inference uses the existing local Ollama
integration; it does not change the Rust-to-Python transport. No request or
worker output is sent to a remote service.

### Hardware and missing-worker behavior

Worker downloads are opt-in and initiated by the user from Settings. Merely
enabling routing or opening Settings must not download a model. Settings stores
each worker model selection locally. A missing, invalid, or unavailable worker
must not prevent the existing application path from working:

- If the Router is disabled, missing, or errors, retain the current keyword
  intent matching.
- Until the other workers are implemented, their work continues through the
  existing supported paths; a future worker integration must define its own
  graceful fallback before it becomes required.
- A worker failure is diagnostic, not a reason to report a successful worker
  result or silently claim that specialized processing occurred.

## Initial implementation boundary

The first slice adds SQLite settings for all six configurable worker models
and the routing toggle, exposes Router selection/download in Settings, and uses
the Router only to classify intents. It does not refactor chat generation,
document skills, memory/cache behavior, reranking, vision, transcription, or
Supervisor dispatch.
