"""tn12: đếm mục mới lấy từ đoạn tài liệu không đổi, từ các workspace tn12 đã lưu (không gọi model).

Mục mới: mục của `quy-trinh-lap-to-khai.md` có lần đề xuất đầu tiên trong lượt cập nhật (ngày chạy tn12, 2026-12-03).
"Lấy từ đoạn không đổi": câu trích (đã gộp khoảng trắng, thẳng hoá ngoặc kép cong) có nguyên văn trong bản tài liệu
trước khi sửa, tức bản ghim không trùng tài liệu hiện tại.

    uv run python paper/experiments/tn12_khong_doi.py
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common  # noqa: E402

WS = common.GOC / "workspaces"
TEP = "quy-trinh-lap-to-khai.md"
NGAY_CHAY = "2026-12-03"


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", s.replace("“", '"').replace("”", '"').replace("’", "'")).strip()


def dem(ws: Path) -> dict:
    d = json.loads((ws / "ontology.json").read_text(encoding="utf-8"))
    dau = lambda i: (i.get("history") or [{}])[0].get("at", "")  # noqa: E731
    cua_tep = [i for i in d["items"] if (i.get("source") or {}).get("file") == TEP]
    moi = [i for i in cua_tep if dau(i) >= NGAY_CHAY]
    hien = (ws / "sources" / f"{TEP}.txt").read_text(encoding="utf-8")
    ghim = ws / "sources" / "ghim"
    cu = {(i.get("source") or {}).get("sha256") for i in cua_tep if dau(i) < NGAY_CHAY}
    van_ban_cu = [t for s in cu if s and (ghim / f"{s}.txt").exists()
                  for t in [(ghim / f"{s}.txt").read_text(encoding="utf-8")] if t != hien]
    goc = _norm("\n".join(van_ban_cu))
    tu_cu = [i["id"] for i in moi if _norm(i["source"]["quote"]) in goc]
    return {"muc_moi": len(moi), "tu_doan_khong_doi": len(tu_cu), "ma": tu_cu, "so_ban_cu": len(van_ban_cu)}


def main() -> int:
    kq = {"meta": common.meta("không gọi model", 3), "dinh_nghia": __doc__.split("\n\n")[1]}
    for kieu in ("vung-doi", "ca-tai-lieu"):
        cac = [dem(WS / f"tn12-luot{n}-{kieu}" / "thue") for n in (1, 2, 3)]
        kq[kieu] = {"cac_luot": cac, "tu_doan_khong_doi": [c["tu_doan_khong_doi"] for c in cac]}
        print(kieu, kq[kieu]["tu_doan_khong_doi"])
    common.ghi_ket_qua("tn12_khong_doi", kq, chay_lai=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
