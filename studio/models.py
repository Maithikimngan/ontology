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
    ten = (ten if ten is not None else os.environ.get("ONTO_MODEL_PROVIDER", "")).strip() or "claude_cli"
    if ten not in NHA_CUNG_CAP:
        raise RuntimeError(f"ONTO_MODEL_PROVIDER={ten!r} không hợp lệ; chọn claude_cli, anthropic hoặc deepseek.")
    return ten


def _effort() -> str:
    e = os.environ.get("ONTO_EFFORT", "").strip() or "high"
    if e not in EFFORT:
        raise RuntimeError(f"ONTO_EFFORT={e!r} không hợp lệ; chọn một trong: {', '.join(EFFORT)}.")
    return e


def _claude_model() -> str:
    return os.environ.get("ONTO_CLAUDE_MODEL", "").strip() or CLAUDE_MODEL_MAC_DINH


def _deepseek_url() -> str:
    return os.environ.get("ONTO_DEEPSEEK_BASE_URL", "").strip() or DEEPSEEK_URL_MAC_DINH


def _deepseek_model() -> str:
    return os.environ.get("ONTO_DEEPSEEK_MODEL", "").strip() or DEEPSEEK_MODEL_MAC_DINH


def _host(url: str) -> str:
    """`host[:port]` của URL; bỏ user, mật khẩu, đường dẫn, query. URL hỏng thì trả ""."""
    try:
        p = urlsplit(url)
        host = p.hostname or ""
        if ":" in host:  # IPv6
            host = f"[{host}]"
        return f"{host}:{p.port}" if host and p.port else host
    except ValueError:
        return ""


def _deepseek_khoa() -> str:
    """Khoá DeepSeek; máy tự host thường không kiểm khoá nên dùng khoá giả."""
    khoa = os.environ.get("DEEPSEEK_API_KEY", "").strip()
    if khoa:
        return khoa
    if _host(_deepseek_url()).split(":")[0] == DEEPSEEK_HOST:
        raise RuntimeError("Thiếu khoá DEEPSEEK_API_KEY cho DeepSeek API.")
    return "khong-can"


# ---------- claude CLI ----------

def chay_claude_cli(prompt: str) -> str:
    """Gọi claude CLI không công cụ, không MCP, trả chữ kết quả."""
    cmd = ["claude", "-p", "--tools", "", "--strict-mcp-config", "--no-session-persistence", "--output-format", "json"]
    if os.environ.get("ONTO_CLAUDE_MODEL"):
        cmd += ["--model", os.environ["ONTO_CLAUDE_MODEL"]]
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

    if msg.stop_reason == "refusal":
        loai = getattr(msg.stop_details, "category", None) or "không rõ"
        raise RuntimeError(f"Claude từ chối xử lý tài liệu này (loại: {loai}).")
    if msg.stop_reason == "max_tokens":
        raise RuntimeError("Kết quả của Claude bị cắt vì quá dài; hãy chia tài liệu nhỏ hơn rồi đề xuất lại.")
    # Chỉ lấy chữ sau khối `fallback` cuối: chữ trước đó là của model đã từ chối giữa chừng.
    blocks = list(msg.content)
    cuoi = max((i for i, b in enumerate(blocks) if b.type == "fallback"), default=-1)
    return "".join(b.text for b in blocks[cuoi + 1:] if b.type == "text")


# ---------- DeepSeek (API kiểu OpenAI) ----------

def chay_deepseek(prompt: str, *, client=None) -> str:
    """Gọi DeepSeek hoặc máy chủ tự host kiểu OpenAI ở chế độ JSON."""
    url = _deepseek_url()
    gui_toi = _host(url) or "máy chủ model"
    khoa = _deepseek_khoa()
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
    except openai.OpenAIError as e:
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


def ten_hien_tai() -> str:
    """Tên ghi vào `proposed_by`, ví dụ "anthropic:claude-opus-5-5". Không ném lỗi."""
    ten = os.environ.get("ONTO_MODEL_PROVIDER", "").strip() or "claude_cli"
    if ten == "anthropic":
        return f"anthropic:{_claude_model()}"
    if ten == "deepseek":
        return f"deepseek:{_deepseek_model()}"
    if ten == "claude_cli":
        m = os.environ.get("ONTO_CLAUDE_MODEL", "").strip()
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
        base = os.environ.get("ANTHROPIC_BASE_URL", "").strip()
        out = dict(rong, nha_cung_cap=ten, model=_claude_model(),
                   gui_toi=(_host(base) if base else "") or "api.anthropic.com")
        try:
            _effort()
        except RuntimeError as e:
            out["loi"] = str(e)
        return out
    out = dict(rong, nha_cung_cap=ten, model=_deepseek_model(), gui_toi=_host(_deepseek_url()))
    try:
        _deepseek_khoa()
    except RuntimeError as e:
        out["loi"] = str(e)
    if not out["gui_toi"] and not out["loi"]:
        out["loi"] = "ONTO_DEEPSEEK_BASE_URL không phải URL hợp lệ."
    return out
