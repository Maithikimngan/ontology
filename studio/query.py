"""Truy vấn bản đã chốt (versions/vN.json) cho agent. Chỉ đọc, không ghi gì.

Không bao giờ trả mục chờ duyệt hay mục đã duyệt mà chưa chốt: mọi hàm chỉ đọc tệp bản chốt. Quan hệ có một đầu không
nằm trong bản (bản chốt cũ chụp cả quan hệ treo) bị ẩn ở mọi nơi.

Tìm kiếm không phân biệt hoa thường và dấu tiếng Việt (`đ` tính là `d`). Một chữ của từ khoá khớp khi nó là đầu của một
từ trong chuỗi đích sau chuẩn hoá; mọi chữ phải khớp, không cần liền nhau.
"""
from __future__ import annotations

import json
import os
import re
import unicodedata

from . import store
from .config import domain_dir

TOI_DA = 10
DONG_DINH_NGHIA = 160
_KHONG_PHAI_CHU_SO = re.compile(r"[\W_]+")


class KhongTraLoi(ValueError):
    """Không có bản nào để trả lời: bộ sai/không có, chưa chốt, sai phiên bản, từ khoá trống. Máy chủ không ghi sổ."""


def chuan_hoa(s: str) -> str:
    s = unicodedata.normalize("NFD", s or "")
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    s = s.replace("đ", "d").replace("Đ", "d").lower()
    return " ".join(_KHONG_PHAI_CHU_SO.sub(" ", s).split())


def _thu_muc_bo(bo: str):
    try:
        d = domain_dir(bo)
    except ValueError as e:
        raise KhongTraLoi(str(e)) from None
    if not (d / "ontology.json").exists():
        raise KhongTraLoi(f"Chưa có bộ {bo}.")
    return d


def ban_chot(bo: str, phien_ban: int | None = None) -> tuple[int, dict[str, dict]]:
    """Bản yêu cầu (hoặc mới nhất) và các mục của nó, đã ẩn quan hệ treo."""
    d = _thu_muc_bo(bo)
    co = [v["version"] for v in store.versions(bo)]
    if not co:
        raise KhongTraLoi("Bộ này chưa chốt phiên bản nào.")
    if isinstance(phien_ban, bool):  # bool là lớp con của int: True không được hiểu là bản 1
        raise KhongTraLoi(f"Không có phiên bản {phien_ban}.")
    n = max(co) if phien_ban is None else phien_ban
    f = d / "versions" / f"v{n}.json"
    if n not in co or not f.exists():
        raise KhongTraLoi(f"Không có phiên bản {n}.")
    # Một hàm bỏ mục treo dùng chung với store và rdf: quan hệ và ánh xạ trỏ tới mục không có trong bản bị ẩn.
    return n, store.bo_quan_he_treo(json.loads(f.read_text(encoding="utf-8")))


def danh_sach_bo() -> dict:
    out = []
    for b in store.domains():
        try:
            n, snap = ban_chot(b["domain"])
        except KhongTraLoi:
            continue
        out.append({"bo": b["domain"], "ten": b["title"], "phien_ban": n, "so_muc": len(snap)})
    return {"ket_qua": out}


def _rong(bo: str, n: int) -> dict:
    return {"bo": bo, "phien_ban": n, "ket_qua": [], "thong_bao": f"Chưa có trong ontology bản v{n}."}


def _mot_dong(s: str | None) -> str:
    dong = (s or "").split("\n", 1)[0].strip()
    return dong if len(dong) <= DONG_DINH_NGHIA else dong[:DONG_DINH_NGHIA] + "…"


def _dau(snap: dict, ma: str | None) -> dict:
    return {"ma": ma, "ten": snap[ma].get("name")}


def _nguon(v: dict) -> dict:
    src = v.get("source") or {}
    return {"tep": src.get("file"), "dong": src.get("line"), "trich": src.get("quote")}


def _khop(chu: list[str], dich: str) -> bool:
    tu = chuan_hoa(dich).split()
    return all(any(t.startswith(c) for t in tu) for c in chu)


def _bac(tk: str, chu: list[str], ma: str, v: dict) -> int | None:
    ten = v.get("name") or ""
    if chuan_hoa(ten) == tk:
        return 0
    if _khop(chu, ten):
        return 1
    if _khop(chu, ma):
        return 2
    if _khop(chu, ten + " " + (v.get("definition") or "")):
        return 3
    return None


def tim(bo: str, tu_khoa: str, phien_ban: int | None = None) -> dict:
    n, snap = ban_chot(bo, phien_ban)
    tk = chuan_hoa(tu_khoa)
    if not tk:
        raise KhongTraLoi("Từ khoá trống.")
    chu = tk.split()
    xep = []
    for ma, v in snap.items():
        if v.get("kind") == "anh_xa":
            continue  # ánh xạ trả qua xem_muc của mục nghiệp vụ, không chiếm chỗ trong kết quả tìm
        bac = _bac(tk, chu, ma, v)
        if bac is not None:
            xep.append((bac, chuan_hoa(v.get("name") or ""), ma))
    xep.sort()
    ket_qua = []
    for _, _, ma in xep[:TOI_DA]:
        v = snap[ma]
        r = {"ma": ma, "loai": v.get("kind"), "ten": v.get("name"), "dinh_nghia": _mot_dong(v.get("definition"))}
        if v.get("kind") == "quan_he":
            r["tu"], r["den"] = _dau(snap, v["from"]), _dau(snap, v["to"])
        ket_qua.append(r)
    if not ket_qua:
        return _rong(bo, n)
    return {"bo": bo, "phien_ban": n, "ket_qua": ket_qua}


def xem_muc(bo: str, ma: str, phien_ban: int | None = None) -> dict:
    n, snap = ban_chot(bo, phien_ban)
    v = snap.get(ma)
    if v is None:
        return _rong(bo, n)
    r = {"ma": ma, "loai": v.get("kind"), "ten": v.get("name"), "dinh_nghia": v.get("definition") or "",
         "do_chac": v.get("certainty") or "khong_ro", "note": v.get("note") or "",
         "review_note": v.get("review_note") or "", "nguon": _nguon(v)}
    if v.get("noi_khac") and os.environ.get("ONTO_AN_CANH_BAO") != "1":
        # Lúc chốt mục này còn chỗ tài liệu khác nói khác mà chưa ai xem: agent phải biết để không trả lời chắc chắn.
        r["canh_bao"] = "Có tài liệu khác nói khác mục này và chưa được người duyệt xem lại."
        nk_ds = []
        for x in v["noi_khac"]:
            nk: dict = {"tep": x.get("file"), "dong": x.get("line"), "trich": x.get("quote"),
                        "ghi_chu": x.get("note") or ""}
            if isinstance(x.get("source_ct"), dict) and x["source_ct"]:
                nk["dong_cau_truc"] = _nguon({"source": x["source_ct"]})
            nk_ds.append(nk)
        r["noi_khac"] = nk_ds
    if v.get("kind") == "quan_he":
        r["tu"], r["den"] = _dau(snap, v["from"]), _dau(snap, v["to"])
    if v.get("kind") == "anh_xa":
        r["muc"], r["cot"] = _dau(snap, v["muc"]), v.get("cot")
        r["nguon_cau_truc"] = _nguon({"source": v.get("source_ct")})
    ax = [{"ma": k, "cot": x.get("cot"), "nguon": _nguon(x), "nguon_cau_truc": _nguon({"source": x.get("source_ct")})}
          for k, x in snap.items() if x.get("kind") == "anh_xa" and x.get("muc") == ma]
    if ax:
        r["anh_xa"] = ax
    return {"bo": bo, "phien_ban": n, "ket_qua": r}


def lien_quan(bo: str, ma: str, phien_ban: int | None = None) -> dict:
    n, snap = ban_chot(bo, phien_ban)
    ket_qua = [{"ma": k, "ten": v.get("name"), "tu": _dau(snap, v["from"]), "den": _dau(snap, v["to"]),
                "nguon": _nguon(v)}
               for k, v in snap.items() if v.get("kind") == "quan_he" and ma in (v.get("from"), v.get("to"))]
    if not ket_qua:
        return _rong(bo, n)
    return {"bo": bo, "phien_ban": n, "ket_qua": ket_qua}


def con_truot(bo: str, tu_khoa: str) -> bool:
    """Từ khoá vẫn trượt trên bản mới nhất. Bộ/từ khoá không trả lời được thì không tính là trượt."""
    try:
        return not tim(bo, tu_khoa)["ket_qua"]
    except KhongTraLoi:
        return False
