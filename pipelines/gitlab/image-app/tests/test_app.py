"""Tests fuer den HTTP-Dienst in app.py."""

import json
import sys
import threading
import urllib.error
import urllib.request
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import app  # noqa: E402


@pytest.fixture(scope="module")
def server():
    httpd = app.create_server(host="127.0.0.1", port=0)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    yield httpd
    httpd.shutdown()
    httpd.server_close()
    thread.join(timeout=5)


def _get(server, path):
    port = server.server_address[1]
    url = "http://127.0.0.1:{}{}".format(port, path)
    try:
        with urllib.request.urlopen(url, timeout=5) as response:
            return response.status, json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        return exc.code, json.loads(exc.read().decode("utf-8"))


def test_health_returns_ok(server):
    status, body = _get(server, "/health")
    assert status == 200
    assert body == {"status": "ok"}


def test_version_returns_version(server):
    status, body = _get(server, "/version")
    assert status == 200
    assert "version" in body
    assert isinstance(body["version"], str)


def test_unknown_path_returns_not_found(server):
    status, body = _get(server, "/unknown")
    assert status == 404
    assert body == {"error": "not found"}
