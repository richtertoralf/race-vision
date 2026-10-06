#!/usr/bin/env python3
"""Expose the number-only view without restarting an ongoing inference run."""
import argparse
import json
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.error import URLError
from urllib.parse import parse_qs, urlencode, urlsplit
from urllib.request import urlopen

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from racevision.live_api import ApiError, bib_tracks


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--upstream', default='http://127.0.0.1:8782')
    parser.add_argument('--port', type=int, default=8783)
    args = parser.parse_args()

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            try:
                target = urlsplit(self.path)
                if target.path != '/api/v1/bibs':
                    raise ApiError(404, 'use /api/v1/bibs')
                query = parse_qs(target.query)
                mode = query.pop('bib', ['plausible'])[0]
                bib_tracks([], mode)
                with urlopen(args.upstream + '/api/v1/tracks?' + urlencode(query, doseq=True), timeout=5) as response:
                    body = json.load(response)
                body['tracks'] = bib_tracks(body['tracks'], mode)
                status = 200
            except ApiError as exc:
                status, body = exc.status, {'error': str(exc)}
            except (URLError, TimeoutError, ValueError, KeyError) as exc:
                status, body = 502, {'error': 'upstream unavailable: ' + str(exc)}
            encoded = (json.dumps(body, ensure_ascii=False) + '\n').encode()
            self.send_response(status)
            self.send_header('Content-Type', 'application/json; charset=utf-8')
            self.send_header('Content-Length', str(len(encoded)))
            self.send_header('Cache-Control', 'no-store')
            self.end_headers()
            self.wfile.write(encoded)

    ThreadingHTTPServer(('0.0.0.0', args.port), Handler).serve_forever()


if __name__ == '__main__':
    main()
