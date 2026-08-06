#!/usr/bin/env python3
"""Offline live preview server for this documentation repository.

Renders Markdown to HTML on every request (so edits show up on refresh) and
serves the repository root so relative assets such as ``assets/gcp-1.png``
load exactly as they do on GitHub. Rendering is done locally with the
``markdown`` package -- no network access or GitHub token is required.

Usage:
    python3 scripts/preview.py [--host HOST] [--port PORT] [--file README.md]
"""
from __future__ import annotations

import argparse
import html
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

try:
    import markdown as md_lib
except ImportError:  # pragma: no cover - guidance for a missing dependency
    raise SystemExit(
        "The 'markdown' package is required. Install dev dependencies with:\n"
        "    pip install --user --break-system-packages -r requirements-dev.txt"
    )

PAGE_TEMPLATE = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{title}</title>
  <style>
    body {{ box-sizing: border-box; max-width: 900px; margin: 0 auto;
           padding: 32px 24px 96px; font-family: -apple-system, BlinkMacSystemFont,
           "Segoe UI", Helvetica, Arial, sans-serif; color: #1f2328; line-height: 1.6; }}
    .status {{ position: fixed; top: 10px; right: 12px; font-size: 12px; color: #57606a;
              background: #f6f8fa; border: 1px solid #d0d7de; border-radius: 6px;
              padding: 3px 8px; }}
    h1, h2, h3 {{ border-bottom: 1px solid #d8dee4; padding-bottom: .3em; }}
    code {{ background: #eff1f3; padding: .2em .4em; border-radius: 6px;
           font-family: ui-monospace, SFMono-Regular, Menlo, monospace; }}
    pre {{ background: #f6f8fa; padding: 16px; border-radius: 6px; overflow: auto; }}
    pre code {{ background: transparent; padding: 0; }}
    img {{ max-width: 100%; border: 1px solid #d0d7de; border-radius: 6px; }}
    table {{ border-collapse: collapse; }}
    th, td {{ border: 1px solid #d0d7de; padding: 6px 13px; }}
    a {{ color: #0969da; }}
  </style>
</head>
<body>
  <span class="status" id="status">live preview</span>
  {body}
  <script>
    // Poll the source file's modification time and reload on change.
    let last = null;
    async function tick() {{
      try {{
        const r = await fetch('__preview_mtime__', {{cache: 'no-store'}});
        const t = await r.text();
        if (last !== null && t !== last) location.reload();
        last = t;
        document.getElementById('status').textContent = 'live preview';
      }} catch (e) {{
        document.getElementById('status').textContent = 'disconnected';
      }}
    }}
    setInterval(tick, 1000); tick();
  </script>
</body>
</html>
"""

EXTENSIONS = ["extra", "sane_lists", "toc", "codehilite"]


class PreviewHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, source: Path, root: Path, **kwargs):
        self.source = source
        self.doc_root = root
        super().__init__(*args, directory=str(root), **kwargs)

    def log_message(self, fmt, *args):  # keep the terminal readable
        return

    def _send(self, body: bytes, content_type: str, status: int = 200) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = urlparse(self.path).path

        if path == "/__preview_mtime__":
            try:
                mtime = str(self.source.stat().st_mtime)
            except OSError:
                mtime = "missing"
            self._send(mtime.encode(), "text/plain")
            return

        if path in ("/", "/index.html"):
            self._render_source()
            return

        # Fall back to static file serving (assets, other docs) from the repo root.
        super().do_GET()

    def _render_source(self):
        if not self.source.exists():
            self._send(
                f"Source file not found: {self.source}".encode(),
                "text/plain; charset=utf-8",
                status=404,
            )
            return
        text = self.source.read_text(encoding="utf-8", errors="replace")
        body = md_lib.markdown(text, extensions=EXTENSIONS)
        page = PAGE_TEMPLATE.format(
            title=html.escape(self.source.name), body=body
        )
        self._send(page.encode("utf-8"), "text/html; charset=utf-8")


def main() -> int:
    repo_root = Path(__file__).resolve().parent.parent
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--port", type=int, default=8080)
    parser.add_argument(
        "--file", default="README.md", help="Markdown file to render at '/'."
    )
    args = parser.parse_args()

    source = (repo_root / args.file).resolve()
    handler = partial(PreviewHandler, source=source, root=repo_root)
    server = ThreadingHTTPServer((args.host, args.port), handler)
    shown_host = "localhost" if args.host in ("0.0.0.0", "") else args.host
    print(f"Docs preview serving {source.name} at http://{shown_host}:{args.port}/")
    print(f"Repository root: {repo_root}")
    print("Rendering offline with python-markdown. Press Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping preview server.")
        server.shutdown()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
