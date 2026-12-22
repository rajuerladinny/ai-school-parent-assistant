import asyncio
import struct
import zlib
from unittest.mock import patch

from fastapi import HTTPException
import pytest

from app.circular_extract import check_image, extract, ocr, run
from app.pilot_limits import PreviewLimit


def png(width):
    def chunk(name, body):
        return struct.pack(">I", len(body)) + name + body + struct.pack(">I", zlib.crc32(name+body))
    header = struct.pack(">IIBBBBB", width, 1, 8, 0, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) +
            chunk(b"IDAT", zlib.compress(bytes(width+1))) + chunk(b"IEND", b""))


def test_oversized_or_corrupt_image_never_runs_ocr():
    with patch("app.circular_extract.ocr") as invoke:
        for data in [png(10001), png(10)[:-1], b"\x89PNG\r\n\x1a\nbroken"]:
            with pytest.raises(HTTPException) as error:
                extract("sample.png", data)
            assert error.value.status_code == 422
        invoke.assert_not_called()


def test_image_integrity_and_missing_language_pack():
    check_image(png(100), ".png")
    # Single component frame and scan headers, without decoding pixel data.
    header = bytes.fromhex("ffd8 ffc0 000b 08 0064 0064 01 01 11 00 ffda 0008 01 01 00 00 3f 00 01 ffd9")
    check_image(header, ".jpeg")
    for invalid in (header[:-2], header.replace(b"\x00\x64", b"\xff\xff"), b"\xff\xd8\xff\xff"):
        with pytest.raises(HTTPException):
            check_image(invalid, ".jpg")
    with patch("app.circular_extract.run", return_value="eng\n"):
        with pytest.raises(HTTPException) as error:
            ocr("sample.jpg", "Kannada")
        assert error.value.status_code == 503


def test_page_with_text_and_scan():
    def simulate(binary, *args):
        return {"pdfinfo": "Pages: 1", "pdfimages": "   1  0 image 400 300",
                "pdftotext": "Sports Day", "pdftoppm": "",
                "tesseract": "Sports Day\nBring shoes"}[binary]
    with patch("app.circular_extract.run", side_effect=simulate):
        assert extract("sample.pdf", b"%PDF-example") == "Sports Day\nBring shoes"


def test_parser_environment_excludes_database_credentials(monkeypatch):
    monkeypatch.setenv("SCHOOL_POSTGRES_DSN", "example")
    with patch("app.circular_extract.shutil.which", return_value="/usr/bin/prlimit"), patch(
            "app.circular_extract.subprocess.run") as worker:
        run("pdfinfo", "sample")
        assert "SCHOOL_POSTGRES_DSN" not in worker.call_args.kwargs["env"]
        assert worker.call_args.kwargs["timeout"] <= 25


@pytest.mark.parametrize("headers", [[], [(b"content-length", b"100")]])
def test_bounded_preview_before_parsing(headers):
    async def check():
        async def unexpected(*args):
            pytest.fail("Multipart parser reached")
        middleware = PreviewLimit(unexpected, None, lambda: True)
        middleware.limit = 5
        received = []
        events = iter([{"type":"http.request","body":b"1234","more_body":True},
                       {"type":"http.request","body":b"56","more_body":False}])

        async def send(msg):
            received.append(msg)

        async def read():
            assert not headers
            return next(events)

        with patch.object(middleware, "check"):
            await middleware({"type":"http","headers":headers,"method":"POST",
                              "path":"/api/circulars/preview"}, read, send)
        assert received[0]["status"] == 413
    asyncio.run(check())
