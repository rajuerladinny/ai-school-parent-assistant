import logging
import socket
import struct
from unittest.mock import patch

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from app import file_scan, main


@pytest.mark.parametrize("reply,status", [(b"stream: OK", 200), (b"stream: sample FOUND", 422),
                                          (b"stream: error", 503), (b"OK", 503)])
def test_scan_protocol(monkeypatch, reply, status):
    monkeypatch.setenv("SCHOOL_CLAMD_SOCKET", "/test/clamd")
    with patch.object(socket, "socket") as create:
        client = create.return_value.__enter__.return_value
        client.recv.return_value = reply + b"\0"
        if status == 200:
            file_scan.check(b"sample")
        else:
            with pytest.raises(HTTPException) as err:
                file_scan.check(b"sample")
            assert err.value.status_code == status
            assert "sample" not in err.value.detail
        assert [call.args[0] for call in client.sendall.call_args_list] == [
            b"zINSTREAM\0", struct.pack("!I", 6) + b"sample", b"\0"*4]


def test_production_requires_scanner(monkeypatch):
    monkeypatch.setenv("SCHOOL_ENV", "production")
    monkeypatch.delenv("SCHOOL_CLAMD_SOCKET", raising=False)
    with pytest.raises(HTTPException) as err:
        file_scan.check(b"test")
    assert err.value.status_code == 503


def test_no_unscanned_parse_and_private_validation(tmp_path, monkeypatch, caplog):
    monkeypatch.setattr(main, "DB", str(tmp_path / "fictional.db"))
    monkeypatch.setenv("SCHOOL_ADMIN_KEY", "test-admin")
    monkeypatch.setenv("SCHOOL_ENV", "test")
    monkeypatch.setenv("SCHOOL_DEMO_MODE", "0")
    monkeypatch.setenv("SCHOOL_DATABASE_BACKEND", "sqlite")
    monkeypatch.delenv("SCHOOL_CLAMD_SOCKET", raising=False)
    monkeypatch.setenv("SCHOOL_REQUIRE_SCAN", "0")
    main.setup()
    caplog.set_level(logging.INFO, logger="school.operations")
    client = TestClient(main.app)
    assert client.get("/api/ready").status_code == 200
    monkeypatch.setenv("SCHOOL_REQUIRE_SCAN", "1")
    assert client.get("/api/ready").status_code == 503
    with patch.object(main, "extract_text") as parser:
        response = client.post("/api/documents", files={"file": ("private-name.txt", b"private-data")},
                               headers={"X-Admin-Key": "test-admin"})
        assert response.status_code == 503
        parser.assert_not_called()
    response = client.post("/api/auth/login", json={"password": ["private-password"]})
    assert response.status_code == 422
    assert "private-password" not in response.text
    assert "api_write" in caplog.text
    assert not any(value in caplog.text for value in ("private-name", "private-data", "private-password", "test-admin"))
