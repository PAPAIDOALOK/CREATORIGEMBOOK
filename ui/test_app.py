import sys
import pathlib
import threading
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from ui.app import create_app

GEN_BODY = {"theme": "mandalas", "pages": 2, "title": "", "lineart_method": "enhanced"}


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
