import json as jsonlib
import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from urllib.parse import quote

from flask import Flask, abort, render_template, request, send_file

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from coloring_book_generator import THEMES
import gerador_local

from ui.jobs import JobBusy, JobManager

LINEART_METHODS = ["enhanced", "standard", "detailed"]

SUITES = {
    "qa": ["test_quality_assurance.py", "--full"],
    "coverage": ["test_expanded_coverage.py"],
    "lineart": ["test_improved_lineart.py", "--quick"],
}


def _open_in_explorer(path: str) -> None:
    subprocess.run(["explorer", path], check=False)


def create_app(output_dir: str | Path | None = None, run_cmd=None) -> Flask:
    app = Flask(__name__)
    app.config["PROJECT_ROOT"] = str(PROJECT_ROOT)
    app.config["OUTPUT_DIR"] = str(output_dir) if output_dir else str(PROJECT_ROOT / "output")
    app.extensions["jobs"] = JobManager(run_cmd=run_cmd, cwd=str(PROJECT_ROOT))

    def book_dir(name: str) -> Path | None:
        """Resolve a book folder only if `name` is a real entry of OUTPUT_DIR.

        Membership in listdir() makes traversal impossible by construction:
        names containing separators or `..` are never directory entries.
        """
        output = Path(app.config["OUTPUT_DIR"])
        if not output.is_dir():
            return None
        if name not in set(os.listdir(output)):
            return None
        path = (output / name).resolve()
        # defense in depth: a symlink/junction planted inside output/ must not
        # point the gallery outside of it
        if not path.is_relative_to(output.resolve()):
            return None
        return path if path.is_dir() else None

    @app.get("/")
    def index():
        return render_template("index.html")

    @app.get("/api/config")
    def api_config():
        themes = [{"key": key, "name": value.get("name", key)} for key, value in THEMES.items()]
        return {
            "themes": themes,
            "lineart_methods": LINEART_METHODS,
            "defaults": {"pages": 30, "lineart_method": "enhanced"},
        }

    @app.post("/api/generate")
    def api_generate():
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            return {"error": "JSON object body expected"}, 400

        theme = data.get("theme", "mandalas")
        if not isinstance(theme, str) or theme not in THEMES:
            return {"error": "unknown theme", "valid": sorted(THEMES)}, 400

        pages = data.get("pages", 30)
        if isinstance(pages, bool) or not isinstance(pages, int) or not 1 <= pages <= 100:
            return {"error": "pages must be an integer between 1 and 100"}, 400

        title = data.get("title") or ""
        if not isinstance(title, str):
            return {"error": "title must be a string"}, 400
        title = title.strip()

        method = data.get("lineart_method", "enhanced")
        if not isinstance(method, str) or method not in LINEART_METHODS:
            return {"error": "unknown lineart_method", "valid": LINEART_METHODS}, 400

        argv = [
            sys.executable, "-X", "utf8", "coloring_book_generator.py",
            "--theme", theme,
            "--pages", str(pages),
            "--backend", "local",
            "--force-lineart",
            "--lineart-method", method,
            "--pdf",
            "--output", app.config["OUTPUT_DIR"],
        ]
        if title:
            argv += ["--title", title]
        try:
            app.extensions["jobs"].submit("generation", argv, f"{theme} ({pages} páginas)")
        except JobBusy:
            return {"error": "busy"}, 409
        return {"ok": True}, 202

    @app.get("/api/status")
    def api_status():
        snapshot = app.extensions["jobs"].snapshot()
        snapshot["system"] = {
            "python_version": sys.version.split()[0],
            "backend": "local",
            "gerador": "Gerador: no seu computador (SDXL + Lightning)",
            "local": gerador_local.situacao(),
        }
        return snapshot

    @app.post("/api/tests")
    def api_tests():
        data = request.get_json(silent=True) or {}
        suite = str(data.get("suite", ""))
        if suite not in SUITES:
            return {"error": "unknown suite", "valid": sorted(SUITES)}, 400
        argv = [sys.executable, "-X", "utf8", *SUITES[suite]]
        try:
            app.extensions["jobs"].submit("test", argv, f"testes: {suite}")
        except JobBusy:
            return {"error": "busy"}, 409
        return {"ok": True}, 202

    @app.get("/api/books")
    def api_books():
        output = Path(app.config["OUTPUT_DIR"])
        books = []
        if output.is_dir():
            for entry in sorted(output.iterdir(), reverse=True):
                if not entry.is_dir():
                    continue
                has_meta = (entry / "metadata.json").is_file()
                has_pdf = bool(list(entry.glob("*.pdf")))
                if not (has_meta or has_pdf):
                    continue
                title = entry.name
                if has_meta:
                    try:
                        meta = jsonlib.loads(
                            (entry / "metadata.json").read_text(encoding="utf-8")
                        )
                        if isinstance(meta, dict):
                            title = meta.get("title") or title
                    except (jsonlib.JSONDecodeError, OSError):
                        pass
                books.append(
                    {
                        "name": entry.name,
                        "title": title,
                        "date": datetime.fromtimestamp(entry.stat().st_mtime).strftime("%Y-%m-%d %H:%M"),
                        "has_pdf": has_pdf,
                        "thumb_url": f"/api/book/{quote(entry.name)}/thumb",
                        "pdf_url": f"/api/book/{quote(entry.name)}/pdf",
                    }
                )
        return books

    @app.get("/api/book/<name>/pdf")
    def api_book_pdf(name: str):
        book = book_dir(name)
        if book is None:
            abort(404)
        pdfs = sorted(book.glob("*.pdf"))
        if not pdfs:
            abort(404)
        return send_file(pdfs[0], mimetype="application/pdf")

    @app.get("/api/book/<name>/thumb")
    def api_book_thumb(name: str):
        book = book_dir(name)
        if book is None:
            abort(404)
        thumb = book / "images" / "page_001.png"
        if not thumb.is_file():
            abort(404)
        return send_file(thumb)

    @app.post("/api/book/<name>/open")
    def api_book_open(name: str):
        book = book_dir(name)
        if book is None:
            abort(404)
        _open_in_explorer(str(book))
        return {"ok": True}

    return app


if __name__ == "__main__":
    create_app().run(host="127.0.0.1", port=5000)
