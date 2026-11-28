"""Đề xuất ontology từ tài liệu bằng `claude -p` (dùng gói Claude đang đăng nhập trên máy, không cần API key).

Máy chỉ được đề xuất; mỗi mục phải kèm câu trích nguyên văn. Mục có câu trích không tìm thấy trong tài liệu bị loại
(chống bịa), quan hệ trỏ tới mã không có cũng bị loại. Mục qua được thì vào hàng chờ duyệt.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
from typing import Callable

from . import sources, store

CHUNK_CHARS = 60_000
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
{known}
{docs}"""


def _clean_id(s: str) -> str:
    import unicodedata
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    return _ID.sub("_", s).strip("_")[:60]


def run_claude(prompt: str) -> str:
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


def chunks(domain: str, names: list[str]) -> list[str]:
    """Ghép tài liệu thành các khối dưới CHUNK_CHARS ký tự; tài liệu dài bị cắt theo dòng."""
    blocks: list[str] = []
    for name in names:
        lines = sources.text_of(domain, name).splitlines()
        part: list[str] = []
        size = 0
        for ln in lines:
            if size + len(ln) > CHUNK_CHARS and part:
                blocks.append(f"=== TÀI LIỆU: {name} ===\n" + "\n".join(part))
                part, size = [], 0
            part.append(ln)
            size += len(ln) + 1
        if part:
            blocks.append(f"=== TÀI LIỆU: {name} ===\n" + "\n".join(part))
    out, cur = [], ""
    for b in blocks:
        if cur and len(cur) + len(b) > CHUNK_CHARS:
            out.append(cur)
            cur = ""
        cur = (cur + "\n\n" + b) if cur else b
    if cur:
        out.append(cur)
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
                "source": {"file": file, "line": line, "quote": " ".join(quote.split())}, "proposed_by": "claude"}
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
    runner = runner or run_claude
    names = names or [s["name"] for s in sources.listing(domain)]
    if not names:
        raise ValueError("Chưa có tài liệu nào.")
    doc = store.load(domain)
    known = {i["id"]: i["name"] for i in doc["items"]}
    blocks = chunks(domain, names)
    total_added = total_skipped = 0
    rejected: list[dict] = []
    for n, block in enumerate(blocks, 1):
        progress(f"Đang đọc phần {n}/{len(blocks)}")
        known_txt = ""
        if known:
            known_txt = ("Các mục ĐÃ CÓ (không đề xuất lại; dùng đúng id này khi làm quan hệ): "
                         + ", ".join(f"{k} ({v})" for k, v in list(known.items())[:200]) + "\n")
        raw = parse(runner(PROMPT.format(max_items=max_items, known=known_txt, docs=block)))
        kept, rej = verify(domain, raw, names, set(known))
        res = store.add_items(domain, kept)
        total_added += res["added"]
        total_skipped += res["skipped"]
        rejected += rej
        known.update({i["id"]: i["name"] for i in kept})
    return {"added": total_added, "skipped": total_skipped, "rejected": rejected, "parts": len(blocks)}
