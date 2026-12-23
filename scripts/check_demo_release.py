"""Run a small concurrent read-only demo rehearsal in an isolated local database."""
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter


def main():
    from fastapi.testclient import TestClient
    with TemporaryDirectory() as folder:
        os.environ.update(SCHOOL_DB=str(Path(folder) / "demo.db"), SCHOOL_ENV="test",
                          SCHOOL_DEMO_MODE="1", SCHOOL_CIRCULARS="0", SCHOOL_DATABASE_BACKEND="sqlite",
                          SCHOOL_ADMIN_KEY="fictional-local-test", RAG_AUTO_LOAD="0")
        from app.main import app
        with TestClient(app) as client:
            if client.get("/api/ready").json() != {"status": "ready", "demo_mode": True}:
                raise RuntimeError("Demo did not report ready")
            if client.get("/circulars").status_code != 404 or client.post("/api/circulars/groups", json={}).status_code != 403:
                raise RuntimeError("Demo isolation failed")

            landing = client.get("/").text
            if not all(tag in landing for tag in ('id="tryParent"', 'id="tryAdmin"', 'href="/chat"')):
                raise RuntimeError("Public dashboard missing")
            if 'id="chatForm"' not in client.get("/chat").text:
                raise RuntimeError("Assistant missing")

            def read(index):
                start = perf_counter()
                response = client.get(("/api/ready", "/api/health", "/api/demo", "/")[index % 4])
                response.raise_for_status()
                if response.headers.get("cache-control") != "no-store":
                    raise RuntimeError("Missing response protection")
                return (perf_counter() - start) * 1000

            with ThreadPoolExecutor(max_workers=8) as pool:
                times = sorted(pool.map(read, range(80)))
            print(f"80 demo requests passed, 8 workers, p95 {times[75]:.1f} ms")


if __name__ == "__main__":
    main()
