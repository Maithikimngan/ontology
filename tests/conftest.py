import pytest


@pytest.fixture(autouse=True)
def data(tmp_path, monkeypatch):
    monkeypatch.setenv("ONTO_DATA", str(tmp_path / "ws"))
    return tmp_path / "ws"
