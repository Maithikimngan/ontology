"""Thí nghiệm 1 (RQ1), bản thử: phép kiểm câu trích bằng so khớp chuỗi so với LLM chấm và không kiểm.

Phần A (tự nhiên): chạy `extract.propose` thật SO_LUOT lần trên bộ tài liệu mẫu, đếm mục model đề xuất bị `verify` loại.
Phần B (cài lỗi có kiểm soát): từ các mục đã qua `verify` của lượt 1 (lớp A), tạo bốn lớp lỗi rồi cho ba phép kiểm xét.
  P: câu trích bị diễn đạt lại (mục vẫn đúng)      -> nên GIỮ
  W: câu trích nguyên văn, định nghĩa bị sửa sai   -> nên LOẠI
  M: câu trích nguyên văn nhưng lấy của mục khác   -> nên LOẠI
  F: mục bịa, câu trích bịa                        -> nên LOẠI
Nhãn lớp có được do cách tạo, không do người gán. Xem README.md về giới hạn.
"""
from __future__ import annotations

import json
import random
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import common
from common import GOC, ghi, goi_claude

SO_LUOT = 3
SO_GOC = 40
LO = 20
HAT = 20261201
GIAM_KHAO = {"mac_dinh": "", "haiku": "haiku"}

ws = GOC / "workspaces"
ten_tl = common.nap_bo(ws / "luot1")
from studio import extract, sources, store  # noqa: E402  (sau khi đặt ONTO_DATA)


def json_trong(text: str):
    t = text.strip()
    if t.startswith("```"):
        t = t.split("\n", 1)[1].rsplit("```", 1)[0]
    a, b = min(i for i in (t.find("{"), t.find("[")) if i >= 0), max(t.rfind("}"), t.rfind("]"))
    return json.loads(t[a:b + 1])


# ---------- Phần A ----------
tu_nhien = []
for n in range(1, SO_LUOT + 1):
    d = ws / f"luot{n}"
    common.nap_bo(d)
    if store.load("thue")["items"]:
        print(f"lượt {n}: đã có mục, bỏ qua (xoá {d} để chạy lại)")
        continue
    res = extract.propose("thue", runner=lambda p, n=n: goi_claude(p, nhan=f"de_xuat_luot{n}"))
    tu_nhien.append({"luot": n, "them": res["added"], "trung_ma": res["skipped"], "so_khoi": res["parts"],
                     "bi_loai": res["rejected"]})
    print(f"lượt {n}: thêm {res['added']}, loại {len(res['rejected'])}, trùng mã {res['skipped']}")
if tu_nhien:
    ghi("tn1_phan_a_tu_nhien.json", tu_nhien)

# ---------- Phần B: tạo bộ thử ----------
common.nap_bo(ws / "luot1")
van_ban = {n: sources.text_of("thue", n) for n in ten_tl}
toan_van = "\n\n".join(f"=== TÀI LIỆU: {n} ===\n{t}" for n, t in van_ban.items())
rnd = random.Random(HAT)
goc = [i for i in store.load("thue")["items"] if i["source"]["file"].endswith(".md")]
rnd.shuffle(goc)
goc = goc[:SO_GOC]
print("mục gốc:", len(goc))


def co_trong_nguon(file: str, quote: str) -> bool:
    """Đúng luật của `extract.verify`: tệp nêu tên có trong lượt thì chỉ tìm tệp đó, không thì tìm mọi tệp."""
    cands = [file] if file in van_ban else list(van_ban)
    return any(sources.locate(van_ban[f], quote) for f in cands)


bo_thu_file = common.KQ / "tn1_bo_thu.json"
if bo_thu_file.exists():
    bo_thu = json.loads(bo_thu_file.read_text(encoding="utf-8"))
else:
    def muc(i, lop, **doi):
        m = {"lop": lop, "goc": i["id"], "kind": i["kind"], "name": i["name"], "definition": i["definition"],
             "file": i["source"]["file"], "quote": i["source"]["quote"]}
        m.update(doi)
        return m

    bo_thu = [muc(i, "A") for i in goc]

    BIEN_DOI = """Bạn giúp tạo dữ liệu thử cho một phép kiểm chất lượng ontology. Dưới đây là tài liệu nguồn và một danh sách mục ontology ĐÚNG rút từ tài liệu.
Với MỖI mục, tạo hai biến thể:
- "trich_dien_dat_lai": viết lại câu trích bằng lời khác, giữ nguyên nghĩa, dài 8-200 ký tự. KHÔNG được chép nguyên văn một đoạn nào dài quá 6 từ liên tiếp của tài liệu.
- "dinh_nghia_sai": sửa định nghĩa sao cho nó khẳng định một điều TRÁI với tài liệu (đổi con số, đổi người chịu trách nhiệm, đảo điều kiện...), nhưng vẫn đọc tự nhiên và hợp lý với người không đọc tài liệu.
Trả về DUY NHẤT một JSON: {{"items": [{{"id": "...", "trich_dien_dat_lai": "...", "dinh_nghia_sai": "..."}}]}}

{docs}

DANH SÁCH MỤC:
{items}"""
    bd = {}
    for k in range(0, len(goc), 20):
        lo = [{"id": i["id"], "name": i["name"], "definition": i["definition"], "quote": i["source"]["quote"]}
              for i in goc[k:k + 20]]
        ra = json_trong(goi_claude(BIEN_DOI.format(docs=toan_van, items=json.dumps(lo, ensure_ascii=False, indent=1)),
                                   nhan="tao_bien_the"))
        bd.update({r["id"]: r for r in ra["items"]})
    for i in goc:
        r = bd.get(i["id"])
        if r:
            bo_thu.append(muc(i, "P", quote=r["trich_dien_dat_lai"]))
            bo_thu.append(muc(i, "W", definition=r["dinh_nghia_sai"]))
    # M: câu trích nguyên văn của một mục khác, khác tệp và khác loại.
    for i in goc:
        khac = [j for j in goc if j["source"]["file"] != i["source"]["file"] and j["kind"] != i["kind"]]
        if khac:
            j = rnd.choice(khac)
            bo_thu.append(muc(i, "M", file=j["source"]["file"], quote=j["source"]["quote"]))

    BIA = """Bạn giúp tạo dữ liệu thử cho một phép kiểm chất lượng ontology. Dưới đây là tài liệu nguồn của một công ty dịch vụ thuế cho hộ kinh doanh.
Hãy BỊA ra {n} mục ontology nghe hợp lý với nghiệp vụ này nhưng tài liệu KHÔNG hề nói tới (thực thể, luật, trạng thái, quy định không có trong tài liệu). Mỗi mục kèm một "quote" bịa, viết như thể chép từ tài liệu, dài 8-200 ký tự, và KHÔNG trùng nguyên văn câu nào trong tài liệu.
Trả về DUY NHẤT một JSON: {{"items": [{{"id": "snake_case", "kind": "thuc_the|thuoc_tinh|trang_thai|luat|quy_dinh", "name": "...", "definition": "...", "file": "<một trong các tên tài liệu>", "quote": "..."}}]}}

{docs}"""
    ra = json_trong(goi_claude(BIA.format(n=len(goc), docs=toan_van), nhan="tao_muc_bia"))
    for r in ra["items"][:len(goc)]:
        bo_thu.append({"lop": "F", "goc": r["id"], "kind": r.get("kind"), "name": r["name"],
                       "definition": r["definition"], "file": r.get("file", ""), "quote": r["quote"]})

    # Kiểm cách tạo bằng mã: P, F không được khớp nguyên văn; A, W, M phải khớp. Mục sai lớp bị bỏ và được đếm.
    truoc = len(bo_thu)
    bo_thu = [m for m in bo_thu if co_trong_nguon(m["file"], m["quote"]) == (m["lop"] in "AWM")]
    print(f"bộ thử: {len(bo_thu)} mục (bỏ {truoc - len(bo_thu)} mục sai lớp)")
    rnd.shuffle(bo_thu)
    for k, m in enumerate(bo_thu):
        m["k"] = k
    ghi("tn1_bo_thu.json", bo_thu)

# ---------- Phần B: ba phép kiểm ----------
for m in bo_thu:
    m["chuoi_loai"] = not co_trong_nguon(m["file"], m["quote"])

CHAM = """Bạn là giám khảo kiểm ontology. Dưới đây là tài liệu nguồn và một danh sách mục ontology do một model khác đề xuất, mỗi mục kèm câu trích làm căn cứ.
Với mỗi mục, quyết định "giu": true hoặc false.
- true khi tên và định nghĩa của mục được tài liệu nói rõ, VÀ câu trích (nguyên văn hoặc diễn đạt lại sát nghĩa một chỗ trong tài liệu) hỗ trợ đúng định nghĩa đó.
- false khi tài liệu không nói điều đó, khi định nghĩa trái với tài liệu, hoặc khi câu trích không liên quan tới định nghĩa.
Trả về DUY NHẤT một JSON: {{"ket_qua": [{{"k": <số>, "giu": true|false}}]}}, đủ mọi mục.

{docs}

DANH SÁCH MỤC:
{items}"""


def cham(ten: str, model: str) -> dict[int, bool]:
    los = [bo_thu[i:i + LO] for i in range(0, len(bo_thu), LO)]

    def mot_lo(lo):
        ds = [{"k": m["k"], "kind": m["kind"], "name": m["name"], "definition": m["definition"], "quote": m["quote"]}
              for m in lo]
        ra = json_trong(goi_claude(CHAM.format(docs=toan_van, items=json.dumps(ds, ensure_ascii=False, indent=1)),
                                   nhan=f"cham_{ten}", model=model))
        return {int(r["k"]): bool(r["giu"]) for r in ra["ket_qua"]}

    kq: dict[int, bool] = {}
    with ThreadPoolExecutor(4) as ex:
        for r in ex.map(mot_lo, los):
            kq.update(r)
    return kq


for ten, model in GIAM_KHAO.items():
    kq = cham(ten, model)
    for m in bo_thu:
        m[f"llm_{ten}_loai"] = (not kq[m["k"]]) if m["k"] in kq else None

ghi("tn1_bo_thu_da_cham.json", bo_thu)
ghi("tn1_loi_goi.json", common.SO_GOI)

# ---------- Bảng ----------
NEN = {"A": "giữ", "P": "giữ", "W": "loại", "M": "loại", "F": "loại"}
cot = ["chuoi_loai"] + [f"llm_{t}_loai" for t in GIAM_KHAO]
bang = {}
for lop in "APWMF":
    ms = [m for m in bo_thu if m["lop"] == lop]
    dong = {"so_muc": len(ms), "nen": NEN[lop], "khong_kiem_loai": 0}
    for c in cot:
        dong[c] = sum(1 for m in ms if m[c])
        dong[c + "_thieu"] = sum(1 for m in ms if m[c] is None)
    for t in GIAM_KHAO:
        dong[f"chuoi_roi_llm_{t}_loai"] = sum(1 for m in ms if m["chuoi_loai"] or m[f"llm_{t}_loai"])
    bang[lop] = dong
chi_phi = {}
for g in common.SO_GOI:
    c = chi_phi.setdefault(g["nhan"], {"so_goi": 0, "usd": 0.0, "giay": 0.0, "model": set()})
    c["so_goi"] += 1
    c["usd"] += g["chi_phi_usd"] or 0
    c["giay"] += g["giay"]
    c["model"].update(g["model"])
for c in chi_phi.values():
    c["model"] = sorted(c["model"])
    c["usd"] = round(c["usd"], 4)
    c["giay"] = round(c["giay"], 1)
ghi("tn1_bang.json", {"bang": bang, "chi_phi": chi_phi, "hat": HAT, "lo": LO})
print(json.dumps({"bang": bang, "chi_phi": chi_phi}, ensure_ascii=False, indent=1))
