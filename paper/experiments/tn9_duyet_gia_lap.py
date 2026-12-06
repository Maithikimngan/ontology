"""Duyệt GIẢ LẬP điều kiện a của tn9: Claude đóng vai business owner, duyệt từng mục theo câu trích.

KHÔNG phải người duyệt. Dùng khi chưa có business owner, để chạy thử cả quy trình tn9. Mọi quyết định ghi `by =
gia-lap-bo`; mọi số đo từ workspace này phải được báo là "duyệt giả lập", không được báo là người duyệt. Không ghi
thời gian duyệt (không đo công duyệt).

    uv run python paper/experiments/tn9_duyet_gia_lap.py --luot 1 --tran-usd 5
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import GOC, Ngansach, ghi_ket_qua, meta  # noqa: E402

BO = "thue"
BY = "gia-lap-bo"
LO = 30
PROMPT = """Bạn đóng vai chủ doanh nghiệp duyệt ontology nghiệp vụ. Mỗi mục có tên, định nghĩa và câu trích nguyên văn từ
tài liệu của công ty. Với từng mục, quyết định:
- "dong_y": định nghĩa đúng ý câu trích và đáng giữ.
- "bo": mục sai ý câu trích, trùng lặp vô ích, hoặc không phải tri thức nghiệp vụ.
Mục có đánh dấu CẦN CĂN CỨ (tài liệu nói khác nhau ở chỗ khác) phải kèm "can_cu": một câu ngắn giải thích vì sao giữ.
Trả về DUY NHẤT JSON {{"quyet_dinh": [{{"id": mã, "hanh_dong": "dong_y" hoặc "bo", "can_cu": ""}}]}}.

CÁC MỤC:
{muc}"""


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--luot", type=int, default=1)
    ap.add_argument("--tran-usd", type=float, default=5.0)
    ap.add_argument("--model", default="")
    a = ap.parse_args(argv)
    ws = GOC / "workspaces" / f"tn9-luot{a.luot}-a"
    os.environ["ONTO_DATA"] = str(ws)
    from studio import store
    ngansach = Ngansach(a.tran_usd)
    runner = ngansach.runner(a.model or None, nhan="tn9_gia_lap_bo")

    doc = store.load(BO)
    cho = [i for i in doc["items"] if i.get("status") == "de_xuat"]
    dem = {"dong_y": 0, "bo": 0, "bo_qua": 0}
    for k in range(0, len(cho), LO):
        lo = cho[k:k + LO]
        doc = store.load(BO)
        dong = []
        for i in lo:
            can = store.can_can_cu(doc, i)
            dong.append(json.dumps({"id": i["id"], "ten": i["name"], "dinh_nghia": i.get("definition") or "",
                                    "cau_trich": (i.get("source") or {}).get("quote") or "",
                                    **({"CAN_CAN_CU": True} if can else {})}, ensure_ascii=False))
        text = runner(PROMPT.format(muc="\n".join(dong)))
        s, e = text.find("{"), text.rfind("}")
        qd = {q["id"]: q for q in json.loads(text[s:e + 1]).get("quyet_dinh", [])}
        for i in lo:
            q = qd.get(i["id"])
            if not q or q.get("hanh_dong") not in ("dong_y", "bo"):
                dem["bo_qua"] += 1
                continue
            note = (q.get("can_cu") or "").strip()
            try:
                store.decide(BO, i["id"], q["hanh_dong"], by=BY, note=note or "")
                dem[q["hanh_dong"]] += 1
            except ValueError:
                # Cần căn cứ mà model không ghi: giữ trong hàng chờ, không tự bịa căn cứ.
                dem["bo_qua"] += 1
        print(f"lô {k // LO + 1}: {dem}", flush=True)
    v = store.freeze(BO, "v1 (duyệt giả lập)", BY)
    kq = {"meta": meta(a.model or "mac-dinh-cua-cli", 1), "luot": a.luot, "gia_lap": True,
          "ghi_chu": "Claude đóng vai business owner; không phải người duyệt.", "dem": dem, "phien_ban": v.get("version"),
          "chi_phi_usd": round(ngansach.da_dung, 4)}
    ghi_ket_qua(f"tn9_duyet_gia_lap_luot{a.luot}", kq, chay_lai=True)
    print(json.dumps(kq, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
