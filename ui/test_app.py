import sys
import pathlib

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from ui.app import create_app


def test_index_returns_html():
    app = create_app()
    client = app.test_client()
    resp = client.get("/")
    assert resp.status_code == 200
    assert b"CREATORIGEMBOOK" in resp.data
    assert b"Gerar" in resp.data
