from pathlib import Path

from flask import Flask, render_template

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def create_app(output_dir: str | Path | None = None) -> Flask:
    app = Flask(__name__)
    app.config["PROJECT_ROOT"] = str(PROJECT_ROOT)
    app.config["OUTPUT_DIR"] = str(output_dir) if output_dir else str(PROJECT_ROOT / "output")

    @app.get("/")
    def index():
        return render_template("index.html")

    return app


if __name__ == "__main__":
    create_app().run(host="127.0.0.1", port=5000)
