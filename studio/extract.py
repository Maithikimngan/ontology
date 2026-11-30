"""Đề xuất ontology từ tài liệu bằng model chọn trong `models` (mặc định `claude -p` với gói Claude trên máy).

Máy chỉ được đề xuất; mỗi mục phải kèm câu trích nguyên văn. Mục có câu trích không tìm thấy trong tài liệu bị loại
(chống bịa), quan hệ trỏ tới mã không có cũng bị loại. Mục qua được thì vào hàng chờ duyệt.
"""
from __future__ import annotations

import json
import re
from typing import Callable

from . import models, sources, store

CHUNK_CHARS = 60_000
CHUNK_STRUCT_LINES = 40
_ID = re.compile(r"[^a-z0-9_]+")

PROMPT = """Bạn là kỹ sư tri thức. Đọc tài liệu nghiệp vụ dưới đây và đề xuất ontology để AI agent hiểu nghiệp vụ.

Trả về DUY NHẤT một JSON hợp lệ dạng {{"items": [...]}}, không markdown, không giải thích. Mỗi mục:
- "id": mã snake_case không dấu, ngắn, duy nhất (ví dụ "ho_so", "luat_khong_tu_nop")
- "kind": một trong thuc_the (đối tượng nghiệp vụ), thuoc_tinh (đặc điểm của một thực thể), quan_he (liên hệ giữa hai
  thực thể), trang_thai (vòng đời, các bước), luat (quy tắc nội bộ phải tuân theo), quy_dinh (quy định pháp luật, con số
  pháp lý)
- "name": tên ngắn bằng tiếng của tài liệu
- "definition": 1-2 câu định nghĩa, chỉ dựa vào tài liệu
- "file": tên tài liệu chứa câu trích (đúng như tiêu đề "=== TÀI LIỆU: ... ===")
- "quote": câu trích NGUYÊN VĂN, chép đúng từng ký tự từ tài liệu, 8 đến 200 ký tự, nằm trong một đoạn liền
- "certainty": "chac" nếu tài liệu nói rõ; "can_doi_chieu" nếu tài liệu tự nói chưa chắc, chưa kiểm, theo nguồn phụ,
  hoặc là con số pháp lý chưa dẫn văn bản gốc; "mau_thuan" nếu các chỗ trong tài liệu nói khác nhau
- "note": ghi chú ngắn cho người duyệt (vì sao cần đối chiếu, mâu thuẫn ở đâu), hoặc ""
- với kind "quan_he": thêm "from" và "to" là id của hai thực thể trong danh sách của bạn
- với kind "thuoc_tinh": ghi thực thể chủ trong "note" (ví dụ "Thuộc Hồ sơ.")

Quy tắc: không bịa điều tài liệu không nói. Ưu tiên thực thể, luật và quy định quan trọng; tối đa {max_items} mục.
{huong_dan}{known}
{docs}"""

HUONG_DAN_CAU_TRUC = """
Hướng dẫn riêng cho văn bản cấu trúc dữ liệu (dòng BẢNG, CỘT, KHOÁ NGOẠI):
- Bảng thường là thực thể (thuc_the); bảng nối nhiều-nhiều là quan hệ (quan_he).
- Cột là thuộc tính (thuoc_tinh); khoá ngoại (KHOÁ NGOẠI) là quan hệ (quan_he).
- Tên bảng/cột viết tắt kiểu VB6 (ví dụ tbl_KH) đổi sang tên nghiệp vụ trong "name", nhưng "quote" giữ nguyên dòng gốc.
- Với thuộc tính (thuoc_tinh): "note" ghi "Thuộc <tên nghiệp vụ của thực thể>." (dùng đúng "name" của thực thể, không ghi tên bảng gốc).
"""


def _clean_id(s: str) -> str:
    import unicodedata
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    return _ID.sub("_", s).strip("_")[:60]


# Tên cũ, giữ để mã và test đang thay `extract.run_claude` vẫn chạy.
run_claude = models.chay_claude_cli


def _mac_dinh() -> Callable[[str], str]:
    """Runner khi không truyền: `extract.run_claude` nếu đã bị thay (test), ngược lại theo ONTO_MODEL_PROVIDER."""
    if run_claude is not models.chay_claude_cli:
        return run_claude
    return models.chon()


def parse(text: str) -> list[dict]:
    t = text.strip()
    if t.startswith("```"):
        t = t.split("\n", 1)[1].rsplit("```", 1)[0]
    start, end = t.find("{"), t.rfind("}")
    if start < 0 or end < 0:
        raise ValueError("Kết quả không có JSON.")
    data = json.loads(t[start:end + 1])
    items = data.get("items") if isinstance(data, dict) else None
    if not isinstance(items, list):
        raise ValueError("JSON không có danh sách items.")
    return items


def _chunks_cau_truc(name: str, text: str) -> list[str]:
    """Chia văn bản cấu trúc thành các khối ≤ CHUNK_STRUCT_LINES dòng cấu trúc, không cắt ngang bảng.

    Bảng dài hơn CHUNK_STRUCT_LINES dòng thành khối riêng, chia theo cột, mỗi khối lặp lại dòng BẢNG ở đầu.
    """
    lines = [ln for ln in text.splitlines() if ln.strip()]
    tables: list[list[str]] = []
    fks: list[str] = []
    orphan: list[str] = []
    for ln in lines:
        if ln.startswith("BẢNG "):
            tables.append([ln])
        elif ln.startswith("KHOÁ NGOẠI "):
            fks.append(ln)
        elif tables:
            tables[-1].append(ln)
        else:
            orphan.append(ln)

    parts: list[list[str]] = []
    cur: list[str] = []

    def _flush() -> None:
        nonlocal cur
        if cur:
            parts.append(cur)
            cur = []

    for i in range(0, len(orphan), CHUNK_STRUCT_LINES):
        parts.append(orphan[i:i + CHUNK_STRUCT_LINES])

    per_col_chunk = max(1, CHUNK_STRUCT_LINES - 1)
    for tbl in tables:
        if len(tbl) > CHUNK_STRUCT_LINES:
            _flush()
            header, cols = tbl[0], tbl[1:]
            for i in range(0, len(cols), per_col_chunk):
                parts.append([header] + cols[i:i + per_col_chunk])
            continue
        if cur and len(cur) + len(tbl) > CHUNK_STRUCT_LINES:
            _flush()
        cur.extend(tbl)

    if fks:
        if cur and len(cur) + len(fks) <= CHUNK_STRUCT_LINES:
            cur.extend(fks)
        else:
            _flush()
            for i in range(0, len(fks), CHUNK_STRUCT_LINES):
                parts.append(fks[i:i + CHUNK_STRUCT_LINES])
    _flush()

    return [f"=== TÀI LIỆU: {name} ===\n" + "\n".join(p) for p in parts]


def chunks(domain: str, names: list[str]) -> list[tuple[str, bool]]:
    """Chia tài liệu thành các khối kèm cờ `la_cau_truc`.

    Tài liệu thường ghép dưới CHUNK_CHARS ký tự; tài liệu cấu trúc chia theo bảng và không chung khối với tài liệu thường.
    """
    cau_truc_names = {s["name"] for s in sources.listing(domain) if s.get("cau_truc")}
    out: list[tuple[str, bool]] = []
    cur = ""

    def _flush_normal() -> None:
        nonlocal cur
        if cur:
            out.append((cur, False))
            cur = ""

    for name in names:
        text = sources.text_of(domain, name)
        if name in cau_truc_names or sources.safe_name(name) in cau_truc_names:
            _flush_normal()
            for block in _chunks_cau_truc(name, text):
                out.append((block, True))
            continue
        lines = text.splitlines()
        part: list[str] = []
        size = 0
        blocks: list[str] = []
        for ln in lines:
            if size + len(ln) > CHUNK_CHARS and part:
                blocks.append(f"=== TÀI LIỆU: {name} ===\n" + "\n".join(part))
                part, size = [], 0
            part.append(ln)
            size += len(ln) + 1
        if part:
            blocks.append(f"=== TÀI LIỆU: {name} ===\n" + "\n".join(part))
        for b in blocks:
            if cur and len(cur) + len(b) > CHUNK_CHARS:
                _flush_normal()
            cur = (cur + "\n\n" + b) if cur else b
    _flush_normal()
    return out


def verify(domain: str, raw: list[dict], names: list[str], known_ids: set[str]) -> tuple[list[dict], list[dict]]:
    """Giữ mục có câu trích thật; trả (giữ, loại kèm lý do)."""
    texts = {n: sources.text_of(domain, n) for n in names}
    kept, rejected, ids = [], [], set()
    for r in raw:
        if not isinstance(r, dict):
            continue
        iid = _clean_id(r.get("id") or r.get("name") or "")
        kind = r.get("kind")
        name = str(r.get("name") or "").strip()
        quote = str(r.get("quote") or "").strip()
        file = str(r.get("file") or "").strip()
        why = None
        if not iid or not name:
            why = "thiếu mã hoặc tên"
        elif kind not in store.KINDS:
            why = f"loại không hợp lệ: {kind}"
        elif iid in ids:
            why = "trùng mã trong cùng lượt"
        line = None
        if not why:
            cands = [file] if file in texts else list(texts)
            for f in cands:
                line = sources.locate(texts[f], quote)
                if line:
                    file = f
                    break
            if not line:
                why = "câu trích không có trong tài liệu"
        if why:
            rejected.append({"id": iid, "name": name, "reason": why, "quote": quote[:200]})
            continue
        cert = r.get("certainty") if r.get("certainty") in store.CERTAINTY else "can_doi_chieu"
        item = {"id": iid, "kind": kind, "name": name, "definition": str(r.get("definition") or "").strip(),
                "certainty": cert, "note": str(r.get("note") or "").strip(),
                "source": {"file": file, "line": line, "quote": " ".join(quote.split())},
                "proposed_by": models.ten_hien_tai()}
        if kind == "quan_he":
            item["from"], item["to"] = _clean_id(r.get("from") or ""), _clean_id(r.get("to") or "")
        kept.append(item)
        ids.add(iid)
    all_ids = ids | known_ids
    final = []
    for it in kept:
        if it["kind"] == "quan_he" and (it["from"] not in all_ids or it["to"] not in all_ids):
            rejected.append({"id": it["id"], "name": it["name"], "reason": "quan hệ trỏ tới thực thể không có",
                             "quote": it["source"]["quote"]})
            continue
        final.append(it)
    return final, rejected


def propose(domain: str, names: list[str] | None = None, *, runner: Callable[[str], str] | None = None,
            max_items: int = 60, progress: Callable[[str], None] = lambda s: None) -> dict:
    """Đọc tài liệu, đề xuất, kiểm câu trích, thêm vào hàng chờ duyệt."""
    runner = runner or _mac_dinh()
    names = names or [s["name"] for s in sources.listing(domain)]
    if not names:
        raise ValueError("Chưa có tài liệu nào.")
    doc = store.load(domain)
    known = {i["id"]: i["name"] for i in doc["items"]}
    blocks = chunks(domain, names)
    total_added = total_skipped = 0
    rejected: list[dict] = []
    for n, (block, la_cau_truc) in enumerate(blocks, 1):
        progress(f"Đang đọc phần {n}/{len(blocks)}")
        known_txt = ""
        if known:
            known_txt = ("Các mục ĐÃ CÓ (không đề xuất lại; dùng đúng id này khi làm quan hệ): "
                         + ", ".join(f"{k} ({v})" for k, v in list(known.items())[:200]) + "\n")
        huong_dan = HUONG_DAN_CAU_TRUC if la_cau_truc else ""
        raw = parse(runner(PROMPT.format(max_items=max_items, huong_dan=huong_dan, known=known_txt, docs=block)))
        kept, rej = verify(domain, raw, names, set(known))
        res = store.add_items(domain, kept)
        total_added += res["added"]
        total_skipped += res["skipped"]
        rejected += rej
        known.update({i["id"]: i["name"] for i in kept})
    return {"added": total_added, "skipped": total_skipped, "rejected": rejected, "parts": len(blocks)}
