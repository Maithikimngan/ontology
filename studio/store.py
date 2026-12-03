"""Ontology của một bộ: workspaces/<domain>/ontology.json.

Máy đề xuất từng mục (thực thể, thuộc tính, quan hệ, trạng thái, luật, quy định), mỗi mục kèm câu trích nguyên văn và
vị trí trong tài liệu. Người duyệt từng mục: đồng ý, sửa (sửa xong tính là đã duyệt), bỏ, mở lại. Chỉ mục đã duyệt ra
approved.yaml cho agent dùng. Mục có độ chắc "mau_thuan", hoặc đang có cờ mâu thuẫn mở, phải kèm căn cứ mới được
đồng ý hay sửa.

Hai thứ máy ghi thêm nằm ngoài các mục, nên không đụng tới quyết định của người:
- `flags`: cờ mâu thuẫn, khi một phần tài liệu đọc sau nói khác một mục đã có. Mỗi cờ có câu trích riêng.
- `cham`: nhận xét của bước máy chấm (tuỳ chọn) cho mục chờ duyệt. Chỉ để người duyệt tham khảo.

Phiên bản: "chốt" chụp lại toàn bộ mục đã duyệt vào versions/vN.json (+ .yaml), so được hai bản với nhau.
"""
from __future__ import annotations

import json
import math
import statistics
import threading
from datetime import datetime, timezone
from typing import Any, Optional

import yaml

from . import sources
from .config import atomic_write, data_dir, domain_dir

KINDS = ("thuc_the", "thuoc_tinh", "quan_he", "trang_thai", "luat", "quy_dinh", "anh_xa")
# Ánh xạ mục nghiệp vụ ↔ bảng/cột. Chỉ tạo qua `extract.them_anh_xa` (hai căn cứ), không qua `propose`.
TRUONG_ANH_XA = ("muc", "cot", "source_ct")
CERTAINTY = ("chac", "can_doi_chieu", "mau_thuan")
ACTIONS = ("dong_y", "sua", "bo", "mo_lai")
QUYET_DINH_DUYET = ("dong_y", "sua", "bo")
STATUSES = ("de_xuat", "da_duyet", "da_bo")
EDITABLE = ("name", "definition")
XEM_TOI_DA_GIAY = 3600
_LOCK = threading.RLock()


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _file(domain: str):
    return domain_dir(domain) / "ontology.json"


def domains() -> list[dict]:
    d = data_dir()
    if not d.exists():
        return []
    out = []
    for f in sorted(d.glob("*/ontology.json")):
        doc = json.loads(f.read_text(encoding="utf-8"))
        out.append({"domain": f.parent.name, "title": doc.get("title", f.parent.name)})
    return out


def create(domain: str, title: str) -> dict:
    with _LOCK:
        if _file(domain).exists():
            raise ValueError(f"Bộ {domain} đã có.")
        doc = {"domain": domain, "title": (title or domain).strip(), "created_at": _now(), "items": []}
        _save(domain, doc)
        return doc


def load(domain: str) -> dict[str, Any]:
    f = _file(domain)
    if not f.exists():
        raise ValueError(f"Chưa có bộ {domain}.")
    return json.loads(f.read_text(encoding="utf-8"))


def _save(domain: str, doc: dict[str, Any]) -> None:
    atomic_write(_file(domain), json.dumps(doc, ensure_ascii=False, indent=2) + "\n")
    atomic_write(domain_dir(domain) / "approved.yaml", export_yaml(domain, doc))


TRUONG_DE_XUAT_LAI = ("kind", "name", "definition", "certainty", "note", "source", "from", "to") + TRUONG_ANH_XA


class DaDoi(ValueError):
    """Mục đã đổi (máy đề xuất lại hay người khác quyết định) từ lúc người duyệt mở nó; quyết định không áp."""


def _may_lam_cuoi(it: dict) -> bool:
    """Lần đổi cuối của mục do máy làm (đề xuất, đề xuất lại, mở lại vì tài liệu đổi), chưa có người đụng vào sau đó."""
    h = (it.get("history") or [{}])[-1]
    return h.get("action") in ("de_xuat", "de_xuat_lai") or (h.get("action") == "mo_lai" and h.get("by") == "cap-nhat")


def add_items(domain: str, items: list[dict], *, thay_the: set[str] | frozenset[str] = frozenset()) -> dict[str, int]:
    """Thêm mục đề xuất mới. Mã đã có (dù đã duyệt hay đã bỏ) thì giữ nguyên, không ghi đè quyết định của người.

    Ngoại lệ duy nhất: mã nằm trong `thay_the` (mục bị mở lại vì tài liệu đổi) và mục đó đang chờ duyệt thì nhận chữ và
    nguồn của bản đề xuất mới. Mục đã duyệt hay đã bỏ vẫn không bị đụng. Cờ "tài liệu đổi" của mục được thay coi như đã
    xử lý (câu trích mới có trong bản hiện tại); người vẫn phải duyệt lại mục."""
    with _LOCK:
        doc = load(domain)
        theo_ma = {i["id"]: i for i in doc["items"]}
        have = set(theo_ma)
        added = skipped = thay = 0
        for it in items:
            if it["id"] in have:
                cu = theo_ma.get(it["id"])
                if (it["id"] in thay_the and cu is not None and cu.get("status", "de_xuat") == "de_xuat"
                        and _may_lam_cuoi(cu)):
                    # Chỉ thay khi chưa người nào đụng vào mục từ lúc nó được mở lại: người đã sửa rồi mở lại để sửa
                    # tiếp thì chữ của người được giữ.
                    luc = _now()
                    ten_cu = cu.get("name")
                    for k in TRUONG_DE_XUAT_LAI:
                        if k in it:
                            cu[k] = it[k]
                    if it.get("kind") != "quan_he":
                        cu.pop("from", None)
                        cu.pop("to", None)
                    if it.get("kind") != "anh_xa":
                        for k in TRUONG_ANH_XA:
                            cu.pop(k, None)
                    cu.pop("review_note", None)  # căn cứ cũ viết cho chữ cũ
                    cu.pop("nli", None)
                    if cu.get("name") != ten_cu:
                        for r in doc["items"]:
                            if r.get("kind") == "quan_he" and it["id"] in (r.get("from"), r.get("to")):
                                r.pop("nli", None)
                    doc.get("cham", {}).pop(it["id"], None)
                    cu.setdefault("history", []).append({"action": "de_xuat_lai", "by": it.get("proposed_by", "may"),
                                                         "at": luc})
                    for f in co_mo(doc, it["id"]):
                        if f.get("loai") == "tai_lieu_doi":
                            f["status"] = "da_xu_ly"
                            f["xu_ly"] = {"action": "de_xuat_lai", "by": "cap-nhat", "at": luc}
                    thay += 1
                    continue
                skipped += 1
                continue
            it = dict(it, status="de_xuat", history=[{"action": "de_xuat", "by": it.get("proposed_by", "may"),
                                                       "at": _now()}])
            doc["items"].append(it)
            have.add(it["id"])
            added += 1
        _save(domain, doc)
        return {"added": added, "skipped": skipped, "thay": thay}


def danh_dau_tai_lieu_doi(domain: str, flags: list[dict], *, ly_do: str) -> dict[str, Any]:
    """Gắn cờ "tài liệu đổi" và đưa mục đã duyệt về hàng chờ duyệt, trong cùng một lần khoá (người duyệt không chen vào
    giữa được). Mục đã có cờ "tài liệu đổi" cho đúng bản tài liệu này (còn mở hay người đã xử lý) thì bỏ qua cả hai việc:
    người đã quyết cho bản này rồi, chạy lại không mở lại. Trả số cờ thêm, số mục mở lại, và mã các mục nhận cờ mới."""
    with _LOCK:
        doc = load(domain)
        theo_ma = {i["id"]: i for i in doc["items"]}
        co = doc.setdefault("flags", [])
        luc = _now()
        ids: list[str] = []
        mo_lai = 0
        for f in flags:
            it = theo_ma.get(f["item"])
            # Một cờ cho mỗi (mục, tệp, bản tệp): ánh xạ có hai căn cứ ở hai tệp; tệp đã xoá có mã băm None, nên phải
            # phân biệt theo tệp, nếu không xoá tệp thứ hai bị coi là trùng cờ của tệp thứ nhất.
            if it is None or any(c["item"] == f["item"] and c.get("loai") == f["loai"]
                                 and c["source"].get("sha256") == f["source"].get("sha256")
                                 and c["source"].get("file") == f["source"].get("file") for c in co):
                continue
            co.append(dict(f, status="mo", at=luc))
            ids.append(it["id"])
            if it.get("status") == "da_duyet":
                it["status"] = "de_xuat"
                it.setdefault("history", []).append({"action": "mo_lai", "by": "cap-nhat", "at": luc, "note": ly_do})
                mo_lai += 1
        if ids:
            _save(domain, doc)
        return {"added": len(ids), "mo_lai": mo_lai, "ids": ids}


def ghi_ban_da_doc(domain: str, ban: dict[str, str]) -> None:
    """Ghi mã băm bản tài liệu mà máy đã đọc xong gần nhất, theo tên tệp. Lần cập nhật sau so vùng đổi với bản này."""
    if not ban:
        return
    with _LOCK:
        doc = load(domain)
        doc.setdefault("ban_da_doc", {}).update(ban)
        _save(domain, doc)


def cap_nhat_nguon(domain: str, moi: dict[str, tuple[int, str]], truong: str = "source") -> int:
    """Câu trích còn nguyên trong bản tài liệu mới: chỉ đổi dòng và mã băm bản. Không đổi trạng thái. `truong` là
    `source` (căn cứ tài liệu) hoặc `source_ct` (dòng cấu trúc của ánh xạ)."""
    with _LOCK:
        doc = load(domain)
        n = 0
        for it in doc["items"]:
            if it["id"] in moi and isinstance(it.get(truong), dict):
                it[truong]["line"], it[truong]["sha256"] = moi[it["id"]]
                n += 1
        if n:
            _save(domain, doc)
        return n


def co_mo(doc: dict, item_id: str) -> list[dict]:
    """Các cờ mâu thuẫn còn mở của một mục."""
    return [f for f in doc.get("flags", []) if f.get("item") == item_id and f.get("status") == "mo"]


def can_can_cu(doc: dict, item: dict) -> bool:
    """Mục phải có căn cứ mới được duyệt: các nguồn nói khác nhau, hoặc đang có cờ mâu thuẫn mở."""
    return item.get("certainty") == "mau_thuan" or bool(co_mo(doc, item["id"]))


def add_flags(domain: str, flags: list[dict]) -> dict[str, int]:
    """Thêm cờ mâu thuẫn cho mục đã có. Không đổi trường nào của mục. Bỏ qua cờ cho mục không có, và cờ trùng câu
    trích (cùng tệp, câu này nằm trong câu kia) với một cờ đã có của cùng mục, kể cả cờ đã xử lý, để chạy lại không mở
    lại việc người đã xử lý. Mục đã bỏ vẫn nhận cờ: mở lại mục đó rồi duyệt thì phải ghi căn cứ."""
    with _LOCK:
        doc = load(domain)
        con = {i["id"] for i in doc["items"]}
        co = doc.setdefault("flags", [])
        added = skipped = 0
        for f in flags:
            if f.get("loai") == "lech_cau_truc":
                q_tl = sources._norm((f.get("source") or {}).get("quote") or "")
                q_ct = (f.get("source_ct") or {}).get("quote") or ""
                trung = any(
                    c["item"] == f["item"]
                    and c.get("loai") == "lech_cau_truc"
                    and sources._norm((c.get("source") or {}).get("quote") or "") == q_tl
                    and ((c.get("source_ct") or {}).get("quote") or "") == q_ct
                    for c in co
                )
            elif f.get("loai"):
                # Cờ có loại (tài liệu đổi): một cờ cho mỗi bản tài liệu, không so câu trích (câu trích là câu cũ).
                trung = any(c["item"] == f["item"] and c.get("loai") == f["loai"]
                            and c["source"].get("sha256") == f["source"].get("sha256") for c in co)
            else:
                trung = any(c["item"] == f["item"] and not c.get("loai")
                            and c["source"]["file"] == f["source"]["file"]
                            and sources.trung_trich(c["source"]["quote"], f["source"]["quote"]) for c in co)
            if f["item"] not in con or trung:
                skipped += 1
                continue
            co.append(dict(f, status="mo", at=_now()))
            added += 1
        if added:
            _save(domain, doc)
        return {"added": added, "skipped": skipped}


def chu_cua(item: dict) -> tuple[str, str]:
    """Phần chữ của mục mà máy chấm nhận xét."""
    return item.get("name") or "", item.get("definition") or ""


def set_nli(domain: str, ket_qua: dict[str, dict], chu_hien_tai) -> list[str]:
    """Ghi nhãn NLI theo mã mục; trả các mã đã ghi. `chu_hien_tai(item, theo_ma)` dựng lại phần chữ nhãn nói về
    (`nli.chu`): khác `kq["chu"]` nghĩa là mục, câu trích hay tên đầu quan hệ đã đổi từ lúc đọc, nhãn là về chữ cũ nên
    bỏ qua. Mục đã bỏ cũng bỏ qua. Không đổi trạng thái hay độ chắc: NLI chỉ là nhãn để người duyệt nhìn."""
    with _LOCK:
        doc = load(domain)
        theo_ma = {i["id"]: i for i in doc["items"]}
        da_ghi = []
        for iid, kq in ket_qua.items():
            it = theo_ma.get(iid)
            if it is None or it.get("status") == "da_bo" or kq.get("chu") != chu_hien_tai(it, theo_ma):
                continue
            it["nli"] = {k: kq[k] for k in ("nhan", "diem", "mo_hinh", "chu")}
            da_ghi.append(iid)
        if da_ghi:
            _save(domain, doc)
        return da_ghi


def set_cham(domain: str, ket_qua: dict[str, dict], da_doc: Optional[dict[str, tuple[str, str]]] = None) -> int:
    """Ghi nhận xét của máy chấm theo mã mục (ghi đè nhận xét cũ của cùng mục). Không đổi mục, không đổi trạng thái.
    Chỉ ghi cho mục còn chờ duyệt. `da_doc` là chữ của từng mục lúc máy chấm đọc: mục đã bị người sửa trong lúc máy
    chấm chạy thì bỏ qua, vì nhận xét là về chữ cũ."""
    with _LOCK:
        doc = load(domain)
        co = {i["id"]: i for i in doc["items"] if i.get("status", "de_xuat") == "de_xuat"}
        cham = doc.setdefault("cham", {})
        luc = _now()
        n = 0
        for iid, kq in ket_qua.items():
            if iid in co and (da_doc is None or da_doc.get(iid) == chu_cua(co[iid])):
                cham[iid] = dict(kq, at=luc)
                n += 1
        if n:
            _save(domain, doc)
        return n


def chu_mien(doc: dict, item: dict) -> list[str] | None:
    """Những người được duyệt mục theo miền. None: hàng chung, ai có vai trò duyệt cũng được (bộ chưa khai owner, mục
    chưa gán miền, hoặc miền của mục không còn owner)."""
    m = (doc.get("owners") or {}).get(item.get("mien") or "")
    return list(m["nguoi"]) if isinstance(m, dict) and m.get("nguoi") else None


def _kiem_mien(doc: dict, items: list[dict], by: str, quan_tri: bool) -> None:
    """PermissionError nếu `by` không được duyệt một mục nào đó trong `items` (route trả 403). Quản trị duyệt được hết."""
    if quan_tri:
        return
    for it in items:
        chu = chu_mien(doc, it)
        if chu is not None and by not in chu:
            raise PermissionError(f"Mục {it['id']} thuộc miền {it.get('mien')}; chỉ owner của miền đó hoặc quản trị "
                                  "được quyết định.")


def decide(domain: str, item_id: str, action: str, *, by: str, changes: Optional[dict] = None,
           note: str = "", giay: Optional[float] = None, phien: Optional[int] = None,
           quan_tri: bool = False) -> dict[str, Any]:
    if action not in ACTIONS:
        raise ValueError(f"Thao tác không hợp lệ: {action}. Chỉ nhận: {', '.join(ACTIONS)}.")
    note = (note or "").strip()
    with _LOCK:
        doc = load(domain)
        item = next((i for i in doc["items"] if i["id"] == item_id), None)
        if item is None:
            raise ValueError(f"Không có mục {item_id}.")
        _kiem_mien(doc, [item], by, quan_tri)
        if phien is not None and len(item.get("history") or []) != phien:
            raise DaDoi(f"Mục {item_id} vừa đổi (máy đề xuất lại theo tài liệu mới, hoặc có người vừa quyết định). "
                        "Xem lại nội dung mới rồi quyết định lại.")
        entry: dict[str, Any] = {"action": action, "by": by, "at": _now()}
        if action == "sua":
            changes = {k: str(v).strip() for k, v in (changes or {}).items()}
            if set(changes) - set(EDITABLE):
                raise ValueError(f"Chỉ sửa được: {', '.join(EDITABLE)}.")
            if not changes.get("name", item["name"]):
                raise ValueError("Tên không được để trống.")
            if can_can_cu(doc, item) and not note:
                raise ValueError("Mục này các nguồn nói khác nhau: ghi căn cứ (văn bản, người xác nhận) rồi mới sửa.")
            entry["before"] = {k: item.get(k, "") for k in changes}
            item.update(changes)
            item["status"] = "da_duyet"
            doc.get("cham", {}).pop(item_id, None)  # nhận xét của máy chấm là về chữ cũ
            item.pop("nli", None)  # nhãn NLI cũng vậy
            if "name" in changes:  # nhãn của quan hệ dựng từ tên hai đầu: đổi tên đầu thì nhãn quan hệ cũ đi
                for r in doc["items"]:
                    if r.get("kind") == "quan_he" and item_id in (r.get("from"), r.get("to")):
                        r.pop("nli", None)
        elif action == "dong_y":
            if can_can_cu(doc, item) and not note:
                raise ValueError("Mục này các nguồn nói khác nhau: ghi căn cứ (văn bản, người xác nhận) rồi mới đồng ý.")
            item["status"] = "da_duyet"
        elif action == "bo":
            item["status"] = "da_bo"
        else:
            item["status"] = "de_xuat"
        if note:
            entry["note"] = note
            item["review_note"] = note
        if action in QUYET_DINH_DUYET and giay is not None and not isinstance(giay, bool) and isinstance(giay, (int, float)):
            g = float(giay)
            if math.isfinite(g) and g > 0:
                if g > XEM_TOI_DA_GIAY:
                    entry["giay"] = float(XEM_TOI_DA_GIAY)
                    entry["kep"] = True
                else:
                    entry["giay"] = g
        if action in ("dong_y", "sua"):
            # Người đã duyệt mục và ghi căn cứ khi thấy cờ: đóng cờ, ghi ai và lúc nào. Bỏ mục không đóng cờ (bỏ không
            # đòi căn cứ), nên mở lại rồi duyệt vẫn phải ghi căn cứ. Mở lại mục không mở lại cờ đã đóng.
            for f in co_mo(doc, item_id):
                f["status"] = "da_xu_ly"
                f["xu_ly"] = {"action": action, "by": by, "at": entry["at"]}
        item.setdefault("history", []).append(entry)
        _save(domain, doc)
        return item


def _tong_hop_duyet(cac_muc: list[tuple[str, float]]) -> dict[str, Any]:
    so_the = len(cac_muc)
    if not so_the:
        return {
            "so_the": 0,
            "giay_tb": 0.0,
            "giay_trung_vi": 0.0,
            "ti_le": {a: 0.0 for a in QUYET_DINH_DUYET},
        }
    ds_giay = [g for _, g in cac_muc]
    return {
        "so_the": so_the,
        "giay_tb": statistics.fmean(ds_giay),
        "giay_trung_vi": float(statistics.median(ds_giay)),
        "ti_le": {a: sum(1 for act, _ in cac_muc if act == a) / so_the for a in QUYET_DINH_DUYET},
    }


def thong_ke_duyet(domain: str, doc: Optional[dict] = None) -> dict[str, Any]:
    """Thống kê công duyệt từ các dòng lịch sử có `giay` (bỏ qua duyệt hàng loạt và quyết định không ghi thời gian)."""
    doc = doc or load(domain)
    tat_ca: list[tuple[str, float]] = []
    theo_nguoi: dict[str, list[tuple[str, float]]] = {}
    for item in doc.get("items", []):
        for h in item.get("history") or []:
            act = h.get("action")
            g = h.get("giay")
            if act not in QUYET_DINH_DUYET or isinstance(g, bool) or not isinstance(g, (int, float)):
                continue
            gf = float(g)
            if not (math.isfinite(gf) and gf > 0):
                continue
            tat_ca.append((act, gf))
            nguoi = h.get("by") or "khong_ro"
            theo_nguoi.setdefault(nguoi, []).append((act, gf))
    kq = _tong_hop_duyet(tat_ca)
    kq["theo_nguoi"] = {nguoi: _tong_hop_duyet(ds) for nguoi, ds in sorted(theo_nguoi.items())}
    return kq


def bang_chung_muc(domain: str, item: dict, *, le: int = 2,
                   _cache: Optional[dict[str, Optional[tuple[str, list[str]]]]] = None) -> Optional[dict[str, Any]]:
    """Đoạn văn bản ±`le` dòng quanh câu trích lấy từ bản ghim; trả None nếu thiếu mã băm hoặc không còn bản ghim."""
    src = item.get("source") or {}
    sha = src.get("sha256")
    quote = src.get("quote") or ""
    if not sha or not quote:
        return None
    if _cache is not None and sha in _cache:
        ban = _cache[sha]
    else:
        text = sources.ban_ghim(domain, sha)
        ban = (text, text.splitlines()) if text is not None else None
        if _cache is not None:
            _cache[sha] = ban
    if ban is None:
        return None
    text, lines = ban
    if not lines:
        return None
    line = src.get("line")
    bd = line if isinstance(line, int) and not isinstance(line, bool) and 1 <= line <= len(lines) else sources.locate(text, quote)
    if bd is None:
        return None
    kt = min(len(lines), bd + quote.count("\n"))
    tu = max(1, bd - le)
    den = min(len(lines), kt + le)
    return {"tu_dong": tu, "den_dong": den, "doan": "\n".join(lines[tu - 1 : den])}


def duyet_tat_ca(domain: str, ids: list[str], *, by: str, quan_tri: bool = False) -> dict[str, int]:
    """Đồng ý một lần các mục trong `ids` (đúng các mục người duyệt đang thấy trên màn hình), trong một lần ghi.
    Chỉ đụng mục còn chờ duyệt: mục đã duyệt/đã bỏ, mục không có, hay mục mới phát sinh ngoài `ids` giữ nguyên.
    Mục có độ chắc `mau_thuan` hoặc có cờ mâu thuẫn mở bị bỏ qua vì phải ghi căn cứ từng mục."""
    can = set(ids)
    luc = _now()
    with _LOCK:
        doc = load(domain)
        # Kiểm quyền cả lô trước khi đổi mục nào: một mục sai miền thì không mục nào đổi.
        _kiem_mien(doc, [i for i in doc["items"] if i["id"] in can and i.get("status", "de_xuat") == "de_xuat"],
                   by, quan_tri)
        duyet = bo_qua = 0
        for item in doc["items"]:
            if item["id"] not in can or item.get("status", "de_xuat") != "de_xuat":
                continue
            if can_can_cu(doc, item):
                bo_qua += 1
                continue
            item["status"] = "da_duyet"
            item.setdefault("history", []).append({"action": "dong_y", "by": by, "at": luc, "note": "Duyệt tất cả"})
            duyet += 1
        if duyet:
            _save(domain, doc)
        return {"da_duyet": duyet, "bo_qua_mau_thuan": bo_qua}


def summary(domain: str, doc: Optional[dict] = None) -> dict[str, int]:
    counts = {s: 0 for s in STATUSES}
    for i in (doc or load(domain))["items"]:
        counts[i.get("status", "de_xuat")] += 1
    return counts


def approved(doc: dict) -> dict[str, dict]:
    return {i["id"]: i for i in doc["items"] if i.get("status") == "da_duyet"}


def export_yaml(domain: str, doc: Optional[dict] = None) -> str:
    """Các mục đã duyệt, dạng YAML gọn cho agent. Quan hệ chỉ ra khi cả hai đầu đã duyệt."""
    doc = doc or load(domain)
    ok = approved(doc)

    def base(i: dict) -> dict:
        out = {"title": i["name"]}
        if i.get("definition"):
            out["description"] = i["definition"]
        src = i.get("source") or {}
        if src:
            out["source"] = f"{src.get('file')}:{src.get('line')}"
        if i.get("review_note"):
            out["review_note"] = i["review_note"]
        return out

    pick = lambda kind: {k: base(v) for k, v in ok.items() if v["kind"] == kind}  # noqa: E731
    relations = [dict(base(v), id=k, **{"from": v["from"], "to": v["to"]})
                 for k, v in ok.items() if v["kind"] == "quan_he" and v.get("from") in ok and v.get("to") in ok]
    out = {"domain": doc.get("domain", domain), "title": doc.get("title", domain),
           "classes": pick("thuc_the"), "attributes": pick("thuoc_tinh"), "relations": relations,
           "states": pick("trang_thai"), "rules": pick("luat"), "regulations": pick("quy_dinh")}
    # Khoá chỉ có khi có ánh xạ, để YAML của bộ không có ánh xạ giữ nguyên như trước.
    mappings = [{"id": k, "item": v["muc"], "column": v["cot"], **base(v),
                 "structure_source": f"{v['source_ct'].get('file')}:{v['source_ct'].get('line')}"}
                for k, v in ok.items() if v["kind"] == "anh_xa" and v.get("muc") in ok
                and isinstance(v.get("source_ct"), dict)]
    if mappings:
        out["mappings"] = mappings
    return yaml.safe_dump(out, allow_unicode=True, sort_keys=False)


# ── Phiên bản ────────────────────────────────────────────────────────────────

def _vdir(domain: str):
    return domain_dir(domain) / "versions"


def versions(domain: str) -> list[dict]:
    f = _vdir(domain) / "index.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else []


SNAPSHOT_FIELDS = ("kind", "name", "definition", "certainty", "note", "from", "to", "review_note", "source")


def _con_dau(v: dict, snap: dict[str, dict]) -> bool:
    if v.get("kind") == "quan_he":
        return v.get("from") in snap and v.get("to") in snap
    if v.get("kind") == "anh_xa":
        return v.get("muc") in snap
    return True


def bo_quan_he_treo(snap: dict[str, dict]) -> dict[str, dict]:
    """Bỏ quan hệ có đầu (from/to), và ánh xạ có mục (muc), không nằm trong ảnh chụp. Bản chốt cũ có thể còn mục treo
    như vậy. Lặp tới khi không bỏ thêm được gì: quan hệ trỏ tới một quan hệ vừa bị bỏ cũng thành treo."""
    while True:
        kept = {k: v for k, v in snap.items() if _con_dau(v, snap)}
        if len(kept) == len(snap):
            return kept
        snap = kept


def snapshot_of(doc: dict) -> dict[str, dict]:
    """Ảnh chụp các mục đã duyệt, chỉ giữ SNAPSHOT_FIELDS; quan hệ chỉ giữ khi cả hai đầu cùng đã duyệt.
    Dùng chung cho freeze và cho diff khi so với hiện tại, để hai nơi không lệch nhau."""
    # Trường của ánh xạ chỉ thêm khi mục có, để ảnh chụp của mục thường giữ đúng dạng cũ (freeze so ảnh chụp với bản
    # trước; thêm khoá rỗng sẽ làm bộ không đổi gì cũng ra bản mới).
    snap = {k: {**{f: v.get(f) for f in SNAPSHOT_FIELDS}, **{f: v[f] for f in TRUONG_ANH_XA if f in v}}
            for k, v in approved(doc).items()}
    for k, v in snap.items():
        # Mục đã duyệt mà còn cờ mở: bản chốt mang theo các chỗ nói khác, để agent đọc mục này thấy được.
        mo = []
        for f in co_mo(doc, k):
            nk: dict[str, Any] = {"file": f["source"]["file"], "line": f["source"]["line"],
                                  "quote": f["source"]["quote"], "note": f.get("note", "")}
            sct = f.get("source_ct")
            if isinstance(sct, dict) and sct:
                nk["source_ct"] = {"file": sct.get("file"), "line": sct.get("line"), "quote": sct.get("quote")}
            mo.append(nk)
        if mo:
            v["noi_khac"] = mo
    return bo_quan_he_treo(snap)


def freeze(domain: str, note: str, by: str) -> dict:
    """Chốt phiên bản: chụp các mục đã duyệt. Không có gì đổi so với bản trước thì từ chối."""
    with _LOCK:
        doc = load(domain)
        snap = snapshot_of(doc)
        if not snap:
            raise ValueError("Chưa có mục nào được duyệt để chốt.")
        idx = versions(domain)
        if idx and _snapshot(domain, idx[-1]["version"]) == snap:
            raise ValueError("Không có gì thay đổi so với bản trước.")
        n = (idx[-1]["version"] + 1) if idx else 1
        vd = _vdir(domain)
        atomic_write(vd / f"v{n}.json", json.dumps(snap, ensure_ascii=False, indent=2))
        atomic_write(vd / f"v{n}.yaml", export_yaml(domain, doc))
        meta = {"version": n, "note": (note or "").strip(), "by": by, "at": _now(), "items": len(snap)}
        mo = sum(1 for k in snap if co_mo(doc, k))
        if mo:
            meta["mau_thuan_mo"] = mo  # mục đã duyệt nhưng có cờ mâu thuẫn tới sau, chưa ai xem
        idx.append(meta)
        atomic_write(vd / "index.json", json.dumps(idx, ensure_ascii=False, indent=2))
        return meta


def _snapshot(domain: str, n: int) -> dict:
    f = _vdir(domain) / f"v{n}.json"
    if not f.exists():
        raise ValueError(f"Không có phiên bản {n}.")
    return json.loads(f.read_text(encoding="utf-8"))


def version_yaml(domain: str, n: int) -> str:
    f = _vdir(domain) / f"v{n}.yaml"
    if not f.exists():
        raise ValueError(f"Không có phiên bản {n}.")
    return f.read_text(encoding="utf-8")


def _ta_canh_bao(v: dict) -> str:
    n = len(v.get("noi_khac") or [])
    return f"{n} chỗ tài liệu khác nói khác, chưa ai xem" if n else "không có"


def diff(domain: str, a: int, b: Optional[int] = None) -> dict:
    """So bản a với bản b (bỏ trống b là so với hiện tại: các mục đang được duyệt)."""
    old = bo_quan_he_treo(_snapshot(domain, a))
    new = snapshot_of(load(domain)) if b is None else bo_quan_he_treo(_snapshot(domain, b))
    added = [dict(new[k], id=k) for k in new if k not in old]
    removed = [dict(old[k], id=k) for k in old if k not in new]
    changed = []
    for k in new:
        if k in old:
            fields = [f for f in ("name", "definition", "from", "to", "muc", "cot")
                      if (old[k].get(f) or "") != (new[k].get(f) or "")]
            doi = {f: [old[k].get(f), new[k].get(f)] for f in fields}
            # Cảnh báo agent nhận kèm mục cũng là thứ đổi giữa hai bản: có cờ mới chưa xem, hoặc cờ đã được xử lý.
            if (old[k].get("noi_khac") or []) != (new[k].get("noi_khac") or []):
                doi["cảnh báo"] = [_ta_canh_bao(old[k]), _ta_canh_bao(new[k])]
            if doi:
                changed.append({"id": k, "fields": doi})
    return {"added": added, "removed": removed, "changed": changed}
