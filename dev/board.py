#!/usr/bin/env python3
"""Shows a board of variants and questions in the browser and receives what the user chose, drew and wrote (change 0026).

    board.py FOLDER [--port N]

FOLDER holds board.json (see dev/board.html for its shape) and the pictures and pages it names. Every SEND is stored in
FOLDER/answers/, and printed as one line that starts with ANSWER, so that whoever started this can wait for it. Drawings
arrive as pages of their own: the frozen screen with the marks on it. Only this computer can reach it, nothing leaves it.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

PAGE = Path(__file__).with_name("board.html")
MAX_BYTES = 64 * 1024 * 1024


class Handler(SimpleHTTPRequestHandler):
    def log_message(self, *_: object) -> None:
        pass

    def end_headers(self) -> None:
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def _ours(self) -> bool:
        """Another website open in the browser must not be able to read or answer a board."""
        here = f"127.0.0.1:{self.server.server_address[1]}"
        origin = self.headers.get("Origin")
        if self.headers.get("Host") == here and origin in (None, f"http://{here}"):
            return True
        self.send_error(403)
        return False

    def do_GET(self) -> None:
        if not self._ours():
            return
        if self.path.split("?")[0] != "/":
            super().do_GET()
            return
        body = PAGE.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self) -> None:
        length = int(self.headers.get("Content-Length") or 0)
        if not self._ours():
            return
        if self.path != "/answer" or self.headers.get("Content-Type") != "application/json" or not 0 < length <= MAX_BYTES:
            self.send_error(400)
            return
        answer = json.loads(self.rfile.read(length))
        folder = Path(self.directory) / "answers" / datetime.now().strftime("%m%d-%H%M%S")
        folder.mkdir(parents=True)
        for number, sheet in enumerate(answer.get("sheets", []), 1):
            name = f"{number}-{re.sub(r'[^a-z0-9]+', '-', str(sheet.get('of', 'sheet')).lower()).strip('-')[:40]}.html"
            (folder / name).write_text(sheet.pop("html"), encoding="utf-8")
            sheet["file"] = name
        (folder / "answer.json").write_text(json.dumps(answer, ensure_ascii=False, indent=1), encoding="utf-8")
        self.send_response(204)
        self.end_headers()
        print(f"ANSWER {folder / 'answer.json'}", flush=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("folder", type=Path)
    parser.add_argument("--port", type=int, default=8737)
    args = parser.parse_args()
    folder = args.folder.resolve()
    json.loads((folder / "board.json").read_text(encoding="utf-8"))
    with ThreadingHTTPServer(("127.0.0.1", args.port), partial(Handler, directory=str(folder))) as server:
        print(f"BOARD http://127.0.0.1:{server.server_address[1]}/", flush=True)
        server.serve_forever()
    return 0


if __name__ == "__main__":
    sys.exit(main())
