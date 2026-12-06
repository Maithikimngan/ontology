"""Gom mọi con số bài viết dùng từ `ket-qua/*.json`, kèm tệp và khoá nguồn. Không gọi model.

Mỗi số trong bài phải có một dòng trong `SO_LIEU` dưới đây; người đọc bài tra ngược được số đó về đúng tệp kết quả.

    uv run python paper/experiments/tong_hop.py              # bảng các số bài dùng
    uv run python paper/experiments/tong_hop.py --chat       # thiếu tệp hay khoá nào thì thoát mã 1
    uv run python paper/experiments/tong_hop.py --tat-ca tn11_bang   # in mọi số lá trong một tệp, để tìm khoá
    uv run python paper/experiments/tong_hop.py --json       # in dạng JSON (tên -> {gia_tri, tep, khoa})
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

KQ = Path(__file__).resolve().parent / "ket-qua"

# (tên dùng trong bài, tệp không đuôi, khoá chấm-cách). Khoá có thể là số chỉ mục danh sách.
SO_LIEU: list[tuple[str, str, str]] = [
    # tn1: cổng câu trích trên bộ thử 5 nhóm × 40 mục
    ("tn1.P.chuoi_loai", "tn1_bang", "bang.P.chuoi_loai"),
    ("tn1.P.so_muc", "tn1_bang", "bang.P.so_muc"),
    ("tn1.W.llm_mac_dinh_loai", "tn1_bang", "bang.W.llm_mac_dinh_loai"),
    # tn3: agent trả lời 32 + 10 câu (bản trước tn9)
    ("tn3.b.dung", "tn3_bang_b_c", "b_co_dap_an.dung"),
    ("tn3.c.dung", "tn3_bang_b_c", "c_co_dap_an.dung"),
    ("tn3.c.sai", "tn3_bang_b_c", "c_co_dap_an.sai"),
    # tn8: kịch bản chín bước qua API
    ("tn8.buoc2.giay", "tn8_kich_ban", "buoc2.giay"),
    ("tn8.buoc2.de_xuat", "tn8_kich_ban", "buoc2.tong_ket.de_xuat"),
    # tn11: mâu thuẫn cài sẵn, a = 60 mục đầu, b = chọn liên quan, c = b + rà soát
    *[(f"tn11.{dk}.{k}.{t}", "tn11_bang", f"bang.{dk}.{k}.{t}")
      for dk in ("a", "b", "c")
      for k in ("recall", "recall_trong_nguong", "recall_ngoai_nguong", "recall_ke_ca_muc_cung_dung", "precision",
                "bao_nham_nhieu", "chi_phi_usd")
      for t in ("tb", "do_lech", "n")],
    # tn12: cập nhật theo vùng đổi
    *[(f"tn12.{k}.{t}", "tn12_cap_nhat", f"bang.{k}.{t}")
      for k in ("dung", "thieu", "thua", "mo_lai", "added", "thay", "ky_tu_gui", "ky_tu_ca_tai_lieu",
                "ky_tu_tai_lieu_gui", "ky_tu_tai_lieu_ca_tai_lieu", "chi_phi_usd", "chi_phi_ca_tai_lieu_usd")
      for t in ("tb", "do_lech")],
    *[(f"tn12.{k}.{t}", "tn12_cap_nhat", f"bang.{k}.{t}")
      for k in ("ti_le_chi_phi", "added_ca_tai_lieu") for t in ("tb", "do_lech")],
    # tn12: mục mới lấy từ đoạn không đổi, từng lượt (tn12_khong_doi.py)
    *[(f"tn12.khong_doi.{kieu}.luot{n + 1}", "tn12_khong_doi", f"{kieu}.tu_doan_khong_doi.{n}")
      for kieu in ("vung-doi", "ca-tai-lieu") for n in range(3)],
    # tn13: cổng câu trích với Qwen2.5-7B, một lượt; nhãn do Opus gán
    ("tn13.nhan", "tn13_cong_7b_luot1", "nhan"),
    ("tn13.loai_vi_cau_trich", "tn13_cong_7b_luot1", "ly_do_loai.câu trích không có trong tài liệu"),
    ("tn13.loai_khac.quan_he_treo", "tn13_cong_7b_luot1", "ly_do_loai.quan hệ trỏ tới thực thể không có"),
    ("tn13.loai_khac.loai_sai", "tn13_cong_7b_luot1", "ly_do_loai.loại không hợp lệ: conflicts"),
    ("tn13.loai_khac.trung_trong_luot", "tn13_cong_7b_luot1", "ly_do_loai.trùng mã trong cùng lượt"),
    ("tn13.trung_ma", "tn13_cong_7b_luot1", "trung_ma"),
    ("tn13.bi_loai.sua_nhe", "tn13_cong_7b_luot1", "nhan_muc_bi_loai.sua_nhe"),
    *[(f"tn13.duoc_nhan.{k}", "tn13_cong_7b_luot1", f"nhan_muc_duoc_nhan.{k}") for k in ("dung", "sai", "vo_ich")],
    # tn9: agent trả lời 32 + 10 câu, bốn điều kiện, một lượt
    *[(f"tn9.{dk}.{k}", "tn9_tong_hop", f"bang.{dk}.{k}.tb")
      for dk in ("a", "b", "c", "c-co")
      for k in ("ti_le_dung", "ti_le_tu_choi_sai", "ti_le_sai", "ti_le_thieu", "ti_le_bia", "ti_le_trich_dung")],
    # xuất OWL: bản chốt duyệt theo đáp án ánh xạ (owl_thong_ke.py)
    *[(f"owl.{bo}.{k}", "owl_thong_ke", f"bo.{bo}.owl.{k}")
      for bo in ("sao-mai", "d2")
      for k in ("lop", "object_prop", "co_domain_range", "datatype_prop", "dp_co_domain", "dp_co_range")],
]


def doc(tep: str) -> dict | None:
    f = KQ / f"{tep}.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else None


def lay(d, khoa: str):
    for k in khoa.split("."):
        if isinstance(d, list) and k.lstrip("-").isdigit():
            d = d[int(k)]
        elif isinstance(d, dict) and k in d:
            d = d[k]
        else:
            raise KeyError(khoa)
    return d


def la(d, tien_to: str = ""):
    """Mọi giá trị lá (số, chuỗi ngắn, bool) kèm khoá chấm-cách."""
    if isinstance(d, dict):
        for k, v in d.items():
            yield from la(v, f"{tien_to}.{k}" if tien_to else str(k))
    elif isinstance(d, list):
        for i, v in enumerate(d):
            yield from la(v, f"{tien_to}.{i}")
    elif d is None or isinstance(d, (int, float, bool)) or (isinstance(d, str) and len(d) <= 60):
        yield tien_to, d


def tong_hop() -> tuple[dict[str, dict], list[str]]:
    ra: dict[str, dict] = {}
    thieu: list[str] = []
    bo_nho: dict[str, dict | None] = {}
    for ten, tep, khoa in SO_LIEU:
        if tep not in bo_nho:
            bo_nho[tep] = doc(tep)
        d = bo_nho[tep]
        if d is None:
            thieu.append(f"{ten}: chưa có {tep}.json")
            continue
        try:
            ra[ten] = {"gia_tri": lay(d, khoa), "tep": f"ket-qua/{tep}.json", "khoa": khoa}
        except (KeyError, IndexError):
            thieu.append(f"{ten}: {tep}.json không có khoá {khoa}")
    return ra, thieu


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--chat", action="store_true", help="thiếu tệp hay khoá nào thì thoát mã 1")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--tat-ca", metavar="TEP", help="in mọi giá trị lá của ket-qua/TEP.json")
    a = ap.parse_args(argv)

    if a.tat_ca:
        d = doc(a.tat_ca)
        if d is None:
            print(f"chưa có ket-qua/{a.tat_ca}.json", file=sys.stderr)
            return 1
        for k, v in la(d):
            print(f"{k}\t{v}")
        return 0

    ra, thieu = tong_hop()
    if a.json:
        print(json.dumps(ra, ensure_ascii=False, indent=1))
    else:
        rong = max((len(t) for t in ra), default=10)
        for ten, v in ra.items():
            g = v["gia_tri"]
            g = f"{g:.4f}".rstrip("0").rstrip(".") if isinstance(g, float) else g
            print(f"{ten:<{rong}}  {g!s:>10}  {v['tep']}:{v['khoa']}")
    for t in thieu:
        print(f"THIẾU  {t}", file=sys.stderr)
    return 1 if (a.chat and thieu) else 0


if __name__ == "__main__":
    sys.exit(main())
