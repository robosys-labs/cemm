"""Run from the extracted project with python3 -B -m chat."""
from __future__ import annotations

import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import json
import secrets

from .session import Conflict, Conversation

HERE = Path(__file__).resolve().parent
ASSETS = {'/': ('index.html', 'text/html'), '/app.css': ('app.css', 'text/css'),
          '/app.js': ('app.js', 'text/javascript')}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def _send(self, status, payload, mime='application/json'):
        if not isinstance(payload, bytes):
            payload = json.dumps(payload, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header('Content-Type', mime+'; charset=utf-8')
        self.send_header('Content-Length', str(len(payload)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Referrer-Policy', 'no-referrer')
        self.send_header('Content-Security-Policy',
                         "default-src 'self'; frame-ancestors 'none'; base-uri 'none'; object-src 'none'")
        self.end_headers()
        self.wfile.write(payload)

    def _local(self):
        host = self.headers.get('Host', '')
        port = self.server.server_port
        return (host in (f'127.0.0.1:{port}', f'localhost:{port}') and
                self.headers.get('Origin', 'http://'+host) == 'http://'+host)

    def do_GET(self):
        if not self._local():
            return self._send(403, {'error': 'Open the local chat address.'})
        if self.path in ASSETS:
            name, mime = ASSETS[self.path]
            return self._send(200, (HERE/name).read_bytes(), mime)
        if self.path == '/api/state':
            try:
                return self._send(200, dict(self.server.chat.state(), token=self.server.token))
            except Exception:
                return self._send(500, {'error': 'The saved checkpoint could not be loaded.'})
        self._send(404, {'error': 'Unknown route.'})

    def do_POST(self):
        if (not self._local() or self.headers.get('X-CEMM') != self.server.token
                or self.headers.get_content_type() != 'application/json'):
            return self._send(403, {'error': 'Refresh the local chat to continue.'})
        if self.path != '/api/turn':
            return self._send(404, {'error': 'Unknown route.'})
        try:
            size = int(self.headers.get('Content-Length', 0))
            if not 0 < size <= 1024 * 1024:
                return self._send(413, {'error': 'Send at most one MiB per turn.'})
            data = json.loads(self.rfile.read(size).decode())
            result = self.server.chat.submit(data)
        except Conflict as e:
            return self._send(409, {'error': str(e)})
        except (ValueError, TypeError) as e:
            return self._send(400, {'error': str(e)})
        except Exception:
            return self._send(500, {'error': 'Could not complete this turn. Check the local checkpoint.'})
        self._send(200, result)


def server(path, port=0):
    chat = Conversation(path)
    httpd = ThreadingHTTPServer(('127.0.0.1', port), Handler)
    httpd.chat = chat
    httpd.token = secrets.token_urlsafe()
    return httpd


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--port', type=int, default=8765)
    p.add_argument('--state', type=Path, default=Path.home()/'.cemm-sapiens'/'chat.json')
    opts = p.parse_args()
    with server(opts.state, opts.port) as app:
        print(f'Open http://127.0.0.1:{app.server_port}/', flush=True)
        print(f'Local checkpoint  {app.chat.path}', flush=True)
        try:
            app.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == '__main__':
    main()
