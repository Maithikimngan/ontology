"""tn11: mâu thuẫn cài sẵn, đo recall/precision của cờ mâu thuẫn.

Nền là bản chép của `workspaces/demo-sau-buoc-2` (146 mục), duyệt hết. Thêm tài liệu biến thể
`du-lieu/tn11/cap-nhat-quy-trinh.md` (15 câu nói trái một mục đã có, 8 câu trong đó nhắm mục ở vị trí > 60 theo thứ tự
lưu, và 5 câu gần giống mà không trái), rồi đề xuất trên riêng tài liệu đó với ngưỡng thu nhỏ `toi_da_da_co = 60`
(tương đương ngưỡng 200 trên bộ lớn). Ba điều kiện, mỗi điều kiện 3 lượt, mỗi lượt một bản chép mới:

- a: 60 mục đầu theo thứ tự lưu (hành vi cũ `ds[:200]`, script tự dựng danh sách thay `extract.chon_muc_da_co`);
- b: chọn mục đã có theo độ liên quan (`extract.chon_muc_da_co`);
- c: như b, thêm lượt `extract.ra_soat_mau_thuan`.

Đo: recall = câu mâu thuẫn có cờ khớp mục chính / 15 (tách 7 trong ngưỡng, 8 ngoài ngưỡng); precision = cờ mới khớp
đáp án / cờ mới (không tính cờ kế thừa, vì cờ kế thừa sinh ra từ một cờ khác); báo nhầm = câu nhiễu có cờ / 5.

    uv run python paper/experiments/tn11_mau_thuan.py --tran-usd 15        # chạy thật (tốn hạn mức)
    uv run python paper/experiments/tn11_mau_thuan.py --kho                # chạy khô: runner giả, thư mục tạm, không gọi model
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


def kiem_dap_an(dap_an: dict, van_ban: str) -> None:
    """Đáp án phải khớp nền: mọi câu có trong tài liệu biến thể, mọi mã mục có thật, và cờ `ngoai_nguong` đúng với vị trí
    của mục trong thứ tự lưu (sau khi duyệt hết, mọi mục đều còn dùng nên thứ tự này là thứ tự `known` của `propose`)."""
    from studio import sources, store
    doc = store.load(BO)
    vi_tri = {i["id"]: n for n, i in enumerate(i for i in doc["items"] if i.get("status") != "da_bo")}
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

def _khop(co: dict, ma_muc: set[str], cau: str, ten_tl: str, theo_ma: dict[str, dict]) -> bool:
    """Cờ nối một mục trong `ma_muc` với câu `cau` của tài liệu biến thể, theo một trong hai chiều:
    thuận: cờ trên mục đã có, câu trích là câu biến thể (đề xuất báo kiểu này);
    ngược: cờ trên mục mới trích từ câu biến thể, câu trích của cờ là câu của mục đã có (rà soát có thể báo kiểu này)."""
    from studio import sources
    src = co.get("source") or {}
    if co["item"] in ma_muc and src.get("file") == ten_tl and sources.trung_trich(src.get("quote") or "", cau):
        return True
    muc = theo_ma.get(co["item"]) or {}
    src_muc = muc.get("source") or {}
    if src_muc.get("file") != ten_tl or not sources.trung_trich(src_muc.get("quote") or "", cau):
        return False
    for ma in ma_muc:
        goc = (theo_ma.get(ma) or {}).get("source") or {}
        if goc.get("file") == src.get("file") and sources.trung_trich(goc.get("quote") or "", src.get("quote") or ""):
            return True
    return False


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
    truc_tiep = [c for c in co_moi if not c.get("ke_thua")]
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
        "precision": dung / len(truc_tiep) if truc_tiep else None,
        "bao_nham_nhieu": sum(nhieu_co_co.values()) / len(dap_an["nhieu"]),
        "so_co_moi": len(co_moi),
        "so_co_truc_tiep": len(truc_tiep),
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
        print(f"bỏ qua {ten}: đã có kết quả", flush=True)
        return None
    from studio import sources, store
    ws = goc_ws / f"tn11-luot{luot}-{dk}"
    chep_nen(ws)
    nen = duyet_het()
    tl = DU_LIEU / dap_an["tai_lieu"]
    sources.add(BO, tl.name, tl.read_bytes())
    kiem_dap_an(dap_an, sources.text_of(BO, tl.name))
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


def tong_hop(dk_list: list[str], so_luot: int, model: str) -> dict:
    """Gộp các tệp `tn11_luot<k>_<dk>.json` đã có thành bảng tb ± độ lệch."""
    bang = {}
    for dk in dk_list:
        cac = []
        for k in range(1, so_luot + 1):
            p = common.KQ / f"{_ten_kq(k, dk)}.json"
            if p.exists():
                cac.append(json.loads(p.read_text(encoding="utf-8")))
        if not cac:
            continue
        do = [c["do"] for c in cac]
        bang[dk] = {
            "so_luot_da_chay": len(cac),
            **{khoa: tom_tat([x[khoa] for x in do if x[khoa] is not None])
               for khoa in ("recall", "recall_trong_nguong", "recall_ngoai_nguong", "recall_ke_ca_muc_cung_dung",
                            "precision", "bao_nham_nhieu", "so_co_truc_tiep", "so_co_ke_thua")},
            "precision_khong_co_co": sum(x["precision"] is None for x in do),
            "chi_phi_usd": tom_tat([c["chi_phi_usd"] for c in cac]),
        }
    return {"meta": meta(model, so_luot), "nguong": NGUONG,
            "ghi_chu": "a = 60 mục đầu theo thứ tự lưu; b = chọn theo liên quan; c = b + rà soát mâu thuẫn. "
                       "Precision không tính cờ kế thừa. recall chỉ tính cờ trên mục chính của câu.",
            "bang": bang}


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
    a = ap.parse_args(argv)

    dap_an = doc_dap_an()
    ngansach = Ngansach(a.tran_usd)
    model = a.model or "mac-dinh-cua-cli"
    tam = None
    if a.kho:
        tam = Path(tempfile.mkdtemp(prefix="tn11-kho-"))
        common.KQ = tam / "ket-qua"
        goc_ws = tam / "workspaces"
        runner = runner_gia(dap_an, ngansach)
        model = "gia"
    else:
        goc_ws = GOC / "workspaces"
        runner = ngansach.runner(a.model or None, nhan="tn11")

    # Bộ thử lưu trước khi chạy bộ kiểm nào; đã có thì giữ nguyên.
    if not da_co("tn11_bo_thu"):
        ghi_ket_qua("tn11_bo_thu", {"meta": meta(model, a.luot), "dap_an": dap_an,
                                    "tai_lieu": (DU_LIEU / dap_an["tai_lieu"]).read_text(encoding="utf-8")})
    try:
        for k in range(1, a.luot + 1):
            for dk in a.dk:
                mot_luot(k, dk, runner=runner, dap_an=dap_an, goc_ws=goc_ws, model=model, chay_lai=a.chay_lai)
        bang = tong_hop(a.dk, a.luot, model)
        ghi_ket_qua("tn11_bang", bang, chay_lai=True)
        print(json.dumps(bang["bang"], ensure_ascii=False, indent=1), flush=True)
        if a.kho:
            # Runner giả chỉ thấy mục có trong prompt: a không thể bắt câu ngoài ngưỡng, b và c phải bắt hơn a.
            b = bang["bang"]
            if "a" in b:
                assert b["a"]["recall_ngoai_nguong"]["tb"] == 0.0, "a thấy mục ngoài ngưỡng: danh sách cũ dựng sai"
            for dk in ("b", "c"):
                if dk in b and "a" in b:
                    assert b[dk]["recall"]["tb"] > b["a"]["recall"]["tb"], f"{dk} không bắt hơn a"
            print("chạy khô xong (thư mục tạm đã xoá)", flush=True)
    finally:
        if tam is not None:
            shutil.rmtree(tam, ignore_errors=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
