# HTTP API used by the helper

The helper script wraps these endpoints of the local server
(default `http://127.0.0.1:8000`). Admin endpoints need the header
`X-Admin-Key: <admin_key from config.json>`.

| Method and path | Admin | Purpose |
|---|---|---|
| `GET /api/health` | no | Status, and whether vector search and Ollama are available. |
| `POST /api/chat` `{"question": "..."}` | no | Ask a parent question. |
| `GET /api/documents` | yes | List uploaded documents. |
| `POST /api/documents` (multipart: `file`, `title`) | yes | Upload a PDF, DOCX, TXT or MD document (max 5 MB). |
| `DELETE /api/documents/{id}` | yes | Delete a document. |
| `GET /api/knowledge` | yes | List FAQ entries. |
| `POST /api/knowledge` `{"topic","answer","source"}` | yes | Add an FAQ entry. |
| `DELETE /api/knowledge/{id}` | yes | Delete an FAQ entry. |
| `POST /api/conflicts/legacy/faq/{id}/deactivate` | yes | Hide an FAQ entry without deleting it. |
| `GET /api/escalations` | yes | Questions that had no confident answer. |

## `POST /api/chat` response

Confident answer:

```json
{
  "answer": "Report absences to the school office before 9 AM ...",
  "source": "Parent handbook",
  "sources": [{"source": "Parent handbook", "topic": "Parent handbook", "distance": 0.41}],
  "needs_staff": false,
  "retrieval": "chroma-vector",
  "generator": "extractive-rag"
}
```

`generator` is `extractive-rag` (quoted passages) or `ollama:<model>` (written by a
local model from the passages). `distance` is cosine distance; matches above 0.62
(`RAG_MAX_DISTANCE`) are ignored.

No confident answer:

```json
{
  "answer": "I don't have verified information for that. Your question has been sent for school staff review.",
  "source": null,
  "needs_staff": true,
  "retrieval": "no-confident-match",
  "escalation_id": 7
}
```

The web interface at `/` also has a staff portal for policy versions, conflict
checks, parent accounts and question assignment. Those features are described in
`app_src/README.md`.
