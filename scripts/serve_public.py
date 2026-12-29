#!/usr/bin/env python3
"""Preview public/ locally the way Cloudflare Pages serves it.

  /a/b          -> a/b.html            /a/b.html -> 308 to /a/b
  /a/           -> a/index.html        /a/index.html -> 308 to /a/
  /a (folder)   -> 308 to /a/          unknown path -> 404.html with status 404
  static rules from _redirects (exact paths) are applied first.
  headers from the "/*" block of _headers (security policy and so on) are sent on every response,
  so the Content-Security-Policy is enforced here just as in production.

Usage: python3 scripts/serve_public.py [--port 8788] [--dir public]
"""
import argparse
import http.server
import os
import sys
from urllib.parse import unquote, urlsplit

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from qcommon import ROOT  # noqa: E402


def make_handler(public):
    redirects = {}
    rpath = os.path.join(public, "_redirects")
    if os.path.exists(rpath):
        for line in open(rpath, encoding="utf-8"):
            parts = line.split()
            if len(parts) == 3 and not parts[0].startswith("#"):
                redirects[parts[0]] = (parts[1], int(parts[2]))

    global_headers = []
    hpath = os.path.join(public, "_headers")
    if os.path.exists(hpath):
        block = None
        for line in open(hpath, encoding="utf-8"):
            if not line.strip() or line.lstrip().startswith("#"):
                continue
            if not line[0].isspace():
                block = line.strip()
            elif block == "/*" and ":" in line:
                name, value = line.strip().split(":", 1)
                global_headers.append((name.strip(), value.strip()))

    class Handler(http.server.SimpleHTTPRequestHandler):
        extensions_map = {**http.server.SimpleHTTPRequestHandler.extensions_map,
                          ".webmanifest": "application/manifest+json", ".tsv": "text/tab-separated-values; charset=utf-8",
                          ".csv": "text/csv; charset=utf-8", ".txt": "text/plain; charset=utf-8",
                          ".html": "text/html; charset=utf-8", ".svg": "image/svg+xml"}

        def __init__(self, *a, **kw):
            super().__init__(*a, directory=public, **kw)

        def end_headers(self):
            for name, value in global_headers:
                if name.lower() != "strict-transport-security" and "upgrade-insecure-requests" not in value:
                    self.send_header(name, value)
                elif name.lower() == "content-security-policy":
                    # upgrade-insecure-requests would push http://localhost to https and break the preview
                    self.send_header(name, value.replace("; upgrade-insecure-requests", ""))
            super().end_headers()

        def redirect(self, location, code=308):
            self.send_response(code)
            self.send_header("Location", location)
            self.send_header("Content-Length", "0")
            self.end_headers()

        def not_found(self):
            body = open(os.path.join(public, "404.html"), "rb").read()
            self.send_response(404)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(body)

        def route(self):
            parts = urlsplit(self.path)
            path = unquote(parts.path)
            query = ("?" + parts.query) if parts.query else ""
            if path in redirects:
                target, code = redirects[path]
                return self.redirect(target, code)
            if path.endswith("/index.html"):
                return self.redirect(path[: -len("index.html")] + query)
            if path.endswith(".html") and path != "/404.html":
                return self.redirect(path[:-5] + query)
            full = os.path.join(public, path.lstrip("/"))
            if path.endswith("/"):
                if os.path.isfile(os.path.join(full, "index.html")):
                    self.path = path + "index.html"
                    return None
                return self.not_found()
            if os.path.isfile(full):
                return None
            if os.path.isfile(full + ".html"):
                self.path = path + ".html"
                return None
            if os.path.isdir(full):
                return self.redirect(path + "/" + query)
            return self.not_found()

        def do_GET(self):
            if self.route() is None:
                super().do_GET()

        def do_HEAD(self):
            if self.route() is None:
                super().do_HEAD()

    return Handler


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8788)
    ap.add_argument("--dir", default=os.path.join(ROOT, "public"))
    args = ap.parse_args()
    public = os.path.abspath(args.dir)
    if not os.path.isfile(os.path.join(public, "index.html")):
        sys.exit(f"{public} has no index.html; run scripts/build_public_site.py first")
    server = http.server.ThreadingHTTPServer(("127.0.0.1", args.port), make_handler(public))
    print(f"serving {public} at http://127.0.0.1:{args.port}/")
    server.serve_forever()


if __name__ == "__main__":
    main()
