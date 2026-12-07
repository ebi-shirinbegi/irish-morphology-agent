"""Browse a frozen pilot resource or call its JSON lookup API."""
import argparse
from html import escape
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from pilot import predict


def serve(resource, port):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            url = urlsplit(self.path)
            if url.path not in ("/", "/api/lemma"):
                self.send_error(404)
                return
            form = parse_qs(url.query).get("form", [""])[0].strip().lower()
            lemma = predict(form, resource["lookup"], resource["rules"])
            method = ("seed lookup" if form in resource["lookup"] else
                      "prefix rule" if lemma != form else "identity fallback")
            if url.path == "/api/lemma":
                body = json.dumps(dict(form=form, lemma=lemma, method=method), ensure_ascii=False)
                mime = "application/json"
            else:
                body = ('<!doctype html><meta charset=utf-8><title>Irish noun lookup</title>'
                        '<main><h1>Irish noun lookup</h1><form><label>Word form '
                        '<input name=form required value="' + escape(form) + '"></label> '
                        '<button>Look up</button></form>')
                if form:
                    body += '<p>Predicted lemma: <strong>' + escape(lemma) + '</strong> (' + method + ')</p>'
                body += '</main>'
                mime = "text/html"
            data = body.encode()
            self.send_response(200)
            self.send_header("Content-Type", mime + "; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
    print(f"Open http://127.0.0.1:{port}", flush=True)
    HTTPServer(("127.0.0.1", port), Handler).serve_forever()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("resource", type=Path)
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    serve(json.loads(args.resource.read_text()), args.port)
