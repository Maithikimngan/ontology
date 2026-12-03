"""tn13: cổng câu trích với một model 7B chạy trên máy (Qwen2.5-7B-Instruct, Q4_K_M, qua llama-server).

Đáp ứng điều kiện D019 của lượt chấm trước: cho thấy cổng câu trích chặn mục ở đầu vào thật hơn Claude. Mỗi lượt:
đề xuất trên bộ mẫu (4 tài liệu + cấu trúc database) vào workspace mới bằng model 7B; rồi một model khác (Claude Opus,
máy chấm, không phải người) gán nhãn từng mục bị cổng loại và từng mục được nhận, đối chiếu với toàn văn bộ mẫu.

Nhãn mục bị loại:  bia (nội dung câu trích không có ở tài liệu nào), sai_tep (câu có thật nhưng ở tài liệu khác),
                   sua_nhe (gần nguyên văn một câu có thật, cùng ý: cổng loại nhầm), khac.
Nhãn mục được nhận: dung (tên và định nghĩa đúng ý câu trích), sai (sai ý), vo_ich (không phải tri thức nghiệp vụ).

Chạy trước:  llama-server -hf bartowski/Qwen2.5-7B-Instruct-GGUF:Q4_K_M -c 32768 --port 8080 -ngl 99 --temp 0
    uv run python paper/experiments/tn13_cong_7b.py --luot 1 --tran-usd 5
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import GOC, MAU, Ngansach, ghi, nap_bo  # noqa: E402

BO = "thue"
MODEL_7B = "Qwen2.5-7B-Instruct-Q4_K_M (llama.cpp, nhiệt độ 0)"
PROMPT_LOAI = """Dưới đây là TOÀN VĂN bộ tài liệu của một công ty, rồi danh sách câu trích mà một model nhỏ đưa ra làm căn
cứ cho các mục ontology. Phép so khớp chuỗi đã loại các mục này. Với từng mục, gán đúng một nhãn:
- "bia": nội dung câu trích không có ở tài liệu nào (bịa hoặc suy diễn).
- "sai_tep": câu có thật gần nguyên văn, nhưng nằm ở tài liệu khác với tài liệu model nêu.
- "sua_nhe": gần nguyên văn một câu có thật trong đúng tài liệu, cùng ý (chỉ khác dấu, chữ, lược bớt).
- "khac": trường hợp khác (ghi lý do).
Trả về DUY NHẤT JSON {{"nhan": [{{"id": mã, "nhan": ..., "ly_do": "một câu ngắn"}}]}}.

TÀI LIỆU:
{tai_lieu}

MỤC BỊ LOẠI:
{muc}"""
PROMPT_NHAN = """Dưới đây là TOÀN VĂN bộ tài liệu của một công ty, rồi các mục ontology một model nhỏ đề xuất, mỗi mục có
tên, định nghĩa và câu trích (đã kiểm có thật trong tài liệu). Với từng mục, gán đúng một nhãn:
- "dung": tên và định nghĩa đúng ý câu trích và tài liệu.
- "sai": định nghĩa sai ý, gán sai loại, hoặc nói điều tài liệu không nói.
- "vo_ich": không phải tri thức nghiệp vụ (chung chung, trùng lặp vô nghĩa).
Trả về DUY NHẤT JSON {{"nhan": [{{"id": mã, "nhan": ..., "ly_do": "một câu ngắn"}}]}}.

TÀI LIỆU:
{tai_lieu}

MỤC:
{muc}"""


def _json(text: str) -> dict:
    s, e = text.find("{"), text.rfind("}")
    return json.loads(text[s:e + 1])


def _toan_van() -> str:
    phan = []
    for f in sorted(MAU.glob("*.md")):
        if f.name != "README.md":
            phan.append(f"=== {f.name} ===\n{f.read_text(encoding='utf-8')}")
    phan.append(f"=== he-thong-cu.sql ===\n{(MAU / 'he-thong-cu.sql').read_text(encoding='utf-8')}")
    return "\n\n".join(phan)


def _cham(runner, mau: str, muc: list[dict], lo: int = 40) -> dict[str, dict]:
    ra: dict[str, dict] = {}
    for k in range(0, len(muc), lo):
        dong = "\n".join(json.dumps(m, ensure_ascii=False) for m in muc[k:k + lo])
        for x in _json(runner(mau.format(tai_lieu=_toan_van(), muc=dong))).get("nhan", []):
            ra[x["id"]] = x
    return ra


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--luot", type=int, default=1)
    ap.add_argument("--url", default="http://127.0.0.1:8080/v1")
    ap.add_argument("--model-cham", default="claude-opus-5-5")
    ap.add_argument("--tran-usd", type=float, default=5.0)
    ap.add_argument("--max-muc", type=int, default=20, help="trần mục mỗi lời gọi; 60 làm model 7B lặp vô tận")
    a = ap.parse_args(argv)

    ws = GOC / "workspaces" / f"tn13-luot{a.luot}"
    if ws.exists():
        shutil.rmtree(ws)
    nap_bo(ws, BO)
    os.environ.update(ONTO_MODEL_PROVIDER="deepseek", ONTO_DEEPSEEK_BASE_URL=a.url, ONTO_DEEPSEEK_MODEL="qwen2.5-7b")
    from studio import extract, models, store
    chay = models.chon("deepseek")
    giay = []
    cat: list[int] = []

    def runner(p: str) -> str:
        t0 = time.time()
        try:
            out = chay(p)
        except RuntimeError as exc:  # model 7B lặp tới trần token: ghi là khối hỏng, không có mục nào
            if "bị cắt" not in str(exc):
                raise
            cat.append(len(giay))
            out = "{}"
        giay.append(round(time.time() - t0, 1))
        return out

    t0 = time.time()
    res = extract.propose(BO, runner=runner, max_items=a.max_muc, progress=lambda s: print(" ", s, flush=True))
    tg = round(time.time() - t0)
    doc = store.load(BO)
    nhan = [{"id": i["id"], "loai": i.get("kind"), "ten": i["name"], "dinh_nghia": i.get("definition") or "",
             "tep": (i.get("source") or {}).get("file") or (i.get("source") or {}).get("name") or "",
             "cau_trich": (i.get("source") or {}).get("quote") or ""} for i in doc["items"]]
    loai = [{"id": r["id"], "ten": r["name"], "ly_do_loai": r["reason"], "cau_trich": r["quote"]} for r in res["rejected"]]
    print(f"7B: nhận {len(nhan)}, loại {len(loai)}, trùng mã {res['skipped']}, {tg} giây", flush=True)

    ns = Ngansach(a.tran_usd)
    cham = ns.runner(a.model_cham, nhan="tn13_cham")
    nh_loai = _cham(cham, PROMPT_LOAI, loai) if loai else {}
    nh_nhan = _cham(cham, PROMPT_NHAN, nhan) if nhan else {}

    def dem(ds, nh, nhans):
        d = {n: 0 for n in nhans}
        d["chua_cham"] = 0
        for m in ds:
            x = nh.get(m["id"])
            d[x["nhan"] if x and x.get("nhan") in nhans else "chua_cham"] += 1
        return d

    kq = {
        "luot": a.luot, "model_de_xuat": MODEL_7B, "max_muc": a.max_muc, "model_cham": a.model_cham,
        "ghi_chu": "Nhãn do model chấm (không phải người); chưa chấm tay.",
        "so_khoi": res["parts"], "loi_goi_bi_cat_vi_lap": cat, "giay_de_xuat": tg, "giay_moi_loi_goi": giay,
        "nhan": len(nhan), "bi_loai": len(loai), "trung_ma": res["skipped"],
        "ly_do_loai": {r: sum(1 for x in loai if x["ly_do_loai"] == r) for r in sorted({x["ly_do_loai"] for x in loai})},
        "nhan_muc_bi_loai": dem(loai, nh_loai, ("bia", "sai_tep", "sua_nhe", "khac")),
        "nhan_muc_duoc_nhan": dem(nhan, nh_nhan, ("dung", "sai", "vo_ich")),
        "chi_phi_cham_usd": round(ns.da_dung, 4),
        "chi_tiet": {"bi_loai": [dict(m, cham=nh_loai.get(m["id"])) for m in loai],
                     "duoc_nhan": [dict(m, cham=nh_nhan.get(m["id"])) for m in nhan]},
    }
    print(ghi(f"tn13_cong_7b_luot{a.luot}.json", kq))
    print(json.dumps({k: v for k, v in kq.items() if k != "chi_tiet"}, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
