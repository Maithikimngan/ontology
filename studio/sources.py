"""Tài liệu nguồn của một bộ: lưu bản gốc và bản chữ (để trích dẫn theo dòng)."""
from __future__ import annotations

import hashlib
import io
import json
import re
import unicodedata
from pathlib import Path

from .config import atomic_write, domain_dir

ALLOWED = (".md", ".txt", ".pdf", ".docx")
MAX_BYTES = 20 * 1024 * 1024
_SAFE = re.compile(r"[^A-Za-z0-9._-]+")


def _dir(domain: str) -> Path:
    return domain_dir(domain) / "sources"


def safe_name(name: str) -> str:
    base = unicodedata.normalize("NFKD", Path(name or "").name).encode("ascii", "ignore").decode()
    base = _SAFE.sub("-", base).strip("-.") or "tai-lieu"
    return base[:80]


def to_text(name: str, data: bytes) -> str:
    ext = Path(name).suffix.lower()
    if ext in (".md", ".txt"):
        return data.decode("utf-8", errors="replace")
    if ext == ".pdf":
        from pypdf import PdfReader
        reader = PdfReader(io.BytesIO(data))
        return "\n".join((p.extract_text() or "") for p in reader.pages)
    if ext == ".docx":
        import docx
        doc = docx.Document(io.BytesIO(data))
        return "\n".join(p.text for p in doc.paragraphs)
    raise ValueError(f"Chưa đọc được loại tệp {ext}. Nhận: {', '.join(ALLOWED)}.")


def add(domain: str, name: str, data: bytes) -> dict:
    """Lưu tài liệu và bản chữ. Trùng tên thì ghi đè (tải lại bản mới)."""
    if len(data) > MAX_BYTES:
        raise ValueError("Tệp lớn hơn 20 MB.")
    if Path(name or "").suffix.lower() not in ALLOWED:
        raise ValueError(f"Chỉ nhận {', '.join(ALLOWED)}.")
    fname = safe_name(name)
    text = to_text(fname, data)
    if not text.strip():
        raise ValueError("Không đọc được chữ nào trong tệp (PDF scan cần OCR trước).")
    d = _dir(domain)
    d.mkdir(parents=True, exist_ok=True)
    (d / fname).write_bytes(data)
    atomic_write(d / f"{fname}.txt", text)
    (d / f"{fname}.meta.json").unlink(missing_ok=True)  # meta cũ của tài liệu cấu trúc cùng tên
    return {"name": fname, "chars": len(text), "lines": text.count("\n") + 1}


def remove(domain: str, name: str) -> None:
    fname = safe_name(name)
    for p in (_dir(domain) / fname, _dir(domain) / f"{fname}.txt", _dir(domain) / f"{fname}.meta.json"):
        p.unlink(missing_ok=True)


def muc(domain: str, name: str) -> dict:
    """Một mục của `listing`. Tài liệu cấu trúc (có `<name>.meta.json`) thêm các khoá meta và `cau_truc: true`."""
    d = _dir(domain)
    name = safe_name(name)
    text = (d / f"{name}.txt").read_text(encoding="utf-8")
    out = {"name": name, "chars": len(text), "lines": text.count("\n") + 1}
    meta = d / f"{name}.meta.json"
    if meta.exists():
        try:
            m = json.loads(meta.read_text(encoding="utf-8"))
        except ValueError:
            m = {}
        for k in ("loai_nguon", "so_bang", "so_cot", "doc_luc", "cau_bo_qua"):
            if isinstance(m, dict) and k in m:
                out[k] = m[k]
        out["cau_truc"] = True
    return out


def listing(domain: str) -> list[dict]:
    d = _dir(domain)
    if not d.exists():
        return []
    out = []
    for txt in sorted(d.glob("*.txt")):
        orig = txt.with_suffix("")
        if not orig.exists():
            continue
        out.append(muc(domain, orig.name))
    return out


def text_of(domain: str, name: str) -> str:
    return (_dir(domain) / f"{safe_name(name)}.txt").read_text(encoding="utf-8")


def ma_bam(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


_BAM: dict[str, tuple[int, int, str]] = {}  # đường dẫn -> (mtime_ns, cỡ, mã băm): khỏi băm lại tệp không đổi


def ma_bam_hien_tai(domain: str, name: str) -> str | None:
    """Mã băm bản chữ hiện tại của tài liệu; tài liệu không còn thì None."""
    f = _dir(domain) / f"{safe_name(name)}.txt"
    try:
        st = f.stat()
    except OSError:
        return None
    co = _BAM.get(str(f))
    if co and co[:2] == (st.st_mtime_ns, st.st_size):
        return co[2]
    sha = ma_bam(f.read_text(encoding="utf-8"))
    _BAM[str(f)] = (st.st_mtime_ns, st.st_size, sha)
    return sha


def ghim(domain: str, name: str) -> str:
    """Giữ lại bản chữ hiện tại của tài liệu dưới tên là mã băm của nó (sources/ghim/<sha256>.txt), trả mã băm.

    Mục đề xuất ghi mã băm này vào nguồn, nên sau khi tài liệu bị tải lại hay xoá vẫn chỉ ra được đúng bản chữ mà câu
    trích đã được tìm thấy."""
    text = text_of(domain, name)
    sha = ma_bam(text)
    f = _dir(domain) / "ghim" / f"{sha}.txt"
    if not f.exists():
        atomic_write(f, text)
    return sha


def ban_ghim(domain: str, sha: str) -> str | None:
    """Bản chữ đã ghim theo mã băm; chưa từng ghim thì None."""
    if not re.fullmatch(r"[0-9a-f]{64}", sha or ""):
        return None
    f = _dir(domain) / "ghim" / f"{sha}.txt"
    return f.read_text(encoding="utf-8") if f.exists() else None


def _nfc(s: str) -> str:
    """Chữ Việt dựng sẵn và chữ tổ hợp (NFC, NFD) nhìn giống nhau nhưng khác mã; PDF và DOCX hay lẫn hai dạng."""
    return unicodedata.normalize("NFC", s)


def _norm(s: str) -> str:
    return " ".join(_nfc(s).replace("“", '"').replace("”", '"').replace("’", "'").split())


def trung_trich(a: str, b: str) -> bool:
    """Hai câu trích là một nếu, sau khi chuẩn hoá, câu này nằm trong câu kia. Model trích cùng một câu dài ngắn khác
    nhau giữa các lượt, và tài liệu tải lại có thể làm câu đó đổi dòng, nên không so theo dòng hay theo từng ký tự."""
    na, nb = _norm(a), _norm(b)
    return bool(na and nb) and (na in nb or nb in na)


def locate(text: str, quote: str) -> int | None:
    """Dòng (tính từ 1) chứa câu trích; so sau khi gộp khoảng trắng và chuẩn hoá ngoặc kép. Không thấy thì None."""
    q = _norm(quote)
    if len(q) < 8:
        return None
    pos = text.find(quote)
    if pos >= 0:
        return text.count("\n", 0, pos) + 1
    # So theo bản đã chuẩn hoá, rồi đổi vị trí về dòng. NFC không thêm bớt dấu xuống dòng nên số dòng giữ nguyên.
    text = _nfc(text)
    flat, index = [], []
    prev_space = False
    for i, ch in enumerate(text.replace("“", '"').replace("”", '"').replace("’", "'")):
        if ch.isspace():
            if prev_space or not flat:
                continue
            flat.append(" ")
            prev_space = True
        else:
            flat.append(ch)
            prev_space = False
        index.append(i)
    pos = "".join(flat).find(q)
    if pos < 0:
        return None
    return text.count("\n", 0, index[pos]) + 1
