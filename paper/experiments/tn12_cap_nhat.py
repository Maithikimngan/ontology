"""tn12: cập nhật khi tài liệu đổi, đo số mục phải duyệt lại và phần chữ gửi model.

Nền là bản chép của `workspaces/demo-sau-buoc-2` (146 mục), duyệt hết. Tài liệu `quy-trinh-lap-to-khai.md` được tải lại
một bản mới mang ba phép sửa cố định (ghi trong `PHEP_SUA`):

1. `sua_so`: đổi một con số trong câu mà một mục trích ("hai mươi phần trăm" -> "mười lăm phần trăm");
2. `chen`: chèn một đoạn mới 5 dòng ở cuối tài liệu;
3. `xoa`: xoá khối 4 dòng (tiêu đề mục 3 và câu mở đầu của nó) mà 2 mục trích.

Đáp án "mục phải duyệt lại" (`DAP_AN`) tính trước từ câu trích: mục có câu trích chồng lên phần chữ bị sửa hay bị xoá.
Mỗi lượt script kiểm lại đáp án trên workspace thật (vị trí câu trích trong bản cũ, và câu trích còn/mất trong bản mới)
rồi mới gọi `extract.cap_nhat`. Đo: `muc_mat_trich` so với đáp án (đúng/thiếu/thừa), số mục mới và mục được đề xuất lại
(thay), ký tự gửi model và chi phí so với chạy `propose` lại cả tài liệu.

Mốc "cả tài liệu" chạy thật: mỗi lượt, ngay sau khi tải bản mới, workspace được chép sang một thư mục riêng; trên bản đó
các mục mất câu trích được mở lại như `cap_nhat` làm, rồi `extract.propose` đọc lại cả tài liệu với cùng `thay_the`, nên
khung prompt cùng loại với `cap_nhat` (cùng hướng dẫn "CẦN ĐỀ XUẤT LẠI"). Ký tự và chi phí của hai bên đều lấy từ nhật
ký lời gọi (`SO_GOI`). Phần khung ngoài tài liệu (hướng dẫn, danh sách mục đã có) vẫn có thể khác nhau vì danh sách mục
đã có được chọn theo khối gửi đi; số ký tự khung của từng bên được ghi riêng. Chi phí CLI phụ thuộc bộ nhớ đệm prompt,
nên thứ tự hai lời gọi đảo theo lượt (lượt lẻ chạy mốc trước, lượt chẵn chạy vùng đổi trước). 3 lượt, mỗi lượt một bản
chép mới.

    uv run python paper/experiments/tn12_cap_nhat.py --tran-usd 5      # chạy thật (tốn hạn mức)
    uv run python paper/experiments/tn12_cap_nhat.py --kho             # chạy khô: runner giả, thư mục tạm, không gọi model
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path
from contextlib import contextmanager
from typing import Callable, Iterator

import common
from common import GOC, SO_GOI, Ngansach, da_co, ghi_ket_qua, meta, tom_tat

BO = "thue"
NEN = GOC / "workspaces" / "demo-sau-buoc-2"
TAI_LIEU = "quy-trinh-lap-to-khai.md"
SO_LUOT = 3
NGUOI_DUYET = "tn12"

DOAN_CHEN = [
    "Phiếu chi là chứng từ ghi khoản tiền hộ kinh doanh đã chi cho hoạt động kinh doanh trong kỳ khai.",
    "Chủ hộ gửi phiếu chi cùng hoá đơn của kỳ qua cổng tải lên của khách hàng.",
    "Kế toán phụ trách lưu phiếu chi trong hồ sơ khách hàng theo từng kỳ khai.",
    "Phiếu chi không được tính vào doanh thu kỳ.",
    "Phiếu chi thiếu chữ ký của chủ hộ phải được gửi lại cho chủ hộ ký trước khi lưu.",
]
KHOI_XOA = [
    "## 3. Vòng đời tờ khai",
    "",
    "Tờ khai đi qua các trạng thái: Nháp, Chờ soát, Chờ chủ hộ xác nhận, Đã xác nhận, Đã nộp, Bị trả lại.",
    "",
]

# Mỗi phép sửa: `neo` là chuỗi duy nhất trong bản cũ đánh dấu chỗ sửa.
#   thay: thay đúng `neo` bằng `moi`;  chen_cuoi: chèn `moi` vào cuối tài liệu (neo là dòng cuối, để kiểm bản cũ);
#   xoa_dong: xoá `so_dong` dòng bắt đầu từ dòng bằng đúng `neo`.
PHEP_SUA = [
    {"ten": "sua_so", "kieu": "thay", "neo": "hai mươi phần trăm", "moi": "mười lăm phần trăm"},
    {"ten": "chen", "kieu": "chen_cuoi", "neo": "con số này chưa được đối chiếu với văn bản hiện hành.\n",
     "moi": "\n" + "\n".join(DOAN_CHEN) + "\n"},
    {"ten": "xoa", "kieu": "xoa_dong", "neo": KHOI_XOA[0], "so_dong": len(KHOI_XOA)},
]

# Đáp án tính trước từ câu trích của nền (xem `kiem_dap_an`): mục có câu trích chồng lên phần chữ bị sửa/xoá.
DAP_AN = {
    "sua_so": ["luat_chenh_doanh_thu_can_duyet"],
    "chen": [],
    "xoa": ["tt_tk_cho_soat", "vong_doi_to_khai"],
}


DAU_TAI_LIEU = f"\n=== TÀI LIỆU: {TAI_LIEU} ===\n"  # phần tài liệu là đuôi prompt `propose`, mở đầu bằng dòng này


def ky_tu_tai_lieu(prompt: str) -> int:
    """Số ký tự của phần tài liệu trong prompt (phần còn lại là hướng dẫn cố định và danh sách mục đã có).
    Hướng dẫn của prompt cũng nhắc tới "=== TÀI LIỆU: ... ===" nên tìm đúng dòng mang tên tài liệu."""
    vt = prompt.find(DAU_TAI_LIEU)
    return len(prompt) - vt - 1 if vt >= 0 else 0


def _ten_kq(luot: int) -> str:
    return f"tn12_luot{luot}"


# ---------------------------------------------------------------- dựng nền

@contextmanager
def _onto_data(thu_muc: Path) -> Iterator[None]:
    """Tạm trỏ `ONTO_DATA` sang `thu_muc`, trả lại giá trị cũ khi ra."""
    goc = os.environ.get("ONTO_DATA")
    os.environ["ONTO_DATA"] = str(thu_muc)
    try:
        yield
    finally:
        if goc is None:
            os.environ.pop("ONTO_DATA", None)
        else:
            os.environ["ONTO_DATA"] = goc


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
        store.decide(BO, ma, "dong_y", by=NGUOI_DUYET, note="tn12: duyệt nền để đo số mục phải duyệt lại")
    return dict(kq, dong_y_kem_can_cu=len(con_lai))


# ---------------------------------------------------------------- phép sửa và đáp án

def _khoang_sua(cu: str) -> list[tuple[str, int, int, str]]:
    """Mỗi phép sửa thành (tên, đầu, cuối, chữ mới) theo vị trí ký tự trong bản cũ; kiểm neo có đúng một lần."""
    ra = []
    for p in PHEP_SUA:
        if cu.count(p["neo"]) != 1:
            raise SystemExit(f"{p['ten']}: neo phải xuất hiện đúng một lần trong bản cũ")
        vt = cu.index(p["neo"])
        if p["kieu"] == "thay":
            ra.append((p["ten"], vt, vt + len(p["neo"]), p["moi"]))
        elif p["kieu"] == "chen_cuoi":
            if not cu.endswith(p["neo"]):
                raise SystemExit(f"{p['ten']}: neo không phải dòng cuối của bản cũ")
            ra.append((p["ten"], len(cu), len(cu), p["moi"]))
        else:
            dong = cu.splitlines(keepends=True)
            dau_dong = [0]
            for d in dong:
                dau_dong.append(dau_dong[-1] + len(d))
            k = next(i for i, d in enumerate(dong) if d.rstrip("\n") == p["neo"])
            if [d.rstrip("\n") for d in dong[k:k + p["so_dong"]]] != KHOI_XOA:
                raise SystemExit(f"{p['ten']}: khối xoá trong bản cũ khác KHOI_XOA")
            ra.append((p["ten"], dau_dong[k], dau_dong[k + p["so_dong"]], ""))
    ra.sort(key=lambda x: x[1])
    for (_, _, c1, _), (t2, d2, _, _) in zip(ra, ra[1:]):
        if d2 < c1:
            raise SystemExit(f"{t2}: chồng lên phép sửa trước")
    return ra


def ap_dung(cu: str) -> str:
    """Bản mới: áp ba phép sửa, từ cuối lên đầu để vị trí của phép trước không đổi."""
    moi = cu
    for _, dau, cuoi, chu in sorted(_khoang_sua(cu), key=lambda x: -x[1]):
        moi = moi[:dau] + chu + moi[cuoi:]
    return moi


def kiem_dap_an(cu: str, moi: str) -> dict:
    """Đối chiếu `DAP_AN` với workspace thật, theo hai cách độc lập với `cap_nhat`:
    (1) vị trí câu trích trong bản cũ chồng lên khoảng bị sửa/xoá (chèn: điểm chèn nằm hẳn trong câu trích);
    (2) câu trích không còn trong bản mới (`sources.locate`), và mọi mục ngoài đáp án vẫn còn câu trích.
    Trả số mục của tài liệu và số mục mà câu trích phải đổi dòng."""
    from studio import sources, store
    muc = [i for i in store.load(BO)["items"]
           if i.get("status") != "da_bo" and (i.get("source") or {}).get("file") == TAI_LIEU]
    khoang = _khoang_sua(cu)
    theo_cach_1: dict[str, set[str]] = {t: set() for t, *_ in khoang}
    loi = []
    for it in muc:
        q = it["source"].get("quote") or ""
        if cu.count(q) != 1:
            loi.append(f"{it['id']}: câu trích không có đúng một lần trong bản cũ")
            continue
        p = cu.index(q)
        for ten, dau, cuoi, _ in khoang:
            cham = (p < dau < p + len(q)) if dau == cuoi else (p < cuoi and dau < p + len(q))
            if cham:
                theo_cach_1[ten].add(it["id"])
    for ten, ds in DAP_AN.items():
        if theo_cach_1.get(ten) != set(ds):
            loi.append(f"{ten}: đáp án {sorted(ds)} khác vị trí câu trích {sorted(theo_cach_1.get(ten, set()))}")
    tat_ca = {m for ds in DAP_AN.values() for m in ds}
    mat_that = {it["id"] for it in muc if sources.locate(moi, it["source"].get("quote") or "") is None}
    if mat_that != tat_ca:
        loi.append(f"câu trích mất trong bản mới {sorted(mat_that)} khác đáp án {sorted(tat_ca)}")
    doi_dong = sum(1 for it in muc if it["id"] not in tat_ca
                   and sources.locate(moi, it["source"]["quote"]) != sources.locate(cu, it["source"]["quote"]))
    if loi:
        raise SystemExit("Đáp án không khớp nền:\n" + "\n".join(loi))
    return {"so_muc_tai_lieu": len(muc), "muc_doi_dong_du_kien": doi_dong}


# ---------------------------------------------------------------- mốc so sánh: propose lại cả tài liệu

def chay_ca_tai_lieu(ws_moc: Path, mat: set[str], runner: Callable[[str], str]) -> dict:
    """Mốc so sánh, gọi model thật: trên `ws_moc` (bản chép đã tải bản mới, chưa cập nhật) mở lại các mục mất câu trích
    như `cap_nhat`, rồi `propose` đọc lại cả tài liệu với cùng `thay_the`. Ký tự và chi phí lấy từ `SO_GOI`."""
    from studio import extract, store
    phan_tl: list[int] = []

    def runner_dem(prompt: str) -> str:
        phan_tl.append(ky_tu_tai_lieu(prompt))
        return runner(prompt)

    goi_dau = len(SO_GOI)
    with _onto_data(ws_moc):
        from studio import sources
        sha = sources.ma_bam_hien_tai(BO, TAI_LIEU)
        theo_ma = {i["id"]: i for i in store.load(BO)["items"]}
        store.danh_dau_tai_lieu_doi(BO, [
            {"item": m, "loai": "tai_lieu_doi", "note": "Câu trích không còn trong tài liệu.", "by": "cap-nhat",
             "source": {"file": TAI_LIEU, "line": None, "quote": theo_ma[m]["source"].get("quote") or "",
                        "sha256": sha}} for m in sorted(mat)], ly_do="tn12: mốc chạy lại cả tài liệu")
        res = extract.propose(BO, [TAI_LIEU], runner=runner_dem, thay_the=mat)
    goi = SO_GOI[goi_dau:]
    ky_tu = sum(g.get("ky_tu_prompt") or 0 for g in goi)
    return {"ky_tu": ky_tu, "ky_tu_tai_lieu": sum(phan_tl), "ky_tu_khung": ky_tu - sum(phan_tl),
            "so_loi_goi": len(goi), "chi_phi_usd": round(sum(g.get("chi_phi_usd") or 0 for g in goi), 4),
            "added": res["added"], "thay": res["thay"], "bi_loai": len(res.get("rejected", [])), "loi_goi": goi}


# ---------------------------------------------------------------- chấm

def cham(doc_truoc: dict, doc_sau: dict, so_co_truoc: int) -> dict:
    """So mục bị cờ "tài liệu đổi" với đáp án; ghi trạng thái cuối của từng mục trong đáp án."""
    tat_ca = {m for ds in DAP_AN.values() for m in ds}
    co_moi = [f for f in doc_sau.get("flags", [])[so_co_truoc:] if f.get("loai") == "tai_lieu_doi"]
    bao = {f["item"] for f in co_moi}
    truoc = {i["id"]: i for i in doc_truoc["items"]}
    mo_lai = sorted(i["id"] for i in doc_sau["items"]
                    if (truoc.get(i["id"]) or {}).get("status") == "da_duyet" and i.get("status") == "de_xuat")
    theo_ma = {i["id"]: i for i in doc_sau["items"]}
    trang_thai = {}
    for ma in sorted(tat_ca):
        it = theo_ma.get(ma) or {}
        trang_thai[ma] = {
            "status": it.get("status"),
            "de_xuat_lai": any(h.get("action") == "de_xuat_lai" for h in it.get("history", [])),
            "co_mo": sum(1 for f in doc_sau.get("flags", [])
                         if f.get("item") == ma and f.get("loai") == "tai_lieu_doi" and f.get("status") == "mo"),
        }
    return {
        "dap_an": sorted(tat_ca),
        "muc_bao": sorted(bao),
        "dung": len(bao & tat_ca),
        "thieu": sorted(tat_ca - bao),
        "thua": sorted(bao - tat_ca),
        "so_co_tai_lieu_doi": len(co_moi),
        "mo_lai": mo_lai,
        "trang_thai_muc_dap_an": trang_thai,
    }


# ---------------------------------------------------------------- một lượt

def mot_luot(luot: int, *, runner: Callable[[str], str], goc_ws: Path, model: str, chay_lai: bool) -> dict | None:
    ten = _ten_kq(luot)
    if da_co(ten) and not chay_lai:  # kiểm trước khi gọi model
        print(f"bỏ qua {ten}: đã có kết quả", flush=True)
        return None
    from studio import extract, sources, store
    ws = goc_ws / f"tn12-luot{luot}-vung-doi"
    chep_nen(ws)
    nen = duyet_het()
    cu = sources.text_of(BO, TAI_LIEU)
    moi = ap_dung(cu)
    kiem = kiem_dap_an(cu, moi)
    sources.add(BO, TAI_LIEU, moi.encode("utf-8"))
    ws_moc = goc_ws / f"tn12-luot{luot}-ca-tai-lieu"
    if ws_moc.exists():
        shutil.rmtree(ws_moc)
    shutil.copytree(ws, ws_moc)  # cùng trạng thái: nền đã duyệt, bản mới đã tải, chưa cập nhật
    mat = {m for ds in DAP_AN.values() for m in ds}  # `kiem_dap_an` đã kiểm đây đúng là các mục mất câu trích
    doc_truoc = store.load(BO)
    so_co_truoc = len(doc_truoc.get("flags", []))
    phan_tl: list[int] = []

    def runner_dem(prompt: str) -> str:
        phan_tl.append(ky_tu_tai_lieu(prompt))
        return runner(prompt)

    moc_truoc = luot % 2 == 1  # đảo thứ tự theo lượt để bộ nhớ đệm prompt không luôn có lợi cho một bên
    print(f"{ten}: bắt đầu ({'mốc cả tài liệu trước' if moc_truoc else 'vùng đổi trước'})", flush=True)
    if moc_truoc:
        ca_tai_lieu = chay_ca_tai_lieu(ws_moc, mat, runner)
    goi_dau = len(SO_GOI)
    res = extract.cap_nhat(BO, TAI_LIEU, runner=runner_dem, progress=lambda s: print(f"  {s}", flush=True))
    goi = SO_GOI[goi_dau:]
    if not moc_truoc:
        ca_tai_lieu = chay_ca_tai_lieu(ws_moc, mat, runner)
    doc_sau = store.load(BO)
    do = cham(doc_truoc, doc_sau, so_co_truoc)
    ky_tu_gui = sum(g.get("ky_tu_prompt") or 0 for g in goi)
    chi_phi = round(sum(g.get("chi_phi_usd") or 0 for g in goi), 4)
    kq = {
        "meta": meta(model, 1),
        "luot": luot,
        "workspace": ws.relative_to(GOC).as_posix() if ws.is_relative_to(GOC) else ws.name,
        "workspace_moc": ws_moc.relative_to(GOC).as_posix() if ws_moc.is_relative_to(GOC) else ws_moc.name,
        "thu_tu": "moc_truoc" if moc_truoc else "vung_doi_truoc",
        "tai_lieu": TAI_LIEU,
        "nen": dict(nen, **kiem),
        "cap_nhat": {k: v for k, v in res.items() if k != "rejected"},
        "bi_loai": res.get("rejected", []),
        "do": dict(do, ky_tu_gui=ky_tu_gui, so_loi_goi=len(goi),
                   ky_tu_ca_tai_lieu=ca_tai_lieu["ky_tu"], so_loi_goi_ca_tai_lieu=ca_tai_lieu["so_loi_goi"],
                   ti_le_ky_tu=round(ky_tu_gui / ca_tai_lieu["ky_tu"], 4) if ca_tai_lieu["ky_tu"] else None,
                   ky_tu_tai_lieu_gui=sum(phan_tl), ky_tu_tai_lieu_ca_tai_lieu=ca_tai_lieu["ky_tu_tai_lieu"],
                   ti_le_ky_tu_tai_lieu=(round(sum(phan_tl) / ca_tai_lieu["ky_tu_tai_lieu"], 4)
                                         if ca_tai_lieu["ky_tu_tai_lieu"] else None),
                   ky_tu_khung_gui=ky_tu_gui - sum(phan_tl), ky_tu_khung_ca_tai_lieu=ca_tai_lieu["ky_tu_khung"],
                   chi_phi_usd=chi_phi, chi_phi_ca_tai_lieu_usd=ca_tai_lieu["chi_phi_usd"],
                   ti_le_chi_phi=(round(chi_phi / ca_tai_lieu["chi_phi_usd"], 4)
                                  if ca_tai_lieu["chi_phi_usd"] else None),
                   added_ca_tai_lieu=ca_tai_lieu["added"], thay_ca_tai_lieu=ca_tai_lieu["thay"],
                   bi_loai_ca_tai_lieu=ca_tai_lieu["bi_loai"]),
        "loi_goi": goi,
        "loi_goi_ca_tai_lieu": ca_tai_lieu["loi_goi"],
    }
    ghi_ket_qua(ten, kq, chay_lai=True)
    d = kq["do"]
    print(f"{ten}: đúng {d['dung']}/{len(d['dap_an'])}, thiếu {d['thieu']}, thừa {d['thua']}; "
          f"mới {res['added']}, thay {res['thay']}; ký tự {ky_tu_gui} / {ca_tai_lieu['ky_tu']} cả tài liệu "
          f"(phần tài liệu {sum(phan_tl)} / {ca_tai_lieu['ky_tu_tai_lieu']}); "
          f"chi phí {chi_phi} / {ca_tai_lieu['chi_phi_usd']} USD", flush=True)
    return kq


def tong_hop(so_luot: int, model: str) -> dict:
    """Gộp các tệp `tn12_luot<k>.json` đã có thành bảng tb ± độ lệch."""
    cac = []
    for k in range(1, so_luot + 1):
        p = common.KQ / f"{_ten_kq(k)}.json"
        if p.exists():
            cac.append(json.loads(p.read_text(encoding="utf-8")))
    bang: dict = {"so_luot_da_chay": len(cac)}
    if cac:
        do = [c["do"] for c in cac]
        cn = [c["cap_nhat"] for c in cac]
        bang.update({
            "dung": tom_tat([x["dung"] for x in do]),
            "thieu": tom_tat([len(x["thieu"]) for x in do]),
            "thua": tom_tat([len(x["thua"]) for x in do]),
            "mo_lai": tom_tat([len(x["mo_lai"]) for x in do]),
            **{k: tom_tat([x[k] for x in cn]) for k in ("vung", "dong_doi", "muc_doi_dong", "added", "thay", "flags")},
            **{k: tom_tat([x[k] for x in do if x[k] is not None])
               for k in ("ky_tu_gui", "so_loi_goi", "ky_tu_ca_tai_lieu", "so_loi_goi_ca_tai_lieu", "ti_le_ky_tu",
                         "ky_tu_tai_lieu_gui", "ky_tu_tai_lieu_ca_tai_lieu", "ti_le_ky_tu_tai_lieu",
                         "ky_tu_khung_gui", "ky_tu_khung_ca_tai_lieu",
                         "chi_phi_usd", "chi_phi_ca_tai_lieu_usd", "ti_le_chi_phi",
                         "added_ca_tai_lieu", "thay_ca_tai_lieu")},
        })
    return {"meta": meta(model, so_luot), "tai_lieu": TAI_LIEU, "dap_an": DAP_AN,
            "phep_sua": [{k: v for k, v in p.items() if k != "neo"} | {"neo": p["neo"].strip()} for p in PHEP_SUA],
            "ghi_chu": "dung/thieu/thua: mục nhận cờ tài_lieu_doi so với đáp án tính trước từ câu trích. "
                       "*_ca_tai_lieu: mốc chạy thật propose lại cả tài liệu bản mới trên bản chép riêng, các mục "
                       "mất câu trích được mở lại và đưa vào cùng thay_the như cap_nhat; ký tự và chi phí lấy từ nhật "
                       "ký lời gọi. ky_tu_tai_lieu_*: chỉ phần tài liệu của prompt; ky_tu_khung_*: phần còn lại "
                       "(hướng dẫn, mục đã có, mục cần đề xuất lại), có thể khác nhau giữa hai bên vì danh sách mục "
                       "đã có chọn theo khối gửi đi; với tài liệu ngắn khung chiếm phần lớn prompt nên vùng đổi tiết "
                       "kiệm ít trên tổng ký tự. Chi phí CLI phụ thuộc bộ nhớ đệm prompt và độ dài trả lời, không tỉ "
                       "lệ với ký tự; thứ tự hai lời gọi đảo theo lượt.",
            "bang": bang}


# ---------------------------------------------------------------- runner giả cho chạy khô

def runner_gia(ngansach: Ngansach) -> Callable[[str], str]:
    """Đề xuất một mục mới khi thấy đoạn chèn, và đề xuất lại `vong_doi_to_khai` (giữ mã, câu trích theo bản mới) khi
    prompt nhờ đề xuất lại mục đó. Nhờ vậy chạy khô đi qua cả nhánh thêm mục lẫn nhánh thay mục."""

    def chay(prompt: str) -> str:
        ngansach.cong(0.0)
        SO_GOI.append({"nhan": "gia", "model": [], "chi_phi_usd": 0.0, "giay": 0.0, "ky_tu_prompt": len(prompt)})
        items = []
        if DOAN_CHEN[0] in prompt:
            items.append({"id": "phieu_chi", "kind": "thuc_the", "name": "Phiếu chi", "file": TAI_LIEU,
                          "definition": "Chứng từ ghi khoản tiền hộ kinh doanh đã chi trong kỳ khai.",
                          "quote": DOAN_CHEN[0], "certainty": "chac"})
        if "CẦN ĐỀ XUẤT LẠI" in prompt and "vong_doi_to_khai (" in prompt:
            items.append({"id": "vong_doi_to_khai", "kind": "trang_thai", "name": "Vòng đời tờ khai", "file": TAI_LIEU,
                          "definition": "Tờ khai bắt đầu ở trạng thái Nháp do bot lập.",
                          "quote": "Bot lập tờ khai tạo tờ khai Nháp từ bảng kê doanh thu.", "certainty": "chac"})
        return json.dumps({"items": items, "conflicts": []}, ensure_ascii=False)

    return chay


# ---------------------------------------------------------------- main

def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--luot", type=int, default=SO_LUOT)
    ap.add_argument("--tran-usd", type=float, default=5.0)
    ap.add_argument("--model", default="")
    ap.add_argument("--chay-lai", action="store_true")
    ap.add_argument("--kho", action="store_true", help="chạy khô: runner giả, thư mục tạm, không gọi model")
    a = ap.parse_args(argv)

    ngansach = Ngansach(a.tran_usd)
    model = a.model or "mac-dinh-cua-cli"
    tam = None
    goc_kq, goc_env = common.KQ, os.environ.get("ONTO_DATA")
    if a.kho:
        tam = Path(tempfile.mkdtemp(prefix="tn12-kho-"))
        common.KQ = tam / "ket-qua"
        goc_ws = tam / "workspaces"
        runner = runner_gia(ngansach)
        model = "gia"
    else:
        goc_ws = GOC / "workspaces"
        runner = ngansach.runner(a.model or None, nhan="tn12")

    try:
        for k in range(1, a.luot + 1):
            mot_luot(k, runner=runner, goc_ws=goc_ws, model=model, chay_lai=a.chay_lai)
        bang = tong_hop(a.luot, model)
        ghi_ket_qua("tn12_cap_nhat", bang, chay_lai=True)
        print(json.dumps(bang["bang"], ensure_ascii=False, indent=1), flush=True)
        if a.kho:
            # Đường code xác định: runner giả không ảnh hưởng tới việc báo mục mất câu trích.
            b = bang["bang"]
            so_dap_an = sum(len(v) for v in DAP_AN.values())
            assert b["dung"]["tb"] == so_dap_an and b["thieu"]["tb"] == 0 and b["thua"]["tb"] == 0, "báo sai mục"
            assert b["mo_lai"]["tb"] == so_dap_an, "số mục mở lại khác đáp án"
            assert b["added"]["tb"] == 1 and b["thay"]["tb"] == 1, "runner giả: phải có 1 mục mới và 1 mục thay"
            assert b["ky_tu_gui"]["tb"] < b["ky_tu_ca_tai_lieu"]["tb"], "vùng đổi không ít hơn cả tài liệu"
            assert b["ky_tu_tai_lieu_gui"]["tb"] < b["ky_tu_tai_lieu_ca_tai_lieu"]["tb"], "phần tài liệu không ít hơn"
            assert b["added_ca_tai_lieu"]["tb"] == 1 and b["thay_ca_tai_lieu"]["tb"] == 1, \
                "mốc cả tài liệu: runner giả phải cho 1 mục mới và 1 mục thay (cùng nhờ đề xuất lại)"
            assert b["ky_tu_khung_gui"]["cac_luot"] == b["ky_tu_khung_ca_tai_lieu"]["cac_luot"], \
                "khung prompt (ngoài phần tài liệu) của hai bên khác nhau"
            print("chạy khô xong (thư mục tạm đã xoá)", flush=True)
    finally:
        common.KQ = goc_kq
        if goc_env is None:
            os.environ.pop("ONTO_DATA", None)
        else:
            os.environ["ONTO_DATA"] = goc_env
        if tam is not None:
            shutil.rmtree(tam, ignore_errors=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
