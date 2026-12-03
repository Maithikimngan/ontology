"""tn15: ánh xạ tài liệu ↔ database (cách 2), trên bộ Sao Mai và bộ D2 (Odoo).

Mỗi lượt, mỗi bộ:
  0. Đề xuất mục nghiệp vụ từ tài liệu (không từ cấu trúc) vào workspace gốc của lượt; dùng chung cho mọi phần sau.
  1. Ánh xạ, hai cấu hình trên hai bản chép của workspace gốc: "luat" (chỉ lớp luật) và "luat_llm" (luật + model).
     So với đáp án lưu trước (paper/du-lieu/<bo>/dap_an_anh_xa.json): một ánh xạ khớp đáp án khi cùng cột và cùng khái
     niệm (câu trích trùng nhau, hoặc tên mục khớp tên khái niệm). Đáp án không đủ mọi cặp đúng, nên ánh xạ ngoài đáp
     án được một model khác (Opus, máy chấm, không phải người) chấm đúng/sai; báo cả độ đúng chỉ theo đáp án và theo
     đáp án + máy chấm.
  2. (chỉ D2) Rà lệch tài liệu ↔ database trên bản luat_llm; so với 10 chỗ lệch cài sẵn (lech_cai_san.json). Cờ
     ngoài 10 chỗ đó được máy chấm xét có thật là lệch không.
  3. Schema đổi 5 chỗ trên bản luat_llm sau khi duyệt hết (duyệt giả lập, by = "tn15"): xoá 2 cột đang có ánh xạ, đổi
     kiểu 1 cột có ánh xạ, thêm giá trị cho phép cho 1 cột có ánh xạ, đổi kiểu 1 cột không có ánh xạ (đối chứng).
     Đếm ánh xạ mở lại đúng / thiếu / thừa. Bước này không gọi model (cập nhật dùng runner rỗng).

    uv run python paper/experiments/tn15_anh_xa.py --bo sao-mai --luot 1 --tran-usd 6
    uv run python paper/experiments/tn15_anh_xa.py --bo d2 --luot 1 --tran-usd 10
    uv run python paper/experiments/tn15_anh_xa.py --tong-hop
"""
from __future__ import annotations

import argparse
import copy
import json
import os
import random
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common  # noqa: E402
from common import D2, GOC, KQ, SAO_MAI_DAP_AN, Ngansach  # noqa: E402

WS = GOC / "workspaces"
TEN_BO = {"sao-mai": "thue", "d2": "d2"}
HAT = 20261203
BY = "tn15"
RONG = lambda p: json.dumps({"items": []})  # noqa: E731  runner không gọi model

PROMPT_CHAM_AX = """Bạn chấm các ánh xạ giữa mục ontology nghiệp vụ và bảng/cột database. Mỗi dòng có tên và định nghĩa của
mục, câu trích tài liệu, và dòng cấu trúc của bảng/cột. Gán đúng một nhãn:
- "dung": mục và bảng/cột nói về cùng một khái niệm (bảng lưu đối tượng đó, hoặc cột lưu đúng thuộc tính/trạng thái đó).
- "sai": khác khái niệm, hoặc chỉ liên quan lỏng lẻo.
Trả về DUY NHẤT JSON {{"nhan": [{{"id": mã, "nhan": "dung"|"sai", "ly_do": "một câu"}}]}}.

{dong}"""
PROMPT_CHAM_LECH = """Bạn chấm các cờ "tài liệu và database nói khác nhau". Mỗi dòng có câu trích tài liệu, dòng cấu trúc của
cột và ghi chú của máy. Gán đúng một nhãn:
- "that": hai bên thật sự không thể cùng đúng.
- "nham": không mâu thuẫn (tài liệu nói chi tiết hơn, nói về chuyện khác, hoặc máy hiểu sai).
Trả về DUY NHẤT JSON {{"nhan": [{{"id": số, "nhan": "that"|"nham", "ly_do": "một câu"}}]}}.

{dong}"""


def _json(text: str) -> dict:
    s, e = text.find("{"), text.rfind("}")
    return json.loads(text[s:e + 1]) if s >= 0 and e > s else {}


def dap_an(bo: str) -> list[dict]:
    p = (SAO_MAI_DAP_AN if bo == "sao-mai" else D2) / "dap_an_anh_xa.json"
    return json.loads(p.read_text(encoding="utf-8"))


def _dat(ws: Path) -> None:
    os.environ["ONTO_DATA"] = str(ws)


def dung_goc(bo: str, luot: int, runner) -> Path:
    """Workspace gốc của lượt: tài liệu + cấu trúc + mục đề xuất từ tài liệu. Đã có thì dùng lại."""
    ws = WS / f"tn15-{bo}-luot{luot}-goc"
    if (ws / TEN_BO[bo] / "ontology.json").exists() and json.loads(
            (ws / TEN_BO[bo] / "ontology.json").read_text(encoding="utf-8")).get("items"):
        return ws
    if ws.exists():
        shutil.rmtree(ws)
    if bo == "sao-mai":
        common.nap_bo(ws, "thue")
        from studio import sources
        ten = [s["name"] for s in sources.listing("thue") if not s.get("cau_truc")]
    else:
        ten = common.nap_d2(ws, "d2")
    from studio import extract
    extract.propose(TEN_BO[bo], ten, runner=runner, progress=lambda s: print(" ", s, flush=True))
    return ws


def chep(goc: Path, ten: str) -> Path:
    dich = WS / ten
    if dich.exists():
        shutil.rmtree(dich)
    shutil.copytree(goc, dich)
    _dat(dich)
    return dich


# ---------- so với đáp án ----------

def _khop_ten(a: str, b: str) -> bool:
    from studio import extract
    x, y = extract.chuan_hoa_ten(a), extract.chuan_hoa_ten(b)
    return bool(x and y) and (x == y or (len(min(x, y, key=len)) >= 4 and (x in y or y in x)))


def _khop(g: dict, ax: dict, muc: dict | None) -> bool:
    from studio import sources
    if (g["cot"] or "").lower() != (ax.get("cot") or "").lower():
        return False
    qs = [(ax.get("source") or {}).get("quote") or "", ((muc or {}).get("source") or {}).get("quote") or ""]
    return any(q and sources.trung_trich(g["cau_trich"], q) for q in qs) or _khop_ten(g["khai_niem"], (muc or {}).get("name") or "")


def danh_gia_anh_xa(bo: str, gold: list[dict], cham) -> dict:
    from studio import extract, store
    doc = store.load(TEN_BO[bo])
    theo_ma = {i["id"]: i for i in doc["items"]}
    ax = [i for i in doc["items"] if i.get("kind") == "anh_xa"]
    khop_gold = {a["id"]: any(_khop(g, a, theo_ma.get(a["muc"])) for g in gold) for a in ax}
    tim_thay = [any(_khop(g, a, theo_ma.get(a["muc"])) for a in ax) for g in gold]
    # Cận trên: khái niệm của đáp án có mục nào tương ứng không (không có mục thì không ánh xạ được).
    from studio import sources
    co_muc = [any(sources.trung_trich(g["cau_trich"], (i.get("source") or {}).get("quote") or "")
                  or _khop_ten(g["khai_niem"], i.get("name") or "")
                  for i in doc["items"] if i.get("kind") != "anh_xa") for g in gold]
    ngoai = [a for a in ax if not khop_gold[a["id"]]]
    nhan: dict[str, str] = {}
    if ngoai and cham is not None:
        ct = extract.van_ban_cau_truc(TEN_BO[bo])
        for k in range(0, len(ngoai), 40):
            dong = "\n".join(json.dumps({
                "id": a["id"], "muc": (theo_ma.get(a["muc"]) or {}).get("name"),
                "dinh_nghia": (theo_ma.get(a["muc"]) or {}).get("definition") or "",
                "cau_trich": a["source"]["quote"],
                "dong_cau_truc": next((d[1] for t in ct.values() for d in [extract.dong_cua_cot(t, a["cot"])] if d), "")},
                ensure_ascii=False) for a in ngoai[k:k + 40])
            for x in _json(cham(PROMPT_CHAM_AX.format(dong=dong))).get("nhan", []):
                nhan[str(x.get("id"))] = x.get("nhan")
    dung_chat = sum(khop_gold.values())
    dung_cham = dung_chat + sum(1 for a in ngoai if nhan.get(a["id"]) == "dung")
    n = len(ax)
    return {"so_anh_xa": n, "khop_dap_an": dung_chat, "ngoai_dap_an": len(ngoai),
            "ngoai_dap_an_may_cham_dung": sum(1 for a in ngoai if nhan.get(a["id"]) == "dung"),
            "ngoai_dap_an_chua_cham": sum(1 for a in ngoai if a["id"] not in nhan),
            "precision_theo_dap_an": dung_chat / n if n else None,
            "precision_dap_an_va_may_cham": dung_cham / n if n else None,
            "so_dap_an": len(gold), "recall": sum(tim_thay) / len(gold) if gold else None,
            "dap_an_co_muc": sum(co_muc),
            "recall_khi_co_muc": (sum(1 for t, c in zip(tim_thay, co_muc) if t and c) / sum(co_muc)) if sum(co_muc) else None,
            "chi_tiet": [{"id": a["id"], "muc": a["muc"], "cot": a["cot"], "khop_dap_an": khop_gold[a["id"]],
                          "may_cham": nhan.get(a["id"])} for a in ax],
            "dap_an_khong_tim_thay": [g for g, t in zip(gold, tim_thay) if not t]}


# ---------- lệch cài sẵn ----------

def danh_gia_lech(kq_ra_soat: dict, cham) -> dict:
    from studio import sources, store
    cai = json.loads((D2 / "lech_cai_san.json").read_text(encoding="utf-8"))
    doc = store.load("d2")
    co = [f for f in doc.get("flags", []) if f.get("loai") == "lech_cau_truc"]
    ax_cot = {i["cot"].lower() for i in doc["items"] if i.get("kind") == "anh_xa" and i.get("status") != "da_bo"}
    theo_ma = {i["id"]: i for i in doc["items"]}

    def trung(c, f):
        cot_f = (theo_ma.get(f.get("qua")) or {}).get("cot") or ""
        return cot_f.lower() == c["cot"].lower() or (f.get("source_ct") or {}).get("quote") == c["dong_cau_truc_mong_doi"]

    bat = [any(trung(c, f) for f in co) for c in cai]
    ngoai = [f for f in co if not any(trung(c, f) for c in cai)]
    nhan: dict[int, str] = {}
    if ngoai and cham is not None:
        dong = "\n".join(json.dumps({"id": k, "cau_trich": f["source"]["quote"], "dong_cau_truc": f["source_ct"]["quote"],
                                     "ghi_chu": f.get("note") or ""}, ensure_ascii=False) for k, f in enumerate(ngoai))
        for x in _json(cham(PROMPT_CHAM_LECH.format(dong=dong))).get("nhan", []):
            try:
                nhan[int(x.get("id"))] = x.get("nhan")
            except (TypeError, ValueError):
                continue
    co_ax = [c["cot"].lower() in ax_cot for c in cai]
    return {"ra_soat": kq_ra_soat, "so_cai": len(cai), "bat": sum(bat),
            "cai_co_anh_xa": sum(co_ax), "bat_khi_co_anh_xa": sum(1 for b, a in zip(bat, co_ax) if b and a),
            "theo_loai": {lo: [sum(1 for c, b in zip(cai, bat) if c["loai"] == lo and b),
                               sum(1 for c in cai if c["loai"] == lo)] for lo in sorted({c["loai"] for c in cai})},
            "co_ngoai_cai_san": len(ngoai), "ngoai_may_cham_that": sum(1 for v in nhan.values() if v == "that"),
            "chi_tiet": [dict(id=c["id"], loai=c["loai"], cot=c["cot"], bat=b, co_anh_xa=a)
                         for c, b, a in zip(cai, bat, co_ax)]}


# ---------- schema đổi ----------

def schema_doi(bo: str, luot: int) -> dict:
    """Duyệt giả lập hết, đổi 5 chỗ trong cấu trúc, cập nhật, đếm ánh xạ mở lại. Không gọi model."""
    from studio import cau_truc, extract, sources, store
    domain = TEN_BO[bo]
    doc = store.load(domain)
    for i in doc["items"]:
        if i.get("status") == "de_xuat":
            store.decide(domain, i["id"], "dong_y", by=BY, note="tn15: duyệt giả lập để đo mở lại")
    ten_ct = next(s["name"] for s in sources.listing(domain) if s.get("cau_truc"))
    sql = (MAU_SQL if bo == "sao-mai" else D2 / "odoo-schema.sql")
    ct = cau_truc.doc_sql(sql.name, sql.read_bytes())
    doc = store.load(domain)
    ax = [i for i in doc["items"] if i.get("kind") == "anh_xa" and i.get("status") == "da_duyet" and "." in i["cot"]]
    cot_ax = sorted({a["cot"] for a in ax})
    rng = random.Random(HAT + luot)
    if len(cot_ax) < 4:
        return {"bo_qua": f"chỉ có {len(cot_ax)} cột có ánh xạ đã duyệt, cần 4"}
    chon = rng.sample(cot_ax, 4)
    tat_ca_cot = [f"{b.ten}.{c.ten}" for b in ct.bang for c in b.cot]
    doi_chung = rng.choice([c for c in tat_ca_cot if c not in set(cot_ax)])
    sua = {"xoa": chon[:2], "doi_kieu": [chon[2]], "them_gia_tri": [chon[3]], "doi_chung": [doi_chung]}
    moi = copy.deepcopy(ct)
    for b in moi.bang:
        giu = []
        for c in b.cot:
            k = f"{b.ten}.{c.ten}"
            if k in sua["xoa"]:
                continue
            if k in sua["doi_kieu"] or k in sua["doi_chung"]:
                c.kieu = "TEXT" if c.kieu.upper() != "TEXT" else "VARCHAR(10)"
            if k in sua["them_gia_tri"]:
                c.gia_tri = ["a", "b"] if not c.gia_tri else c.gia_tri + ["gia_tri_moi"]
            giu.append(c)
        b.cot = giu
    cau_truc.luu(domain, ten_ct[: -len(cau_truc.DUOI)], moi)
    kq_cn = extract.cap_nhat(domain, ten_ct, runner=RONG)
    doc = store.load(domain)
    mong = {a["id"] for a in ax if a["cot"] in set(sua["xoa"] + sua["doi_kieu"] + sua["them_gia_tri"])}
    mo = {i["id"] for i in doc["items"] if i.get("kind") == "anh_xa" and i.get("status") == "de_xuat"
          and any(h.get("action") == "mo_lai" for h in i.get("history") or [])}
    mo |= {i["id"] for i in doc["items"] if i.get("kind") == "anh_xa"
           and any(f["item"] == i["id"] and f.get("loai") == "tai_lieu_doi" for f in doc.get("flags", []))}
    thuong_mo = sum(1 for i in doc["items"] if i.get("kind") != "anh_xa" and i.get("status") == "de_xuat")
    return {"sua": sua, "cap_nhat": {k: v for k, v in kq_cn.items() if k != "rejected"},
            "mong_mo_lai": len(mong), "dung": len(mo & mong), "thieu": len(mong - mo), "thua": len(mo - mong),
            "muc_thuong_ve_hang_cho": thuong_mo, "anh_xa_da_duyet_truoc": len(ax)}


MAU_SQL = GOC.parent / "tai-lieu-mau" / "he-thong-cu.sql"


def chay_luot(bo: str, luot: int, ns: Ngansach, model_cham: str, chay_lai: bool) -> dict:
    ten = f"tn15_anh_xa_{bo}_luot{luot}"
    if common.da_co(ten) and not chay_lai:
        return json.loads((KQ / f"{ten}.json").read_text(encoding="utf-8"))
    de_xuat = ns.runner(None, nhan="tn15_de_xuat")
    cham = ns.runner(model_cham, nhan="tn15_cham")
    goc = dung_goc(bo, luot, de_xuat)
    gold = dap_an(bo)
    from studio import extract, store
    kq = {"meta": common.meta("mac-dinh-cua-cli (đề xuất, ánh xạ); " + model_cham + " (máy chấm)", 1),
          "bo": bo, "luot": luot, "ghi_chu": ("Đáp án ánh xạ do agent soạn, chưa người kiểm. Nhãn ngoài đáp án do máy "
                                             "chấm (không phải người). Bước schema đổi duyệt giả lập (by=tn15).")}
    _dat(goc)
    kq["so_muc_de_xuat"] = sum(1 for i in store.load(TEN_BO[bo])["items"] if i.get("kind") != "anh_xa")
    for cau_hinh, dung_llm in (("luat", False), ("luat_llm", True)):
        ws = chep(goc, f"tn15-{bo}-luot{luot}-{cau_hinh}")
        r = extract.de_xuat_anh_xa(TEN_BO[bo], runner=de_xuat, dung_llm=dung_llm,
                                   progress=lambda s: print(" ", s, flush=True))
        kq[cau_hinh] = {"de_xuat": {k: v for k, v in r.items() if k != "rejected"}, "bi_cong_loai": len(r["rejected"]),
                        "ly_do_loai": _dem([x["reason"].split(":")[0] for x in r["rejected"]]),
                        "danh_gia": danh_gia_anh_xa(bo, gold, cham)}
        print(f"{bo} lượt {luot} {cau_hinh}: {json.dumps({k: v for k, v in kq[cau_hinh]['danh_gia'].items() if not isinstance(v, list)}, ensure_ascii=False)}", flush=True)
    _dat(WS / f"tn15-{bo}-luot{luot}-luat_llm")
    if bo == "d2":
        r = extract.ra_soat_lech_cau_truc("d2", runner=de_xuat, progress=lambda s: print(" ", s, flush=True))
        kq["lech"] = danh_gia_lech(r, cham)
        print(f"lệch: bắt {kq['lech']['bat']}/{kq['lech']['so_cai']}", flush=True)
    kq["schema_doi"] = schema_doi(bo, luot)
    print(f"schema đổi: {json.dumps({k: v for k, v in kq['schema_doi'].items() if k != 'sua'}, ensure_ascii=False)}")
    kq["chi_phi_usd"] = round(ns.da_dung, 4)
    common.ghi_ket_qua(ten, kq, chay_lai=True)
    return kq


def _dem(xs: list[str]) -> dict[str, int]:
    out: dict[str, int] = {}
    for x in xs:
        out[x] = out.get(x, 0) + 1
    return out


def tong_hop() -> dict:
    out = {}
    for bo in TEN_BO:
        luot = sorted(KQ.glob(f"tn15_anh_xa_{bo}_luot*.json"))
        if not luot:
            continue
        ds = [json.loads(p.read_text(encoding="utf-8")) for p in luot]
        o = {"so_luot": len(ds)}
        for ch in ("luat", "luat_llm"):
            o[ch] = {k: common.tom_tat([d[ch]["danh_gia"][k] for d in ds if d[ch]["danh_gia"][k] is not None])
                     for k in ("precision_theo_dap_an", "precision_dap_an_va_may_cham", "recall", "recall_khi_co_muc",
                               "so_anh_xa")}
        if all("lech" in d for d in ds):
            o["lech_bat"] = common.tom_tat([d["lech"]["bat"] for d in ds])
            o["lech_cai_co_anh_xa"] = common.tom_tat([d["lech"]["cai_co_anh_xa"] for d in ds])
            o["lech_ngoai_cai_san"] = common.tom_tat([d["lech"]["co_ngoai_cai_san"] for d in ds])
        sd = [d["schema_doi"] for d in ds if "dung" in d["schema_doi"]]
        o["schema_doi"] = {k: common.tom_tat([x[k] for x in sd]) for k in ("mong_mo_lai", "dung", "thieu", "thua")}
        out[bo] = o
    common.ghi("tn15_anh_xa.json", out)
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--bo", choices=sorted(TEN_BO))
    ap.add_argument("--luot", type=int, default=1)
    ap.add_argument("--model-cham", default="claude-opus-5-5")
    ap.add_argument("--tran-usd", type=float, default=10.0)
    ap.add_argument("--chay-lai", action="store_true")
    ap.add_argument("--tong-hop", action="store_true")
    a = ap.parse_args(argv)
    if a.tong_hop:
        print(json.dumps(tong_hop(), ensure_ascii=False, indent=1))
        return 0
    if not a.bo:
        ap.error("cần --bo hoặc --tong-hop")
    kq = chay_luot(a.bo, a.luot, Ngansach(a.tran_usd), a.model_cham, a.chay_lai)
    print(f"chi phí lượt: {kq.get('chi_phi_usd')} USD")
    return 0


if __name__ == "__main__":
    sys.exit(main())
