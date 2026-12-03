"""Miền nghiệp vụ (tài chính, nhân sự, ...), owner của từng miền, và hàng chờ duyệt theo owner.

`ontology.json` có thể có `owners`: {mã miền: {"ten", "nguoi": [tên tài khoản], "nguon": [mẫu tên tệp hay tên bảng]}}.
Không có `owners` thì mọi thứ như cũ. Có thì mỗi mục mang `mien` (và `mien_boi`: "luat" hoặc "llm:<độ tin cậy>"), và
`store.decide`/`store.duyet_tat_ca` chỉ cho owner của miền đó (hoặc quản trị) quyết định. Mục chưa gán miền, hay thuộc
miền không còn owner, vào hàng chung: ai có vai trò duyệt cũng duyệt được.

Gán miền theo luật trước (tên tệp nguồn, tên bảng của dòng cấu trúc hay của ánh xạ khớp mẫu trong `nguon`); chỉ khi luật
không quyết được (không khớp, hoặc khớp nhiều miền) mới hỏi model, theo lô. Model trả độ tin cậy dưới NGUONG_TIN_CAY thì
mục ở hàng chung: không đoán.
"""
from __future__ import annotations

import fnmatch
import json
import re
from typing import Callable

from . import store

NGUONG_TIN_CAY = 0.7
LO = 40
_MA = re.compile(r"^[a-z0-9_]{1,40}$")
_BANG_TRONG_DONG = re.compile(r"^(?:BẢNG|CỘT|KHOÁ NGOẠI) ([^\s.:(]+)")

PROMPT = """Gán mỗi mục ontology dưới đây vào ĐÚNG MỘT miền nghiệp vụ trong danh sách, dựa vào tên, định nghĩa và câu trích.
Nếu mục không thuộc rõ miền nào (dùng chung, hoặc không đủ thông tin) thì trả "mien": null.
"tin_cay" là số từ 0 đến 1: bạn chắc đến đâu.

Trả về DUY NHẤT một JSON hợp lệ dạng {{"mien": [{{"id": mã mục, "mien": mã miền hoặc null, "tin_cay": số}}]}}.

CÁC MIỀN:
{mien}

CÁC MỤC:
{muc}"""


def _owners(doc: dict) -> dict:
    o = doc.get("owners")
    return o if isinstance(o, dict) else {}


def kiem_owners(owners: dict, tai_khoan_co: dict[str, str] | None = None) -> dict:
    """Chuẩn hoá và kiểm `owners`; sai thì ValueError. `tai_khoan_co` ({tên: vai trò}, chế độ server): mỗi owner phải là
    tài khoản có thật với vai trò duyet hoặc quan_tri."""
    if not isinstance(owners, dict):
        raise ValueError("owners phải là {mã miền: {...}}.")
    out = {}
    for ma, v in owners.items():
        if not isinstance(ma, str) or not _MA.match(ma):
            raise ValueError(f"Mã miền {ma!r} chỉ gồm chữ thường không dấu, số và _.")
        if not isinstance(v, dict) or not isinstance(v.get("nguoi", []), list) \
                or not isinstance(v.get("nguon", []), list):
            raise ValueError(f"Miền {ma}: cần {{'ten', 'nguoi': [...], 'nguon': [...]}}.")
        nguoi = [str(x).strip() for x in v.get("nguoi", []) if str(x).strip()]
        nguon = [str(x).strip() for x in v.get("nguon", []) if str(x).strip()]
        if tai_khoan_co is not None:
            for n in nguoi:
                if n not in tai_khoan_co:
                    raise ValueError(f"Miền {ma}: không có tài khoản {n}.")
                if tai_khoan_co[n] not in ("duyet", "quan_tri"):
                    raise ValueError(f"Miền {ma}: tài khoản {n} chỉ có quyền xem, không duyệt được.")
        out[ma] = {"ten": str(v.get("ten") or ma).strip(), "nguoi": nguoi, "nguon": nguon}
    return out


def dat_owners(domain: str, owners: dict, *, tai_khoan_co: dict[str, str] | None = None) -> dict:
    """Ghi `owners` của bộ. Trả owners đã chuẩn hoá và số mục chờ duyệt vừa chuyển sang hàng chung (miền mất owner)."""
    moi = kiem_owners(owners, tai_khoan_co)
    with store._LOCK:
        doc = store.load(domain)
        cho = [i for i in doc["items"] if i.get("status", "de_xuat") == "de_xuat"]
        truoc = sum(1 for i in cho if store.chu_mien(doc, i) is not None)
        doc["owners"] = moi
        sau = sum(1 for i in cho if store.chu_mien(doc, i) is not None)
        store._save(domain, doc)
    return {"owners": moi, "chuyen_hang_chung": max(0, truoc - sau)}


def _ten_nguon(it: dict) -> list[str]:
    """Tên tệp và tên bảng mà mục dựa vào, để so với mẫu `nguon` của từng miền."""
    ra = []
    for k in ("source", "source_ct"):
        src = it.get(k) if isinstance(it.get(k), dict) else {}
        if src.get("file"):
            ra.append(src["file"])
        m = _BANG_TRONG_DONG.match(src.get("quote") or "")
        if m:
            ra.append(m.group(1))
    if it.get("kind") == "anh_xa" and it.get("cot"):
        ra.append(it["cot"].split(".")[0])
    return ra


def mien_theo_luat(owners: dict, it: dict) -> str | None:
    """Miền duy nhất có mẫu khớp tên tệp/bảng của mục; không khớp hay khớp nhiều miền thì None."""
    ten = [t.lower() for t in _ten_nguon(it)]
    khop = {ma for ma, v in owners.items()
            if any(fnmatch.fnmatchcase(t, mau.lower()) for mau in v.get("nguon", []) for t in ten)}
    return khop.pop() if len(khop) == 1 else None


def gan_mien(domain: str, *, runner: Callable[[str], str] | None = None, ids: list[str] | None = None,
             dung_llm: bool = True, lo: int = LO, progress: Callable[[str], None] = lambda s: None) -> dict:
    """Gán miền cho mục chưa gán (chưa có `mien_boi`), hoặc đúng các mục trong `ids`. Mục đã gán theo luật không bị
    model ghi đè. Trả {"luat", "llm", "khong_ro"}: số mục gán theo luật, số mục model trả lời, số mục model không chắc."""
    doc = store.load(domain)
    owners = _owners(doc)
    if not owners:
        raise ValueError("Bộ này chưa khai miền và owner.")
    can = set(ids) if ids is not None else None
    chon = [i for i in doc["items"] if i.get("status") != "da_bo"
            and (i["id"] in can if can is not None else "mien_boi" not in i)
            and i.get("mien_boi") != "luat"]
    gan: dict[str, tuple[str | None, str]] = {}
    con = []
    for it in chon:
        m = mien_theo_luat(owners, it)
        if m:
            gan[it["id"]] = (m, "luat")
        else:
            con.append(it)
    kq = {"luat": len(gan), "llm": 0, "khong_ro": 0}
    if con and dung_llm:
        if runner is None:
            from .extract import _mac_dinh
            runner = _mac_dinh()
        ds_mien = "\n".join(f"- {ma}: {v['ten']}" + (f" (nguồn: {', '.join(v['nguon'])})" if v["nguon"] else "")
                            for ma, v in owners.items())
        cac_lo = [con[k:k + lo] for k in range(0, len(con), lo)]
        for n, lot in enumerate(cac_lo, 1):
            progress(f"Gán miền: lô {n}/{len(cac_lo)}")
            muc = "\n".join(json.dumps({"id": i["id"], "ten": i.get("name"), "dinh_nghia": i.get("definition") or "",
                                        "cau_trich": (i.get("source") or {}).get("quote") or ""}, ensure_ascii=False)
                            for i in lot)
            text = runner(PROMPT.format(mien=ds_mien, muc=muc))
            s, e = text.find("{"), text.rfind("}")
            try:
                tra = json.loads(text[s:e + 1]).get("mien", []) if s >= 0 and e > s else []
            except ValueError:
                tra = []
            trong_lo = {i["id"] for i in lot}
            for x in tra if isinstance(tra, list) else []:
                if not isinstance(x, dict) or x.get("id") not in trong_lo or x["id"] in gan:
                    continue
                try:
                    tc = max(0.0, min(1.0, float(x.get("tin_cay"))))
                except (TypeError, ValueError):
                    tc = 0.0
                m = x.get("mien") if x.get("mien") in owners and tc >= NGUONG_TIN_CAY else None
                gan[x["id"]] = (m, f"llm:{tc:g}")
                kq["llm"] += 1
                kq["khong_ro"] += m is None
    _ghi(domain, gan)
    return kq


def _ghi(domain: str, gan: dict[str, tuple[str | None, str]]) -> None:
    if not gan:
        return
    with store._LOCK:
        doc = store.load(domain)
        for it in doc["items"]:
            if it["id"] in gan and not (it.get("mien_boi") == "luat" and gan[it["id"]][1] != "luat"):
                it["mien"], it["mien_boi"] = gan[it["id"]]
        store._save(domain, doc)


def hang_cho(doc: dict, ten: str, *, quan_tri: bool) -> dict:
    """Mục chờ duyệt mà `ten` quyết định được: của miền mình và hàng chung (quản trị: tất cả)."""
    ids, chung = [], 0
    for it in doc["items"]:
        if it.get("status", "de_xuat") != "de_xuat":
            continue
        chu = store.chu_mien(doc, it)
        if chu is None:
            chung += 1
        if quan_tri or chu is None or ten in chu:
            ids.append(it["id"])
    return {"ids": ids, "chung": chung}
