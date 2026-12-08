---
name: school-parent-assistant
description: Answer parents' questions using only a school's approved documents (handbooks, fee policies, calendars, FAQs), with the source shown for every answer and unanswered questions queued for staff. Runs a private, local FastAPI + RAG app on this machine; no hosted AI service or API key. Use when the user wants to load school documents and answer, check or draft replies to parent questions from them.
---

# School Parent Assistant

This skill runs a small local web app that answers parent questions **only** from
school documents the user has approved. It never guesses: if no passage matches
closely enough, it says it has no verified information and records the question
for staff.

Everything runs on this machine. Documents, the database and the search index stay
in `~/.school-parent-assistant` (or the folder in `SPA_HOME`).

## Requirements

- Python 3.10 or newer, with `venv` and `pip` available.
- About 1 GB of free disk space for dependencies and the embedding model.
- Internet access once, during `setup` and the first `start`, to install packages and
  download the small embedding model. After that it works offline.
- Optional: [Ollama](https://ollama.com) running locally, for written answers
  instead of quoted passages (see "Better answers" below).

## How to run it

All commands use the helper script in this skill. Run them from this skill's folder
and use the same Python each time. Every command prints JSON.

1. **Set up (first time only).** Creates a virtual environment and installs dependencies.
   ```bash
   python scripts/spa.py setup
   ```
   Add `--port 8010` if port 8000 is taken.

2. **Start the server.** Waits until it is ready. The first start can take a minute while the model downloads.
   ```bash
   python scripts/spa.py start
   ```

3. **Load the school's approved documents.** PDF (with selectable text), DOCX, TXT and Markdown, up to 5 MB each.
   ```bash
   python scripts/spa.py add-folder "/path/to/approved-school-docs"
   python scripts/spa.py add-doc "/path/to/fee-policy.pdf" --title "Fee policy 2026"
   ```
   Short facts can be added as FAQ entries:
   ```bash
   python scripts/spa.py add-faq --topic "School hours" --answer "Monday to Friday, 8:30 AM to 3:30 PM." --source "Parent handbook 2026"
   ```
   A new database contains a few generic sample FAQs. Hide them once real content is loaded:
   ```bash
   python scripts/spa.py remove-samples
   ```

4. **Ask questions.**
   ```bash
   python scripts/spa.py ask "What is the deadline for term 2 fees?"
   ```
   Read the JSON:
   - `needs_staff: false`: `answer` is grounded in the passages listed in `sources`. Always show the user the `source`.
     Without Ollama, `answer` is the best-matching section quoted from the documents (the first source listed).
     Give the user the part that answers the question. If the quoted section does not actually answer it,
     treat it as no answer: say so, and suggest the user check the named source document.
   - `needs_staff: true`: no confident match. Tell the user plainly there is no verified answer and that the question was saved for staff. Do **not** fill the gap with your own knowledge.

5. **Review unanswered questions** to see what documents are missing:
   ```bash
   python scripts/spa.py list questions
   ```

6. **Stop the server** when finished: `python scripts/spa.py stop`. Use `status` to check it.

Other commands: `list docs`, `list faqs`, `delete doc <id>`, `delete faq <id>`.

The user can also open the web interface at the printed URL (default
http://127.0.0.1:8000) to use the parent chat and the staff portal. The staff portal
asks for the admin key, which is stored in `config.json` in the data folder. Read it
from there only when the user asks to open the staff portal, and never paste it
anywhere else.

## Rules for the agent

- Answer parent questions **only** with what `ask` returns. Quote or lightly rephrase
  the returned answer and always name its source. Never add facts, fees, dates or
  rules that are not in the returned text.
- If `ask` returns `needs_staff: true`, say so; do not answer from general knowledge.
- Staff must check answers about fees, dates, health, safety and discipline before
  sending them to parents. When drafting a reply to a parent, remind the user to verify it.
- Only load documents the user says are approved for parents. Never load student
  records, medical information, report cards or other personal data. If a folder looks
  like it contains such files, ask before uploading.
- The server listens on 127.0.0.1 only. Do not expose it to the internet or a shared network.

## Better answers (optional)

Without a language model, answers are the best-matching section quoted from the
documents. For short written answers, install Ollama, pull a small model, and set
these before `start`:

```bash
ollama pull llama3.2:3b
export OLLAMA_BASE_URL=http://localhost:11434   # PowerShell: $env:OLLAMA_BASE_URL="http://localhost:11434"
export OLLAMA_MODEL=llama3.2:3b
python scripts/spa.py stop && python scripts/spa.py start
```

For higher-quality search on a machine with more memory, use
`python scripts/spa.py setup --full`, which installs Sentence Transformers (PyTorch, about 2 GB).

## Try it with sample data

`examples/` holds a fictional school handbook and fee policy. To try the skill
without real documents:

```bash
python scripts/spa.py add-folder examples
python scripts/spa.py ask "When are parent-teacher meetings?"
```

## Troubleshooting

See `references/troubleshooting.md`. Server output is in `server.log` in the data folder.
For the HTTP API behind the helper, see `references/api.md`.

## Limits

This is a prototype for a single school on one computer. It has no production
identity system, audit log or OCR (scanned PDFs are rejected). Do not use it as a
public parent portal. Source code: https://github.com/rajuerladinny/ai-school-parent-assistant
(Apache License 2.0; see `app_src/LICENSE`).
