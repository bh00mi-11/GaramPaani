"""Run local demo: python -m garam_pani.local"""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit
import argparse
import json
import mimetypes
from .api import dispatch, MemoryStore

ROOT = Path(__file__).resolve().parent.parent / "web"
STORE = MemoryStore()

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.handle_request("GET")
    def do_POST(self):
        self.handle_request("POST")
    def handle_request(self, method):
        path = urlsplit(self.path).path
        if method == "GET" and path in ("/", "/index.html", "/style.css", "/app.js", "/config.js"):
            p = ROOT / ("index.html" if path == "/" else path[1:])
            data = p.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", mimetypes.guess_type(p.name)[0] or "text/plain")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return
        if not path.startswith("/api/"):
            self.send_error(404)
            return
        try:
            n = int(self.headers.get("Content-Length", "0"))
            if not 0 <= n <= 100_000:
                self.send_error(413); return
            body = json.loads(self.rfile.read(n)) if n else {}
        except (ValueError, UnicodeError):
            self.send_error(400); return
        status, payload = dispatch(method, path[4:], body, dict(self.headers), STORE)
        data = json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    server = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    print(f"Garam Pani at http://127.0.0.1:{args.port}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.server_close()
