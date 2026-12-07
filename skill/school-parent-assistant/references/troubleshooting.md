# Troubleshooting

Server output goes to `server.log` in the data folder (`~/.school-parent-assistant`
by default, or `SPA_HOME`). Check it first.

| Symptom | Fix |
|---|---|
| `Not set up yet` | Run `python scripts/spa.py setup`. |
| `pip` fails during setup | Check Python is 3.10+ (`python --version`) and that the machine can reach PyPI. On Debian/Ubuntu, install `python3-venv` first. |
| `Server did not answer within 180s` | The first start downloads the embedding model. Check the internet connection, then run `start --wait 600`. |
| Port 8000 already in use | `python scripts/spa.py stop`, then `python scripts/spa.py start --port 8010`. |
| `Server not reachable` | The server is stopped. Run `python scripts/spa.py start`. |
| `health.vector_search_enabled` is `false` | Semantic search failed to load and the app is using keyword matching. Rerun `setup`, restart, and check `server.log`. |
| `Could not read this PDF` or `too little extractable text` | The PDF is scanned (an image). Run it through OCR first, or export the text as TXT or DOCX. |
| `Maximum upload size is 5 MB` | Split the document, or save only the text as TXT. |
| Answers are just quoted passages | Expected without a language model. See "Better answers" in `SKILL.md`. |
| Answers are wrong or off-topic | Remove outdated documents (`list docs`, `delete doc <id>`) so old and new rules do not compete, and phrase questions the way parents would. |
| Too many questions go to staff | The documents do not cover the topic. Add the missing document or an FAQ entry with `add-faq`. |
| Start over completely | `python scripts/spa.py stop`, then delete `school.db` and `chroma_data/` in the data folder. Keep `venv/` and `config.json` to skip setup. |
