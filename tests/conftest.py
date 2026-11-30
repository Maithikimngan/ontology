import pytest

# Biến môi trường chọn model ngoài shell không được làm lệch test.
_BIEN_MODEL = ("ONTO_MODEL_PROVIDER", "ONTO_EFFORT", "ONTO_CLAUDE_MODEL", "ONTO_DEEPSEEK_BASE_URL",
               "ONTO_DEEPSEEK_MODEL", "DEEPSEEK_API_KEY", "ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN",
               "ANTHROPIC_BASE_URL")


@pytest.fixture(autouse=True)
def data(tmp_path, monkeypatch):
    monkeypatch.setenv("ONTO_DATA", str(tmp_path / "ws"))
    for k in _BIEN_MODEL:
        monkeypatch.delenv(k, raising=False)
    return tmp_path / "ws"
