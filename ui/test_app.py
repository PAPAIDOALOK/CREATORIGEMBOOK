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
