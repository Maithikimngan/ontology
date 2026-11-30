"""Dựng dữ liệu sơ đồ ontology (chỉ đọc) từ bản hiện tại hoặc một bản đã chốt."""
from __future__ import annotations

import re

from . import query, store

_CHU_RE = re.compile(r"^\s*Thuộc\s+(.+?)\.?\s*$")


def _khop(chu: list[str], dich: str) -> bool:
    tu = query.chuan_hoa(dich).split()
    return all(any(t.startswith(c) for t in tu) for c in chu)


def _tim_chu(note: str, nut: list[dict]) -> dict | None:
    """Tìm đúng một nút chủ cho thuộc tính theo 3 bước; có >= 2 nút khớp ở bước nào thì dừng."""
    m = _CHU_RE.match(note or "")
    if not m:
        return None
    tk = query.chuan_hoa(m.group(1))
    if not tk:
        return None
    for ung_vien in (
        [n for n in nut if query.chuan_hoa(n["ten"]) == tk],
        [n for n in nut if query.chuan_hoa(n["ma"]) == tk],
        [n for n in nut if _khop(tk.split(), n["ten"])],
    ):
        if len(ung_vien) == 1:
            return ung_vien[0]
        if len(ung_vien) >= 2:
            return None
    return None


def _nguon_muc(domain: str, phien_ban: int | None, chua_duyet: bool) -> list[tuple[str, dict, str]]:
    doc = store.load(domain)
    if phien_ban is None:
        cho_phep = {"da_duyet", "de_xuat"} if chua_duyet else {"da_duyet"}
        return [
            (it["id"], it, it.get("status", "de_xuat"))
            for it in doc["items"]
            if it.get("status", "de_xuat") in cho_phep
        ]
    if isinstance(phien_ban, bool) or phien_ban < 1:
        raise ValueError(f"Không có phiên bản {phien_ban}.")
    co = {v["version"] for v in store.versions(domain)}
    if phien_ban not in co:
        raise ValueError(f"Không có phiên bản {phien_ban}.")
    snap = store.bo_quan_he_treo(store._snapshot(domain, phien_ban))
    return [(ma, v, "da_duyet") for ma, v in snap.items()]


def du_lieu(domain: str, phien_ban: int | None = None, chua_duyet: bool = False) -> dict:
    """Trả dữ liệu sơ đồ (nút thực thể, cạnh quan hệ, mục lẻ và số lượng mục khác)."""
    muc = _nguon_muc(domain, phien_ban, chua_duyet)
    nut = [
        {
            "ma": ma,
            "ten": v.get("name") or "",
            "dinh_nghia": v.get("definition") or "",
            "trang_thai": st,
            "thuoc_tinh": [],
        }
        for ma, v, st in muc
        if v.get("kind") == "thuc_the"
    ]
    nut_ids = {n["ma"] for n in nut}
    canh: list[dict] = []
    thuoc_tinh_le: list[dict] = []
    quan_he_le: list[dict] = []
    khac = {"trang_thai": 0, "luat": 0, "quy_dinh": 0}

    for ma, v, st in muc:
        kind = v.get("kind")
        if kind == "thuoc_tinh":
            chu = _tim_chu(v.get("note") or "", nut)
            if chu is not None:
                chu["thuoc_tinh"].append({"ma": ma, "ten": v.get("name") or "", "trang_thai": st})
            else:
                thuoc_tinh_le.append({"ma": ma, "ten": v.get("name") or "", "note": v.get("note") or ""})
        elif kind == "quan_he":
            tu, den = v.get("from"), v.get("to")
            if tu in nut_ids and den in nut_ids:
                canh.append({"ma": ma, "ten": v.get("name") or "", "tu": tu, "den": den, "trang_thai": st})
            else:
                quan_he_le.append({"ma": ma, "ten": v.get("name") or ""})
        elif kind in khac:
            khac[kind] += 1

    return {
        "bo": domain,
        "phien_ban": phien_ban,
        "nut": nut,
        "canh": canh,
        "thuoc_tinh_le": thuoc_tinh_le,
        "quan_he_le": quan_he_le,
        "khac": khac,
    }
