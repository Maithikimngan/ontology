"""Thử xem cổng câu trích có lúc nào loại mục thật không, khi đổi sang model nhỏ hơn và tài liệu ở dạng PDF.

Mỗi điều kiện một workspace mới, một lượt đề xuất bằng model thật, không máy chấm. Ghi số mục thêm và danh sách bị loại.

    ../ontology/.venv/bin/python tn7_muc_bi_loai.py haiku_md haiku_pdf [fable_pdf]
"""
from __future__ import annotations

import os
import shutil
import sys

from common import GOC, MAU, SO_GOI, ghi, goi_claude

DK = {"haiku_md": ("haiku", "md"), "haiku_pdf": ("haiku", "pdf"), "fable_pdf": ("", "pdf"),
      # Model nhỏ chạy trên máy qua Ollama (cổng kiểu OpenAI), gọi bằng đúng runner `deepseek` của Studio.
      # Tạo trước: ollama pull qwen2.5:3b; ollama create qwen2.5-3b-16k (num_ctx 16384, temperature 0).
      "qwen3b_md": ("ollama:qwen2.5-3b-16k", "md")}


def chay(ten: str) -> dict:
    model, dang = DK[ten]
    ws = GOC / "workspaces" / f"tn7-{ten}"
    if ws.exists():
        shutil.rmtree(ws)
    os.environ["ONTO_DATA"] = str(ws)
    from studio import cau_truc, extract, sources, store
    ws.mkdir(parents=True)
    store.create("thue", "Dịch vụ thuế hộ kinh doanh (mẫu)")
    thu_muc = MAU / "pdf" if dang == "pdf" else MAU
    for f in sorted(thu_muc.glob(f"*.{dang}")):
        if f.name != "README.md":
            sources.add("thue", f.name, f.read_bytes())
    sql = MAU / "he-thong-cu.sql"
    cau_truc.luu("thue", "he-thong-cu", cau_truc.doc_sql(sql.name, sql.read_bytes()))
    dau = len(SO_GOI)
    if model.startswith("ollama:"):
        import time
        from studio import models
        os.environ.update(ONTO_MODEL_PROVIDER="deepseek", ONTO_DEEPSEEK_BASE_URL="http://127.0.0.1:11434/v1",
                          ONTO_DEEPSEEK_MODEL=model.split(":", 1)[1])
        chay = models.chon("deepseek")

        def runner(p: str) -> str:
            t0 = time.time()
            out = chay(p)
            SO_GOI.append({"nhan": f"de_xuat_{ten}", "model": [model], "chi_phi_usd": 0, "giay": round(time.time() - t0, 1),
                           "ky_tu_prompt": len(p)})
            return out
    else:
        def runner(p: str) -> str:
            return goi_claude(p, nhan=f"de_xuat_{ten}", model=model)
    try:
        res = extract.propose("thue", runner=runner)
    except Exception as exc:  # noqa: BLE001 - model nhỏ có thể trả JSON hỏng; đó cũng là một kết quả
        return {"dieu_kien": ten, "model": [model], "dang_tai_lieu": dang, "loi": f"{type(exc).__name__}: {exc}"[:400],
                "so_loi_goi": len(SO_GOI) - dau}
    goi = SO_GOI[dau:]
    return {"dieu_kien": ten, "model": sorted({m for g in goi for m in g["model"]}), "dang_tai_lieu": dang,
            "so_khoi": res["parts"], "them": res["added"], "trung_ma": res["skipped"], "co": res["flags"],
            "bi_loai": res["rejected"], "chi_phi_usd": round(sum(g["chi_phi_usd"] or 0 for g in goi), 3),
            "giay": round(sum(g["giay"] for g in goi))}


if __name__ == "__main__":
    out = [chay(t) for t in sys.argv[1:]]
    for o in out:
        if "loi" in o:
            print(o["dieu_kien"], "LỖI", o["loi"])
            continue
        print(o["dieu_kien"], o["model"], "thêm", o["them"], "loại", len(o["bi_loai"]), "cờ", o["co"], o["chi_phi_usd"], "USD")
    print(ghi("tn7_muc_bi_loai_" + "_".join(sys.argv[1:]) + ".json", out))
