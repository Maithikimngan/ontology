"""Nhà cung cấp model: không gọi mạng thật, client nào cũng là đồ giả."""
import inspect
import json
import socket
from types import SimpleNamespace as NS

import anthropic
import httpx2
import openai
import pytest

from studio import extract, models, sources, store

KHOA_CLAUDE = "sk-ant-khoa-bi-mat-123"
KHOA_DS = "sk-bi-mat"


# ---------- đồ giả ----------

class _Stream:
    def __init__(self, msg):
        self.msg = msg

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def get_final_message(self):
        return self.msg


class FakeAnthropic:
    """Giả `client.beta.messages.stream(...)`; ghi lại tham số."""

    def __init__(self, content=None, stop_reason="end_turn", stop_details=None, loi=None):
        self.kw = None
        self.content = content if content is not None else [NS(type="text", text="{}")]
        self.stop_reason, self.stop_details, self.loi = stop_reason, stop_details, loi
        self.beta = NS(messages=NS(stream=self._stream))

    def _stream(self, **kw):
        self.kw = kw
        if self.loi:
            raise self.loi
        return _Stream(NS(content=self.content, stop_reason=self.stop_reason, stop_details=self.stop_details))


class FakeOpenAI:
    """Giả `client.chat.completions.create(...)`; ghi lại tham số."""

    def __init__(self, text="{}", finish_reason="stop", loi=None):
        self.kw = None
        self.text, self.finish_reason, self.loi = text, finish_reason, loi
        self.chat = NS(completions=NS(create=self._create))

    def _create(self, **kw):
        self.kw = kw
        if self.loi:
            raise self.loi
        return NS(choices=[NS(message=NS(content=self.text), finish_reason=self.finish_reason)])


def _resp(code, url="https://api.example.com/v1/x"):
    return httpx2.Response(code, request=httpx2.Request("POST", url))


# ---------- chọn nhà cung cấp ----------

def test_chon_mac_dinh_la_claude_cli():
    assert models.chon() is models.chay_claude_cli
    assert models.chon("claude_cli") is models.chay_claude_cli
    assert extract._mac_dinh() is models.chay_claude_cli


def test_chon_sai_ten(monkeypatch):
    for sai in ("Anthropic", "openai"):
        monkeypatch.setenv("ONTO_MODEL_PROVIDER", sai)
        with pytest.raises(RuntimeError) as e:
            models.chon()
        msg = str(e.value)
        assert sai in msg and all(t in msg for t in models.NHA_CUNG_CAP)
    # chọn không tạo client mạng: thiếu khoá vẫn chọn được
    monkeypatch.setenv("ONTO_MODEL_PROVIDER", "deepseek")
    assert callable(models.chon())
    monkeypatch.setenv("ONTO_MODEL_PROVIDER", "anthropic")
    assert callable(models.chon())
    with pytest.raises(RuntimeError) as e:  # tên rỗng truyền vào: không lặng lẽ về mặc định
        models.chon("")
    assert all(t in str(e.value) for t in models.NHA_CUNG_CAP)


# ---------- Claude API ----------

def test_anthropic_goi_dung_tham_so(monkeypatch):
    fake = FakeAnthropic(content=[NS(type="thinking", thinking="nghĩ thầm"), NS(type="text", text='{"items": '),
                                  NS(type="text", text="[]}")])
    assert models.chay_anthropic("TÀI LIỆU X", client=fake) == '{"items": []}'
    kw = fake.kw
    assert kw["model"] == "claude-opus-5-5"
    assert kw["thinking"] == {"type": "adaptive"}
    assert kw["output_config"]["effort"] == "high"
    assert kw["max_tokens"] == 64000
    assert (kw["fallbacks"] if models._FALLBACKS_LA_THAM_SO else kw["extra_body"]["fallbacks"]) == "default"
    assert "server-side-fallback-2026-07-01" in kw["betas"]
    assert kw["messages"][0] == {"role": "user", "content": "TÀI LIỆU X"}

    monkeypatch.setenv("ONTO_CLAUDE_MODEL", "claude-sonnet-5-5")
    monkeypatch.setenv("ONTO_EFFORT", "max")
    fake = FakeAnthropic()
    models.chay_anthropic("p", client=fake)
    assert fake.kw["model"] == "claude-sonnet-5-5" and fake.kw["output_config"]["effort"] == "max"


def test_anthropic_bo_chu_truoc_khi_chuyen_model_du_phong():
    fake = FakeAnthropic(content=[NS(type="text", text="dở dang"), NS(type="fallback"), NS(type="text", text="{}")])
    assert models.chay_anthropic("p", client=fake) == "{}"


def test_anthropic_tu_choi_va_bi_cat():
    fake = FakeAnthropic(content=[NS(type="text", text='{"items": [')], stop_reason="refusal",
                         stop_details=NS(category="cyber", explanation="..."))
    with pytest.raises(RuntimeError, match="từ chối"):
        models.chay_anthropic("p", client=fake)
    fake = FakeAnthropic(content=[NS(type="text", text='{"items": [')], stop_reason="max_tokens")
    with pytest.raises(RuntimeError, match="bị cắt"):
        models.chay_anthropic("p", client=fake)


def test_anthropic_loi_khoa(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", KHOA_CLAUDE)
    cases = [
        (anthropic.AuthenticationError(f"invalid x-api-key {KHOA_CLAUDE}", response=_resp(401), body=None), "Khoá"),
        (anthropic.PermissionDeniedError(f"no {KHOA_CLAUDE}", response=_resp(403), body=None), "quyền"),
        (anthropic.RateLimitError(f"rate {KHOA_CLAUDE}", response=_resp(429), body=None), "giới hạn"),
        (anthropic.InternalServerError(f"boom {KHOA_CLAUDE}", response=_resp(500), body=None), "500"),
        (anthropic.APIConnectionError(message=f"conn {KHOA_CLAUDE}", request=httpx2.Request("POST", "https://x")),
         "Không nối được"),
    ]
    for loi, chu in cases:
        with pytest.raises(RuntimeError) as e:
            models.chay_anthropic("p", client=FakeAnthropic(loi=loi))
        assert chu in str(e.value) and KHOA_CLAUDE not in str(e.value)
        assert e.value.__cause__ is None and e.value.__suppress_context__


def test_anthropic_rong_va_vuot_ngu_canh():
    with pytest.raises(RuntimeError, match="rỗng"):
        models.chay_anthropic("p", client=FakeAnthropic(content=[NS(type="thinking", thinking="")]))
    with pytest.raises(RuntimeError, match="chia tài liệu"):
        models.chay_anthropic("p", client=FakeAnthropic(stop_reason="model_context_window_exceeded"))


def test_anthropic_url_hong(monkeypatch):
    """ANTHROPIC_BASE_URL hỏng: lỗi cấu hình tiếng Việt, không để httpx2.InvalidURL lọt ra."""
    monkeypatch.setenv("ANTHROPIC_API_KEY", KHOA_CLAUDE)
    monkeypatch.setenv("ANTHROPIC_BASE_URL", "http://u:mat-khau@10.0.0.5:abc/v1")
    with pytest.raises(RuntimeError) as e:
        models.chay_anthropic("p")
    assert "ANTHROPIC_BASE_URL" in str(e.value) and "mat-khau" not in str(e.value)


@pytest.mark.parametrize("dat_config_dir", [True, False])
def test_anthropic_that_khong_co_khoa(tmp_path, monkeypatch, dat_config_dir):
    """Đường tạo `anthropic.Anthropic()` thật khi không có khoá nào: RuntimeError tiếng Việt, không mạng.

    Có ANTHROPIC_CONFIG_DIR rỗng thì SDK ném CredentialsError; không có thì ném TypeError (ngoài cây lỗi SDK)."""
    for k in ("ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_PROFILE", "ANTHROPIC_CONFIG_DIR", "ANTHROPIC_FEDERATION_RULE_ID", "ANTHROPIC_ORGANIZATION_ID",
              "ANTHROPIC_IDENTITY_TOKEN", "ANTHROPIC_IDENTITY_TOKEN_FILE", "ANTHROPIC_SERVICE_ACCOUNT_ID"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("HOME", str(tmp_path))
    if dat_config_dir:
        monkeypatch.setenv("ANTHROPIC_CONFIG_DIR", str(tmp_path / "anthropic"))

    def cam_mang(*a, **k):
        raise AssertionError("không được gọi mạng")
    monkeypatch.setattr(socket, "create_connection", cam_mang)
    monkeypatch.setattr(socket.socket, "connect", cam_mang)
    with pytest.raises(RuntimeError) as e:
        models.chay_anthropic("p")
    assert "Claude API" in str(e.value) and e.value.__cause__ is None


def test_effort_sai(monkeypatch):
    monkeypatch.setenv("ONTO_EFFORT", "cao")
    fake = FakeAnthropic()
    with pytest.raises(RuntimeError) as e:
        models.chay_anthropic("p", client=fake)
    assert all(v in str(e.value) for v in ("low", "medium", "high", "xhigh", "max"))
    assert fake.kw is None  # chưa gọi API


def test_sdk_that_nhan_tham_so():
    """Trên SDK đã cài (không gọi mạng): `stream` nhận các tham số mà chay_anthropic truyền."""
    params = inspect.signature(anthropic.Anthropic(api_key="x").beta.messages.stream).parameters
    for p in ("model", "max_tokens", "messages", "thinking", "output_config", "betas"):
        assert p in params
    assert models._FALLBACKS_LA_THAM_SO == ("fallbacks" in params)


# ---------- DeepSeek ----------

def test_deepseek_goi_dung_tham_so(monkeypatch):
    monkeypatch.setenv("DEEPSEEK_API_KEY", KHOA_DS)
    tao = {}
    monkeypatch.setattr(models.openai, "OpenAI", lambda **kw: tao.update(kw) or FakeOpenAI(text="{}"))
    fake = FakeOpenAI(text='{"items": []}')
    assert models.chay_deepseek("TÀI LIỆU", client=fake) == '{"items": []}'
    kw = fake.kw
    assert kw["response_format"] == {"type": "json_object"}
    assert kw["model"] == "deepseek-v4-pro"
    assert kw["messages"] == [{"role": "user", "content": "TÀI LIỆU"}]
    # không truyền client: tạo client với base URL mặc định
    models.chay_deepseek("p")
    assert tao["base_url"] == "https://api.deepseek.com" and tao["api_key"] == KHOA_DS
    # máy tự host không có khoá vẫn tạo được client
    monkeypatch.delenv("DEEPSEEK_API_KEY")
    monkeypatch.setenv("ONTO_DEEPSEEK_BASE_URL", "http://127.0.0.1:8000/v1")
    monkeypatch.setenv("ONTO_DEEPSEEK_MODEL", "qwen")
    tao.clear()
    models.chay_deepseek("p")
    assert tao["base_url"] == "http://127.0.0.1:8000/v1" and tao["api_key"] == "khong-can"
    fake = FakeOpenAI(text="{}")
    models.chay_deepseek("p", client=fake)
    assert fake.kw["model"] == "qwen" and fake.kw["timeout"] == 900


def test_deepseek_rong(monkeypatch):
    monkeypatch.setenv("DEEPSEEK_API_KEY", KHOA_DS)
    with pytest.raises(RuntimeError, match="rỗng"):
        models.chay_deepseek("p", client=FakeOpenAI(text=""))
    with pytest.raises(RuntimeError, match="rỗng"):
        models.chay_deepseek("p", client=FakeOpenAI(text=None))
    with pytest.raises(RuntimeError, match="bị cắt"):
        models.chay_deepseek("p", client=FakeOpenAI(text='{"items": [', finish_reason="length"))


def test_deepseek_loi_khoa_va_mang(monkeypatch):
    # thiếu khoá với base URL mặc định: lỗi trước khi gọi
    fake = FakeOpenAI()
    with pytest.raises(RuntimeError, match="DEEPSEEK_API_KEY"):
        models.chay_deepseek("p", client=fake)
    assert fake.kw is None

    monkeypatch.setenv("DEEPSEEK_API_KEY", KHOA_DS)
    cases = [
        (openai.AuthenticationError(f"Incorrect API key {KHOA_DS}", response=_resp(401), body=None), "Khoá DeepSeek"),
        (openai.RateLimitError(KHOA_DS, response=_resp(429), body=None), "giới hạn"),
        (openai.APIConnectionError(message=KHOA_DS, request=httpx2.Request("POST", "https://api.deepseek.com")),
         "api.deepseek.com"),
        (openai.InternalServerError(KHOA_DS, response=_resp(503), body=None), "503"),
        (ValueError(KHOA_DS), "ValueError"),
    ]
    for loi, chu in cases:
        with pytest.raises(RuntimeError) as e:
            models.chay_deepseek("p", client=FakeOpenAI(loi=loi))
        assert chu in str(e.value) and KHOA_DS not in str(e.value)
        assert e.value.__cause__ is None and e.value.__suppress_context__


def test_deepseek_url_hong(monkeypatch):
    """URL hỏng là lỗi cấu hình trước khi tạo client; cổng hỏng không được bỏ qua kiểm khoá."""
    for hong in ("https://api.deepseek.com:abc", "http://u:mat-khau@10.0.0.5:abc/v1", "ftp://10.0.0.5/v1"):
        monkeypatch.setenv("ONTO_DEEPSEEK_BASE_URL", hong)
        with pytest.raises(RuntimeError) as e:
            models.chay_deepseek("p")  # không đồ giả: đi đường tạo openai.OpenAI thật
        assert "ONTO_DEEPSEEK_BASE_URL" in str(e.value) and "mat-khau" not in str(e.value)
    monkeypatch.setenv("ONTO_DEEPSEEK_BASE_URL", "https://API.deepseek.com:443/v1")
    with pytest.raises(RuntimeError, match="DEEPSEEK_API_KEY"):
        models.chay_deepseek("p", client=FakeOpenAI())


# ---------- thông tin cho giao diện ----------

def test_thong_tin_khong_nem_loi(monkeypatch):
    monkeypatch.setenv("ONTO_MODEL_PROVIDER", "openai")
    t = models.thong_tin()
    assert t["loi"] and "openai" in t["loi"] and t["gui_toi"] == ""
    monkeypatch.setenv("ONTO_MODEL_PROVIDER", "anthropic")
    monkeypatch.setenv("ONTO_EFFORT", "cao")
    assert "ONTO_EFFORT" in models.thong_tin()["loi"]
    monkeypatch.setenv("ONTO_MODEL_PROVIDER", "deepseek")
    monkeypatch.setenv("ONTO_DEEPSEEK_BASE_URL", "http://u:mat-khau@10.0.0.5:8000/v1?api_key=xyz")
    t = models.thong_tin()
    assert t["gui_toi"] == "10.0.0.5:8000" and t["loi"] == ""
    assert "mat-khau" not in json.dumps(t) and "xyz" not in json.dumps(t)
    for hong in ("http://10.0.0.5:abc/v1", "ftp://10.0.0.5/v1", "10.0.0.5:8000"):  # cổng hỏng, sai scheme
        monkeypatch.setenv("ONTO_DEEPSEEK_BASE_URL", hong)
        t = models.thong_tin()
        assert t["loi"] != "" and t["gui_toi"] == "" and t["nha_cung_cap"] == "deepseek"
    monkeypatch.setenv("ONTO_MODEL_PROVIDER", "anthropic")
    monkeypatch.delenv("ONTO_EFFORT")
    monkeypatch.setenv("ANTHROPIC_BASE_URL", "https://api.anthropic.com:abc")
    t = models.thong_tin()
    assert "ANTHROPIC_BASE_URL" in t["loi"] and t["gui_toi"] == "" and t["model"] == "claude-opus-5-5"


def test_thong_tin_khong_lo_khoa(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", KHOA_CLAUDE)
    monkeypatch.setenv("DEEPSEEK_API_KEY", KHOA_DS)
    mong = {"claude_cli": "Claude qua claude CLI trên máy này", "anthropic": "api.anthropic.com",
            "deepseek": "api.deepseek.com"}
    for ten, gui_toi in mong.items():
        monkeypatch.setenv("ONTO_MODEL_PROVIDER", ten)
        t = models.thong_tin()
        assert t["gui_toi"] == gui_toi and t["nha_cung_cap"] == ten and t["loi"] == ""
        s = json.dumps(t, ensure_ascii=False)
        assert KHOA_CLAUDE not in s and KHOA_DS not in s
    assert models.thong_tin()["model"] == "deepseek-v4-pro"
    monkeypatch.delenv("DEEPSEEK_API_KEY")
    assert "DEEPSEEK_API_KEY" in models.thong_tin()["loi"]


# ---------- nối với extract ----------

DOC = "Bot không bao giờ tự nộp tờ khai.\n"


@pytest.fixture
def bo():
    store.create("thu", "Thử")
    sources.add("thu", "Quy trình.md", DOC.encode())
    return "thu"


def test_proposed_by_theo_nha_cung_cap(bo, monkeypatch):
    assert models.ten_hien_tai() == "claude"
    monkeypatch.setenv("ONTO_MODEL_PROVIDER", "anthropic")
    assert models.ten_hien_tai() == "anthropic:claude-opus-5-5"
    monkeypatch.setenv("ONTO_MODEL_PROVIDER", "deepseek")
    assert models.ten_hien_tai() == "deepseek:deepseek-v4-pro"
    raw = [{"id": "x", "kind": "luat", "name": "X", "quote": "Bot không bao giờ tự nộp tờ khai."}]
    kept, _ = extract.verify(bo, raw, ["Quy-trinh.md"], set())
    assert kept[0]["proposed_by"] == "deepseek:deepseek-v4-pro"


def test_propose_qua_deepseek(bo, monkeypatch):
    monkeypatch.setenv("ONTO_MODEL_PROVIDER", "deepseek")
    monkeypatch.setenv("DEEPSEEK_API_KEY", KHOA_DS)
    item = {"id": "khong_nop", "kind": "luat", "name": "Không tự nộp", "file": "Quy-trinh.md",
            "quote": "Bot không bao giờ tự nộp tờ khai.", "certainty": "chac"}
    text = "Đây là kết quả:\n```json\n" + json.dumps({"items": [item]}, ensure_ascii=False) + "\n```"
    fake = FakeOpenAI(text="```json\n" + json.dumps({"items": [item]}, ensure_ascii=False) + "\n```")
    res = extract.propose(bo, runner=lambda p: models.chay_deepseek(p, client=fake))
    assert res["added"] == 1 and fake.kw["response_format"] == {"type": "json_object"}
    assert store.load(bo)["items"][0]["proposed_by"] == "deepseek:deepseek-v4-pro"
    # kèm chữ trước khối JSON: parse vẫn lấy được
    assert extract.parse(text)[0]["id"] == "khong_nop"
    # không truyền runner: propose tự chọn theo ONTO_MODEL_PROVIDER
    monkeypatch.setattr(models.openai, "OpenAI", lambda **kw: fake)
    store.create("thu2", "Thử 2")
    sources.add("thu2", "Quy trình.md", DOC.encode())
    assert extract.propose("thu2")["added"] == 1


def test_claude_cli_model_chi_khoang_trang(monkeypatch):
    goi = {}

    def run(cmd, **kw):
        goi["cmd"] = cmd
        return NS(returncode=0, stdout=json.dumps({"result": "{}"}), stderr="")
    monkeypatch.setattr(models.subprocess, "run", run)
    monkeypatch.setenv("ONTO_CLAUDE_MODEL", "   ")
    assert models.chay_claude_cli("p") == "{}" and "--model" not in goi["cmd"]
    monkeypatch.setenv("ONTO_CLAUDE_MODEL", " claude-opus-5-5 ")
    models.chay_claude_cli("p")
    assert goi["cmd"][-2:] == ["--model", "claude-opus-5-5"]
