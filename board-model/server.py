#!/usr/bin/env python3
"""Shark UR2360EE Interactive 2D Board Model & Diagnostic Workbench Server."""
import json
import os
import mimetypes
from datetime import datetime
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_FILE = os.path.join(BASE_DIR, "board_data.json")
LOG_FILE = os.path.join(BASE_DIR, "test_log.json")
REF_LOG_FILE = os.path.join(os.path.dirname(BASE_DIR), "docs", "reference", "case-study-test-log.json")
ASSETS_DIR = os.path.join(BASE_DIR, "assets")


def _resolve_viewer_3d_dir():
    candidates = [
        os.environ.get("VIEWER_3D_DIR", ""),
        os.path.join(BASE_DIR, "vendor", "3d-viewer"),
        os.path.expanduser("~/.local/share/adom-3d-viewer-babylon9"),
    ]
    for c in candidates:
        if c and os.path.isdir(c):
            return c
    return candidates[-1]


VIEWER_3D_DIR = _resolve_viewer_3d_dir()

mimetypes.add_type("model/gltf-binary", ".glb")
mimetypes.add_type("application/javascript", ".js")
mimetypes.add_type("application/javascript", ".mjs")


def load_json(path, default):
    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return default
    return default


def save_json(path, obj):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=2)
    os.replace(tmp, path)


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass

    def _send_json(self, obj, code=200):
        body = json.dumps(obj).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _send_file(self, path):
        if not os.path.isfile(path):
            self.send_error(404, "Not found")
            return
        ctype, _ = mimetypes.guess_type(path)
        ctype = ctype or "application/octet-stream"
        with open(path, "rb") as f:
            data = f.read()
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        parsed = urlparse(self.path)
        p = parsed.path
        if p in ("/", "/index.html"):
            return self._send_file(os.path.join(BASE_DIR, "index.html"))
        if p in ("/3d", "/3d/", "/viewer_3d.html"):
            return self._send_file(os.path.join(BASE_DIR, "viewer_3d.html"))
        if p == "/health":
            return self._send_json({"ok": True, "service": "shark-2d-board"})
        if p == "/api/data":
            board = load_json(DATA_FILE, {})
            log = load_json(LOG_FILE, {"tests": {}, "components": {}, "updated": None})
            return self._send_json({"board": board, "log": log})
        if p == "/api/reference-log":
            ref = load_json(REF_LOG_FILE, {})
            return self._send_json(ref)
        if p == "/api/copper":
            copper = load_json(os.path.join(BASE_DIR, "copper_polylines.json"), {"count": 0, "polylines": []})
            return self._send_json(copper)
        if p.startswith("/vendor/3d-viewer/"):
            rel = os.path.basename(p[len("/vendor/3d-viewer/"):])
            return self._send_file(os.path.join(VIEWER_3D_DIR, rel))
        if p.startswith("/assets/"):
            rel = os.path.basename(p[len("/assets/"):])
            return self._send_file(os.path.join(ASSETS_DIR, rel))
        self.send_error(404, "Not found")

    def do_POST(self):
        parsed = urlparse(self.path)
        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length) if length > 0 else b"{}"
        try:
            payload = json.loads(raw.decode("utf-8"))
        except Exception:
            return self._send_json({"ok": False, "error": "Invalid JSON"}, 400)

        if parsed.path == "/api/log/test":
            tid = payload.get("id")
            if not tid:
                return self._send_json({"ok": False, "error": "Missing test id"}, 400)
            log = load_json(LOG_FILE, {"tests": {}, "components": {}, "updated": None})
            log["tests"][tid] = {
                "status": payload.get("status", "untested"),
                "reading": payload.get("reading", ""),
                "notes": payload.get("notes", ""),
                "updated": datetime.now().isoformat(timespec="seconds"),
            }
            log["updated"] = datetime.now().isoformat(timespec="seconds")
            save_json(LOG_FILE, log)
            return self._send_json({"ok": True, "log": log})

        if parsed.path == "/api/log/component":
            cid = payload.get("id")
            if not cid:
                return self._send_json({"ok": False, "error": "Missing component id"}, 400)
            log = load_json(LOG_FILE, {"tests": {}, "components": {}, "updated": None})
            entry = log["components"].get(cid, {"status": None, "readings": []})
            if "status" in payload and payload["status"]:
                entry["status"] = payload["status"]
            if payload.get("reading"):
                entry.setdefault("readings", []).insert(0, {
                    "mode": payload.get("mode", "Note"),
                    "value": payload.get("reading", ""),
                    "notes": payload.get("notes", ""),
                    "ts": datetime.now().isoformat(timespec="seconds"),
                })
            log["components"][cid] = entry
            log["updated"] = datetime.now().isoformat(timespec="seconds")
            save_json(LOG_FILE, log)
            return self._send_json({"ok": True, "log": log})

        if parsed.path == "/api/board/save":
            board = load_json(DATA_FILE, {})
            backup_path = os.path.join(BASE_DIR, "board_data.backup.json")
            if not os.path.exists(backup_path) and os.path.exists(DATA_FILE):
                save_json(backup_path, board)
            if "components" in payload and isinstance(payload["components"], list):
                board["components"] = payload["components"]
            if "traces" in payload and isinstance(payload["traces"], list):
                board["traces"] = payload["traces"]
            if "outline" in payload and isinstance(payload["outline"], list):
                board.setdefault("board", {})["outline"] = payload["outline"]
            if "holes" in payload and isinstance(payload["holes"], list):
                board.setdefault("board", {})["holes"] = payload["holes"]
            save_json(DATA_FILE, board)
            return self._send_json({
                "ok": True,
                "count": len(board.get("components", [])),
                "outline_pts": len(board.get("board", {}).get("outline", [])),
                "holes": len(board.get("board", {}).get("holes", [])),
            })

        if parsed.path == "/api/build-3d":
            try:
                import importlib
                import build_3d_glb
                importlib.reload(build_3d_glb)
                build_3d_glb.build()
                glb_path = os.path.join(ASSETS_DIR, "shark_board_3d.glb")
                board = load_json(DATA_FILE, {})
                return self._send_json({
                    "ok": True,
                    "size_kb": round(os.path.getsize(glb_path) / 1024.0, 1),
                    "components": len(board.get("components", [])),
                })
            except Exception as e:
                return self._send_json({"ok": False, "error": str(e)}, 500)

        if parsed.path == "/api/export-md":
            board = load_json(DATA_FILE, {})
            log = load_json(LOG_FILE, {"tests": {}, "components": {}})
            lines = [
                "# Shark UR2360EE — Logged Bench Readings",
                f"Exported: {datetime.now().isoformat(timespec='seconds')}",
                "",
                "## Guided Probe Tests",
                "| Test | Status | Reading | Notes |",
                "|---|---|---|---|",
            ]
            for t in board.get("probe_tests", []):
                st = log.get("tests", {}).get(t["id"], {})
                lines.append(
                    f"| {t['id']}: {t['title']} | {st.get('status', 'untested')} | {st.get('reading', '')} | {st.get('notes', '')} |"
                )
            lines += ["", "## Component Readings"]
            for cid, cdata in log.get("components", {}).items():
                lines.append(f"### {cid} (status: {cdata.get('status', 'default')})")
                for r in cdata.get("readings", []):
                    lines.append(f"- [{r.get('ts')}] **{r.get('mode')}**: `{r.get('value')}` {r.get('notes','')}")
            out_md = os.path.join(BASE_DIR, "bench_log_export.md")
            with open(out_md, "w", encoding="utf-8") as f:
                f.write("\n".join(lines) + "\n")
            return self._send_json({"ok": True, "path": out_md, "markdown": "\n".join(lines)})

        self.send_error(404, "Not found")


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8842"))
    srv = ThreadingHTTPServer(("0.0.0.0", port), Handler)
    print(f"Shark UR2360EE 2D Board Model serving on http://0.0.0.0:{port}/", flush=True)
    srv.serve_forever()
