"""Stream bounded uploads to a local ClamAV daemon without exposing filenames."""
import os
import socket
import struct
import time

from fastapi import HTTPException
from starlette.concurrency import run_in_threadpool


def required():
    return os.getenv("SCHOOL_ENV") == "production" or os.getenv("SCHOOL_REQUIRE_SCAN") == "1"


def exchange(path, data=None):
    deadline = time.monotonic() + 10
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as client:
        def remaining():
            seconds = deadline - time.monotonic()
            if seconds <= 0:
                raise TimeoutError()
            client.settimeout(seconds)
        remaining()
        client.connect(path)
        if data is None:
            client.sendall(b"zPING\0")
        else:
            client.sendall(b"zINSTREAM\0")
            for pos in range(0, len(data), 65536):
                remaining()
                chunk = data[pos:pos + 65536]
                client.sendall(struct.pack("!I", len(chunk)) + chunk)
            client.sendall(b"\0" * 4)
        reply = bytearray()
        while len(reply) < 4096:
            remaining()
            piece = client.recv(4096 - len(reply))
            if not piece:
                break
            reply.extend(piece)
            if reply.endswith(b"\0"):
                return bytes(reply[:-1])
        raise OSError("Invalid scanner response")


def check(data=None):
    path = os.getenv("SCHOOL_CLAMD_SOCKET", "")
    if not required() and not path:
        return
    try:
        if path:
            result = exchange(path, data)
            if result == (b"PONG" if data is None else b"stream: OK"):
                return
            if data is not None and result.endswith(b" FOUND"):
                raise HTTPException(422, "Upload rejected by the file scanner.")
    except (OSError, ValueError, AttributeError):
        pass
    raise HTTPException(503, "File scanner unavailable.")


async def check_async(data):
    await run_in_threadpool(check, data)
