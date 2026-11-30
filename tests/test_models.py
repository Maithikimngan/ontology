"""Nhà cung cấp model: không gọi mạng thật, client nào cũng là đồ giả."""
import inspect
import json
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
    assert "fallbacks" in kw or kw.get("extra_body", {}).get("fallbacks") == "default"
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
    loi = openai.AuthenticationError(f"Incorrect API key {KHOA_DS}", response=_resp(401), body=None)
    with pytest.raises(RuntimeError) as e:
        models.chay_deepseek("p", client=FakeOpenAI(loi=loi))
    assert "Khoá DeepSeek" in str(e.value) and KHOA_DS not in str(e.value)

    loi = openai.APIConnectionError(message=KHOA_DS, request=httpx2.Request("POST", "https://api.deepseek.com"))
    with pytest.raises(RuntimeError) as e:
        models.chay_deepseek("p", client=FakeOpenAI(loi=loi))
    assert "api.deepseek.com" in str(e.value) and KHOA_DS not in str(e.value)

    loi = openai.InternalServerError(KHOA_DS, response=_resp(503), body=None)
    with pytest.raises(RuntimeError) as e:
        models.chay_deepseek("p", client=FakeOpenAI(loi=loi))
    assert "503" in str(e.value) and KHOA_DS not in str(e.value)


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
    monkeypatch.setenv("ONTO_DEEPSEEK_BASE_URL", "http://10.0.0.5:abc/v1")  # cổng hỏng: không ném
    assert isinstance(models.thong_tin(), dict)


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
