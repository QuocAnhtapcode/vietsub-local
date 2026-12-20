"""Serve one private subtitle review session on the local machine."""

import argparse
import json
import mimetypes
import os
import re
import secrets
import subprocess
import tempfile
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs

from runtime import HOME, PROJECTS, claim
from session import Session

WEB = HOME / "web"
TYPES = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".svg": "image/svg+xml",
    ".woff2": "font/woff2",
}
# Nothing else is served.
STATIC = {f.relative_to(WEB).as_posix(): f for f in WEB.rglob("*") if f.suffix in TYPES}


def byte_range(header, size):
    """Return inclusive byte limits for a single HTTP Range."""
    match = re.fullmatch(r"bytes=(\d{0,20})-(\d{0,20})", header.strip(), re.ASCII)
    if not match or not any(match.groups()) or not size:
        raise ValueError()
    start, end = match.groups()
    if not start:
        first, last = max(0, size - int(end)), size - 1
    else:
        first, last = int(start), min(size - 1, int(end) if end else size - 1)
    if first > last:
        raise ValueError()
    return first, last


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass  # Do not put the private session URL or filenames in access logs.

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        super().end_headers()

    def reply(self, payload, status=200):
        content = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(content)

    def route(self):
        path, _, query = self.path.partition("?")
        host = f"127.0.0.1:{self.server.server_port}"
        if (
            self.headers.get_all("Host") != [host]
            or self.headers.get_all("Origin") not in (None, ["http://" + host])
            or not path.startswith(self.server.prefix)
        ):
            self.reply({"error": "Phiên làm việc không hợp lệ."}, 403)
            return
        name = path[len(self.server.prefix) :]
        session = self.server.session
        if self.command == "POST":
            if self.headers.get_content_type() != "application/json":
                self.reply({"error": "Cần gửi dữ liệu JSON."}, 415)
                return
            try:
                length = int(self.headers.get("Content-Length", "-1"))
                if not 0 < length <= 32 * 1024 * 1024 or "Transfer-Encoding" in self.headers:
                    raise ValueError("Kích thước yêu cầu không hợp lệ.")
                body = json.loads(self.rfile.read(length).decode("utf-8"))
                if not isinstance(body, dict):
                    raise TypeError("Dữ liệu không hợp lệ.")
                response = session.action(name, body)
            except (TypeError, ValueError, RuntimeError, OSError, subprocess.TimeoutExpired) as exc:
                self.reply({"error": str(exc)}, 400)
                return
            self.reply(response)
        elif name == "projects":
            self.reply(session.overview())
        elif name == "status":
            self.reply(session.status())
        elif not name or name in STATIC:
            page = STATIC[name or "index.html"]
            self.file(page, TYPES[page.suffix])
        elif name in ("source", "preview"):
            path = session.media(name, parse_qs(query).get("id", [""])[0])
            if not path:
                self.reply({"error": "Không tìm thấy video."}, 404)
                return
            mime = mimetypes.guess_type(str(path))[0] or ""
            self.file(path, mime if mime.startswith("video/") else "application/octet-stream")
        else:
            self.reply({"error": "Không tìm thấy nội dung."}, 404)

    def file(self, path, mime):
        try:
            handle = path.open("rb")
        except OSError:
            self.reply({"error": "Không mở được tệp."}, 404)
            return
        with handle:
            size = os.fstat(handle.fileno()).st_size
            first, last = 0, size - 1
            if "Range" in self.headers:
                try:
                    first, last = byte_range(self.headers["Range"], size)
                except ValueError:
                    self.send_response(416)
                    self.send_header("Content-Range", f"bytes */{size}")
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                    return
                self.send_response(206)
                self.send_header("Content-Range", f"bytes {first}-{last}/{size}")
            else:
                self.send_response(200)
            remaining = last - first + 1
            self.send_header("Accept-Ranges", "bytes")
            self.send_header("Content-Type", mime)
            self.send_header("Content-Length", str(remaining))
            self.end_headers()
            if self.command == "HEAD":
                return
            handle.seek(first)
            while remaining:
                block = handle.read(min(remaining, 256 * 1024))
                if not block:
                    break
                self.wfile.write(block)
                remaining -= len(block)

    def do_GET(self):
        try:
            self.route()
        except (ConnectionError, TimeoutError):
            pass  # The player can abandon an outstanding range while seeking.

    do_HEAD = do_POST = do_GET


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument("--video", type=Path)
    args = parser.parse_args()
    # Two copies would run, and cancel, each other's steps.
    address = PROJECTS / ".address"
    held = claim(PROJECTS)
    if not held:
        print("Ung dung dang mo san. Dung lai cua so truoc.", flush=True)
        if address.is_file() and not args.no_browser:
            webbrowser.open(address.read_text(encoding="utf-8"))
        return
    address.unlink(missing_ok=True)
    with tempfile.TemporaryDirectory(prefix="subtitle-", ignore_cleanup_errors=True) as tempdir:
        session = Session(Path(tempdir))
        if args.video:
            session.set_source(args.video)
        with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
            server.session = session
            server.prefix = "/" + secrets.token_urlsafe(24) + "/"
            url = f"http://127.0.0.1:{server.server_port}{server.prefix}"
            address.write_text(url, encoding="utf-8")
            print(url, flush=True)
            if not args.no_browser:
                print("Giu cua so nay khi su dung. Nhan Ctrl+C de dung.", flush=True)
                webbrowser.open(url)
            try:
                server.serve_forever()
            except KeyboardInterrupt:
                pass
            finally:
                address.unlink(missing_ok=True)
                session.close()


if __name__ == "__main__":
    main()
