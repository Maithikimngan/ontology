"""T9: sinh bộ câu hỏi năng lực (CQ) cho tn14, trên bộ D2 (Odoo), khoảng 20 câu mỗi miền.

Mỗi miền một lời gọi model, chỉ thấy tài liệu của miền đó (miền của tài liệu lấy từ paper/du-lieu/d2/dap_an_mien.json).
Mỗi CQ: câu hỏi một nhân viên nghiệp vụ sẽ hỏi, đáp án ngắn, câu trích NGUYÊN VĂN làm căn cứ và tệp chứa nó. Câu trích
được kiểm bằng `sources.locate`; câu không có trong tệp bị loại (không sửa, không thay). Thêm vài câu hỏi mà tài liệu
không trả lời được (đáp án null) để đo việc từ chối.

Bộ CQ được lưu (ket-qua/tn14_cq.json) TRƯỚC khi chạy tn14 và không sinh lại nếu đã có (trừ --chay-lai). Model sinh CQ
(mặc định Sonnet) khác model chấm của tn14 (Opus), ghi trong meta.

    uv run python paper/experiments/sinh_cq.py --tran-usd 3
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common  # noqa: E402
from common import D2, Ngansach  # noqa: E402

TEN = "tn14_cq"
MOI_MIEN = 20
KHONG_CO = 2  # mỗi miền thêm vài câu tài liệu không trả lời được
PROMPT = """Bạn soạn câu hỏi năng lực (competency questions) để kiểm một ontology nghiệp vụ của miền "{mien}".
Dưới đây là TOÀN VĂN các tài liệu của miền này (tiếng Anh). Soạn đúng {n} câu hỏi mà một nhân viên của miền sẽ hỏi trợ lý
nội bộ, mỗi câu trả lời được bằng MỘT câu trong tài liệu. Câu hỏi viết bằng tiếng Việt; đáp án ngắn bằng tiếng Việt.
Rải đều các tài liệu và các khái niệm (đối tượng, trường, trạng thái, quy tắc). Không hỏi về giao diện (nút bấm, menu).
Thêm đúng {k} câu hỏi cùng chủ đề miền mà tài liệu KHÔNG trả lời được (đáp án null, cau_trich "", tep "").

Trả về DUY NHẤT JSON {{"cq": [{{"hoi": "...", "dap_an": "..." hoặc null, "tep": "tên tệp", "cau_trich": "câu NGUYÊN VĂN
chép đúng từng ký tự từ tệp đó"}}]}}.

{tai_lieu}"""


def mien_cua_tep() -> dict[str, str]:
    return json.loads((D2 / "dap_an_mien.json").read_text(encoding="utf-8"))["tai_lieu"]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--model", default="claude-sonnet-5-5")
    ap.add_argument("--tran-usd", type=float, default=3.0)
    ap.add_argument("--chay-lai", action="store_true")
    a = ap.parse_args(argv)
    if common.da_co(TEN) and not a.chay_lai:
        print(f"Đã có ket-qua/{TEN}.json; dùng --chay-lai để sinh lại.")
        return 0
    from studio import sources
    theo_mien: dict[str, list[Path]] = {}
    for tep, m in mien_cua_tep().items():
        if m != "chung":
            theo_mien.setdefault(m, []).append(D2 / "tai-lieu" / tep)
    ns = Ngansach(a.tran_usd)
    runner = ns.runner(a.model, nhan="tn14_sinh_cq")
    cq, loai = [], []
    for m in sorted(theo_mien):
        van = {f.name: f.read_text(encoding="utf-8") for f in sorted(theo_mien[m])}
        tai_lieu = "\n\n".join(f"=== TÀI LIỆU: {t} ===\n{v}" for t, v in van.items())
        text = runner(PROMPT.format(mien=m, n=MOI_MIEN, k=KHONG_CO, tai_lieu=tai_lieu))
        s, e = text.find("{"), text.rfind("}")
        for x in json.loads(text[s:e + 1]).get("cq", []):
            if not isinstance(x, dict) or not str(x.get("hoi") or "").strip():
                continue
            r = {"mien": m, "hoi": x["hoi"].strip(), "dap_an": x.get("dap_an"), "tep": x.get("tep") or "",
                 "cau_trich": (x.get("cau_trich") or "").strip()}
            if r["dap_an"] is None:
                r["tep"], r["cau_trich"], r["dong"] = "", "", None
                cq.append(r)
                continue
            dong = sources.locate(van.get(r["tep"], ""), r["cau_trich"]) if r["tep"] in van else None
            if dong is None:
                loai.append(dict(r, ly_do="câu trích không có nguyên văn trong tệp"))
                continue
            cq.append(dict(r, dong=dong))
    for k, r in enumerate(cq, 1):
        r["k"] = k
    kq = {"meta": common.meta(a.model, 1), "ghi_chu": ("CQ do model sinh (không phải người soạn), mỗi miền một lời gọi "
                                                       "chỉ thấy tài liệu miền đó; câu trích đã kiểm nguyên văn."),
          "so_cq": len(cq), "theo_mien": {m: sum(1 for r in cq if r["mien"] == m) for m in sorted(theo_mien)},
          "khong_co_dap_an": sum(1 for r in cq if r["dap_an"] is None), "bi_loai": loai,
          "chi_phi_usd": round(ns.da_dung, 4), "cq": cq}
    common.ghi_ket_qua(TEN, kq, chay_lai=a.chay_lai)
    print(json.dumps({k: v for k, v in kq.items() if k not in ("cq", "bi_loai")}, ensure_ascii=False, indent=1))
    print(f"bị loại: {len(loai)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
