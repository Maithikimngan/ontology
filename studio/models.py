"""Các cách gọi model để đề xuất ontology, chung một chữ ký `Runner = Callable[[str], str]`.

Chọn nhà cung cấp bằng biến môi trường `ONTO_MODEL_PROVIDER` (mặc định `claude_cli`, giữ hành vi cũ):
- `claude_cli`: `claude -p` với gói Claude đang đăng nhập trên máy.
- `anthropic`: Claude API qua SDK `anthropic` (khoá `ANTHROPIC_API_KEY` hoặc `ant auth login`).
- `deepseek`: API kiểu OpenAI qua gói `openai`; mặc định `api.deepseek.com`, đổi sang máy tự host bằng
  `ONTO_DEEPSEEK_BASE_URL`.

Khoá API chỉ đọc từ biến môi trường. Thông điệp lỗi là câu tiếng Việt tự viết, không bao giờ nối `str(exc)` của SDK
(có thể chứa một phần khoá hoặc URL nội bộ); lỗi gốc bị cắt khỏi chuỗi nguyên nhân (`from None`).
"""
from __future__ import annotations

import contextvars
import inspect
import json
import os
import subprocess
from typing import Callable
from urllib.parse import urlsplit

import anthropic
import openai

Runner = Callable[[str], str]

NHA_CUNG_CAP = ("claude_cli", "anthropic", "deepseek")
EFFORT = ("low", "medium", "high", "xhigh", "max")

CLAUDE_MODEL_MAC_DINH = "claude-opus-5-5"
DEEPSEEK_URL_MAC_DINH = "https://api.deepseek.com"
DEEPSEEK_HOST = "api.deepseek.com"
DEEPSEEK_MODEL_MAC_DINH = "deepseek-v4-pro"
_FALLBACK_BETA = "server-side-fallback-2026-07-01"

# SDK đã cài có nhận `fallbacks` làm tham số không; SDK cũ hơn tài liệu thì gửi qua extra_body.
_FALLBACKS_LA_THAM_SO = "fallbacks" in inspect.signature(anthropic.resources.beta.messages.Messages.stream).parameters


# ---------- cấu hình ----------

def _ten_nha_cung_cap(ten: str | None = None) -> str:
    """Tên truyền vào phải đúng (chuỗi rỗng cũng sai); bỏ trống (None) thì đọc ONTO_MODEL_PROVIDER, mặc định claude_cli."""
    ten = ten.strip() if ten is not None else (os.environ.get("ONTO_MODEL_PROVIDER", "").strip() or "claude_cli")
    if ten not in NHA_CUNG_CAP:
        raise RuntimeError(f"ONTO_MODEL_PROVIDER={ten!r} không hợp lệ; chọn claude_cli, anthropic hoặc deepseek.")
    return ten


def _effort() -> str:
    e = os.environ.get("ONTO_EFFORT", "").strip() or "high"
    if e not in EFFORT:
        raise RuntimeError(f"ONTO_EFFORT={e!r} không hợp lệ; chọn một trong: {', '.join(EFFORT)}.")
    return e


# Model ghi đè cho một lời gọi (bước máy chấm dùng model riêng); rỗng là theo biến môi trường như cũ.
_MODEL_GHI_DE: contextvars.ContextVar[str] = contextvars.ContextVar("onto_model_ghi_de", default="")


def _claude_model() -> str:
    return _MODEL_GHI_DE.get() or os.environ.get("ONTO_CLAUDE_MODEL", "").strip() or CLAUDE_MODEL_MAC_DINH


def _deepseek_url() -> str:
    return os.environ.get("ONTO_DEEPSEEK_BASE_URL", "").strip() or DEEPSEEK_URL_MAC_DINH


def _deepseek_model() -> str:
    return _MODEL_GHI_DE.get() or os.environ.get("ONTO_DEEPSEEK_MODEL", "").strip() or DEEPSEEK_MODEL_MAC_DINH


def _tach_url(url: str) -> tuple[str, int | None] | None:
    """(hostname, port) nếu URL là http/https, có hostname và cổng đọc được; ngược lại None."""
    try:
        p = urlsplit(url)
        if p.scheme not in ("http", "https") or not p.hostname:
            return None
        return p.hostname, p.port
    except ValueError:
        return None


def _host(url: str) -> str:
    """`host[:port]` của URL; bỏ user, mật khẩu, đường dẫn, query. URL không hợp lệ thì trả ""."""
    t = _tach_url(url)
    if not t:
        return ""
    host, port = t
    if ":" in host:  # IPv6
        host = f"[{host}]"
    return f"{host}:{port}" if port else host


def _deepseek_cau_hinh() -> tuple[str, str, str]:
    """(base URL, gui_toi, khoá) của DeepSeek; cấu hình sai thì RuntimeError. Máy tự host dùng khoá giả."""
    url = _deepseek_url()
    t = _tach_url(url)
    if not t:
        raise RuntimeError("ONTO_DEEPSEEK_BASE_URL không phải URL hợp lệ.")
    khoa = os.environ.get("DEEPSEEK_API_KEY", "").strip()
    if not khoa:
        if t[0].lower() == DEEPSEEK_HOST:
            raise RuntimeError("Thiếu khoá DEEPSEEK_API_KEY cho DeepSeek API.")
        khoa = "khong-can"
    return url, _host(url), khoa


def _anthropic_gui_toi() -> str:
    """Nơi SDK anthropic gửi tới (SDK tự đọc ANTHROPIC_BASE_URL); URL sai thì RuntimeError."""
    base = os.environ.get("ANTHROPIC_BASE_URL", "").strip()
    if not base:
        return "api.anthropic.com"
    if not _tach_url(base):
        raise RuntimeError("ANTHROPIC_BASE_URL không phải URL hợp lệ.")
    return _host(base)


# ---------- claude CLI ----------

def chay_claude_cli(prompt: str) -> str:
    """Gọi claude CLI không công cụ, không MCP, trả chữ kết quả."""
    cmd = ["claude", "-p", "--tools", "", "--strict-mcp-config", "--no-session-persistence", "--output-format", "json"]
    model = _MODEL_GHI_DE.get() or os.environ.get("ONTO_CLAUDE_MODEL", "").strip()
    if model:
        cmd += ["--model", model]
    proc = subprocess.run(cmd, input=prompt, capture_output=True, text=True, timeout=900, cwd=os.path.expanduser("~"))
    if proc.returncode != 0:
        raise RuntimeError(f"claude lỗi (mã {proc.returncode}): {(proc.stderr or proc.stdout)[-400:]}")
    out = json.loads(proc.stdout)
    if out.get("is_error"):
        raise RuntimeError(f"claude báo lỗi: {str(out.get('result'))[:400]}")
    return out.get("result") or ""


# ---------- Claude API ----------

def chay_anthropic(prompt: str, *, client=None) -> str:
    """Gọi Claude API dạng stream (prompt tới ~60.000 ký tự), bật dự phòng phía máy chủ khi bị từ chối."""
    effort = _effort()
    _anthropic_gui_toi()  # kiểm ANTHROPIC_BASE_URL trước khi SDK tạo client
    kw = dict(model=_claude_model(), max_tokens=64000, thinking={"type": "adaptive"},
              output_config={"effort": effort}, betas=[_FALLBACK_BETA],
              messages=[{"role": "user", "content": prompt}])
    if _FALLBACKS_LA_THAM_SO:
        kw["fallbacks"] = "default"
    else:  # SDK cũ hơn tài liệu: gửi thẳng vào thân request
        kw["extra_body"] = {"fallbacks": "default"}
    try:
        client = client or anthropic.Anthropic()
        with client.beta.messages.stream(**kw) as stream:
            msg = stream.get_final_message()
    except anthropic.AuthenticationError:
        raise RuntimeError("Khoá Claude API sai hoặc thiếu.") from None
    except anthropic.PermissionDeniedError:
        raise RuntimeError("Khoá Claude API không có quyền dùng model này.") from None
    except anthropic.RateLimitError:
        raise RuntimeError("Claude đang giới hạn lượt gọi, thử lại sau.") from None
    except anthropic.APIStatusError as e:
        raise RuntimeError(f"Claude API báo lỗi {e.status_code}.") from None
    except anthropic.APIConnectionError:  # gồm cả APITimeoutError
        raise RuntimeError("Không nối được tới Claude API.") from None
    except anthropic.AnthropicError as e:  # vd. không tìm thấy khoá nào (CredentialsError)
        raise RuntimeError(f"Không gọi được Claude API ({type(e).__name__}); kiểm tra ANTHROPIC_API_KEY.") from None
    except Exception as e:  # noqa: BLE001 - chốt chặn cuối: vd. không có khoá nào (TypeError), URL hỏng
        raise RuntimeError(f"Không gọi được Claude API ({type(e).__name__}); kiểm tra ANTHROPIC_API_KEY "
                           "và cấu hình.") from None

    if msg.stop_reason == "refusal":
        loai = getattr(msg.stop_details, "category", None) or "không rõ"
        raise RuntimeError(f"Claude từ chối xử lý tài liệu này (loại: {loai}).")
    if msg.stop_reason == "max_tokens":
        raise RuntimeError("Kết quả của Claude bị cắt vì quá dài; hãy chia tài liệu nhỏ hơn rồi đề xuất lại.")
    if msg.stop_reason == "model_context_window_exceeded":
        raise RuntimeError("Tài liệu vượt quá cửa sổ ngữ cảnh của Claude; hãy chia tài liệu nhỏ hơn rồi đề xuất lại.")
    # Chỉ lấy chữ sau khối `fallback` cuối: chữ trước đó là của model đã từ chối giữa chừng.
    blocks = list(msg.content)
    cuoi = max((i for i, b in enumerate(blocks) if b.type == "fallback"), default=-1)
    text = "".join(b.text for b in blocks[cuoi + 1:] if b.type == "text")
    if not text.strip():
        raise RuntimeError("Claude API trả về kết quả rỗng.")
    return text


# ---------- DeepSeek (API kiểu OpenAI) ----------

def chay_deepseek(prompt: str, *, client=None) -> str:
    """Gọi DeepSeek hoặc máy chủ tự host kiểu OpenAI ở chế độ JSON."""
    url, gui_toi, khoa = _deepseek_cau_hinh()
    try:
        client = client or openai.OpenAI(base_url=url, api_key=khoa)
        res = client.chat.completions.create(model=_deepseek_model(), messages=[{"role": "user", "content": prompt}],
                                             response_format={"type": "json_object"}, timeout=900)
    except openai.AuthenticationError:
        raise RuntimeError("Khoá DeepSeek sai hoặc thiếu.") from None
    except openai.RateLimitError:
        raise RuntimeError("DeepSeek đang giới hạn lượt gọi, thử lại sau.") from None
    except openai.APIConnectionError:  # gồm cả APITimeoutError
        raise RuntimeError(f"Không nối được tới {gui_toi}.") from None
    except openai.APIStatusError as e:
        raise RuntimeError(f"DeepSeek báo lỗi {e.status_code}.") from None
    except Exception as e:  # noqa: BLE001 - gồm OpenAIError và lỗi ngoài SDK (vd. URL hỏng); chỉ nêu tên loại lỗi
        raise RuntimeError(f"Không gọi được {gui_toi} ({type(e).__name__}).") from None
    choice = res.choices[0] if res.choices else None
    text = (choice.message.content if choice else None) or ""
    if getattr(choice, "finish_reason", None) == "length":
        raise RuntimeError("Kết quả của DeepSeek bị cắt vì quá dài; hãy chia tài liệu nhỏ hơn rồi đề xuất lại.")
    if not text.strip():
        raise RuntimeError(f"{gui_toi} trả về kết quả rỗng.")
    return text


# ---------- chọn và mô tả ----------

_RUNNERS: dict[str, Runner] = {"claude_cli": chay_claude_cli, "anthropic": chay_anthropic, "deepseek": chay_deepseek}


def chon(ten: str | None = None) -> Runner:
    """Runner theo tên (bỏ trống: `ONTO_MODEL_PROVIDER`). Không tạo client mạng ở đây."""
    return _RUNNERS[_ten_nha_cung_cap(ten)]


def chon_cham() -> Runner:
    """Runner cho bước máy chấm: cùng nhà cung cấp với bước đề xuất. `ONTO_CHAM_MODEL` đặt model riêng cho bước này
    (thường là một model rẻ hơn); bỏ trống thì dùng đúng model đề xuất."""
    runner = chon()
    model = os.environ.get("ONTO_CHAM_MODEL", "").strip()
    if not model:
        return runner

    def chay(prompt: str) -> str:
        token = _MODEL_GHI_DE.set(model)
        try:
            return runner(prompt)
        finally:
            _MODEL_GHI_DE.reset(token)

    return chay


def ten_cham() -> str:
    """Tên ghi vào kết quả máy chấm, cùng dạng với `ten_hien_tai`. Không ném lỗi."""
    model = os.environ.get("ONTO_CHAM_MODEL", "").strip()
    if not model:
        return ten_hien_tai()
    token = _MODEL_GHI_DE.set(model)
    try:
        ten = ten_hien_tai()
    finally:
        _MODEL_GHI_DE.reset(token)
    return ten if ":" in ten else f"claude:{model}"


def ten_hien_tai() -> str:
    """Tên ghi vào `proposed_by`, ví dụ "anthropic:claude-opus-5-5". Không ném lỗi."""
    ten = os.environ.get("ONTO_MODEL_PROVIDER", "").strip() or "claude_cli"
    if ten == "anthropic":
        return f"anthropic:{_claude_model()}"
    if ten == "deepseek":
        return f"deepseek:{_deepseek_model()}"
    if ten == "claude_cli":
        m = _MODEL_GHI_DE.get() or os.environ.get("ONTO_CLAUDE_MODEL", "").strip()
        return f"claude:{m}" if m else "claude"
    return ten


def thong_tin() -> dict:
    """Nhà cung cấp, model, nơi tài liệu được gửi tới, lỗi cấu hình (nếu có). Không chứa khoá, không ném lỗi."""
    rong = {"nha_cung_cap": "", "model": "", "gui_toi": "", "loi": ""}
    try:
        ten = _ten_nha_cung_cap()
    except RuntimeError as e:
        return dict(rong, loi=str(e))
    if ten == "claude_cli":
        return dict(rong, nha_cung_cap=ten, model=os.environ.get("ONTO_CLAUDE_MODEL", "").strip(),
                    gui_toi="Claude qua claude CLI trên máy này")
    if ten == "anthropic":
        out = dict(rong, nha_cung_cap=ten, model=_claude_model())
        try:
            out["gui_toi"] = _anthropic_gui_toi()
            _effort()
        except RuntimeError as e:
            out["loi"] = str(e)
        return out
    out = dict(rong, nha_cung_cap=ten, model=_deepseek_model(), gui_toi=_host(_deepseek_url()))
    try:
        _deepseek_cau_hinh()
    except RuntimeError as e:
        out["loi"] = str(e)
    return out
