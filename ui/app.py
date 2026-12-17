import sys
from pathlib import Path

from flask import Flask, render_template, request

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from coloring_book_generator import THEMES

from ui.jobs import JobBusy, JobManager

LINEART_METHODS = ["enhanced", "standard", "detailed"]


def create_app(output_dir: str | Path | None = None, run_cmd=None) -> Flask:
    app = Flask(__name__)
    app.config["PROJECT_ROOT"] = str(PROJECT_ROOT)
    app.config["OUTPUT_DIR"] = str(output_dir) if output_dir else str(PROJECT_ROOT / "output")
    app.extensions["jobs"] = JobManager(run_cmd=run_cmd, cwd=str(PROJECT_ROOT))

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
        data = request.get_json(silent=True) or {}
        theme = str(data.get("theme", "mandalas"))
        pages = int(data.get("pages", 30))
        title = str(data.get("title") or "").strip()
        method = str(data.get("lineart_method", "enhanced"))
        argv = [
            sys.executable, "-X", "utf8", "coloring_book_generator.py",
            "--theme", theme,
            "--pages", str(pages),
            "--force-lineart",
            "--lineart-method", method,
            "--pdf",
            "--output", "output",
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
        return app.extensions["jobs"].snapshot()

    return app


if __name__ == "__main__":
    create_app().run(host="127.0.0.1", port=5000)
