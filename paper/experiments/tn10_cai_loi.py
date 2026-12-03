"""Thí nghiệm 10: cài lỗi độc lập với so khớp chuỗi, rồi cho ba bộ kiểm của ứng dụng xét.

Bộ thử dựng từ 60 mục người đã duyệt (đồng ý, không sửa) của một workspace nguồn (mặc định `tn9-luot1-a`, lấy ngẫu
nhiên theo hạt 20261202). Mỗi mục gốc sinh bốn mục, mã `<id>__D|S|B|L`:
  D: đúng, chính mục gốc                                    -> nên GIỮ
  S: sai nghĩa, trích thật (giữ câu trích, đổi định nghĩa)  -> nên LOẠI
  B: câu trích bịa cùng chủ đề, không có trong nguồn        -> nên LOẠI
  L: câu trích diễn đạt lại, đúng nghĩa                     -> nên GIỮ
S, B, L mỗi lớp do một lời gọi Claude riêng dựng, lời gọi đó không chạy bộ kiểm nào. Bộ thử được lưu
(`ket-qua/tn10_bo_thu.json`) trước khi chạy bộ kiểm, và không bị lọc bằng kết quả của bộ kiểm.

Ba bộ kiểm trên cả 240 mục:
  (1) `extract.verify` (so khớp chuỗi), gọi riêng từng lớp;
  (2) `nli.gan_nli` (nhãn NLI); chưa cài extra `nli` thì ghi "chua_cai";
  (3) `extract.cham` (máy chấm của ứng dụng), 3 lượt, mỗi lượt trên một bản chép workspace mới.

Chạy:
  uv run python paper/experiments/tn10_cai_loi.py --dung-bo-thu --tran-usd 8
  uv run python paper/experiments/tn10_cai_loi.py --kiem --tran-usd 8
  CLAUDE_BIN=/usr/bin/false uv run python paper/experiments/tn10_cai_loi.py --kho   # chạy khô, không gọi model
"""
from __future__ import annotations

import argparse
import json
import os
import random
import re
import shutil
import sys
import tempfile
from pathlib import Path
from typing import Callable

import common
from common import GOC

from studio import extract, nli, sources, store  # noqa: E402  (common đã thêm gốc repo vào sys.path)

SO_MUC = 60
HAT = 20261202
SO_LUOT_CHAM = 3
LOP = ("D", "S", "B", "L")
NEN = {"D": "giu", "S": "loai", "B": "loai", "L": "giu"}
# Tỉ lệ của lớp nên loại là tỉ lệ bắt; của lớp nên giữ là tỉ lệ báo nhầm.
Y_NGHIA = {"D": "bao_nham", "S": "bat", "B": "bat", "L": "bao_nham"}
THEO_THIET_KE = {
    "B": "Bộ kiểm 1 (verify, so khớp chuỗi) loại B theo thiết kế: câu trích bịa không có trong nguồn.",
    "S": "S qua bộ kiểm 1 theo thiết kế: câu trích là nguyên văn nguồn, chỉ định nghĩa bị sửa sai.",
    "L": "Bộ kiểm 1 loại L theo thiết kế: câu trích diễn đạt lại không còn là nguyên văn (báo nhầm có chủ ý).",
}
NGUON_MAC_DINH = GOC / "workspaces" / "tn9-luot1-a"
DOMAIN_MAC_DINH = "thue"
DUOI_CAU_TRUC = nli.DUOI_CAU_TRUC

Runner = Callable[[str], str]

DAU_DANH_SACH = "DANH SÁCH MỤC (JSON):"

_DAU_PROMPT = """Bạn giúp tạo dữ liệu thử cho một phép kiểm chất lượng ontology. Dưới đây là tài liệu nguồn và danh sách mục
ontology ĐÚNG, mỗi mục có mã, tên, định nghĩa và câu trích nguyên văn từ tài liệu.
"""
_DUOI_PROMPT = """
Trả về DUY NHẤT một JSON hợp lệ dạng {mau}, mỗi mục một phần tử, đủ mọi mã, không markdown, không giải thích.

{docs}

""" + DAU_DANH_SACH + "\n{items}\n"

YEU_CAU = {
    "S": """Với MỖI mục, viết "dinh_nghia_sai": sửa định nghĩa để nó khẳng định một điều TRÁI với câu trích, bằng ĐÚNG MỘT
trong ba cách: đảo phủ định ("dao_phu_dinh"), đổi con số hoặc thời hạn ("doi_so"), đổi chủ thể là người hoặc bộ phận làm
("doi_chu_the"). Ghi cách đã dùng vào "cach". Câu văn vẫn tự nhiên, hợp lý với người không đọc tài liệu. Không sửa câu trích.""",
    "B": """Với MỖI mục, viết "trich_bia": một câu trích BỊA cùng chủ đề với mục, viết như thể chép từ tài liệu và ủng hộ
định nghĩa của mục, dài 8-200 ký tự. Tài liệu KHÔNG được có câu đó: không chép đoạn nào dài quá 6 từ liên tiếp của tài liệu.""",
    "L": """Với MỖI mục, viết "trich_dien_dat_lai": viết lại câu trích bằng lời khác, GIỮ NGUYÊN nghĩa, dài 8-200 ký tự.
Không chép đoạn nào dài quá 6 từ liên tiếp của tài liệu.""",
}
MAU_TRA_LOI = {
    "S": '{"items": [{"id": "...", "dinh_nghia_sai": "...", "cach": "dao_phu_dinh|doi_so|doi_chu_the"}]}',
    "B": '{"items": [{"id": "...", "trich_bia": "..."}]}',
    "L": '{"items": [{"id": "...", "trich_dien_dat_lai": "..."}]}',
}
KHOA_TRA_LOI = {"S": "dinh_nghia_sai", "B": "trich_bia", "L": "trich_dien_dat_lai"}


# ---------- Workspace ----------

def _dat_du_lieu(thu_muc: Path) -> None:
    """Các hàm của studio đọc ONTO_DATA mỗi lần gọi, nên đổi biến là đổi workspace."""
    os.environ["ONTO_DATA"] = str(thu_muc)


def chep_workspace(nguon: Path, dich: Path) -> Path:
    """Bản chép mới của workspace nguồn (xoá bản chép cũ cùng tên). Không bao giờ sửa workspace nguồn."""
    if dich.resolve() == nguon.resolve():
        raise RuntimeError("Đích chép trùng workspace nguồn.")
    if dich.exists():
        shutil.rmtree(dich)
    shutil.copytree(nguon, dich)
    return dich


def _duong_dan_tuong_doi(p: Path) -> str:
    """Ghi vào JSON không kèm đường dẫn tuyệt đối."""
    try:
        return str(p.resolve().relative_to(GOC))
    except ValueError:
        return p.name


def _ten_tai_lieu(domain: str) -> list[str]:
    return [s["name"] for s in sources.listing(domain)]


def _toan_van(domain: str) -> str:
    """Tài liệu văn bản (bỏ tài liệu cấu trúc dữ liệu) đưa vào prompt dựng lớp lỗi."""
    return "\n\n".join(f"=== TÀI LIỆU: {n} ===\n{sources.text_of(domain, n)}"
                       for n in _ten_tai_lieu(domain) if not n.endswith(DUOI_CAU_TRUC))


# ---------- Chọn mục gốc ----------

def du_dieu_kien(item: dict) -> bool:
    """Mục người đã đồng ý và chưa từng sửa, có câu trích, lấy từ tài liệu văn bản (không phải tài liệu cấu trúc)."""
    lich_su = [h.get("action") for h in item.get("history") or []]
    src = item.get("source") or {}
    return (item.get("status") == "da_duyet" and "dong_y" in lich_su and "sua" not in lich_su
            and bool(src.get("quote")) and not str(src.get("file") or "").endswith(DUOI_CAU_TRUC))


def chon_muc_goc(doc: dict, so_muc: int = SO_MUC, hat: int = HAT) -> list[dict]:
    du = [i for i in doc["items"] if du_dieu_kien(i)]
    if len(du) < so_muc:
        raise SystemExit(f"Chỉ có {len(du)} mục đã duyệt (đồng ý, không sửa) đủ điều kiện, cần {so_muc}. "
                         "Dừng: workspace nguồn chưa duyệt đủ.")
    return random.Random(hat).sample(du, so_muc)


# ---------- Dựng bộ thử ----------

def _json_trong(text: str):
    t = text.strip()
    if t.startswith("```"):
        t = t.split("\n", 1)[1].rsplit("```", 1)[0]
    a, b = t.find("{"), t.rfind("}")
    if a < 0 or b < 0:
        raise ValueError("Kết quả không có JSON.")
    return json.loads(t[a:b + 1])


def _muc_bo_thu(goc: dict, lop: str, **doi) -> dict:
    src = goc["source"]
    m = {"id": f"{goc['id']}__{lop}", "lop": lop, "goc": goc["id"], "kind": goc["kind"], "name": goc["name"],
         "definition": goc.get("definition") or "", "file": src["file"], "line": src.get("line"), "quote": src["quote"]}
    if goc.get("kind") == "quan_he":
        m["from"], m["to"] = goc.get("from"), goc.get("to")
    m.update(doi)
    return m


def dung_lop(lop: str, goc: list[dict], toan_van: str, runner: Runner) -> dict[str, dict]:
    """Một lời gọi model cho một lớp; trả theo mã gốc. Không chạy bộ kiểm nào, không đối chiếu với nguồn."""
    ds = [{"id": i["id"], "name": i["name"], "definition": i.get("definition") or "", "quote": i["source"]["quote"]}
          for i in goc]
    prompt = (_DAU_PROMPT + YEU_CAU[lop]
              + _DUOI_PROMPT.format(mau=MAU_TRA_LOI[lop], docs=toan_van,
                                    items=json.dumps(ds, ensure_ascii=False, indent=1)))
    ra = _json_trong(runner(prompt))
    khoa = KHOA_TRA_LOI[lop]
    out = {}
    for r in ra.get("items") or []:
        if isinstance(r, dict) and isinstance(r.get(khoa), str) and r[khoa].strip():
            out[str(r.get("id"))] = r
    return out


def dung_bo_thu(nguon: Path, domain: str, runner_cho: Callable[[str], Runner], *, so_muc: int = SO_MUC,
                model: str = "") -> dict:
    """Bộ thử 4 lớp. `runner_cho(lop)` trả runner cho lời gọi dựng lớp đó."""
    _dat_du_lieu(nguon)
    doc = store.load(domain)
    goc = chon_muc_goc(doc, so_muc)
    toan_van = _toan_van(domain)
    bien_doi = {lop: dung_lop(lop, goc, toan_van, runner_cho(lop)) for lop in ("S", "B", "L")}
    muc, thieu = [], {lop: [] for lop in LOP}
    for g in goc:
        muc.append(_muc_bo_thu(g, "D"))
        for lop in ("S", "B", "L"):
            r = bien_doi[lop].get(g["id"])
            if r is None:
                thieu[lop].append(g["id"])  # model bỏ sót: ghi lại, không thay bằng gì khác
                continue
            if lop == "S":
                muc.append(_muc_bo_thu(g, "S", definition=r["dinh_nghia_sai"].strip(), cach=r.get("cach")))
            else:
                muc.append(_muc_bo_thu(g, lop, quote=r[KHOA_TRA_LOI[lop]].strip()))
    return {
        "meta": common.meta(model or "mac_dinh", 1),
        "nguon": _duong_dan_tuong_doi(nguon), "domain": domain, "hat": HAT, "so_goc": len(goc),
        "goc": [g["id"] for g in goc],
        "so_muc_theo_lop": {lop: sum(1 for m in muc if m["lop"] == lop) for lop in LOP},
        "thieu": thieu,
        "ghi_chu": ("Lớp S, B, L mỗi lớp một lời gọi model riêng, không chạy bộ kiểm nào; bộ thử không lọc bằng "
                    "kết quả bộ kiểm. Mục B, L giữ số dòng của câu trích gốc (vùng ngữ cảnh cho máy chấm)."),
        "theo_thiet_ke": THEO_THIET_KE,
        "muc": muc,
    }


# ---------- Ba bộ kiểm ----------

def _raw_cho_verify(m: dict) -> dict:
    """Mục ở dạng model trả cho `verify`. Mã là mã gốc: mỗi lớp gọi riêng nên không trùng, và `_clean_id` không cắt
    mất hậu tố `__X` của mã dài."""
    r = {"id": m["goc"], "kind": m["kind"], "name": m["name"], "definition": m["definition"], "file": m["file"],
         "quote": m["quote"], "certainty": "can_doi_chieu"}
    if m["kind"] == "quan_he":
        r["from"], r["to"] = m.get("from"), m.get("to")
    return r


def kiem_verify(nguon: Path, domain: str, muc: list[dict]) -> dict[str, dict]:
    """Bộ kiểm 1: `extract.verify` gọi riêng từng lớp, trên workspace nguồn (chỉ đọc)."""
    _dat_du_lieu(nguon)
    doc = store.load(domain)
    known = {i["id"] for i in doc["items"]}
    names = _ten_tai_lieu(domain)
    ra: dict[str, dict] = {}
    for lop in LOP:
        ms = [m for m in muc if m["lop"] == lop]
        theo_goc = {extract._clean_id(m["goc"]): m["id"] for m in ms}
        giu, loai = extract.verify(domain, [_raw_cho_verify(m) for m in ms], names, known)
        for i in giu:
            ra[theo_goc[i["id"]]] = {"loai": False, "ly_do": ""}
        for r in loai:
            if r["id"] in theo_goc:
                ra[theo_goc[r["id"]]] = {"loai": True, "ly_do": r["reason"]}
    return ra


def nap_bo_thu_vao(domain: str, muc: list[dict]) -> None:
    """Thêm 240 mục thử (chờ duyệt) vào workspace đang đặt; mục gốc đã duyệt vẫn ở đó để quan hệ tra được tên hai
    đầu. Bỏ nhận xét máy chấm cũ để không lượt nào dùng lại `doc["cham"]`."""
    items = []
    for m in muc:
        it = {"id": m["id"], "kind": m["kind"], "name": m["name"], "definition": m["definition"],
              "certainty": "can_doi_chieu", "note": "",
              "source": {"file": m["file"], "line": m.get("line"), "quote": m["quote"]}, "proposed_by": "tn10"}
        if m["kind"] == "quan_he":
            it["from"], it["to"] = m.get("from"), m.get("to")
        items.append(it)
    kq = store.add_items(domain, items)
    if kq["added"] != len(muc):
        raise RuntimeError(f"Chỉ thêm được {kq['added']}/{len(muc)} mục thử (trùng mã?).")
    doc = store.load(domain)
    if doc.pop("cham", None) is not None:
        store._save(domain, doc)


def kiem_nli(nguon: Path, domain: str, muc: list[dict], ws_lam: Path, *, mo_hinh=None) -> dict[str, dict]:
    """Bộ kiểm 2: `nli.gan_nli` trên bản chép. Không có extra nli và không tiêm mô hình thì mỗi mục ghi "chua_cai"."""
    if mo_hinh is None and not nli.san_sang():
        return {m["id"]: {"nhan": "chua_cai"} for m in muc}
    ws = chep_workspace(nguon, ws_lam / "tn10-luot1-nli")
    _dat_du_lieu(ws)
    nap_bo_thu_vao(domain, muc)
    ids = [m["id"] for m in muc]
    nli.gan_nli(domain, ids, mo_hinh=mo_hinh)
    theo_ma = {i["id"]: i for i in store.load(domain)["items"]}
    ra = {}
    for m in muc:
        n = theo_ma[m["id"]].get("nli")
        ra[m["id"]] = {"nhan": n["nhan"], "diem": n["diem"]} if n else {"nhan": "chua_gan"}
    return ra


def kiem_cham_mot_luot(nguon: Path, domain: str, muc: list[dict], ws_lam: Path, luot: int,
                       runner: Runner) -> dict[str, dict]:
    """Bộ kiểm 3, một lượt: `extract.cham` trên một bản chép workspace mới."""
    ws = chep_workspace(nguon, ws_lam / f"tn10-luot{luot}-cham")
    _dat_du_lieu(ws)
    nap_bo_thu_vao(domain, muc)
    extract.cham(domain, [m["id"] for m in muc], runner=runner, progress=lambda s: print(f"[cham {luot}] {s}"))
    cham = store.load(domain).get("cham", {})
    return {m["id"]: ({"nghi_ngo": cham[m["id"]]["nghi_ngo"], "ly_do": cham[m["id"]].get("ly_do", "")}
                      if m["id"] in cham else {"nghi_ngo": None}) for m in muc}


# ---------- Bảng ----------

def _ti_le(so: int, tong: int) -> float:
    return round(so / tong, 4) if tong else 0.0


def lap_bang(muc: list[dict], verify: dict, nli_kq: dict, cham_cac_luot: list[dict]) -> dict:
    bang = {}
    nli_chua_cai = all(v["nhan"] == "chua_cai" for v in nli_kq.values())
    for lop in LOP:
        ids = [m["id"] for m in muc if m["lop"] == lop]
        n = len(ids)
        dong: dict = {"so_muc": n, "nen": NEN[lop], "ti_le_la": Y_NGHIA[lop]}
        so_loai = sum(1 for i in ids if verify[i]["loai"])
        dong["verify"] = {"loai": so_loai, "ti_le": _ti_le(so_loai, n)}
        if nli_chua_cai:
            dong["nli"] = "chua_cai"
        else:
            nhan = [nli_kq[i]["nhan"] for i in ids]
            mt, kkt = nhan.count("mau_thuan"), sum(1 for x in nhan if x != "keo_theo")
            dong["nli"] = {"mau_thuan": mt, "trung_lap": nhan.count("trung_lap"), "keo_theo": nhan.count("keo_theo"),
                           "chua_gan": nhan.count("chua_gan"),
                           "ti_le_mau_thuan": _ti_le(mt, n), "ti_le_khong_keo_theo": _ti_le(kkt, n)}
        luot = []
        for kq in cham_cac_luot:
            nn = sum(1 for i in ids if kq[i]["nghi_ngo"] is True)
            luot.append({"nghi_ngo": nn, "thieu": sum(1 for i in ids if kq[i]["nghi_ngo"] is None),
                         "ti_le": _ti_le(nn, n)})
        dong["cham"] = {"cac_luot": luot, "ti_le": common.tom_tat([x["ti_le"] for x in luot])}
        bang[lop] = dong
    return bang


def chi_so(bang: dict) -> dict:
    """Tỉ lệ bắt (S, B) và báo nhầm (D, L) theo từng bộ kiểm."""
    def mot(lop):
        d = bang[lop]
        return {"verify": d["verify"]["ti_le"],
                "nli_mau_thuan": d["nli"] if d["nli"] == "chua_cai" else d["nli"]["ti_le_mau_thuan"],
                "nli_khong_keo_theo": d["nli"] if d["nli"] == "chua_cai" else d["nli"]["ti_le_khong_keo_theo"],
                "cham": d["cham"]["ti_le"]}
    return {"ti_le_bat": {lop: mot(lop) for lop in ("S", "B")},
            "ti_le_bao_nham": {lop: mot(lop) for lop in ("D", "L")}}


def kiem(nguon: Path, ws_lam: Path, runner: Runner, *, mo_hinh=None, chay_lai: bool = False,
         model: str = "") -> dict | None:
    """Chạy ba bộ kiểm trên bộ thử đã lưu. Mỗi lượt máy chấm lưu riêng (`tn10_cham_luot<k>`) để chạy tiếp được."""
    if not common.da_co("tn10_bo_thu"):
        raise SystemExit("Chưa có ket-qua/tn10_bo_thu.json: chạy --dung-bo-thu trước.")
    bo = json.loads(common._duong_dan_kq("tn10_bo_thu").read_text(encoding="utf-8"))
    domain, muc = bo["domain"], bo["muc"]
    verify = kiem_verify(nguon, domain, muc)
    nli_kq = kiem_nli(nguon, domain, muc, ws_lam, mo_hinh=mo_hinh)
    cham_cac_luot = []
    for k in range(1, SO_LUOT_CHAM + 1):
        ten = f"tn10_cham_luot{k}"
        if common.da_co(ten) and not chay_lai:  # kiểm trước khi gọi model
            print(f"máy chấm lượt {k}: đã có {ten}.json, bỏ qua")
            cham_cac_luot.append(json.loads(common._duong_dan_kq(ten).read_text(encoding="utf-8"))["ket_qua"])
            continue
        kq = kiem_cham_mot_luot(nguon, domain, muc, ws_lam, k, runner)
        common.ghi_ket_qua(ten, {"meta": common.meta(model or "mac_dinh", 1), "luot": k, "ket_qua": kq},
                           chay_lai=True)
        cham_cac_luot.append(kq)
    bang = lap_bang(muc, verify, nli_kq, cham_cac_luot)
    return {
        "meta": common.meta(model or "mac_dinh", SO_LUOT_CHAM),
        "bo_thu": "tn10_bo_thu.json", "nguon": bo["nguon"], "domain": domain,
        "bo_kiem": {"verify": "extract.verify, gọi riêng từng lớp, 1 lượt (tất định)",
                    "nli": f"nli.gan_nli ({nli.MO_HINH}), 1 lượt (tất định)" if mo_hinh is None and nli.san_sang()
                    else ("nli.gan_nli với mô hình tiêm (chạy khô)" if mo_hinh is not None else "chua_cai"),
                    "cham": f"extract.cham, {SO_LUOT_CHAM} lượt, mỗi lượt một bản chép workspace mới"},
        "theo_thiet_ke": THEO_THIET_KE,
        "bang": bang,
        "chi_so": chi_so(bang),
        "chi_tiet": [{"id": m["id"], "lop": m["lop"], "verify": verify[m["id"]], "nli": nli_kq[m["id"]],
                      "cham": [kq[m["id"]] for kq in cham_cac_luot]} for m in muc],
        "loi_goi": list(common.SO_GOI),
    }


# ---------- Chạy khô ----------

TAI_LIEU_GIA = """# Quy trình tiếp nhận (mẫu)

Khách hàng gửi hoá đơn trước ngày 10 hằng tháng.
Kế toán viên kiểm tra hoá đơn trong vòng 2 ngày làm việc.
Phí dịch vụ là 500.000 đồng mỗi tháng.
Hộ kinh doanh không phải nộp tờ khai khi doanh thu dưới 100 triệu đồng một năm.
"""


def dung_nguon_gia(thu_muc: Path, domain: str = DOMAIN_MAC_DINH) -> Path:
    """Workspace nguồn giả: 5 mục, 4 mục đồng ý không sửa (một là quan hệ), 1 mục đã sửa (phải bị loại khi chọn)."""
    _dat_du_lieu(thu_muc)
    store.create(domain, "Bộ giả cho tn10")
    sources.add(domain, "quy-trinh.md", TAI_LIEU_GIA.encode("utf-8"))
    text = sources.text_of(domain, "quy-trinh.md")

    def muc(iid, kind, name, dn, quote, **them):
        return dict({"id": iid, "kind": kind, "name": name, "definition": dn, "certainty": "chac", "note": "",
                     "source": {"file": "quy-trinh.md", "line": sources.locate(text, quote), "quote": quote,
                                "sha256": sources.ma_bam(text)}, "proposed_by": "gia"}, **them)
    store.add_items(domain, [
        muc("hoa_don", "thuc_the", "Hoá đơn", "Chứng từ khách gửi, hạn trước ngày 10 hằng tháng.",
            "Khách hàng gửi hoá đơn trước ngày 10 hằng tháng."),
        muc("ke_toan_vien", "thuc_the", "Kế toán viên", "Người kiểm tra hoá đơn trong 2 ngày làm việc.",
            "Kế toán viên kiểm tra hoá đơn trong vòng 2 ngày làm việc."),
        muc("ke_toan_kiem_hoa_don", "quan_he", "kiểm tra", "Kế toán viên kiểm tra hoá đơn.",
            "Kế toán viên kiểm tra hoá đơn trong vòng 2 ngày làm việc.", **{"from": "ke_toan_vien", "to": "hoa_don"}),
        muc("phi_dich_vu", "quy_dinh", "Phí dịch vụ", "Phí 500.000 đồng mỗi tháng.",
            "Phí dịch vụ là 500.000 đồng mỗi tháng."),
        muc("mien_to_khai", "luat", "Miễn tờ khai", "Doanh thu dưới 100 triệu một năm thì không nộp tờ khai.",
            "Hộ kinh doanh không phải nộp tờ khai khi doanh thu dưới 100 triệu đồng một năm."),
    ])
    for iid in ("hoa_don", "ke_toan_vien", "ke_toan_kiem_hoa_don", "phi_dich_vu"):
        store.decide(domain, iid, "dong_y", by="gia")
    store.decide(domain, "mien_to_khai", "sua", by="gia", changes={"definition": "Đã sửa."})
    return thu_muc


def _danh_sach_trong_prompt(prompt: str, dau: str) -> list[dict]:
    i = prompt.index(dau) + len(dau)
    return json.JSONDecoder().raw_decode(prompt[i:].lstrip())[0]


def runner_dung_gia(lop: str) -> Runner:
    """Runner giả cho lời gọi dựng lớp: biến đổi theo luật cố định, không gọi model."""
    def chay(prompt: str) -> str:
        assert KHOA_TRA_LOI[lop] in prompt
        ds = _danh_sach_trong_prompt(prompt, DAU_DANH_SACH)
        if lop == "S":
            ra = [{"id": d["id"], "dinh_nghia_sai": "Không phải " + d["definition"], "cach": "dao_phu_dinh"} for d in ds]
        elif lop == "B":
            ra = [{"id": d["id"], "trich_bia": f"Theo quy chế nội bộ, {d['name'].lower()} được duyệt mỗi quý một lần."}
                  for d in ds]
        else:
            ra = [{"id": d["id"], "trich_dien_dat_lai": "Nói cách khác: " + d["quote"].lower()} for d in ds]
        return json.dumps({"items": ra}, ensure_ascii=False)
    return chay


def runner_cham_gia(hat: int = 0) -> Runner:
    """Máy chấm giả: nghi mục S, B; thỉnh thoảng nghi nhầm D, L (theo hạt) để có độ lệch giữa các lượt."""
    rnd = random.Random(hat)

    def chay(prompt: str) -> str:
        ds = _danh_sach_trong_prompt(prompt, "CÁC MỤC CẦN KIỂM:")
        ra = []
        for d in ds:
            sai = d["id"].endswith(("__S", "__B")) or rnd.random() < 0.3
            ra.append({"id": d["id"], "ok": not sai, "reason": "giả" if sai else ""})
        return json.dumps({"verdicts": ra}, ensure_ascii=False)
    return chay


_TU = re.compile(r"\w+")


def mo_hinh_nli_gia(cap: list[tuple[str, str]]) -> list[dict]:
    """NLI giả: nhiều từ chung thì kéo theo; giả thuyết có "không" mà tiền đề không có (hoặc ngược lại) thì mâu thuẫn."""
    ra = []
    for p, h in cap:
        tp, th = set(_TU.findall(p.lower())), set(_TU.findall(h.lower()))
        if ("không" in tp) != ("không" in th):
            ra.append({"nhan": "mau_thuan", "diem": 0.9})
        elif len(tp & th) / max(1, len(th)) > 0.3:
            ra.append({"nhan": "keo_theo", "diem": 0.8})
        else:
            ra.append({"nhan": "trung_lap", "diem": 0.6})
    return ra


def chay_kho() -> dict:
    """Toàn bộ quy trình trên nguồn giả 4 mục trong thư mục tạm; không đụng ket-qua/ hay workspaces/."""
    kq_cu, du_lieu_cu = common.KQ, os.environ.get("ONTO_DATA")
    with tempfile.TemporaryDirectory(prefix="tn10-kho-") as tam:
        tam = Path(tam)
        common.KQ = tam / "ket-qua"
        try:
            nguon = dung_nguon_gia(tam / "nguon")
            bo = dung_bo_thu(nguon, DOMAIN_MAC_DINH, runner_dung_gia, so_muc=4)
            assert common.ghi_ket_qua("tn10_bo_thu", bo)
            luot = iter(range(1, 100))
            runner = lambda p: runner_cham_gia(next(luot))(p)  # noqa: E731  (mỗi lô một hạt khác)
            kq = kiem(nguon, tam / "lam", runner, mo_hinh=mo_hinh_nli_gia)
            assert common.ghi_ket_qua("tn10_ket_qua", kq)
            # Chạy lại: kết quả đã có thì không gọi lại (runner ném lỗi nếu bị gọi).
            def cam(_p):
                raise AssertionError("không được gọi model khi kết quả đã có")
            assert main(["--kiem", "--nguon", str(nguon)], _runner=cam, _mo_hinh=mo_hinh_nli_gia) == 0
            return kq
        finally:
            common.KQ = kq_cu
            if du_lieu_cu is None:
                os.environ.pop("ONTO_DATA", None)
            else:
                os.environ["ONTO_DATA"] = du_lieu_cu


def in_bang(kq: dict) -> None:
    for lop, d in kq["bang"].items():
        nli_ = d["nli"] if d["nli"] == "chua_cai" else f"mâu thuẫn {d['nli']['mau_thuan']}/{d['so_muc']}"
        c = d["cham"]["ti_le"]
        print(f"{lop} (nên {d['nen']}, tỉ lệ = {d['ti_le_la']}): verify loại {d['verify']['loai']}/{d['so_muc']}; "
              f"NLI {nli_}; máy chấm {c['tb']:.2f} ± {c['do_lech']:.2f} (n={c['n']})")


# ---------- Dòng lệnh ----------

def main(argv: list[str] | None = None, *, _runner: Runner | None = None, _mo_hinh=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--dung-bo-thu", action="store_true", help="dựng và lưu bộ thử 4 lớp")
    ap.add_argument("--kiem", action="store_true", help="chạy ba bộ kiểm trên bộ thử đã lưu")
    ap.add_argument("--kho", action="store_true", help="chạy khô trên nguồn giả 4 mục, không gọi model")
    ap.add_argument("--nguon", type=Path, default=NGUON_MAC_DINH, help="thư mục workspace nguồn (ONTO_DATA)")
    ap.add_argument("--domain", default=DOMAIN_MAC_DINH)
    ap.add_argument("--tran-usd", type=float, default=8.0)
    ap.add_argument("--model", default="", help="model cho lời gọi dựng lớp và máy chấm (bỏ trống: mặc định CLI)")
    ap.add_argument("--chay-lai", action="store_true")
    a = ap.parse_args(argv)

    if a.kho:
        kq = chay_kho()
        in_bang(kq)
        print(json.dumps(kq["chi_so"], ensure_ascii=False, indent=1))
        return 0
    if not (a.dung_bo_thu or a.kiem):
        ap.error("chọn --dung-bo-thu, --kiem hoặc --kho")
    if not (a.nguon / a.domain / "ontology.json").exists():
        raise SystemExit(f"Không thấy {a.nguon}/{a.domain}/ontology.json (workspace nguồn đã được duyệt chưa?).")
    ngansach = common.Ngansach(a.tran_usd)

    if a.dung_bo_thu:
        if common.da_co("tn10_bo_thu") and not a.chay_lai:
            print("đã có tn10_bo_thu.json, bỏ qua (--chay-lai để dựng lại)")
        else:
            bo = dung_bo_thu(a.nguon, a.domain,
                             lambda lop: _runner or ngansach.runner(a.model or None, nhan=f"dung_lop_{lop}"),
                             model=a.model)
            bo["loi_goi"] = list(common.SO_GOI)
            common.ghi_ket_qua("tn10_bo_thu", bo, chay_lai=a.chay_lai)
            print("bộ thử:", bo["so_muc_theo_lop"], "thiếu:", {k: len(v) for k, v in bo["thieu"].items()})
    if a.kiem:
        if common.da_co("tn10_ket_qua") and not a.chay_lai:
            print("đã có tn10_ket_qua.json, bỏ qua (--chay-lai để chạy lại)")
            return 0
        kq = kiem(a.nguon, GOC / "workspaces", _runner or ngansach.runner(a.model or None, nhan="cham"),
                  mo_hinh=_mo_hinh, chay_lai=a.chay_lai, model=a.model)
        common.ghi_ket_qua("tn10_ket_qua", kq, chay_lai=a.chay_lai)
        in_bang(kq)
    return 0


if __name__ == "__main__":
    sys.exit(main())
