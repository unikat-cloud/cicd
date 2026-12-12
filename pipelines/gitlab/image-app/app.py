"""Minimaler HTTP-Dienst mit den Endpunkten /health und /version.

Es wird ausschliesslich die Python-Standardbibliothek verwendet.
"""

import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

VERSION = os.environ.get("APP_VERSION", "dev")


class Handler(BaseHTTPRequestHandler):
    """Beantwortet GET-Anfragen fuer die beiden definierten Pfade."""

    def _send(self, status, payload):
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = self.path.split("?", 1)[0].rstrip("/") or "/"
        if path == "/health":
            self._send(200, {"status": "ok"})
        elif path == "/version":
            self._send(200, {"version": VERSION})
        else:
            self._send(404, {"error": "not found"})

    def log_message(self, format, *args):
        """Unterdrueckt die Standard-Zugriffsprotokollierung."""
        return


def create_server(host="127.0.0.1", port=0):
    """Erzeugt einen HTTP-Server; Port 0 waehlt einen freien Port."""
    return ThreadingHTTPServer((host, port), Handler)


if __name__ == "__main__":
    listen_port = int(os.environ.get("PORT", "8000"))
    create_server(host="", port=listen_port).serve_forever()
