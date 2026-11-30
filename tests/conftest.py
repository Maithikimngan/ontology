import pytest


@pytest.fixture(autouse=True)
def data(tmp_path, monkeypatch):
    monkeypatch.setenv("ONTO_DATA", str(tmp_path / "ws"))
    monkeypatch.setenv("ONTO_DB_SOURCES", str(tmp_path / "ws" / "nguon-du-lieu.json"))
    return tmp_path / "ws"
