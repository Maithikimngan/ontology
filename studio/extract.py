"""Đề xuất ontology từ tài liệu bằng model chọn trong `models` (mặc định `claude -p` với gói Claude trên máy).

Máy chỉ được đề xuất; mỗi mục phải kèm câu trích nguyên văn. Mục có câu trích không tìm thấy trong tài liệu bị loại
(chống bịa), quan hệ trỏ tới mã không có cũng bị loại. Mục qua được thì vào hàng chờ duyệt.
"""
from __future__ import annotations

import difflib
import json
from pathlib import Path
import re
from typing import Callable
import unicodedata

import yaml

from . import config, models, query, sources, store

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

# Chỉ thêm vào prompt khi bộ đã có mục: model báo chỗ tài liệu nói khác mục đã có thay vì im lặng bỏ qua.
HUONG_DAN_MAU_THUAN = """Nếu phần tài liệu dưới đây nói KHÁC một mục ĐÃ CÓ (khác con số, thời hạn, điều kiện, người làm), không đề xuất lại
mục đó. Thay vào đó thêm vào JSON khoá "conflicts", là danh sách các phần tử {{"id": mã của mục ĐÃ CÓ, "file": tên tài
liệu, "quote": câu NGUYÊN VĂN trong phần tài liệu dưới đây nói khác, "note": khác ở điểm nào}}. Chỉ báo khi hai chỗ không
thể cùng đúng; nói thêm chi tiết mà không trái nhau thì không báo. Không có thì bỏ khoá này.
"""
DINH_NGHIA_DA_CO = 120  # số ký tự định nghĩa của mỗi mục đã có được đưa vào prompt
MUC_DA_CO_TOI_DA = 200  # số mục đã có tối đa đưa vào prompt mỗi khối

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


def _json(text: str):
    t = text.strip()
    if t.startswith("```"):
        t = t.split("\n", 1)[1].rsplit("```", 1)[0]
    start, end = t.find("{"), t.rfind("}")
    if start < 0 or end < 0:
        raise ValueError("Kết quả không có JSON.")
    return json.loads(t[start:end + 1])


def parse(text: str) -> list[dict]:
    data = _json(text)
    items = data.get("items") if isinstance(data, dict) else None
    if not isinstance(items, list):
        raise ValueError("JSON không có danh sách items.")
    return items


def parse_mau_thuan(text: str) -> list[dict]:
    """Danh sách "conflicts" trong kết quả của model; không có hoặc sai dạng thì rỗng (khoá này là tuỳ chọn)."""
    data = _json(text)
    if not isinstance(data, dict):
        return []
    co = data.get("conflicts") if "conflicts" in data else data.get("mau_thuan")
    return [c for c in co if isinstance(c, dict)] if isinstance(co, list) else []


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
        elif kind == "anh_xa":
            why = "ánh xạ chỉ đề xuất qua them_anh_xa (cần dòng cấu trúc làm căn cứ thứ hai)"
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
                "source": {"file": file, "line": line, "quote": " ".join(quote.split()),
                           "sha256": sources.ma_bam(texts[file])},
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


def van_ban_cau_truc(domain: str) -> dict[str, str]:
    """Văn bản của mọi tài liệu cấu trúc dữ liệu (`.cau-truc`) của bộ, theo tên tệp."""
    return {s["name"]: sources.text_of(domain, s["name"]) for s in sources.listing(domain) if s.get("cau_truc")}


def dong_cua_cot(text: str, cot: str) -> tuple[int, str] | None:
    """Dòng (tính từ 1) và câu trích của `cot` trong văn bản cấu trúc. `cot` là `bang` hoặc `bang.cot`.

    Cột: nguyên dòng `CỘT bang.cot: ...`. Bảng: chỉ `BẢNG bang`, không lấy `(bảng, N cột)`, để thêm hay xoá một cột khác
    không làm câu trích của ánh xạ cấp bảng mất. So đúng từng ký tự (không chuỗi con như `sources.locate`): câu trích cắt
    dở dòng thì không khớp."""
    # Thử bảng trước: tên bảng có thể chứa dấu chấm (tên trong ngoặc "a.b"), nên dấu chấm không đủ để biết là cột.
    dong = text.splitlines()
    for n, d in enumerate(dong, 1):
        if d.startswith(f"BẢNG {cot} ("):
            return n, f"BẢNG {cot}"
    if "." in cot:
        for n, d in enumerate(dong, 1):
            if d.startswith(f"CỘT {cot}:"):
                return n, d
    return None


def verify_anh_xa(domain: str, raw: list[dict], muc_co: dict[str, dict]) -> tuple[list[dict], list[dict]]:
    """Kiểm hai căn cứ của từng ánh xạ; trả (giữ, loại kèm lý do).

    Mỗi phần tử raw: {"muc", "cot", "file", "quote", tuỳ chọn "quote_ct", "note"}. Nhận khi: `muc` là mục có sẵn (chưa
    bỏ) và không phải ánh xạ; `quote` có trong một tài liệu thường của bộ; `cot` có dòng trong một tài liệu cấu trúc; và
    nếu có `quote_ct` thì nó phải đúng bằng dòng đó. Dòng cấu trúc làm căn cứ do máy lấy theo `cot`, không do model chép.
    """
    ct = van_ban_cau_truc(domain)
    thuong = {s["name"] for s in sources.listing(domain) if not s.get("cau_truc")}
    texts: dict[str, str] = {}
    kept, rejected, ids = [], [], set()
    for r in raw:
        if not isinstance(r, dict):
            continue
        muc = _clean_id(r.get("muc") or "")
        cot = " ".join(str(r.get("cot") or "").split())
        file = str(r.get("file") or "").strip()
        quote = str(r.get("quote") or "").strip()
        quote_ct = " ".join(str(r.get("quote_ct") or "").split())
        iid = f"anh_xa_{muc}__{_clean_id(cot)}"
        why, line, tim_ct = None, None, None
        m = muc_co.get(muc)
        if m is None or m.get("status") == "da_bo":
            why = "mục không có (hoặc đã bỏ)"
        elif m.get("kind") == "anh_xa":
            why = "không ánh xạ được một ánh xạ"
        elif not cot:
            why = "thiếu cột"
        elif iid in ids:
            why = "trùng ánh xạ trong cùng lượt"
        if not why:
            for f, t in ct.items():
                d = dong_cua_cot(t, cot)
                if d:
                    tim_ct = (f, d[0], d[1], sources.ma_bam(t))
                    break
            if not tim_ct:
                why = f"{cot} không có trong cấu trúc dữ liệu"
            elif quote_ct and quote_ct != tim_ct[2]:
                why = f"dòng cấu trúc không khớp: cần đúng {tim_ct[2]!r}"
        if not why:
            cands = [file] if file in thuong else sorted(thuong)
            for f in cands:
                if f not in texts:
                    texts[f] = sources.text_of(domain, f)
                line = sources.locate(texts[f], quote)
                if line:
                    file = f
                    break
            if not line:
                why = "câu trích không có trong tài liệu"
        if why:
            rejected.append({"id": iid, "name": f"{muc} ↔ {cot}", "reason": why, "quote": quote[:200]})
            continue
        f_ct, l_ct, q_ct, sha_ct = tim_ct
        kept.append({"id": iid, "kind": "anh_xa", "name": f"{m.get('name') or muc} ↔ {cot}", "definition": "",
                     "certainty": "chac", "note": str(r.get("note") or "").strip(), "muc": muc, "cot": cot,
                     "source": {"file": file, "line": line, "quote": " ".join(quote.split()),
                                "sha256": sources.ma_bam(texts[file])},
                     "source_ct": {"file": f_ct, "line": l_ct, "quote": q_ct, "sha256": sha_ct},
                     "proposed_by": str(r.get("proposed_by") or models.ten_hien_tai())})
        ids.add(iid)
    return kept, rejected


def them_anh_xa(domain: str, raw: list[dict], *, thay_the: set[str] | frozenset[str] = frozenset()) -> dict:
    """Kiểm rồi thêm ánh xạ vào hàng chờ duyệt; ghim bản của mọi tài liệu làm căn cứ (cả tài liệu cấu trúc), để lần cập
    nhật sau so được vùng đổi. Trả {"added", "skipped", "thay", "rejected"}."""
    doc = store.load(domain)
    kept, rejected = verify_anh_xa(domain, raw, {i["id"]: i for i in doc["items"]})
    res = store.add_items(domain, kept, thay_the=thay_the)
    _ghim(domain, sorted({i["source"]["file"] for i in kept} | {i["source_ct"]["file"] for i in kept}))
    return dict(res, rejected=rejected)


VIET_TAT_MAC_DINH = Path(__file__).with_name("viet_tat.yaml")
ANH_XA_MOI_LO = 40
LOAI_ANH_XA = frozenset({"thuc_the", "thuoc_tinh", "trang_thai"})
_TIEN_TO_BANG = re.compile(r"^(?:tbl_|tb_|t_)", re.IGNORECASE)
_CAMEL_1 = re.compile(r"([a-z0-9])([A-Z])")
_CAMEL_2 = re.compile(r"([A-Z]+)([A-Z][a-z])")
_THUOC = re.compile(r"thu[oộ]c\s+([^.;,\n]+)", re.IGNORECASE)

PROMPT_ANH_XA = """Bạn là kỹ sư tri thức. Hãy ánh xạ các mục nghiệp vụ dưới đây vào đúng bảng hoặc cột tương ứng trong cấu trúc dữ liệu.

Chỉ đề xuất ánh xạ khi CHẮC CHẮN mục nghiệp vụ và bảng/cột nói về cùng một khái niệm:
- Thực thể (thuc_the) ánh xạ vào tên bảng (ví dụ "tbl_HKD").
- Thuộc tính (thuoc_tinh) và trạng thái (trang_thai) ánh xạ vào tên cột dạng "bang.cot" (ví dụ "tbl_HKD.MST").
- Không chắc hoặc không có bảng/cột tương ứng thì bỏ qua, không đoán.

Trả về DUY NHẤT một JSON hợp lệ dạng {{"anh_xa": [{{"muc": mã mục, "cot": "bang" hoặc "bang.cot", "file": tên tệp tài liệu, "quote": câu NGUYÊN VĂN trong tài liệu nói về đúng khái niệm đó (có thể dùng đúng "quote" của mục), "note": giải thích ngắn}}]}}, không markdown, không giải thích. Không có ánh xạ nào chắc chắn thì trả {{"anh_xa": []}}.

CÁC MỤC NGHIỆP VỤ CHƯA ÁNH XẠ:
{items}

CẤU TRÚC DỮ LIỆU:
{cau_truc}"""


def _nap_yaml_viet_tat(path: Path) -> dict[str, str]:
    if not path.is_file():
        return {}
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError):
        return {}
    if not isinstance(data, dict):
        return {}
    out: dict[str, str] = {}
    for k, v in data.items():
        if isinstance(k, str) and isinstance(v, str):
            kk, vv = query.chuan_hoa(k), query.chuan_hoa(v)
            if kk and vv:
                out[kk] = vv
    return out


def doc_viet_tat(domain: str | None = None) -> dict[str, str]:
    """Đọc từ điển viết tắt mặc định (`studio/viet_tat.yaml`), gộp đè `domain_dir(domain)/viet_tat.yaml` nếu hợp lệ."""
    vt = _nap_yaml_viet_tat(VIET_TAT_MAC_DINH)
    if domain:
        try:
            rieng = config.domain_dir(domain) / "viet_tat.yaml"
        except ValueError:
            return vt
        vt.update(_nap_yaml_viet_tat(rieng))
    return vt


def _bo_dau_giu_hoa(s: str) -> str:
    s = unicodedata.normalize("NFD", s or "")
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    return s.replace("đ", "d").replace("Đ", "D")


def chuan_hoa_ten(ten: str, viet_tat: dict[str, str] | None = None) -> str:
    """Chuẩn hoá tên mục hoặc tên bảng/cột: bỏ dấu, bỏ tiền tố tbl_/tb_/t_, tách CamelCase và `_`, mở rộng viết tắt."""
    s = _bo_dau_giu_hoa(ten).strip()
    s = _TIEN_TO_BANG.sub("", s)
    s = _CAMEL_2.sub(r"\1 \2", s)
    s = _CAMEL_1.sub(r"\1 \2", s)
    s = query.chuan_hoa(s)
    if not s:
        return ""
    vt = viet_tat if viet_tat is not None else doc_viet_tat()
    return " ".join(vt.get(t) or vt.get(t.upper()) or t for t in s.split())


def _phan_tich_cau_truc(ct: dict[str, str]) -> tuple[list[str], list[tuple[str, str, str]], list[str]]:
    """Tách danh sách bảng, danh sách cột `(bang, ten_cot, bang.cot)` và các dòng BẢNG/CỘT từ văn bản cấu trúc."""
    bang_ds: list[str] = []
    cot_ds: list[tuple[str, str, str]] = []
    dong_ct: list[str] = []
    thay_bang: set[str] = set()
    thay_cot: set[str] = set()
    for text in ct.values():
        for dong in text.splitlines():
            if dong.startswith("BẢNG ") and " (" in dong:
                dong_ct.append(dong)
                ten = dong[len("BẢNG "):].split(" (", 1)[0].strip()
                if ten and ten not in thay_bang:
                    thay_bang.add(ten)
                    bang_ds.append(ten)
            elif dong.startswith("CỘT ") and ":" in dong:
                dong_ct.append(dong)
                day_du = dong[len("CỘT "):].split(":", 1)[0].strip()
                if "." in day_du and day_du not in thay_cot:
                    b, c = day_du.split(".", 1)
                    thay_cot.add(day_du)
                    cot_ds.append((b, c, day_du))
    return bang_ds, cot_ds, dong_ct


def de_xuat_anh_xa(domain: str, *, runner: Callable[[str], str] | None = None, dung_llm: bool = True,
                   ids: list[str] | set[str] | frozenset[str] | None = None,
                   progress: Callable[[str], None] = lambda s: None) -> dict:
    """Đề xuất ánh xạ mục nghiệp vụ ↔ bảng/cột: lớp luật trước, lớp LLM cho phần còn lại, tất cả qua `them_anh_xa`."""
    doc = store.load(domain)
    ct = van_ban_cau_truc(domain)
    if not ct:
        return {"luat": 0, "llm": 0, "added": 0, "skipped": 0, "rejected": []}
    bang_ds, cot_ds, dong_ct = _phan_tich_cau_truc(ct)
    vt = doc_viet_tat(domain)
    theo_ma = {i["id"]: i for i in doc["items"]}
    da_anh_xa: set[str] = set()
    bang_cua_thuc_the: dict[str, str] = {}
    for it in doc["items"]:
        if it.get("kind") == "anh_xa" and it.get("status") != "da_bo":
            muc = it.get("muc")
            if muc:
                da_anh_xa.add(muc)
            cot = it.get("cot") or ""
            if muc and cot and "." not in cot and muc in theo_ma:
                m = theo_ma[muc]
                bang_cua_thuc_the[chuan_hoa_ten(m.get("name") or "", vt)] = cot
                bang_cua_thuc_the[chuan_hoa_ten(m["id"], vt)] = cot

    id_loc = set(ids) if ids is not None else None
    ung_vien = [
        i for i in doc["items"]
        if i.get("status") != "da_bo"
        and i.get("kind") in LOAI_ANH_XA
        and not str((i.get("source") or {}).get("file") or "").endswith(".cau-truc")
        and i["id"] not in da_anh_xa
        and (id_loc is None or i["id"] in id_loc)
    ]
    if not ung_vien:
        return {"luat": 0, "llm": 0, "added": 0, "skipped": 0, "rejected": []}

    progress("Đề xuất ánh xạ: đối chiếu theo luật")
    bang_chuan: dict[str, list[str]] = {}
    for b in bang_ds:
        k = chuan_hoa_ten(b, vt)
        if k:
            bang_chuan.setdefault(k, []).append(b)
    cot_chuan: dict[str, list[tuple[str, str]]] = {}
    for b, c, day_du in cot_ds:
        k = chuan_hoa_ten(c, vt)
        if k:
            cot_chuan.setdefault(k, []).append((b, day_du))

    raw_luat: list[dict] = []
    khop_luat: set[str] = set()

    # Lượt 1: thực thể ↔ bảng, ghi lại để lượt 2 ưu tiên cột trong bảng của thực thể chủ.
    for it in ung_vien:
        if it.get("kind") != "thuc_the":
            continue
        k = chuan_hoa_ten(it.get("name") or "", vt)
        cands = bang_chuan.get(k) or []
        if len(cands) == 1:
            bang = cands[0]
            src = it.get("source") or {}
            raw_luat.append({"muc": it["id"], "cot": bang, "file": src.get("file") or "",
                             "quote": src.get("quote") or "", "note": "luat", "proposed_by": "luat"})
            khop_luat.add(it["id"])
            bang_cua_thuc_the[k] = bang
            bang_cua_thuc_the[chuan_hoa_ten(it["id"], vt)] = bang

    # Lượt 2: thuộc tính và trạng thái ↔ cột.
    for it in ung_vien:
        if it.get("kind") not in ("thuoc_tinh", "trang_thai"):
            continue
        k = chuan_hoa_ten(it.get("name") or "", vt)
        cands = cot_chuan.get(k) or []
        if not cands:
            continue
        bang_uu_tien = None
        m_thuoc = _THUOC.search(it.get("note") or "")
        if m_thuoc:
            bang_uu_tien = bang_cua_thuc_the.get(chuan_hoa_ten(m_thuoc.group(1), vt))
        chon_cot = None
        if bang_uu_tien:
            trong_bang = [day_du for b, day_du in cands if b == bang_uu_tien]
            if trong_bang:
                chon_cot = trong_bang[0]
            elif len(cands) == 1:
                chon_cot = cands[0][1]
        elif len(cands) == 1:
            chon_cot = cands[0][1]
        if chon_cot:
            src = it.get("source") or {}
            raw_luat.append({"muc": it["id"], "cot": chon_cot, "file": src.get("file") or "",
                             "quote": src.get("quote") or "", "note": "luat", "proposed_by": "luat"})
            khop_luat.add(it["id"])

    raw_llm: list[dict] = []
    con_lai = [i for i in ung_vien if i["id"] not in khop_luat]
    if dung_llm and con_lai:
        runner = runner or _mac_dinh()
        cau_truc_txt = "\n".join(dong_ct)
        lots = [con_lai[i:i + ANH_XA_MOI_LO] for i in range(0, len(con_lai), ANH_XA_MOI_LO)]
        theo_ma_con = {i["id"]: i for i in con_lai}
        for n, lot in enumerate(lots, 1):
            progress(f"Đề xuất ánh xạ (LLM): lô {n}/{len(lots)}")
            muc_lo = [{"id": i["id"], "kind": i["kind"], "name": i["name"],
                       "definition": i.get("definition") or "", "note": i.get("note") or "",
                       "file": (i.get("source") or {}).get("file") or "",
                       "quote": (i.get("source") or {}).get("quote") or ""} for i in lot]
            tra_loi = runner(PROMPT_ANH_XA.format(items=json.dumps(muc_lo, ensure_ascii=False, indent=1),
                                                  cau_truc=cau_truc_txt))
            try:
                data = _json(tra_loi)
            except ValueError:
                continue
            ds = data.get("anh_xa") if isinstance(data, dict) else None
            if not isinstance(ds, list):
                continue
            for r in ds:
                if not isinstance(r, dict):
                    continue
                muc_id = _clean_id(r.get("muc") or "")
                file_mac_dinh = ((theo_ma_con.get(muc_id) or {}).get("source") or {}).get("file") or ""
                raw_llm.append({"muc": r.get("muc") or "", "cot": r.get("cot") or "",
                                "file": r.get("file") or file_mac_dinh,
                                "quote": r.get("quote") or "", "note": r.get("note") or ""})

    tat_ca = raw_luat + raw_llm
    res = them_anh_xa(domain, tat_ca) if tat_ca else {"added": 0, "skipped": 0, "thay": 0, "rejected": []}
    return {"luat": len(raw_luat), "llm": len(raw_llm), "added": res["added"], "skipped": res["skipped"],
            "rejected": res["rejected"]}


_KIEU_LECH = frozenset({"gia_tri", "bat_buoc", "dinh_dang", "khac"})
_KHONG_BAT_BUOC = re.compile(
    r"(?i)\b(?:không\s+bắt\s+buộc|tuỳ\s+chọn|tùy\s+chọn|có\s+thể\s+để\s+trống"
    r"|optional|not\s+required|can\s+be\s+left\s+empty)\b"
)
_BAT_BUOC = re.compile(
    r"(?i)(?<!không\s)(?<!not\s)\b(?:bắt\s+buộc|phải\s+có|required|mandatory)\b"
)
_DO_DAI_COT = re.compile(r"(?i)\bN?(?:VAR)?CHAR\s*\(\s*(\d+)\s*\)")
_KIEU_INT = re.compile(r"(?i)\b(?:SMALLINT|INTEGER|INT)\b")
_SO_KY_TU = re.compile(
    r"(?i)\b(\d+)\s*(?:-|\s)?(?:chữ\s+số|ký\s+tự|kí\s+tự"
    r"|số(?!\s+(?:lượng|liệu|hiệu|thứ|tiền|dư|ngày|tháng|năm|lần|mục|bản|tờ|hồ))"
    r"|digits?|characters?|chars?)\b"
)

PROMPT_LECH = """Bạn là kỹ sư tri thức. So sánh từng cặp (đoạn tài liệu nghiệp vụ, dòng cấu trúc cột database) dưới đây để tìm chỗ HAI BÊN NÓI KHÁC NHAU không thể cùng đúng:
- "gia_tri": tài liệu liệt kê danh sách giá trị/trạng thái khác với danh sách "giá trị:" của cột (thiếu, thừa, hoặc khác hẳn).
- "bat_buoc": một bên nói bắt buộc / không rỗng, bên kia nói không bắt buộc / có thể để trống.
- "dinh_dang": độ dài, kiểu dữ liệu, số chữ số hoặc định dạng không khớp nhau.
- "khac": mâu thuẫn rõ ràng khác giữa tài liệu và cột.

Chỉ báo khi hai bên KHÔNG THỂ CÙNG ĐÚNG; một bên chỉ nói chi tiết hơn hoặc bổ sung mà không trái nhau thì không báo.

Trả về DUY NHẤT một JSON hợp lệ dạng {{"lech": [{{"anh_xa": mã ánh xạ, "loai": "gia_tri"|"bat_buoc"|"dinh_dang"|"khac", "quote": câu NGUYÊN VĂN chép đúng từng ký tự từ "doan_tai_lieu" nói khác, "note": khác nhau ở điểm nào}}]}}, không markdown, không giải thích. Không thấy chỗ lệch thì trả {{"lech": []}}.

CÁC CẶP CẦN SO:
{caps}"""


def _doan_tai_lieu_cap(domain: str, ax: dict, muc_item: dict | None,
                       cache: dict[str, tuple[str, list[str]] | None]) -> str:
    """Gộp đoạn ±2 dòng quanh câu trích của ánh xạ và của mục nghiệp vụ."""
    cac_doan: list[str] = []
    for it in (ax, muc_item):
        if it is None:
            continue
        bc = store.bang_chung_muc(domain, it, le=2, _cache=cache)
        doan = (bc["doan"] if bc is not None else str((it.get("source") or {}).get("quote") or "")).strip()
        if not doan:
            continue
        if any(doan in d for d in cac_doan):
            continue
        cac_doan = [d for d in cac_doan if d not in doan]
        cac_doan.append(doan)
    return "\n".join(cac_doan)


def _dong_ve_muc(dong: str, ax: dict, muc_item: dict | None, cot: str, vt: dict[str, str]) -> bool:
    """Dòng có nhắc đúng khái niệm của cặp ánh xạ (trùng câu trích của ánh xạ/mục, hoặc nhắc tên mục/cột)."""
    q_ax = str((ax.get("source") or {}).get("quote") or "")
    q_muc = str(((muc_item or {}).get("source") or {}).get("quote") or "")
    if (q_ax and sources.trung_trich(dong, q_ax)) or (q_muc and sources.trung_trich(dong, q_muc)):
        return True
    dong_chuan = query.chuan_hoa(dong)
    if not dong_chuan:
        return False
    ten_cot = cot.split(".", 1)[1] if "." in cot else cot
    ten_cand = [
        query.chuan_hoa((muc_item or {}).get("name") or ""),
        chuan_hoa_ten((muc_item or {}).get("name") or "", vt),
        chuan_hoa_ten(ten_cot, vt),
        query.chuan_hoa(ten_cot),
    ]
    return any(len(t) >= 2 and t in dong_chuan for t in ten_cand)


def _chon_trich_dong(dong: str, ax: dict) -> str:
    q = dong.strip()
    if len(sources._norm(q)) >= 8:
        return q
    return str((ax.get("source") or {}).get("quote") or "").strip()


def _luat_bat_buoc(doan: str, dong_ct: str, ax: dict, muc_item: dict | None, cot: str,
                   vt: dict[str, str]) -> list[tuple[str, str, str]]:
    """Luật `bat_buoc`: tài liệu nói không bắt buộc nhưng cột không rỗng/khoá chính, hoặc ngược lại."""
    phan_cot = dong_ct.split(" — ", 1)[0]
    cot_bat_buoc = (", không rỗng" in phan_cot) or (", khoá chính" in phan_cot)
    for ln in doan.splitlines():
        if not ln.strip() or not _dong_ve_muc(ln, ax, muc_item, cot, vt):
            continue
        norm_ln = " ".join(ln.split())
        co_khong = bool(_KHONG_BAT_BUOC.search(norm_ln))
        co_bat = bool(_BAT_BUOC.search(norm_ln))
        if co_khong and co_bat:
            # Một dòng có cả hai vế: ưu tiên mệnh đề nhắc đúng khái niệm.
            cac_ve = [v.strip() for v in re.split(r"[;.!?]", norm_ln) if v.strip()]
            ve_dung = [v for v in cac_ve if _dong_ve_muc(v, ax, muc_item, cot, vt)]
            if ve_dung:
                norm_ln = " ".join(ve_dung)
                co_khong = bool(_KHONG_BAT_BUOC.search(norm_ln))
                co_bat = bool(_BAT_BUOC.search(norm_ln))
        if cot_bat_buoc and co_khong:
            return [("bat_buoc", _chon_trich_dong(ln, ax),
                     "Tài liệu nói không bắt buộc nhưng cột trong cấu trúc không cho rỗng.")]
        if not cot_bat_buoc and not co_khong and co_bat:
            return [("bat_buoc", _chon_trich_dong(ln, ax),
                     "Tài liệu nói bắt buộc nhưng cột trong cấu trúc cho phép rỗng.")]
    return []


def _luat_dinh_dang(doan: str, dong_ct: str, ax: dict, muc_item: dict | None, cot: str,
                    vt: dict[str, str]) -> list[tuple[str, str, str]]:
    """Luật `dinh_dang`: độ dài/số chữ số trong tài liệu vượt độ dài kiểu cột (VARCHAR/NVARCHAR/CHAR) hoặc > 9 cho INT."""
    phan_cot = dong_ct.split(" — ", 1)[0]
    phan_kieu = phan_cot.split(":", 1)[1] if ":" in phan_cot else ""
    m_char = _DO_DAI_COT.search(phan_kieu)
    m_int = None if m_char else _KIEU_INT.search(phan_kieu)
    if m_char:
        gioi_han, la_int, ten_kieu = int(m_char.group(1)), False, m_char.group(0)
    elif m_int:
        gioi_han, la_int, ten_kieu = 9, True, m_int.group(0)
    else:
        return []
    for ln in doan.splitlines():
        if not ln.strip() or not _dong_ve_muc(ln, ax, muc_item, cot, vt):
            continue
        norm_ln = " ".join(ln.split())
        cac_so = [int(m.group(1)) for m in _SO_KY_TU.finditer(norm_ln)]
        if not cac_so:
            continue
        so_lon = max(cac_so)
        if so_lon > gioi_han:
            note = (f"Tài liệu nói {so_lon} chữ số nhưng cột kiểu {ten_kieu} chỉ chứa tối đa 9 chữ số đầy đủ."
                    if la_int else f"Tài liệu nói {so_lon} ký tự/chữ số nhưng cột chỉ khai {ten_kieu}.")
            return [("dinh_dang", _chon_trich_dong(ln, ax), note)]
    return []


def _tao_co_lech(cap: dict, kieu: str, quote: str, note: str, by: str, texts: dict[str, str]) -> dict | None:
    """Kiểm câu trích trong đúng tệp của `anh_xa.source.file`; qua được thì dựng cờ `lech_cau_truc`."""
    ax_file = cap["ax_file"]
    text = texts.get(ax_file, "")
    line = sources.locate(text, quote) if text and quote else None
    if not line:
        return None
    return {
        "item": cap["muc"],
        "loai": "lech_cau_truc",
        "kieu": kieu if kieu in _KIEU_LECH else "khac",
        "qua": cap["id"],
        "note": note.strip(),
        "by": by,
        "source": {"file": ax_file, "line": line, "quote": " ".join(quote.split()), "sha256": cap["ax_sha"]},
        "source_ct": {"file": cap["ct_file"], "line": cap["ct_line"], "quote": cap["dong_ct"], "sha256": cap["ct_sha"]},
    }


def ra_soat_lech_cau_truc(domain: str, *, runner: Callable[[str], str] | None = None, dung_llm: bool = True,
                          lo: int = 40, progress: Callable[[str], None] = lambda s: None) -> dict:
    """Rà chỗ tài liệu và database nói khác nhau qua các mục `anh_xa` cấp cột: lớp luật trước, lớp model sau."""
    if lo <= 0:
        raise ValueError("Kích thước lô phải dương.")
    doc = store.load(domain)
    ct = van_ban_cau_truc(domain)
    if not ct:
        return {"cap": 0, "luat": 0, "llm": 0, "co_moi": 0, "bi_loai": 0}
    theo_ma = {i["id"]: i for i in doc["items"]}
    vt = doc_viet_tat(domain)
    bc_cache: dict[str, tuple[str, list[str]] | None] = {}
    texts: dict[str, str] = {}
    shas: dict[str, str] = {}

    caps: list[dict] = []
    for ax in doc["items"]:
        if ax.get("kind") != "anh_xa" or ax.get("status") == "da_bo":
            continue
        cot = str(ax.get("cot") or "")
        muc = str(ax.get("muc") or "")
        if "." not in cot or not muc:
            continue
        ct_file_uu_tien = str((ax.get("source_ct") or {}).get("file") or "")
        thu_tu_ct = ([ct_file_uu_tien] if ct_file_uu_tien in ct else []) + [f for f in ct if f != ct_file_uu_tien]
        tim_ct = None
        for f_ct in thu_tu_ct:
            d = dong_cua_cot(ct[f_ct], cot)
            if d:
                tim_ct = (f_ct, d[0], d[1], sources.ma_bam(ct[f_ct]))
                break
        if not tim_ct:
            continue
        ax_file = str((ax.get("source") or {}).get("file") or "")
        if ax_file and ax_file not in texts:
            try:
                texts[ax_file] = sources.text_of(domain, ax_file)
                shas[ax_file] = sources.ma_bam(texts[ax_file])
            except OSError:
                texts[ax_file] = ""
                shas[ax_file] = ""
        muc_item = theo_ma.get(muc)
        doan = _doan_tai_lieu_cap(domain, ax, muc_item, bc_cache)
        caps.append({
            "id": ax["id"],
            "ax": ax,
            "muc": muc,
            "muc_item": muc_item,
            "cot": cot,
            "ax_file": ax_file,
            "ax_sha": shas.get(ax_file, ""),
            "ct_file": tim_ct[0],
            "ct_line": tim_ct[1],
            "dong_ct": tim_ct[2],
            "ct_sha": tim_ct[3],
            "doan": doan,
        })

    if not caps:
        return {"cap": 0, "luat": 0, "llm": 0, "co_moi": 0, "bi_loai": 0}

    progress("Rà lệch cấu trúc: đối chiếu theo luật")
    co_luat: list[dict] = []
    bi_loai = 0
    da_bat_luat: set[str] = set()
    for cap in caps:
        phat_hien = (
            _luat_bat_buoc(cap["doan"], cap["dong_ct"], cap["ax"], cap["muc_item"], cap["cot"], vt)
            + _luat_dinh_dang(cap["doan"], cap["dong_ct"], cap["ax"], cap["muc_item"], cap["cot"], vt)
        )
        for kieu, quote, note in phat_hien:
            co = _tao_co_lech(cap, kieu, quote, note, "luat", texts)
            if co is None:
                bi_loai += 1
            else:
                co_luat.append(co)
                da_bat_luat.add(cap["id"])

    co_llm: list[dict] = []
    if dung_llm:
        gui_llm = [
            cap for cap in caps
            if ", giá trị: " in cap["dong_ct"].split(" — ", 1)[0] or cap["id"] not in da_bat_luat
        ]
        if gui_llm:
            runner = runner or _mac_dinh()
            ten_model = models.ten_hien_tai()
            theo_ax = {cap["id"]: cap for cap in gui_llm}
            lots = [gui_llm[i:i + lo] for i in range(0, len(gui_llm), lo)]
            for n, lot in enumerate(lots, 1):
                progress(f"Rà lệch cấu trúc (LLM): lô {n}/{len(lots)}")
                du_lieu = [{"anh_xa": c["id"], "doan_tai_lieu": c["doan"], "dong_cau_truc": c["dong_ct"]} for c in lot]
                tra_loi = runner(PROMPT_LECH.format(caps=json.dumps(du_lieu, ensure_ascii=False, indent=1)))
                try:
                    data = _json(tra_loi)
                except ValueError:
                    continue
                ds = data.get("lech") if isinstance(data, dict) else None
                if not isinstance(ds, list):
                    continue
                for r in ds:
                    if not isinstance(r, dict):
                        continue
                    ax_id = str(r.get("anh_xa") or "").strip()
                    cap = theo_ax.get(ax_id)
                    if cap is None:
                        bi_loai += 1
                        continue
                    kieu = str(r.get("loai") or "khac").strip()
                    quote = str(r.get("quote") or "").strip()
                    note = str(r.get("note") or "").strip()
                    co = _tao_co_lech(cap, kieu, quote, note, ten_model, texts)
                    if co is None:
                        bi_loai += 1
                    else:
                        co_llm.append(co)

    tat_ca = co_luat + co_llm
    co_moi = store.add_flags(domain, tat_ca)["added"] if tat_ca else 0
    return {"cap": len(caps), "luat": len(co_luat), "llm": len(co_llm), "co_moi": co_moi, "bi_loai": bi_loai}


def verify_mau_thuan(domain: str, raw: list[dict], names: list[str],
                     nguon_da_co: dict[str, dict]) -> tuple[list[dict], list[dict]]:
    """Giữ cờ mâu thuẫn trỏ tới mục đã có và có câu trích thật; trả (giữ, loại kèm lý do). Cùng phép tìm câu trích với
    `verify`: cờ không có câu trích trong tài liệu thì bị loại như một mục bịa. `nguon_da_co` là nguồn của từng mục đã
    có (kể cả mục đã bỏ): cờ trích lại chính câu mà mục đang trích thì không phải chỗ nói khác, bị loại."""
    texts: dict[str, str] = {}
    for n in names:
        if not n or n in texts:
            continue
        try:
            texts[n] = sources.text_of(domain, n)
        except OSError:
            continue  # tài liệu đã bị gỡ: bỏ qua, không tìm câu trích trong tệp đó
    kept, rejected = [], []
    for r in raw:
        iid = _clean_id(r.get("id") or "")
        quote = str(r.get("quote") or "").strip()
        file = str(r.get("file") or "").strip()
        line = None
        if iid not in nguon_da_co:
            why = "cờ mâu thuẫn trỏ tới mục không có"
        else:
            cands = [file] if file in texts else list(texts)
            for f in cands:
                line = sources.locate(texts[f], quote)
                if line:
                    file = f
                    break
            why = None if line else "cờ mâu thuẫn: câu trích không có trong tài liệu"
            goc = nguon_da_co[iid]
            if line and goc.get("file") == file and sources.trung_trich(goc.get("quote") or "", quote):
                why = "cờ mâu thuẫn trùng chính câu trích của mục"
        if why:
            rejected.append({"id": iid, "name": "", "reason": why, "quote": quote[:200]})
            continue
        kept.append({"item": iid, "note": str(r.get("note") or "").strip(),
                     "source": {"file": file, "line": line, "quote": " ".join(quote.split()),
                                "sha256": sources.ma_bam(texts[file])},
                     "by": models.ten_hien_tai()})
    return kept, rejected


def _co_ke_thua(doc: dict) -> list[dict]:
    """Mục mà câu trích chính là một chỗ đã bị báo nói khác mục X: mục đó cũng trái với X, nên nhận một cờ trỏ về câu
    trích của X. Không có bước này, model đưa chỗ nói khác vào thành một mục riêng ở mức "chắc" và mục đó được duyệt mà
    không ai phải ghi căn cứ. Xét mọi mục của bộ, nên mục có trước cờ hay có sau cờ đều được gắn; `add_flags` bỏ qua cờ
    đã có, kể cả cờ đã xử lý."""
    theo_ma = {i["id"]: i for i in doc["items"]}
    out = []
    for it in doc["items"]:
        if it.get("status") == "da_bo":
            continue
        src_it = it.get("source") or {}
        if not src_it.get("file") or not src_it.get("quote"):
            continue
        for f in doc.get("flags", []):
            goc = theo_ma.get(f["item"])
            src_f = f.get("source") or {}
            src_goc = (goc or {}).get("source") or {}
            # Cờ kế thừa không sinh tiếp cờ kế thừa: nếu không, một câu được nhiều mục trích sẽ kéo cờ đi thành chuỗi.
            if (f.get("ke_thua") or f.get("loai") or goc is None or f["item"] == it["id"]
                    or not src_goc.get("quote") or src_f.get("file") != src_it.get("file")
                    or not sources.trung_trich(src_f.get("quote") or "", src_it["quote"])):
                continue
            out.append({"item": it["id"], "source": dict(src_goc), "by": f.get("by", "may"), "ke_thua": True,
                        "note": f"Câu trích của mục này đã được báo là nói khác mục «{goc['name']}» ({goc['id']})."})
    return out


def _ghim(domain: str, names: list[str]) -> dict[str, str]:
    return {n: sources.ghim(domain, n) for n in names}


def _tu(van_ban: str) -> set[str]:
    return {t for t in query.chuan_hoa(van_ban).split() if len(t) >= 2}


def chon_muc_da_co(van_ban: str, known: dict[str, tuple[str, str]], da_bo: dict[str, str],
                   toi_da: int = MUC_DA_CO_TOI_DA) -> list[str]:
    """Chọn tối đa `toi_da` mã mục đã có (kể cả mục đã bỏ) liên quan nhất tới `van_ban`.

    Điểm = số từ (sau `query.chuan_hoa`, bỏ từ < 2 ký tự) của tên (×3) cộng số từ của định nghĩa có mặt trong
    `van_ban`. Hoà điểm giữ thứ tự lưu; tổng mục ≤ `toi_da` thì trả hết theo thứ tự lưu.
    """
    if toi_da <= 0:
        return []
    tat_ca = [(k, ten, dn) for k, (ten, dn) in known.items()]
    tat_ca += [(k, ten, "") for k, ten in da_bo.items() if k not in known]
    if len(tat_ca) <= toi_da:
        return [k for k, _, _ in tat_ca]
    tu_vb = _tu(van_ban)

    def _diem(muc: tuple[str, str, str]) -> int:
        _, ten, dn = muc
        return len(_tu(ten) & tu_vb) * 3 + len(_tu(dn) & tu_vb)

    # `sort` của Python ổn định nên các mục hoà điểm giữ nguyên thứ tự lưu.
    tat_ca.sort(key=lambda m: -_diem(m))
    return [k for k, _, _ in tat_ca[:toi_da]]


def propose(domain: str, names: list[str] | None = None, *, runner: Callable[[str], str] | None = None,
            max_items: int = 60, progress: Callable[[str], None] = lambda s: None,
            toi_da_da_co: int = MUC_DA_CO_TOI_DA, khoi: list[tuple[str, bool]] | None = None,
            thay_the: set[str] | frozenset[str] = frozenset()) -> dict:
    """Đọc tài liệu, đề xuất, kiểm câu trích, thêm vào hàng chờ duyệt.

    `khoi`: các khối đã dựng sẵn (cập nhật theo vùng đổi) thay cho chia cả tài liệu. `thay_the`: mã mục bị mở lại vì
    tài liệu đổi; model được nhờ đề xuất lại chúng theo bản mới, giữ mã, và bản mới thay chữ của mục cũ."""
    runner = runner or _mac_dinh()
    names = names or [s["name"] for s in sources.listing(domain)]
    if not names:
        raise ValueError("Chưa có tài liệu nào.")
    doc = store.load(domain)
    known = {i["id"]: (i["name"], i.get("definition") or "") for i in doc["items"]
             if i.get("status") != "da_bo" and i["id"] not in thay_the}
    lam_lai = {i["id"]: (i["name"], i.get("definition") or "") for i in doc["items"] if i["id"] in thay_the}
    con_thay = set(thay_the)  # mục đã được đề xuất lại ở một khối thì khối sau không nhờ lại, không thay lần nữa
    da_bo = {i["id"]: i["name"] for i in doc["items"] if i.get("status") == "da_bo"}
    nguon = {i["id"]: i.get("source") or {} for i in doc["items"]}
    blocks = khoi if khoi is not None else chunks(domain, names)
    ban = _ghim(domain, names)  # giữ bản chữ của lượt này để câu trích còn kiểm lại được sau khi tài liệu đổi
    total_added = total_skipped = total_flags = muc_da_co_dua_vao = total_thay = 0
    rejected: list[dict] = []
    for n, (block, la_cau_truc) in enumerate(blocks, 1):
        progress(f"Đang đọc phần {n}/{len(blocks)}")
        known_txt = ""
        if known or da_bo:
            # Mục đã bỏ chỉ nêu mã và tên (để model không đề xuất lại); mục còn dùng nêu thêm định nghĩa để model
            # thấy được khi tài liệu nói khác.
            chon = chon_muc_da_co(block, known, da_bo, toi_da=toi_da_da_co)
            muc_da_co_dua_vao = max(muc_da_co_dua_vao, len(chon))
            if chon:
                ds = [
                    (f"{k} ({known[k][0]})" + (f": {known[k][1][:DINH_NGHIA_DA_CO]}" if known[k][1] else ""))
                    if k in known else f"{k} ({da_bo[k]})"
                    for k in chon
                ]
                known_txt = ("Các mục ĐÃ CÓ (không đề xuất lại; dùng đúng id này khi làm quan hệ): "
                             + "; ".join(ds) + "\n")
                known_txt += HUONG_DAN_MAU_THUAN.format()
        if lam_lai:
            known_txt += ("Các mục CẦN ĐỀ XUẤT LẠI theo bản tài liệu mới (câu trích cũ không còn): nếu phần tài liệu dưới "
                          "đây vẫn nói về điều đó, đề xuất lại với ĐÚNG mã này, định nghĩa và câu trích theo bản mới: "
                          + "; ".join(f"{k} ({t})" + (f": {d[:DINH_NGHIA_DA_CO]}" if d else "")
                                      for k, (t, d) in lam_lai.items()) + "\n")
        huong_dan = HUONG_DAN_CAU_TRUC if la_cau_truc else ""
        text = runner(PROMPT.format(max_items=max_items, huong_dan=huong_dan, known=known_txt, docs=block))
        raw = parse(text)
        kept, rej = verify(domain, raw, names, set(known) | set(da_bo) | set(lam_lai))
        res = store.add_items(domain, kept, thay_the=con_thay)
        total_thay += res.get("thay", 0)
        total_added += res["added"]
        total_skipped += res["skipped"]
        rejected += rej
        if nguon:
            co, rej_co = verify_mau_thuan(domain, parse_mau_thuan(text), names, nguon)
            total_flags += store.add_flags(domain, co)["added"]
            rejected += rej_co
        total_flags += store.add_flags(domain, _co_ke_thua(store.load(domain)))["added"]
        # Chỉ mục thật sự mới: mục model đề xuất lại dưới mã đã có đã bị bỏ qua, nguồn và chữ của mục cũ giữ nguyên.
        moi = [i for i in kept if i["id"] not in nguon]
        known.update({i["id"]: (i["name"], i["definition"]) for i in moi})
        nguon.update({i["id"]: i["source"] for i in moi})
        for i in kept:
            if i["id"] in con_thay:
                con_thay.discard(i["id"])
                lam_lai.pop(i["id"], None)
                known[i["id"]] = (i["name"], i.get("definition") or "")
                nguon[i["id"]] = i["source"]
    if khoi is None:
        store.ghi_ban_da_doc(domain, ban)
    return {"added": total_added, "skipped": total_skipped, "rejected": rejected, "parts": len(blocks),
            "flags": total_flags, "muc_da_co_dua_vao": muc_da_co_dua_vao, "thay": total_thay}


PROMPT_CHAM = """Bạn kiểm lại các mục ontology do một model khác đề xuất từ tài liệu dưới đây. Mỗi mục có tên, định nghĩa và một câu trích
đã được xác nhận là có trong tài liệu. Việc của bạn: câu trích và tài liệu có thật sự nói điều mà tên và định nghĩa nêu không.

Đánh "ok": false khi: định nghĩa nêu điều tài liệu không nói hoặc nói ngược lại (sai con số, thời hạn, người làm, điều
kiện); hoặc câu trích không liên quan tới mục. Đánh "ok": true khi định nghĩa chỉ diễn đạt lại hay tóm gọn đúng ý tài liệu.
Không chắc thì đánh true và ghi điều cần xem vào "reason".

Trả về DUY NHẤT một JSON hợp lệ dạng {{"verdicts": [{{"id": mã mục, "ok": true hoặc false, "reason": lý do ngắn, hoặc ""}}]}},
mỗi mục một phần tử, không markdown, không giải thích.

CÁC MỤC CẦN KIỂM:
{items}

{docs}"""
CHAM_MOI_LOT = 20
CHAM_CA_TEP = 20_000  # tài liệu ngắn hơn ngưỡng này đưa cả tệp cho máy chấm; dài hơn thì chỉ đưa vùng quanh câu trích
CHAM_QUANH = 30       # số dòng mỗi phía quanh câu trích


def _ngu_canh(text: str, dong: list[int]) -> str:
    if len(text) <= CHAM_CA_TEP:
        return text
    lines = text.splitlines()
    giu: set[int] = set()
    for d in dong:
        giu.update(range(max(0, d - 1 - CHAM_QUANH), min(len(lines), d + CHAM_QUANH)))
    out, truoc = [], None
    for i in sorted(giu):
        if truoc is not None and i != truoc + 1:
            out.append("[...]")
        out.append(lines[i])
        truoc = i
    return "\n".join(out)


def cham(domain: str, ids: list[str] | None = None, *, runner: Callable[[str], str] | None = None,
         progress: Callable[[str], None] = lambda s: None) -> dict:
    """Máy chấm (tuỳ chọn): một model đọc lại các mục chờ duyệt và đánh dấu mục đáng nghi cho người duyệt.

    Không loại mục, không đổi trạng thái: phép so khớp chuỗi vẫn là cổng duy nhất, người vẫn là người quyết định. Bước
    này bắt loại lỗi mà so khớp chuỗi không thấy, là câu trích có thật nhưng định nghĩa sai."""
    runner = runner or (run_claude if run_claude is not models.chay_claude_cli else models.chon_cham())
    doc = store.load(domain)
    can = [i for i in doc["items"] if i.get("status", "de_xuat") == "de_xuat"
           and (i["id"] in ids if ids is not None else i["id"] not in doc.get("cham", {}))]
    can.sort(key=lambda i: ((i.get("source") or {}).get("file") or "", (i.get("source") or {}).get("line") or 0))
    ten = models.ten_cham()
    ket_qua: dict[str, dict] = {}
    lots = [can[i:i + CHAM_MOI_LOT] for i in range(0, len(can), CHAM_MOI_LOT)]
    for n, lot in enumerate(lots, 1):
        progress(f"Máy chấm: phần {n}/{len(lots)}")
        theo_tep: dict[str, list[int]] = {}
        for i in lot:
            src = i.get("source") or {}
            theo_tep.setdefault(src.get("file") or "", []).append(src.get("line") or 1)
        docs = []
        for f, dong in theo_tep.items():
            try:
                docs.append(f"=== TÀI LIỆU: {f} ===\n" + _ngu_canh(sources.text_of(domain, f), dong))
            except OSError:
                continue  # tài liệu đã bị xoá: máy chấm không có gì để so
        muc = [{"id": i["id"], "kind": i["kind"], "name": i["name"], "definition": i.get("definition", ""),
                "file": (i.get("source") or {}).get("file"), "quote": (i.get("source") or {}).get("quote")} for i in lot]
        tra_loi = runner(PROMPT_CHAM.format(items=json.dumps(muc, ensure_ascii=False, indent=1),
                                            docs="\n\n".join(docs)))
        try:
            data = _json(tra_loi)
        except ValueError:
            continue  # lô này model trả hỏng: bỏ lô, giữ kết quả các lô khác
        verdicts = data.get("verdicts") if isinstance(data, dict) else None
        co = {i["id"] for i in lot}
        da_doc = {i["id"]: store.chu_cua(i) for i in lot}
        lo: dict[str, dict] = {}
        for v in verdicts if isinstance(verdicts, list) else []:
            if isinstance(v, dict) and v.get("id") in co and isinstance(v.get("ok"), bool):
                lo[v["id"]] = {"nghi_ngo": not v["ok"], "ly_do": str(v.get("reason") or "").strip()[:300], "by": ten}
        # Ghi từng lô, để lô sau hỏng không làm mất lô trước; mục bị sửa trong lúc chờ model thì không ghi.
        store.set_cham(domain, lo, da_doc)
        ket_qua.update(lo)
    return {"da_cham": len(ket_qua), "nghi_ngo": sum(1 for v in ket_qua.values() if v["nghi_ngo"]),
            "khong_tra_loi": len(can) - len(ket_qua)}


def kiem_lai(domain: str) -> list[dict]:
    """Các mục (chưa bỏ) mà nguồn không còn như lúc đề xuất: tài liệu đã xoá, câu trích không còn trong bản hiện tại,
    hoặc câu trích đã chuyển dòng. Mục có mã băm trùng bản hiện tại thì khỏi tìm lại."""
    doc = store.load(domain)
    bam: dict[str, str | None] = {}
    chu: dict[str, str] = {}
    out = []
    for it, truong in cac_can_cu(doc["items"]):
        src = it[truong]
        f = src.get("file") or ""
        them = {"truong": truong} if truong != "source" else {}
        if f not in bam:
            bam[f] = sources.ma_bam_hien_tai(domain, f) if f else None
        if bam[f] is not None and src.get("sha256") == bam[f]:
            continue
        if any(c["item"] == it["id"] and c.get("loai") == "tai_lieu_doi" and c["source"].get("sha256") == bam[f]
               and c["source"].get("file") == f
               for c in doc.get("flags", [])):
            continue  # đã cập nhật theo bản này: cờ còn chờ người, hoặc người đã quyết giữ mục
        con_ghim = sources.ban_ghim(domain, src.get("sha256") or "") is not None
        if bam[f] is None:
            out.append({"id": it["id"], "tinh_trang": "tai_lieu_da_xoa", "file": f, "con_ban_ghim": con_ghim, **them})
            continue
        if f not in chu:
            chu[f] = sources.text_of(domain, f)
        line = _dong_moi(it, truong, chu[f])
        if line is None:
            out.append({"id": it["id"], "tinh_trang": "mat_cau_trich", "file": f, "con_ban_ghim": con_ghim, **them})
        elif line != src.get("line"):
            out.append({"id": it["id"], "tinh_trang": "doi_dong", "file": f, "dong_moi": line, "con_ban_ghim": con_ghim,
                        **them})
    return out


def cac_can_cu(items: list[dict]) -> list[tuple[dict, str]]:
    """Các căn cứ của mục chưa bỏ: (mục, "source") với mọi mục có nguồn, thêm (mục, "source_ct") với ánh xạ."""
    out = []
    for it in items:
        if it.get("status") == "da_bo":
            continue
        for truong in ("source", "source_ct"):
            if isinstance(it.get(truong), dict) and (truong == "source" or it.get("kind") == "anh_xa"):
                out.append((it, truong))
    return out


def _dong_moi(it: dict, truong: str, text: str) -> int | None:
    """Dòng của căn cứ trong bản hiện tại (không biết bản cũ). Dòng cấu trúc của ánh xạ: lấy lại theo `cot` và phải
    giống hệt dòng đã trích (cột đổi kiểu, đổi giá trị cho phép, bị xoá: đều là mất căn cứ)."""
    if truong == "source_ct":
        d = dong_cua_cot(text, it.get("cot") or "")
        return d[0] if d and d[1] == it[truong].get("quote") else None
    return sources.locate(text, it[truong].get("quote") or "")


RA_SOAT_MOI_LO = 40
PROMPT_RA_SOAT = """Bạn là kỹ sư tri thức. Rà soát các mục ontology dưới đây để tìm những cặp mục NÓI TRÁI NHAU (khác con số, thời hạn, điều
kiện, người làm, hoặc quy tắc không thể cùng đúng).

Tìm mâu thuẫn ở cả hai phạm vi:
1. Giữa các mục TRONG LÔ với nhau.
2. Giữa một mục TRONG LÔ với một mục trong DANH SÁCH THAM CHIẾU (nếu có).

Chỉ báo khi hai mục thật sự trái nhau, không thể cùng đúng; một mục chỉ nói chi tiết hơn hoặc bổ sung mà không mâu thuẫn thì
không báo. Mỗi cặp mâu thuẫn chỉ cần báo một chiều.

Trả về DUY NHẤT một JSON hợp lệ dạng {{"conflicts": [{{"id": mã mục bị nói khác, "file": tên tệp của mục trong lô nói trái lại,
"quote": câu trích NGUYÊN VĂN chép đúng từng ký tự từ trường "quote" của mục trong lô nói trái lại, "note": khác nhau ở điểm
nào}}]}}, không markdown, không giải thích. Không thấy mâu thuẫn thì trả {{"conflicts": []}}.

CÁC MỤC TRONG LÔ:
{items}
{tham_chieu}"""


def ra_soat_mau_thuan(domain: str, *, runner: Callable[[str], str] | None = None, lo: int = RA_SOAT_MOI_LO,
                      progress: Callable[[str], None] = lambda s: None,
                      toi_da_da_co: int = MUC_DA_CO_TOI_DA) -> dict:
    """Rà mâu thuẫn trên toàn bộ các mục chưa bỏ của bộ, chia theo lô `lo`."""
    if lo <= 0:
        raise ValueError("Kích thước lô phải dương.")
    doc = store.load(domain)
    muc = [i for i in doc["items"] if i.get("status") != "da_bo"]
    if not muc:
        return {"lo": 0, "co_moi": 0, "co_ke_thua": 0, "bi_loai": 0}
    runner = runner or _mac_dinh()
    nguon_da_co = {i["id"]: i.get("source") or {} for i in muc}
    theo_ma = {i["id"]: i for i in muc}
    names = [n for n in dict.fromkeys(
        [s["name"] for s in sources.listing(domain)]
        + [(i.get("source") or {}).get("file") or "" for i in muc]
    ) if n]
    lots = [muc[i:i + lo] for i in range(0, len(muc), lo)]
    co_moi = bi_loai = 0
    for n, lot in enumerate(lots, 1):
        progress(f"Rà mâu thuẫn: lô {n}/{len(lots)}")
        ma_trong_lo = {i["id"] for i in lot}
        ngoai_lo = {i["id"]: (i["name"], i.get("definition") or "") for i in muc if i["id"] not in ma_trong_lo}
        van_ban_lo = "\n".join(
            f"{i.get('name') or ''} {i.get('definition') or ''} {(i.get('source') or {}).get('quote') or ''}"
            for i in lot
        )
        chon = chon_muc_da_co(van_ban_lo, ngoai_lo, {}, toi_da=toi_da_da_co)
        tham_chieu = ""
        if chon:
            ds = []
            for k in chon:
                ten, dn = ngoai_lo[k]
                mo_ta = dn or ((theo_ma[k].get("source") or {}).get("quote") or "")
                ds.append(f"- {k} ({ten})" + (f": {mo_ta[:DINH_NGHIA_DA_CO]}" if mo_ta else ""))
            tham_chieu = "\nDANH SÁCH THAM CHIẾU (các mục ngoài lô):\n" + "\n".join(ds)
        muc_lo = [{"id": i["id"], "name": i["name"], "definition": i.get("definition") or "",
                   "file": (i.get("source") or {}).get("file") or "",
                   "quote": (i.get("source") or {}).get("quote") or ""} for i in lot]
        tra_loi = runner(PROMPT_RA_SOAT.format(items=json.dumps(muc_lo, ensure_ascii=False, indent=1),
                                               tham_chieu=tham_chieu))
        co, rej_co = verify_mau_thuan(domain, parse_mau_thuan(tra_loi), names, nguon_da_co)
        for c in co:
            c["by"] = "ra-soat"
        co_moi += store.add_flags(domain, co)["added"]
        bi_loai += len(rej_co)
    co_ke_thua = store.add_flags(domain, _co_ke_thua(store.load(domain)))["added"]
    return {"lo": len(lots), "co_moi": co_moi, "co_ke_thua": co_ke_thua, "bi_loai": bi_loai}


def vung_doi(cu: str, moi: str, *, le: int = 3) -> list[tuple[int, int]]:
    """Các khoảng dòng (tính từ 1, nửa mở) trong `moi` bị thêm hoặc sửa so với `cu`, mở rộng `le` dòng hai phía và gộp
    khoảng chồng nhau. Chỗ bị xoá thành khoảng rỗng tại vị trí xoá rồi mở rộng, để model thấy ngữ cảnh quanh chỗ đó."""
    a, b = cu.splitlines(), moi.splitlines()
    n = len(b)
    ra: list[list[int]] = []
    for tag, _, _, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if tag == "equal":
            continue
        tu, den = max(1, j1 + 1 - le), min(n + 1, j2 + 1 + le)
        if tu >= den:
            continue
        if ra and tu <= ra[-1][1]:
            ra[-1][1] = max(ra[-1][1], den)
        else:
            ra.append([tu, den])
    return [(x, y) for x, y in ra]


def _ban_cu(domain: str, name: str, nguon: list[dict], sha_moi: str | None) -> str | None:
    """Bản chữ cũ để so vùng đổi: bản máy đọc xong gần nhất (ghi lúc đề xuất hay cập nhật), nếu khác bản hiện tại và
    còn ghim. Dữ liệu cũ chưa ghi thì lấy bản ghim muộn nhất trong các bản mà các căn cứ (`nguon`: source hay source_ct
    trỏ vào tài liệu này) đang trích. Mọi căn cứ đã ở bản hiện tại và máy cũng đã đọc bản này: trả chính bản hiện tại
    (không có vùng đổi), thay vì None (None nghĩa là không biết bản cũ, cả tài liệu sẽ được đọc lại)."""
    da_doc = (store.load(domain).get("ban_da_doc") or {}).get(name)
    if da_doc and da_doc != sha_moi:
        ban = sources.ban_ghim(domain, da_doc)
        if ban is not None:
            return ban
    cac_sha = {s.get("sha256") for s in nguon} - {None, sha_moi}
    if not cac_sha and sha_moi is not None and da_doc in (None, sha_moi) and nguon:
        return sources.text_of(domain, name)
    ung_vien = []
    for sha in cac_sha:
        f = sources._dir(domain) / "ghim" / f"{sha}.txt"
        if f.exists():
            ung_vien.append((f.stat().st_mtime_ns, sha))
    return sources.ban_ghim(domain, max(ung_vien)[1]) if ung_vien else None


def _tim_lai(cu: str | None, moi: str, quote: str, dong_cu) -> int | None:
    """Dòng của câu trích trong bản mới, theo đúng chỗ của nó trong bản cũ: câu nằm ở đoạn không đổi thì lấy dòng tương
    ứng; nằm ở đoạn bị sửa thì chỉ tìm trong đoạn mới thay vào. Câu lặp ở chỗ khác trong tài liệu không làm mục giữ
    nhầm căn cứ. Không có bản cũ hay dòng cũ thì tìm trên cả bản mới như trước."""
    if cu is None or not isinstance(dong_cu, int) or isinstance(dong_cu, bool) or dong_cu < 1:
        return sources.locate(moi, quote)
    a, b = cu.splitlines(), moi.splitlines()
    i = dong_cu - 1
    if i >= len(a):
        return sources.locate(moi, quote)
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if not i1 <= i < i2:
            continue
        if tag == "equal":
            tu = j1 + (i - i1)
            den = min(len(b), tu + quote.count("\n") + 3)
        else:
            tu, den = j1, j2
        if tu >= den:
            return None
        d = sources.locate("\n".join(b[tu:den]), quote)
        if d is None:
            return None
        return tu + d if tag != "equal" or d == 1 else None
    return sources.locate(moi, quote)


def _them_tieu_de_bang(dong: list[str], a: int) -> str:
    """Tài liệu cấu trúc: dòng `BẢNG ...` gần nhất phía trên vùng đổi, để model biết các cột trong vùng thuộc bảng nào."""
    for k in range(a - 2, -1, -1):
        if dong[k].startswith("BẢNG "):
            return f"(dòng {k + 1})\n{dong[k]}\n"
    return ""


def cap_nhat(domain: str, name: str, *, runner: Callable[[str], str] | None = None,
             progress: Callable[[str], None] = lambda s: None) -> dict:
    """Tài liệu `name` đã được tải lại (hoặc bị gỡ): đối chiếu mục đang trích nó với bản mới.

    - Tài liệu đã gỡ: mọi mục của nó nhận cờ "tài liệu đổi" và về hàng chờ duyệt; không gọi model.
    - Câu trích không còn ở đúng chỗ của nó trong bản mới: cờ "tài liệu đổi", mục về hàng chờ duyệt (duyệt lại phải ghi
      căn cứ). Mục đã có cờ này cho đúng bản mới (người đã xử lý) thì để yên.
    - Câu trích còn: chỉ cập nhật dòng và mã băm, sau khi model đọc xong vùng đổi (model lỗi thì chạy lại được).
    - Chỉ các vùng đổi được gửi cho model để đề xuất mục mới; mục mất câu trích được nhờ đề xuất lại, giữ mã.
    """
    ten = {name, sources.safe_name(name)}
    doc = store.load(domain)
    # Mỗi phần tử là (mục, trường căn cứ trỏ vào tài liệu này): "source", hoặc "source_ct" với ánh xạ khi tài liệu là
    # tài liệu cấu trúc dữ liệu.
    can_cu = [(i, t) for i, t in cac_can_cu(doc["items"]) if i[t].get("file") in ten]
    if not can_cu:
        raise ValueError(f"Chưa có mục nào lấy từ tài liệu {name}.")
    name = can_cu[0][0][can_cu[0][1]]["file"]
    muc = [i for i, _ in can_cu]
    kq = {"vung": 0, "dong_doi": 0, "muc_mat_trich": 0, "muc_doi_dong": 0, "mo_lai": 0, "added": 0, "thay": 0,
          "flags": 0, "lam_moi_anh_xa": 0}
    sha_moi = sources.ma_bam_hien_tai(domain, name)

    def co(it: dict, truong: str, note: str) -> dict:
        return {"item": it["id"], "loai": "tai_lieu_doi", "note": note, "by": "cap-nhat",
                "source": {"file": name, "line": None, "quote": it[truong].get("quote") or "", "sha256": sha_moi}}

    if sha_moi is None:
        r = store.danh_dau_tai_lieu_doi(domain, [co(i, t, "Tài liệu đã xoá.") for i, t in can_cu],
                                        ly_do="Tài liệu nguồn đã bị gỡ.")
        kq["flags"], kq["mo_lai"], kq["muc_mat_trich"] = r["added"], r["mo_lai"], len(can_cu)
        return kq

    progress("Đang đối chiếu câu trích với bản mới")
    moi = sources.text_of(domain, name)
    cu = _ban_cu(domain, name, [i[t] for i, t in can_cu], sha_moi)
    ban_cua: dict[str, str | None] = {}
    mat: list[tuple[dict, str]] = []
    doi_dong: dict[str, dict[str, tuple[int, str]]] = {"source": {}, "source_ct": {}}
    for it, truong in can_cu:
        src = it[truong]
        sha = src.get("sha256")
        if sha == sha_moi:
            continue
        if truong == "source_ct":
            dong = _dong_moi(it, truong, moi)  # tên cột là duy nhất: lấy lại theo cot, không cần bản cũ
        else:
            if sha not in ban_cua:
                ban_cua[sha] = sources.ban_ghim(domain, sha or "")
            dong = _tim_lai(ban_cua[sha], moi, src.get("quote") or "", src.get("line"))
        if dong is None:
            mat.append((it, truong))
        else:
            doi_dong[truong][it["id"]] = (dong, sha_moi)
    r = store.danh_dau_tai_lieu_doi(domain, [co(i, t, "Câu trích không còn trong tài liệu.") for i, t in mat],
                                    ly_do="Tài liệu đổi, câu trích không còn.")
    kq["flags"], kq["mo_lai"], kq["muc_mat_trich"] = r["added"], r["mo_lai"], len(mat)
    kq["muc_doi_dong"] = sum(1 for i, t in can_cu if i["id"] in doi_dong[t] and doi_dong[t][i["id"]][0] != i[t].get("line"))
    # Nhờ đề xuất lại: mục mất câu trích còn cờ "tài liệu đổi" mở cho bản này (mới gắn, hoặc gắn lần trước mà người
    # chưa xử lý). Mục người đã quyết giữ thì không. Ánh xạ không qua `propose` (prompt mục thường không hiểu nó): làm
    # mới bằng `them_anh_xa` sau khi các mục nghiệp vụ đã được đề xuất lại.
    doc = store.load(domain)
    can_lai = {f["item"] for f in doc.get("flags", []) if f.get("status") == "mo" and f.get("loai") == "tai_lieu_doi"
               and f["source"].get("sha256") == sha_moi}
    thay_the = {i["id"] for i, _ in mat if i["id"] in can_lai and i.get("kind") != "anh_xa"}
    ax_lai = {i["id"] for i, _ in mat if i["id"] in can_lai and i.get("kind") == "anh_xa"}

    dong_moi = moi.splitlines()
    vung = vung_doi(cu, moi) if cu is not None else ([(1, len(dong_moi) + 1)] if dong_moi else [])
    kq["vung"] = len(vung)
    kq["dong_doi"] = sum(b - a for a, b in vung)
    if vung:
        la_cau_truc = any(s.get("cau_truc") for s in sources.listing(domain) if s["name"] == name)
        khoi: list[tuple[str, bool]] = []
        cur = ""
        for a, b in vung:
            dau = _them_tieu_de_bang(dong_moi, a) if la_cau_truc else ""
            doan = dau + f"(dòng {a}–{b - 1})\n" + "\n".join(dong_moi[a - 1:b - 1])
            if cur and len(cur) + len(doan) > CHUNK_CHARS:
                khoi.append((f"=== TÀI LIỆU: {name} ===\n" + cur, la_cau_truc))
                cur = ""
            cur = (cur + "\n...\n" + doan) if cur else doan
        if cur:
            khoi.append((f"=== TÀI LIỆU: {name} ===\n" + cur, la_cau_truc))
        res = propose(domain, [name], runner=runner, progress=progress, khoi=khoi, thay_the=thay_the)
        kq["added"], kq["thay"] = res["added"], res["thay"]
        kq["flags"] += res["flags"]
        kq["rejected"] = res["rejected"]
    if ax_lai:
        kq["lam_moi_anh_xa"] = _lam_moi_anh_xa(domain, ax_lai)
    for truong, d in doi_dong.items():
        store.cap_nhat_nguon(domain, d, truong)  # mục cùng dòng vẫn nhận mã băm bản mới
    store.ghi_ban_da_doc(domain, {name: sha_moi})
    return kq


def _lam_moi_anh_xa(domain: str, ids: set[str]) -> int:
    """Ánh xạ mất một căn cứ: kiểm lại với căn cứ hiện có. Dòng cấu trúc lấy lại theo `cot` (cột đổi kiểu thì nhận dòng
    mới, cột bị xoá thì không qua); câu trích tài liệu lấy câu của chính ánh xạ nếu còn, không thì câu hiện tại của mục
    nghiệp vụ (có thể vừa được đề xuất lại). Qua được thì mục nhận căn cứ mới nhưng vẫn ở hàng chờ duyệt; không qua thì
    giữ nguyên cờ chờ người."""
    doc = store.load(domain)
    theo_ma = {i["id"]: i for i in doc["items"]}
    raw = []
    for ma in sorted(ids):
        a = theo_ma.get(ma)
        m = theo_ma.get((a or {}).get("muc") or "")
        if a is None or m is None:
            continue
        src = a["source"]
        try:
            con = sources.locate(sources.text_of(domain, src.get("file") or ""), src.get("quote") or "")
        except OSError:
            con = None
        if not con:
            src = m.get("source") or {}
        raw.append({"muc": a["muc"], "cot": a["cot"], "file": src.get("file"), "quote": src.get("quote"),
                    "note": a.get("note") or "", "proposed_by": "cap-nhat"})
    return them_anh_xa(domain, raw, thay_the=ids)["thay"] if raw else 0


