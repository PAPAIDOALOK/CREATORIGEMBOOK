import sys
import pathlib
import threading
import time
import json as jsonlib

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from ui.app import create_app

GEN_BODY = {"theme": "mandalas", "pages": 2, "title": "", "lineart_method": "enhanced"}


@pytest.fixture
def books_app(tmp_path):
    output = tmp_path / "output"
    book = output / "Livelo_Test_20260101_000000"
    (book / "images").mkdir(parents=True)
    (book / "images" / "page_001.png").write_bytes(b"\x89PNG fake")
    (book / "Livelo_Test.pdf").write_bytes(b"%PDF-1.4 fake")
    (book / "metadata.json").write_text(
        jsonlib.dumps({"title": "Livelo Test"}), encoding="utf-8"
    )
    # sibling secret OUTSIDE output/ — must never be served by any URL
    (tmp_path / "FORA_do_output.pdf").write_bytes(b"%PDF-FORA secret")
    return create_app(output_dir=output)


@pytest.fixture
def corrupt_app(tmp_path):
    output = tmp_path / "output"
    book = output / "Corrompido_20260101_000000"
    (book / "images").mkdir(parents=True)
    (book / "images" / "page_001.png").write_bytes(b"\x89PNG fake")
    (book / "Corrompido.pdf").write_bytes(b"%PDF-1.4 fake")
    (book / "metadata.json").write_text("[]", encoding="utf-8")  # valid JSON, not an object
    return create_app(output_dir=output)


def poll_done(client, timeout=5.0):
    deadline = time.time() + timeout
    status = client.get("/api/status").get_json()
    while status["busy"] and time.time() < deadline:
        time.sleep(0.05)
        status = client.get("/api/status").get_json()
    return status


def test_index_returns_html():
    app = create_app()
    client = app.test_client()
    resp = client.get("/")
    assert resp.status_code == 200
    assert b"CREATORIGEMBOOK" in resp.data
    assert b"Gerar" in resp.data


def test_config_lists_all_themes():
    app = create_app()
    client = app.test_client()
    resp = client.get("/api/config")
    assert resp.status_code == 200
    data = resp.get_json()
    keys = {t["key"] for t in data["themes"]}
    for required in ["mandalas", "animals", "nature", "geometric", "fantasy", "patterns", "inspirational"]:
        assert required in keys
    assert len(keys) >= 7
    assert data["defaults"]["lineart_method"] == "enhanced"


def test_generate_reports_progress():
    lines = ["Generating page 1/2...", "Generating page 2/2...", "Generated 2/2 pages"]

    def fake(argv, on_line):
        for line in lines:
            on_line(line)
        return 0

    app = create_app(run_cmd=fake)
    client = app.test_client()
    resp = client.post("/api/generate", json=GEN_BODY)
    assert resp.status_code == 202

    status = poll_done(client)
    job = status["job"]
    assert job["status"] == "done"
    assert job["current"] == 2
    assert job["total"] == 2
    assert any("Generating page 2/2" in line for line in job["log"])
    assert job["exit_code"] == 0
    assert status["busy"] is False


def test_generate_conflict_when_busy():
    release = threading.Event()

    def blocking(argv, on_line):
        on_line("started")
        release.wait(timeout=5)
        return 0

    app = create_app(run_cmd=blocking)
    client = app.test_client()
    first = client.post("/api/generate", json=GEN_BODY)
    assert first.status_code == 202

    second = client.post("/api/generate", json=GEN_BODY)
    assert second.status_code == 409

    release.set()
    status = poll_done(client)
    assert status["job"]["status"] == "done"


def test_failed_run_reports_error_with_log():
    def failing(argv, on_line):
        on_line("boom")
        return 1

    app = create_app(run_cmd=failing)
    client = app.test_client()
    resp = client.post("/api/generate", json=GEN_BODY)
    assert resp.status_code == 202

    status = poll_done(client)
    job = status["job"]
    assert job["status"] == "error"
    assert job["exit_code"] == 1
    assert any("boom" in line for line in job["log"])


def test_books_lists_existing(books_app):
    client = books_app.test_client()
    resp = client.get("/api/books")
    assert resp.status_code == 200
    books = resp.get_json()
    assert len(books) == 1
    book = books[0]
    assert book["name"] == "Livelo_Test_20260101_000000"
    assert book["title"] == "Livelo Test"
    assert book["has_pdf"] is True
    assert book["thumb_url"].endswith("/thumb")
    assert book["pdf_url"].endswith("/pdf")
    assert book["date"]  # spec §4.4: each card carries a date


def test_status_includes_system_info():
    app = create_app()
    client = app.test_client()
    data = client.get("/api/status").get_json()
    assert data["system"]["python_version"].startswith("3.")
    assert data["system"]["backend"] == "local"
    assert data["system"]["gerador"] == "Gerador: no seu computador (SDXL + Lightning)"
    assert set(data["system"]["local"]) >= {"pronto", "mensagem", "placa", "modelos"}


def test_generate_manda_backend_local():
    recebidos = []

    def fake(argv, on_line):
        recebidos.append(list(argv))
        return 0

    app = create_app(run_cmd=fake)
    client = app.test_client()
    assert client.post("/api/generate", json=GEN_BODY).status_code == 202
    poll_done(client)
    argv = recebidos[0]
    assert argv[argv.index("--backend") + 1] == "local"


def test_book_pdf_serves_file(books_app):
    client = books_app.test_client()
    resp = client.get("/api/book/Livelo_Test_20260101_000000/pdf")
    assert resp.status_code == 200
    assert resp.headers["Content-Type"].startswith("application/pdf")
    assert resp.data.startswith(b"%PDF")


def test_book_pdf_rejects_traversal(books_app):
    client = books_app.test_client()
    # `%2F` dies at routing (decodes into extra segments) — kept as a regression
    # guard, but the cases below are the ones that actually reach book_dir()
    assert client.get("/api/book/..%2F..%2Fetc/pdf").status_code == 404
    # without book_dir()'s listdir guard, `..` would resolve to the parent dir
    # and serve the sibling secret planted outside output/
    for name in ("%2E%2E", "..%5C", "%2E%2E%5C%2E%2E", "%2E%2E%2F"):
        resp = client.get(f"/api/book/{name}/pdf", follow_redirects=True)
        assert resp.status_code == 404, name
        assert b"%PDF-FORA" not in resp.data, name
        assert b"%PDF-1.4" not in resp.data, name


def test_books_survives_corrupt_metadata(corrupt_app):
    client = corrupt_app.test_client()
    resp = client.get("/api/books")
    assert resp.status_code == 200
    books = resp.get_json()
    assert len(books) == 1
    assert books[0]["name"] == "Corrompido_20260101_000000"
    assert books[0]["has_pdf"] is True


def test_open_folder_rejects_unknown(books_app):
    client = books_app.test_client()
    resp = client.post("/api/book/nao-existe/open")
    assert resp.status_code == 404


def test_tests_enqueue_valid_suite():
    seen = {}

    def fake(argv, on_line):
        seen["argv"] = argv
        on_line("ok")
        return 0

    app = create_app(run_cmd=fake)
    client = app.test_client()
    resp = client.post("/api/tests", json={"suite": "qa"})
    assert resp.status_code == 202

    status = poll_done(client)
    assert status["job"]["kind"] == "test"
    assert "-X" in seen["argv"]
    assert "utf8" in seen["argv"]
    assert any("test_quality_assurance.py" in arg for arg in seen["argv"])


def test_unknown_suite_rejected():
    def fake(argv, on_line):  # pragma: no cover - must never run
        raise AssertionError("nothing must be enqueued for an unknown suite")

    app = create_app(run_cmd=fake)
    client = app.test_client()
    resp = client.post("/api/tests", json={"suite": "xyz"})
    assert resp.status_code == 400
    status = client.get("/api/status").get_json()
    assert status["job"] is None
    assert status["busy"] is False


def test_generate_rejects_invalid_input():
    def fake(argv, on_line):  # pragma: no cover - must only run for valid input
        on_line("ok")
        return 0

    app = create_app(run_cmd=fake)
    client = app.test_client()

    # non-object bodies
    assert client.post("/api/generate", json=[1, 2]).status_code == 400
    assert client.post("/api/generate", data="not json").status_code == 400

    # garbage / out-of-range pages
    for bad in ["abc", "2.5", None, -5, 0, 10**9, True, [3]]:
        resp = client.post("/api/generate", json={**GEN_BODY, "pages": bad})
        assert resp.status_code == 400, f"pages={bad!r} must be rejected"

    # unknown theme / lineart method
    resp = client.post("/api/generate", json={**GEN_BODY, "theme": "nope"})
    assert resp.status_code == 400
    resp = client.post("/api/generate", json={**GEN_BODY, "lineart_method": "nope"})
    assert resp.status_code == 400

    # non-string title
    resp = client.post("/api/generate", json={**GEN_BODY, "title": 123})
    assert resp.status_code == 400

    # nothing may have been enqueued by any of the rejects above
    status = client.get("/api/status").get_json()
    assert status["job"] is None
    assert status["busy"] is False
