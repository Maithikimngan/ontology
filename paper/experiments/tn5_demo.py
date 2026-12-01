"""Chạy thử ba bổ sung (cờ mâu thuẫn, máy chấm, ghim tài liệu) trên bộ tài liệu mẫu, bằng model thật.

Tạo workspace `workspaces/demo` mới, đề xuất một lượt, cho máy chấm đọc lại, rồi ghi lại: có cờ mâu thuẫn nào không,
máy chấm nghi ngờ mục nào, có mục nào lệch nguồn không. Workspace này cũng là bộ dùng để trình diễn.

    ../ontology/.venv/bin/python tn5_demo.py
"""
from __future__ import annotations

import shutil

from common import GOC, SO_GOI, ghi, goi_claude, nap_bo

WS = GOC / "workspaces" / "demo"
MODEL_CHAM = "haiku"


def main() -> None:
    if WS.exists():
        shutil.rmtree(WS)
    names = nap_bo(WS)
    from studio import extract, store

    res = extract.propose("thue", names, runner=lambda p: goi_claude(p, nhan="de_xuat"),
                          progress=lambda s: print(s, flush=True))
    print("đề xuất:", {k: (len(v) if isinstance(v, list) else v) for k, v in res.items()}, flush=True)
    cham = extract.cham("thue", runner=lambda p: goi_claude(p, nhan="cham", model=MODEL_CHAM),
                        progress=lambda s: print(s, flush=True))
    print("máy chấm:", cham, flush=True)

    doc = store.load("thue")
    ten = {i["id"]: i["name"] for i in doc["items"]}
    out = {
        "de_xuat": {"them": res["added"], "trung_ma": res["skipped"], "so_khoi": res["parts"],
                    "bi_loai": res["rejected"], "co_mau_thuan": res["flags"]},
        "muc_mau_thuan_trong_khoi": [i["id"] for i in doc["items"] if i["certainty"] == "mau_thuan"],
        "co": [{"muc": f["item"], "ten_muc": ten.get(f["item"]), "ghi_chu": f["note"], "nguon": f["source"]}
               for f in doc.get("flags", [])],
        "may_cham": dict(cham, model=MODEL_CHAM,
                         nghi_ngo_chi_tiet=[{"muc": k, "ten_muc": ten.get(k), "ly_do": v["ly_do"]}
                                            for k, v in doc.get("cham", {}).items() if v["nghi_ngo"]]),
        "lech_nguon": extract.kiem_lai("thue"),
        "loi_goi": SO_GOI,
        "tong_chi_phi_usd": round(sum(g["chi_phi_usd"] or 0 for g in SO_GOI), 2),
    }
    print(ghi("tn5_demo.json", out))


if __name__ == "__main__":
    main()
