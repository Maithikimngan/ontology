import pytest

# Biến môi trường chọn model ngoài shell không được làm lệch test.
_BIEN_MODEL = ("ONTO_MODEL_PROVIDER", "ONTO_EFFORT", "ONTO_CLAUDE_MODEL", "ONTO_DEEPSEEK_BASE_URL",
               "ONTO_DEEPSEEK_MODEL", "DEEPSEEK_API_KEY", "ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN",
               "ANTHROPIC_BASE_URL", "ONTO_CHAM", "ONTO_CHAM_MODEL")
# Biến chế độ server: test mặc định chạy chế độ local; test nào cần server tự đặt.
_BIEN_SERVER = ("ONTO_MODE", "ONTO_SECRET_KEY", "ONTO_PUBLIC_URL", "ONTO_INIT_ADMIN_USER",
                "ONTO_INIT_ADMIN_PASSWORD_FILE", "ONTO_TRUSTED_PROXY", "ONTO_COOKIE_INSECURE")


@pytest.fixture(autouse=True)
def data(tmp_path, monkeypatch):
    monkeypatch.setenv("ONTO_DATA", str(tmp_path / "ws"))
    monkeypatch.setenv("ONTO_DB_SOURCES", str(tmp_path / "ws" / "nguon-du-lieu.json"))
    for k in _BIEN_MODEL + _BIEN_SERVER:
        monkeypatch.delenv(k, raising=False)
    return tmp_path / "ws"
