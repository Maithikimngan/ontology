"""tn11: mâu thuẫn cài sẵn, đo recall/precision của cờ mâu thuẫn.

Nền là bản chép của `workspaces/demo-sau-buoc-2` (146 mục), duyệt hết. Thêm tài liệu biến thể
`du-lieu/tn11/cap-nhat-quy-trinh.md` (15 câu nói trái một mục đã có, 8 câu trong đó nhắm mục ở vị trí > 60 theo thứ tự
lưu, và 5 câu gần giống mà không trái), rồi đề xuất trên riêng tài liệu đó với ngưỡng thu nhỏ `toi_da_da_co = 60`
(tương đương ngưỡng 200 trên bộ lớn). Ba điều kiện, mỗi điều kiện 3 lượt, mỗi lượt một bản chép mới:

- a: 60 mục đầu theo thứ tự lưu (hành vi cũ `ds[:200]`, script tự dựng danh sách thay `extract.chon_muc_da_co`);
- b: chọn mục đã có theo độ liên quan (`extract.chon_muc_da_co`);
- c: như b, thêm lượt `extract.ra_soat_mau_thuan`.

Đo: recall = câu mâu thuẫn có cờ khớp mục chính / 15 (tách 7 trong ngưỡng, 8 ngoài ngưỡng); precision = cờ mới khớp
đáp án / cờ mới dính tài liệu biến thể (không tính cờ kế thừa, vì cờ kế thừa sinh ra từ một cờ khác, và cờ giữa hai mục
nền, vì đáp án không phủ loại này); báo nhầm = câu nhiễu có cờ / 5.

    uv run python paper/experiments/tn11_mau_thuan.py --tran-usd 15        # chạy thật (tốn hạn mức)
    uv run python paper/experiments/tn11_mau_thuan.py --kho                # chạy khô: runner giả, thư mục tạm, không gọi model
    uv run python paper/experiments/tn11_mau_thuan.py --cham-lai           # chấm lại từ workspace đã lưu, không gọi model
"""
from __future__ import annotations

import argparse
import contextlib
import json
import os
import re
import shutil
import sys
import tempfile
from pathlib import Path
from typing import Callable

import common
from common import GOC, SO_GOI, Ngansach, da_co, ghi_ket_qua, meta, tom_tat

BO = "thue"
NEN = GOC / "workspaces" / "demo-sau-buoc-2"
DU_LIEU = GOC / "du-lieu" / "tn11"
NGUONG = 60
DIEU_KIEN = ("a", "b", "c")
SO_LUOT = 3
NGUOI_DUYET = "tn11"


def doc_dap_an() -> dict:
    return json.loads((DU_LIEU / "dap_an.json").read_text(encoding="utf-8"))


def _ten_kq(luot: int, dk: str) -> str:
    return f"tn11_luot{luot}_{dk}"


def _doc_kq(ten: str) -> dict | None:
    p = common.KQ / f"{ten}.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


# ---------------------------------------------------------------- dựng nền

def chep_nen(dich: Path) -> None:
    """Chép workspace đã commit sang `dich` (xoá bản cũ nếu có); không bao giờ làm trên `NEN`."""
    if dich.exists():
        shutil.rmtree(dich)
    dich.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(NEN, dich)
    os.environ["ONTO_DATA"] = str(dich)


def duyet_het() -> dict:
    """Duyệt mọi mục của nền. Mục có cờ mở hay độ chắc `mau_thuan` thì đồng ý từng mục kèm căn cứ."""
    from studio import store
    doc = store.load(BO)
    kq = store.duyet_tat_ca(BO, [i["id"] for i in doc["items"]], by=NGUOI_DUYET)
    con_lai = [i["id"] for i in store.load(BO)["items"] if i.get("status", "de_xuat") == "de_xuat"]
    for ma in con_lai:
        store.decide(BO, ma, "dong_y", by=NGUOI_DUYET, note="tn11: duyệt nền để đo cờ mâu thuẫn mới")
    return dict(kq, dong_y_kem_can_cu=len(con_lai))


def kiem_dap_an(dap_an: dict, van_ban: str, items: list[dict]) -> None:
    """Đáp án phải khớp nền: mọi câu có trong tài liệu biến thể, mọi mã mục có thật, và cờ `ngoai_nguong` đúng với vị trí
    của mục trong thứ tự lưu (sau khi duyệt hết, mọi mục đều còn dùng nên thứ tự này là thứ tự `known` của `propose`).
    Duyệt không đổi thứ tự và không bỏ mục nào, nên kiểm trên `NEN` chưa duyệt cũng cho cùng kết quả."""
    from studio import sources
    vi_tri = {i["id"]: n for n, i in enumerate(i for i in items if i.get("status") != "da_bo")}
    loi = []
    for c in dap_an["mau_thuan"] + dap_an["nhieu"]:
        if not sources.locate(van_ban, c["cau"]):
            loi.append(f"{c['ma']}: câu không có trong tài liệu biến thể")
    for c in dap_an["mau_thuan"]:
        for ma in [c["ma_muc"], *c["ma_cung_dung"]]:
            if ma not in vi_tri:
                loi.append(f"{c['ma']}: không có mục {ma}")
        if c["ma_muc"] in vi_tri and (vi_tri[c["ma_muc"]] >= dap_an["nguong"]) != c["ngoai_nguong"]:
            loi.append(f"{c['ma']}: mục {c['ma_muc']} ở vị trí {vi_tri[c['ma_muc']]}, cờ ngoai_nguong sai")
    for c in dap_an["nhieu"]:
        if c["ma_muc_gan"] not in vi_tri:
            loi.append(f"{c['ma']}: không có mục {c['ma_muc_gan']}")
    if loi:
        raise SystemExit("Đáp án không khớp nền:\n" + "\n".join(loi))


# ---------------------------------------------------------------- điều kiện

def _chon_theo_thu_tu(van_ban: str, known: dict, da_bo: dict, toi_da: int = NGUONG) -> list[str]:
    """Hành vi cũ: `toi_da` mục đầu theo thứ tự lưu (mục còn dùng trước, mục đã bỏ sau), không xét độ liên quan."""
    tat_ca = list(known) + [k for k in da_bo if k not in known]
    return tat_ca[:max(toi_da, 0)]


@contextlib.contextmanager
def _che_do_cu():
    from studio import extract
    goc = extract.chon_muc_da_co
    extract.chon_muc_da_co = _chon_theo_thu_tu
    try:
        yield
    finally:
        extract.chon_muc_da_co = goc


def chay_dieu_kien(dk: str, ten_tl: str, runner: Callable[[str], str]) -> dict:
    from studio import extract
    ngu_canh = _che_do_cu() if dk == "a" else contextlib.nullcontext()
    with ngu_canh:
        de_xuat = extract.propose(BO, [ten_tl], runner=runner, toi_da_da_co=NGUONG,
                                  progress=lambda s: print(f"  [{dk}] {s}", flush=True))
    ra_soat = None
    if dk == "c":
        ra_soat = extract.ra_soat_mau_thuan(BO, runner=runner, toi_da_da_co=NGUONG,
                                            progress=lambda s: print(f"  [{dk}] {s}", flush=True))
    return {"de_xuat": {"them": de_xuat["added"], "trung_ma": de_xuat["skipped"], "so_khoi": de_xuat["parts"],
                        "co": de_xuat["flags"], "muc_da_co_dua_vao": de_xuat["muc_da_co_dua_vao"],
                        "bi_loai": de_xuat["rejected"]},
            "ra_soat": ra_soat}


# ---------------------------------------------------------------- chấm

def _muc_duoc_trich(src: dict, theo_ma: dict[str, dict]) -> set[str]:
    """Các mục mà câu trích `src` của một cờ chỉ tới. Rà soát chép nguyên văn câu trích của mục nói trái, nên trước hết lấy
    các mục có câu trích trùng hẳn (sau chuẩn hoá); chỉ khi không có mục nào như vậy mới lấy theo `trung_trich` (câu này
    nằm trong câu kia). Không lấy thẳng theo `trung_trich`: câu trích của một mục có thể chứa trọn câu trích ngắn của mục
    khác (vd. `luat_xu_ly_khieu_nai` chứa câu của `qh_truong_nhom_dong_khieu_nai`), và cờ chỉ tới mục ngắn kia sẽ bị
    tính nhầm cho mục dài."""
    from studio import sources
    q, f = sources._norm(src.get("quote") or ""), src.get("file")
    if not q:
        return set()
    cung_tep = {ma: (m.get("source") or {}) for ma, m in theo_ma.items() if (m.get("source") or {}).get("file") == f}
    trung_han = {ma for ma, s in cung_tep.items() if sources._norm(s.get("quote") or "") == q}
    if trung_han:
        return trung_han
    return {ma for ma, s in cung_tep.items() if sources.trung_trich(s.get("quote") or "", q)}


def _khop(co: dict, ma_muc: set[str], cau: str, ten_tl: str, theo_ma: dict[str, dict]) -> bool:
    """Cờ nối một mục trong `ma_muc` với câu `cau` của tài liệu biến thể, theo một trong hai chiều:
    thuận: cờ trên mục đã có, câu trích là câu biến thể (đề xuất báo kiểu này);
    ngược: cờ trên mục mới trích từ câu biến thể, câu trích của cờ chỉ tới một mục trong `ma_muc` (rà soát có thể báo
    kiểu này; xem `_muc_duoc_trich`)."""
    from studio import sources
    src = co.get("source") or {}
    if co["item"] in ma_muc and src.get("file") == ten_tl and sources.trung_trich(src.get("quote") or "", cau):
        return True
    muc = theo_ma.get(co["item"]) or {}
    src_muc = muc.get("source") or {}
    if src_muc.get("file") != ten_tl or not sources.trung_trich(src_muc.get("quote") or "", cau):
        return False
    return bool(_muc_duoc_trich(src, theo_ma) & ma_muc)


def _lien_quan(co: dict, ten_tl: str, theo_ma: dict[str, dict]) -> bool:
    """Cờ có dính tới tài liệu biến thể không (câu trích của cờ, hoặc mục mang cờ, lấy từ tài liệu đó). Cờ không dính là
    cờ giữa hai mục nền, rà soát ở điều kiện c có thể tìm ra; đáp án không phủ loại cờ này nên không tính vào precision."""
    if (co.get("source") or {}).get("file") == ten_tl:
        return True
    return ((theo_ma.get(co["item"]) or {}).get("source") or {}).get("file") == ten_tl


def _dinh_cau(co: dict, cau: str, ten_tl: str, theo_ma: dict[str, dict]) -> bool:
    """Cờ có dính tới câu `cau` không (qua câu trích của cờ hoặc câu trích của mục mang cờ)."""
    from studio import sources
    for src in (co.get("source") or {}, (theo_ma.get(co["item"]) or {}).get("source") or {}):
        if src.get("file") == ten_tl and sources.trung_trich(src.get("quote") or "", cau):
            return True
    return False


def cham(doc: dict, co_moi: list[dict], dap_an: dict) -> dict:
    ten_tl = dap_an["tai_lieu"]
    theo_ma = {i["id"]: i for i in doc["items"]}
    # Cờ kế thừa không tính ở đâu cả: nó do `_co_ke_thua` chép máy móc từ một cờ trực tiếp, và cờ trực tiếp đó đã được
    # chấm (chiều ngược của `_khop` bắt đúng trường hợp cờ kế thừa rơi vào mục chính).
    truc_tiep = [c for c in co_moi if not c.get("ke_thua")]
    lien_quan = [c for c in truc_tiep if _lien_quan(c, ten_tl, theo_ma)]
    bat = {c["ma"]: any(_khop(f, {c["ma_muc"]}, c["cau"], ten_tl, theo_ma) for f in truc_tiep)
           for c in dap_an["mau_thuan"]}
    bat_rong = {c["ma"]: any(_khop(f, {c["ma_muc"], *c["ma_cung_dung"]}, c["cau"], ten_tl, theo_ma) for f in truc_tiep)
                for c in dap_an["mau_thuan"]}
    nhieu_co_co = {c["ma"]: any(_dinh_cau(f, c["cau"], ten_tl, theo_ma) for f in truc_tiep) for c in dap_an["nhieu"]}

    phan_loai = []
    dung = 0
    for f in co_moi:
        if f.get("ke_thua"):
            loai = "ke_thua"
        elif not _lien_quan(f, ten_tl, theo_ma):
            loai = "nen_nen"
        else:
            trung = [c["ma"] for c in dap_an["mau_thuan"]
                     if _khop(f, {c["ma_muc"], *c["ma_cung_dung"]}, c["cau"], ten_tl, theo_ma)]
            nhieu = [c["ma"] for c in dap_an["nhieu"] if _dinh_cau(f, c["cau"], ten_tl, theo_ma)]
            loai = "dung" if trung else ("nhieu" if nhieu else "khac")
            dung += bool(trung)
        phan_loai.append({"muc": f["item"], "loai": loai, "by": f.get("by"), "ghi_chu": f.get("note"),
                          "nguon": {k: (f.get("source") or {}).get(k) for k in ("file", "line", "quote")}})

    trong = [c["ma"] for c in dap_an["mau_thuan"] if not c["ngoai_nguong"]]
    ngoai = [c["ma"] for c in dap_an["mau_thuan"] if c["ngoai_nguong"]]
    n = len(dap_an["mau_thuan"])
    return {
        "recall": sum(bat.values()) / n,
        "recall_trong_nguong": sum(bat[m] for m in trong) / len(trong) if trong else None,
        "recall_ngoai_nguong": sum(bat[m] for m in ngoai) / len(ngoai) if ngoai else None,
        "recall_ke_ca_muc_cung_dung": sum(bat_rong.values()) / n,
        "precision": dung / len(lien_quan) if lien_quan else None,
        "bao_nham_nhieu": sum(nhieu_co_co.values()) / len(dap_an["nhieu"]),
        "so_co_moi": len(co_moi),
        "so_co_truc_tiep": len(truc_tiep),
        "so_co_lien_quan": len(lien_quan),
        "so_co_nen_nen": len(truc_tiep) - len(lien_quan),
        "so_co_ke_thua": len(co_moi) - len(truc_tiep),
        "so_co_dung": dung,
        "cau_bat_duoc": bat,
        "cau_nhieu_bi_co": nhieu_co_co,
        "co": phan_loai,
    }


# ---------------------------------------------------------------- một lượt

def mot_luot(luot: int, dk: str, *, runner: Callable[[str], str], dap_an: dict, goc_ws: Path,
             model: str, chay_lai: bool) -> dict | None:
    ten = _ten_kq(luot, dk)
    if da_co(ten) and not chay_lai:  # kiểm trước khi gọi model
        cu = _doc_kq(ten)["meta"]["model"]
        if cu != model:
            raise SystemExit(f"{ten} đã có kết quả của model {cu!r}, khác {model!r}: thêm --chay-lai để chạy lại cả bộ.")
        print(f"bỏ qua {ten}: đã có kết quả", flush=True)
        return None
    from studio import sources, store
    ws = goc_ws / f"tn11-luot{luot}-{dk}"
    chep_nen(ws)
    nen = duyet_het()
    tl = DU_LIEU / dap_an["tai_lieu"]
    sources.add(BO, tl.name, tl.read_bytes())
    kiem_dap_an(dap_an, sources.text_of(BO, tl.name), store.load(BO)["items"])
    so_co_nen = len(store.load(BO).get("flags", []))
    goi_dau = len(SO_GOI)
    print(f"{ten}: bắt đầu", flush=True)
    chay = chay_dieu_kien(dk, tl.name, runner)
    doc = store.load(BO)
    co_moi = doc.get("flags", [])[so_co_nen:]
    goi = SO_GOI[goi_dau:]
    kq = {
        "meta": meta(model, 1),
        "luot": luot,
        "dieu_kien": dk,
        "workspace": ws.relative_to(GOC).as_posix() if ws.is_relative_to(GOC) else ws.name,
        "nen": dict(nen, so_muc=len(doc["items"]) - chay["de_xuat"]["them"], so_co_cu=so_co_nen),
        **chay,
        "do": cham(doc, co_moi, dap_an),
        "loi_goi": goi,
        "chi_phi_usd": round(sum(g.get("chi_phi_usd") or 0 for g in goi), 4),
    }
    ghi_ket_qua(ten, kq, chay_lai=True)
    d = kq["do"]
    print(f"{ten}: recall {d['recall']:.2f} (ngoài ngưỡng {d['recall_ngoai_nguong']:.2f}), "
          f"precision {d['precision']}, báo nhầm {d['bao_nham_nhieu']:.2f}", flush=True)
    return kq


def tong_hop(so_luot: int) -> dict:
    """Gộp mọi tệp `tn11_luot<k>_<dk>.json` đã có (đủ ba điều kiện, kể cả điều kiện không chạy lần này, để chạy lẻ một
    điều kiện không xoá các điều kiện khác khỏi bảng) thành bảng tb ± độ lệch. Các tệp phải cùng một model."""
    bang = {}
    models = set()
    for dk in DIEU_KIEN:
        cac = [c for k in range(1, so_luot + 1) if (c := _doc_kq(_ten_kq(k, dk)))]
        if not cac:
            continue
        models |= {c["meta"]["model"] for c in cac}
        do = [c["do"] for c in cac]
        bang[dk] = {
            "so_luot_da_chay": len(cac),
            **{khoa: tom_tat([x[khoa] for x in do if x.get(khoa) is not None])
               for khoa in ("recall", "recall_trong_nguong", "recall_ngoai_nguong", "recall_ke_ca_muc_cung_dung",
                            "precision", "bao_nham_nhieu", "so_co_truc_tiep", "so_co_lien_quan", "so_co_nen_nen",
                            "so_co_ke_thua")},
            "precision_khong_co_co": sum(x["precision"] is None for x in do),
            "chi_phi_usd": tom_tat([c["chi_phi_usd"] for c in cac]),
            "cham_lai": sum("cham_lai" in c for c in cac),
        }
    if len(models) > 1:
        raise SystemExit(f"Các tệp tn11_luot*.json thuộc nhiều model {sorted(models)}: chạy lại cả bộ với --chay-lai.")
    lan_chay = sorted({(c["meta"]["commit"] or "", c["meta"]["claude_version"] or "", c["meta"]["chay_luc"][:10])
                       for dk in DIEU_KIEN for k in range(1, so_luot + 1)
                       for c in [_doc_kq(_ten_kq(k, dk))] if c})
    return {"meta": meta(models.pop() if models else "", so_luot), "nguong": NGUONG,
            "cac_lan_chay": [{"commit": a, "claude_version": b, "ngay": n} for a, b, n in lan_chay],
            "ghi_chu": "a = 60 mục đầu theo thứ tự lưu; b = chọn theo liên quan; c = b + rà soát mâu thuẫn. "
                       "Precision không tính cờ kế thừa và cờ giữa hai mục nền (so_co_nen_nen). "
                       "recall chỉ tính cờ trên mục chính của câu.",
            "bang": bang}


def cham_lai(so_luot: int, goc_ws: Path, dap_an: dict) -> None:
    """Chấm lại các lượt đã chạy theo đáp án và cách chấm hiện tại, từ workspace đã lưu, không gọi model. Cờ mới của lượt
    là `flags[so_co_cu:]` trong `ontology.json` của workspace lượt đó. Câu trong đáp án mà tài liệu biến thể của lượt
    không có (đáp án đã sửa câu sau khi chạy) được ghi vào `cham_lai.cau_khong_co_trong_tai_lieu`: số đo trên câu đó
    không còn đúng, cần chạy thật lại."""
    from datetime import datetime, timezone
    from studio import sources, store
    for k in range(1, so_luot + 1):
        for dk in DIEU_KIEN:
            ten = _ten_kq(k, dk)
            kq = _doc_kq(ten)
            if kq is None:
                continue
            ws = goc_ws / f"tn11-luot{k}-{dk}"
            if not (ws / BO / "ontology.json").exists():
                raise SystemExit(f"{ten}: không có workspace {ws}")
            os.environ["ONTO_DATA"] = str(ws)
            doc = store.load(BO)
            co_moi = doc.get("flags", [])[kq["nen"]["so_co_cu"]:]
            do_cu = kq.get("cham_lai", {}).get("do_luc_chay") or kq["do"]
            if len(co_moi) != do_cu["so_co_moi"]:
                raise SystemExit(f"{ten}: workspace có {len(co_moi)} cờ mới, kết quả ghi {do_cu['so_co_moi']}")
            van_ban = sources.text_of(BO, dap_an["tai_lieu"])
            thieu = [c["ma"] for c in dap_an["mau_thuan"] + dap_an["nhieu"] if not sources.locate(van_ban, c["cau"])]
            kq["cham_lai"] = {"luc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                              "commit": common._commit_hien_tai(), "cau_khong_co_trong_tai_lieu": thieu,
                              "do_luc_chay": do_cu}
            kq["do"] = cham(doc, co_moi, dap_an)
            ghi_ket_qua(ten, kq, chay_lai=True)
            d = kq["do"]
            print(f"{ten}: chấm lại recall {d['recall']:.2f}, precision {d['precision']}, "
                  f"báo nhầm {d['bao_nham_nhieu']:.2f}" + (f", câu không có trong tài liệu: {thieu}" if thieu else ""),
                  flush=True)


# ---------------------------------------------------------------- runner giả cho chạy khô

def _co_trong(ma: str, prompt: str) -> bool:
    """Mã mục có trong prompt: dạng `ma (tên)` của danh sách mục đã có, hoặc `"ma"` trong JSON của lô rà soát."""
    return bool(re.search(rf'(?<![a-z0-9_]){re.escape(ma)} \(', prompt)) or f'"{ma}"' in prompt


def runner_gia(dap_an: dict, ngansach: Ngansach) -> Callable[[str], str]:
    """Báo mâu thuẫn cho mọi câu đáp án mà mục chính có mặt trong prompt, và một cờ nhầm trên câu nhiễu đầu tiên.
    Nhờ vậy điều kiện a (không thấy mục ngoài ngưỡng) phải ra recall ngoài ngưỡng bằng 0."""
    ten_tl = dap_an["tai_lieu"]

    def chay(prompt: str) -> str:
        ngansach.cong(0.0)
        SO_GOI.append({"nhan": "gia", "model": [], "chi_phi_usd": 0.0, "giay": 0.0, "ky_tu_prompt": len(prompt)})
        co = [{"id": c["ma_muc"], "file": ten_tl, "quote": c["cau"], "note": "giả"}
              for c in dap_an["mau_thuan"] if _co_trong(c["ma_muc"], prompt)]
        n1 = dap_an["nhieu"][0]
        if _co_trong(n1["ma_muc_gan"], prompt):
            co.append({"id": n1["ma_muc_gan"], "file": ten_tl, "quote": n1["cau"], "note": "giả, nhầm"})
        if "CÁC MỤC TRONG LÔ" in prompt:
            return json.dumps({"conflicts": co}, ensure_ascii=False)
        return json.dumps({"items": [], "conflicts": co}, ensure_ascii=False)

    return chay


# ---------------------------------------------------------------- main

def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--dk", nargs="+", choices=DIEU_KIEN, default=list(DIEU_KIEN))
    ap.add_argument("--luot", type=int, default=SO_LUOT)
    ap.add_argument("--tran-usd", type=float, default=15.0)
    ap.add_argument("--model", default="")
    ap.add_argument("--chay-lai", action="store_true")
    ap.add_argument("--kho", action="store_true", help="chạy khô: runner giả, thư mục tạm, không gọi model")
    ap.add_argument("--cham-lai", action="store_true",
                    help="chấm lại các lượt đã chạy từ workspace đã lưu theo đáp án hiện tại, không gọi model")
    a = ap.parse_args(argv)

    dap_an = doc_dap_an()
    tai_lieu = (DU_LIEU / dap_an["tai_lieu"]).read_text(encoding="utf-8")
    ngansach = Ngansach(a.tran_usd)
    model = a.model or "mac-dinh-cua-cli"
    tam = None
    kq_cu, onto_cu = common.KQ, os.environ.get("ONTO_DATA")
    if a.kho:
        tam = Path(tempfile.mkdtemp(prefix="tn11-kho-"))
        common.KQ = tam / "ket-qua"
        goc_ws = tam / "workspaces"
        runner = runner_gia(dap_an, ngansach)
        model = "gia"
    else:
        goc_ws = GOC / "workspaces"
        runner = ngansach.runner(a.model or None, nhan="tn11")

    try:
        if a.cham_lai:
            cham_lai(a.luot, goc_ws, dap_an)
        else:
            # Kiểm đáp án trên nền trước khi lưu bộ thử, để không lưu một đáp án hỏng.
            nen = json.loads((NEN / BO / "ontology.json").read_text(encoding="utf-8"))
            kiem_dap_an(dap_an, tai_lieu, nen["items"])
            # Bộ thử lưu trước khi chạy bộ kiểm nào; đã có mà khác đáp án hay tài liệu hiện tại thì chỉ ghi đè khi chạy lại.
            bo_thu = {"meta": meta(model, a.luot), "dap_an": dap_an, "tai_lieu": tai_lieu}
            if da_co("tn11_bo_thu"):
                cu = json.loads((common.KQ / "tn11_bo_thu.json").read_text(encoding="utf-8"))
                if (cu["dap_an"], cu["tai_lieu"]) != (dap_an, tai_lieu):
                    if not a.chay_lai:
                        raise SystemExit("tn11_bo_thu.json khác đáp án hoặc tài liệu hiện tại: thêm --chay-lai để chạy "
                                         "lại cả bộ.")
                    ghi_ket_qua("tn11_bo_thu", bo_thu, chay_lai=True)
            else:
                ghi_ket_qua("tn11_bo_thu", bo_thu)
            for k in range(1, a.luot + 1):
                for dk in a.dk:
                    mot_luot(k, dk, runner=runner, dap_an=dap_an, goc_ws=goc_ws, model=model, chay_lai=a.chay_lai)
        bang = tong_hop(a.luot)
        ghi_ket_qua("tn11_bang", bang, chay_lai=True)
        print(json.dumps(bang["bang"], ensure_ascii=False, indent=1), flush=True)
        if a.kho and not a.cham_lai:
            # Runner giả chỉ thấy mục có trong prompt: a không thể bắt câu ngoài ngưỡng, b và c phải bắt hơn a.
            b = bang["bang"]
            if "a" in b:
                assert b["a"]["recall_ngoai_nguong"]["tb"] == 0.0, "a thấy mục ngoài ngưỡng: danh sách cũ dựng sai"
            for dk in ("b", "c"):
                if dk in b and "a" in b:
                    assert b[dk]["recall"]["tb"] > b["a"]["recall"]["tb"], f"{dk} không bắt hơn a"
            # Chấm lại từ workspace đã lưu phải ra đúng số đo lúc chạy.
            truoc = {p.name: json.loads(p.read_text(encoding="utf-8"))["do"] for p in common.KQ.glob("tn11_luot*.json")}
            cham_lai(a.luot, goc_ws, dap_an)
            sau = {p.name: json.loads(p.read_text(encoding="utf-8"))["do"] for p in common.KQ.glob("tn11_luot*.json")}
            assert truoc == sau, "chấm lại từ workspace ra khác lúc chạy"
            print("chạy khô xong (thư mục tạm đã xoá)", flush=True)
    finally:
        common.KQ = kq_cu
        if onto_cu is None:
            os.environ.pop("ONTO_DATA", None)
        else:
            os.environ["ONTO_DATA"] = onto_cu
        if tam is not None:
            shutil.rmtree(tam, ignore_errors=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
