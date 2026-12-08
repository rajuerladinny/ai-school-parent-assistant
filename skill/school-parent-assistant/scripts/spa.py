#!/usr/bin/env python3
"""School Parent Assistant: local helper for AI coding agents.

Sets up, runs and queries the bundled FastAPI app on this machine. Uses only
the Python standard library, so the agent can run it with any Python 3.10+.

    python scripts/spa.py setup            # one time: venv + dependencies
    python scripts/spa.py start            # start the local server
    python scripts/spa.py add-folder DIR   # upload approved school documents
    python scripts/spa.py ask "When does school start?"
    python scripts/spa.py stop

Data (database, search index, admin key, logs) lives in ~/.school-parent-assistant
or in the folder named by SPA_HOME. Nothing is sent to any hosted AI service.
"""
import argparse
import json
import mimetypes
import os
import secrets
import signal
import subprocess
import sys
import time
import urllib.error
import urllib.request
import uuid
import venv
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent
APP_SRC = SKILL_DIR / "app_src"
HOME = Path(os.environ.get("SPA_HOME", Path.home() / ".school-parent-assistant")).expanduser()
CONFIG = HOME / "config.json"
PID_FILE = HOME / "server.pid"
LOG_FILE = HOME / "server.log"
VENV = HOME / "venv"
SUPPORTED = {".pdf", ".docx", ".txt", ".md"}
# FAQ entries the app inserts into an empty database (app/main.py SAMPLE).
SAMPLE_SOURCES = {"Sample school handbook", "Sample school calendar", "Admissions office",
                  "Fees office", "Events calendar", "School handbook"}


def fail(message, code=1):
    print(f"ERROR: {message}", file=sys.stderr)
    sys.exit(code)


def out(data):
    print(json.dumps(data, indent=2, ensure_ascii=False))


def venv_python():
    return VENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def load_config():
    if not CONFIG.exists():
        fail("Not set up yet. Run: python scripts/spa.py setup")
    return json.loads(CONFIG.read_text())


def save_config(cfg):
    HOME.mkdir(parents=True, exist_ok=True)
    CONFIG.write_text(json.dumps(cfg, indent=2))
    try:
        os.chmod(CONFIG, 0o600)
    except OSError:
        pass


def base_url(cfg):
    return f"http://127.0.0.1:{cfg['port']}"


def request(method, path, body=None, headers=None, timeout=120):
    cfg = load_config()
    headers = dict(headers or {})
    data = None
    if isinstance(body, (dict, list)):
        data = json.dumps(body).encode()
        headers["Content-Type"] = "application/json"
    elif isinstance(body, bytes):
        data = body
    req = urllib.request.Request(base_url(cfg) + path, data=data, method=method, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read()
            return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as e:
        detail = e.read().decode(errors="replace")
        try:
            detail = json.loads(detail).get("detail", detail)
        except ValueError:
            pass
        fail(f"HTTP {e.code} on {method} {path}: {detail}")
    except urllib.error.URLError as e:
        fail(f"Server not reachable at {base_url(cfg)} ({e.reason}). Run: python scripts/spa.py start")


def admin(method, path, body=None, headers=None):
    headers = dict(headers or {})
    headers["X-Admin-Key"] = load_config()["admin_key"]
    return request(method, path, body, headers)


def running_pid():
    if not PID_FILE.exists():
        return None
    try:
        pid = int(PID_FILE.read_text().strip())
    except ValueError:
        return None
    if os.name == "nt":
        res = subprocess.run(["tasklist", "/FI", f"PID eq {pid}"], capture_output=True, text=True)
        return pid if str(pid) in res.stdout else None
    try:
        os.kill(pid, 0)
        return pid
    except OSError:
        return None


# ---------------------------------------------------------------- commands

def cmd_setup(args):
    if sys.version_info < (3, 10):
        fail("Python 3.10 or newer is required")
    if not (APP_SRC / "app" / "main.py").exists():
        fail(f"Bundled app not found at {APP_SRC}. The skill package is incomplete.")
    HOME.mkdir(parents=True, exist_ok=True)
    if not venv_python().exists():
        print(f"Creating virtual environment in {VENV} ...")
        venv.EnvBuilder(with_pip=True).create(VENV)
    req = "requirements-rag.txt" if args.full else "requirements-demo.txt"
    print(f"Installing dependencies from {req} (this can take a few minutes) ...")
    subprocess.run([str(venv_python()), "-m", "pip", "install", "--disable-pip-version-check",
                    "-q", "-r", str(APP_SRC / req)], check=True)
    cfg = json.loads(CONFIG.read_text()) if CONFIG.exists() else {}
    cfg.setdefault("admin_key", secrets.token_urlsafe(32))
    cfg["port"] = args.port or cfg.get("port", 8000)
    cfg["embedder"] = "sentence-transformers" if args.full else "onnx"
    save_config(cfg)
    out({"setup": "ok", "data_dir": str(HOME), "port": cfg["port"], "embedder": cfg["embedder"],
         "next": "python scripts/spa.py start"})


def cmd_start(args):
    cfg = load_config()
    if args.port:
        cfg["port"] = args.port
        save_config(cfg)
    if running_pid():
        out({"started": False, "reason": "already running", "url": base_url(cfg)})
        return
    if not venv_python().exists():
        fail("Dependencies not installed. Run: python scripts/spa.py setup")
    env = dict(os.environ)
    env.update({
        "SCHOOL_ADMIN_KEY": cfg["admin_key"],
        "SCHOOL_DB": str(HOME / "school.db"),
        "RAG_VECTOR_PATH": str(HOME / "chroma_data"),
        "PYTHONUNBUFFERED": "1",
    })
    if cfg.get("embedder") == "onnx":
        env["RAG_EMBEDDER"] = "onnx"
    for key in ("SCHOOL_ENV", "SCHOOL_DEMO_MODE"):
        env.pop(key, None)  # local, private, non-demo mode
    cmd = [str(venv_python()), "-m", "uvicorn", "app.main:app",
           "--host", "127.0.0.1", "--port", str(cfg["port"])]
    log = open(LOG_FILE, "ab")
    kwargs = {"cwd": str(APP_SRC), "env": env, "stdout": log, "stderr": subprocess.STDOUT,
              "stdin": subprocess.DEVNULL}
    if os.name == "nt":
        kwargs["creationflags"] = 0x00000008 | 0x00000200  # DETACHED_PROCESS | NEW_PROCESS_GROUP
    else:
        kwargs["start_new_session"] = True
    proc = subprocess.Popen(cmd, **kwargs)
    PID_FILE.write_text(str(proc.pid))
    deadline = time.time() + args.wait
    while time.time() < deadline:
        if proc.poll() is not None:
            fail(f"Server exited with code {proc.returncode}. See {LOG_FILE}")
        try:
            with urllib.request.urlopen(base_url(cfg) + "/api/health", timeout=3) as r:
                health = json.loads(r.read())
                out({"started": True, "url": base_url(cfg), "pid": proc.pid, "health": health,
                     "log": str(LOG_FILE)})
                return
        except (urllib.error.URLError, ConnectionError, OSError):
            time.sleep(1)
    fail(f"Server did not answer within {args.wait}s. See {LOG_FILE}")


def cmd_stop(_args):
    pid = running_pid()
    if not pid:
        PID_FILE.unlink(missing_ok=True)
        out({"stopped": False, "reason": "not running"})
        return
    if os.name == "nt":
        subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], capture_output=True)
    else:
        try:
            os.killpg(pid, signal.SIGTERM)
        except OSError:
            os.kill(pid, signal.SIGTERM)
    PID_FILE.unlink(missing_ok=True)
    out({"stopped": True, "pid": pid})


def cmd_status(_args):
    cfg = load_config()
    pid = running_pid()
    result = {"running": bool(pid), "pid": pid, "url": base_url(cfg), "data_dir": str(HOME)}
    if pid:
        result["health"] = request("GET", "/api/health")
    out(result)


def upload(path, title):
    path = Path(path)
    if path.suffix.lower() not in SUPPORTED:
        fail(f"{path.name}: supported types are {', '.join(sorted(SUPPORTED))}")
    boundary = uuid.uuid4().hex
    ctype = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
    parts = [
        f"--{boundary}\r\nContent-Disposition: form-data; name=\"title\"\r\n\r\n{title}\r\n".encode(),
        (f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"{path.name}\"\r\n"
         f"Content-Type: {ctype}\r\n\r\n").encode(),
        path.read_bytes(),
        f"\r\n--{boundary}--\r\n".encode(),
    ]
    return admin("POST", "/api/documents", b"".join(parts),
                 {"Content-Type": f"multipart/form-data; boundary={boundary}"})


def cmd_add_doc(args):
    out(upload(args.path, args.title or Path(args.path).stem))


def cmd_add_folder(args):
    folder = Path(args.folder)
    if not folder.is_dir():
        fail(f"Not a folder: {folder}")
    files = sorted(p for p in folder.rglob("*") if p.is_file() and p.suffix.lower() in SUPPORTED)
    if not files:
        fail(f"No PDF, DOCX, TXT or MD files in {folder}")
    results = [{"file": str(p), **upload(p, p.stem)} for p in files]
    out({"uploaded": len(results), "documents": results})


def cmd_add_faq(args):
    out(admin("POST", "/api/knowledge", {"topic": args.topic, "answer": args.answer, "source": args.source}))


def cmd_list(args):
    path = {"docs": "/api/documents", "faqs": "/api/knowledge", "questions": "/api/escalations"}[args.what]
    out(admin("GET", path))


def cmd_delete(args):
    path = {"doc": "/api/documents/", "faq": "/api/knowledge/"}[args.kind] + str(args.id)
    out(admin("DELETE", path))


def cmd_remove_samples(_args):
    # Deactivate (not delete): an empty FAQ table is re-seeded on the next start.
    done = []
    for row in admin("GET", "/api/knowledge"):
        if row.get("active") and row.get("source") in SAMPLE_SOURCES:
            admin("POST", f"/api/conflicts/legacy/faq/{row['id']}/deactivate")
            done.append({"id": row["id"], "topic": row["topic"]})
    out({"deactivated_sample_faqs": done})


def cmd_ask(args):
    out(request("POST", "/api/chat", {"question": args.question}))


def main():
    p = argparse.ArgumentParser(description="School Parent Assistant local helper")
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("setup", help="create venv and install dependencies")
    s.add_argument("--full", action="store_true", help="use Sentence Transformers (PyTorch) instead of ONNX")
    s.add_argument("--port", type=int)
    s.set_defaults(fn=cmd_setup)
    s = sub.add_parser("start", help="start the local server")
    s.add_argument("--port", type=int)
    s.add_argument("--wait", type=int, default=180, help="seconds to wait for the server")
    s.set_defaults(fn=cmd_start)
    sub.add_parser("stop").set_defaults(fn=cmd_stop)
    sub.add_parser("status").set_defaults(fn=cmd_status)
    s = sub.add_parser("add-doc", help="upload one approved document")
    s.add_argument("path")
    s.add_argument("--title")
    s.set_defaults(fn=cmd_add_doc)
    s = sub.add_parser("add-folder", help="upload every PDF/DOCX/TXT/MD in a folder")
    s.add_argument("folder")
    s.set_defaults(fn=cmd_add_folder)
    s = sub.add_parser("add-faq", help="add one approved FAQ entry")
    s.add_argument("--topic", required=True)
    s.add_argument("--answer", required=True)
    s.add_argument("--source", required=True)
    s.set_defaults(fn=cmd_add_faq)
    s = sub.add_parser("list", help="list docs, faqs or unanswered questions")
    s.add_argument("what", choices=["docs", "faqs", "questions"])
    s.set_defaults(fn=cmd_list)
    s = sub.add_parser("delete", help="delete a document or FAQ by id")
    s.add_argument("kind", choices=["doc", "faq"])
    s.add_argument("id", type=int)
    s.set_defaults(fn=cmd_delete)
    sub.add_parser("remove-samples", help="hide the built-in sample FAQs").set_defaults(fn=cmd_remove_samples)
    s = sub.add_parser("ask", help="ask a parent question")
    s.add_argument("question")
    s.set_defaults(fn=cmd_ask)
    args = p.parse_args()
    args.fn(args)


if __name__ == "__main__":
    main()
