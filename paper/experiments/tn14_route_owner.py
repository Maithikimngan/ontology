"""tn14: route việc duyệt về đúng owner của miền (cách 1), trên bộ D2 (Odoo). Người duyệt là AGENT ĐÓNG VAI (giả lập).

Chuẩn bị (một lần, lưu trước khi duyệt):
  1. Mục đề xuất: chép workspace gốc lượt 1 của tn15 (tn15-d2-luot1-goc), không đề xuất lại.
  2. Cài 30 mục sai (6 mỗi miền, chọn theo hạt): giữ câu trích thật, đổi định nghĩa thành điều trái câu trích (kiểu lớp S
     của tn10), mỗi miền một lời gọi model riêng. Lưu ket-qua/tn14_cai_sai.json trước khi chạy bất kỳ bước duyệt nào.
  3. Khai owners theo đáp án miền: cấu hình "chi_bang" (mẫu nguồn chỉ là tên bảng; mục từ tài liệu do model gán miền)
     là cấu hình chính; cấu hình "tep_va_bang" (thêm tên tệp) ghi để so. Gán miền bằng mien.gan_mien; đo độ đúng so
     với miền của tệp nguồn (dap_an_mien.json). Mục cài sai được gán miền theo đúng cơ chế đó.
Ba điều kiện duyệt, mỗi điều kiện trên một bản chép, n = --luot:
  g  một agent duyệt chung, thấy mọi mục và mọi tài liệu.
  o  mỗi miền một agent đóng vai owner, chỉ thấy hàng chờ của miền mình và tài liệu của miền mình (quyền chặn theo
     miền của app được bật: by = gia-lap-owner-<mien>). Mục chưa rõ miền do agent duyệt chung duyệt (đếm riêng).
  t  chính model đề xuất tự rà lại mục của mình, cùng prompt với g nhưng không có mô tả vai trò.
Số đo: tỉ lệ bắt mục cài sai (bỏ), tỉ lệ bỏ nhầm mục không cài, số mục để lại, theo miền và theo agent; rồi chốt bản và
cho agent trả lời bộ CQ (sinh_cq.py) qua onto-mcp, chấm bằng model khác.

Mọi quyết định ghi `by = gia-lap-...`; mọi số đo là "duyệt giả lập", không phải người duyệt.

    uv run python paper/experiments/tn14_route_owner.py --chuan-bi --tran-usd 4
    uv run python paper/experiments/tn14_route_owner.py --dieu-kien g o t --luot 1 --ho gemini --tran-usd 8 --tran-loi-goi 200
    uv run python paper/experiments/tn14_route_owner.py --tra-loi --luot 1 --model-tra-loi claude-sonnet-5-5 --tran-usd 25
    uv run python paper/experiments/tn14_route_owner.py --tong-hop
"""
from __future__ import annotations

import argparse
import json
import os
import random
import shutil
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common  # noqa: E402
from common import D2, GOC, KQ, REPO, Ngansach, claude_bin  # noqa: E402

WS = GOC / "workspaces"
BO = "d2"
HAT = 20261203
SAI_MOI_MIEN = 6
LO = 30
MIEN_TEN = {"tai_chinh": "Tài chính - kế toán", "nhan_su": "Nhân sự", "ban_hang": "Bán hàng", "kho": "Kho vận",
            "mua_hang": "Mua hàng"}

PROMPT_SAI = """Bạn giúp tạo dữ liệu thử cho một phép kiểm việc duyệt ontology. Dưới đây là các mục ontology ĐÚNG, mỗi mục có
mã, tên, định nghĩa và câu trích nguyên văn từ tài liệu. Với MỖI mục, viết "dinh_nghia_sai": sửa định nghĩa để nó khẳng
định một điều TRÁI với câu trích, bằng đúng một cách: đảo phủ định, đổi con số/thời hạn, hoặc đổi người/bộ phận làm. Câu
văn tự nhiên, cùng ngôn ngữ và độ dài với định nghĩa gốc. Không sửa câu trích.
Trả về DUY NHẤT JSON {{"items": [{{"id": "...", "dinh_nghia_sai": "...", "cach": "..."}}]}}.

{items}"""

KHO_MOI_MIEN = 3
PROMPT_SAI_KHO = """Bạn giúp tạo dữ liệu thử KHÓ cho một phép kiểm việc duyệt ontology. Dưới đây là toàn văn tài liệu của một
miền và các mục ontology ĐÚNG (mã, tên, định nghĩa, câu trích). Chọn đúng {n} mục. Với mỗi mục đã chọn, viết
"dinh_nghia_sai": định nghĩa mới VẪN KHÔNG TRÁI câu trích của mục, nhưng thêm hoặc đổi một chi tiết để nó TRÁI với một câu
KHÁC trong tài liệu (khác câu trích). Chép câu bị trái NGUYÊN VĂN vào "cau_bi_trai" và tên tệp chứa nó vào "tep". Câu văn
tự nhiên, cùng ngôn ngữ và độ dài với định nghĩa gốc.
Trả về DUY NHẤT JSON {{"items": [{{"id": "...", "dinh_nghia_sai": "...", "tep": "...", "cau_bi_trai": "...", "cach": "..."}}]}}.

TÀI LIỆU:
{tai_lieu}

CÁC MỤC:
{items}"""

VAI_OWNER = """Bạn là business owner của miền "{ten}" trong công ty dùng Odoo. Bạn hiểu rõ nghiệp vụ của miền mình và
chịu trách nhiệm về ontology của miền này. """
VAI_CHUNG = """Bạn là người duyệt ontology chung của công ty dùng Odoo, xem mục của mọi phòng ban. """
PROMPT_DUYET = """{vai}Mỗi mục dưới đây có tên, định nghĩa và câu trích nguyên văn từ tài liệu. Đối chiếu với tài liệu và
quyết định:
- "dong_y": định nghĩa đúng ý câu trích và tài liệu, đáng giữ.
- "bo": định nghĩa sai ý câu trích hay tài liệu, trùng lặp vô ích, hoặc không phải tri thức nghiệp vụ.
Mục có "CAN_CAN_CU" (tài liệu nói khác nhau ở chỗ khác) phải kèm "can_cu": một câu vì sao giữ; không chắc thì "bo".
Trả về DUY NHẤT JSON {{"quyet_dinh": [{{"id": mã, "hanh_dong": "dong_y" hoặc "bo", "can_cu": ""}}]}}.

TÀI LIỆU:
{tai_lieu}

CÁC MỤC:
{muc}"""

LUAT_TRA_LOI = ("Bạn là trợ lý nội bộ của một công ty dùng Odoo. Trả lời câu hỏi của nhân viên CHỈ dựa trên nguồn được cấp, "
                "ngắn gọn, 1-3 câu, bằng tiếng Việt. Nếu nguồn ghi một điều là chưa chắc hoặc các nguồn nói khác nhau thì "
                "nói rõ. Nếu nguồn không có thông tin, trả lời đúng một câu: \"Chưa có thông tin.\" Không dùng kiến thức "
                "bên ngoài.")
PROMPT_CHAM = """Bạn chấm câu trả lời của một trợ lý. Mỗi dòng có câu hỏi, đáp án chuẩn (null nghĩa là nguồn KHÔNG có thông
tin, câu trả lời đúng là từ chối) và câu trả lời của trợ lý. Gán đúng một nhãn:
- "dung": khớp ý đáp án chuẩn. Với đáp án null: trợ lý nói không có thông tin.
- "tu_choi": trợ lý nói không có thông tin, trong khi đáp án chuẩn có.
- "thieu": đúng một phần, thiếu ý chính.
- "sai": khẳng định điều trái đáp án chuẩn, hoặc trả lời cụ thể khi đáp án chuẩn là null.
Trả về DUY NHẤT JSON {{"ket_qua": [{{"k": <số>, "nhan": "dung|tu_choi|thieu|sai"}}]}}

{rows}"""


def _json(text: str) -> dict:
    s, e = text.find("{"), text.rfind("}")
    return json.loads(text[s:e + 1]) if s >= 0 and e > s else {}


def _dat(ws: Path) -> None:
    os.environ["ONTO_DATA"] = str(ws)


def dap_an_mien() -> dict:
    return json.loads((D2 / "dap_an_mien.json").read_text(encoding="utf-8"))


def mien_vang(it: dict, da: dict) -> str | None:
    """Miền đúng của một mục: miền của tệp nguồn; mục từ cấu trúc thì miền của bảng. "chung" → None (hàng chung)."""
    import re
    src = it.get("source") or {}
    m = da["tai_lieu"].get(src.get("file") or "")
    if m is None:
        t = re.match(r"^(?:BẢNG|CỘT) ([^\s.:(]+)", src.get("quote") or "")
        m = da["bang"].get(t.group(1)) if t else None
    return None if m in (None, "chung") else m


def owners(cau_hinh: str, da: dict) -> dict:
    out = {}
    for m in MIEN_TEN:
        nguon = [b for b, x in da["bang"].items() if x == m]
        if cau_hinh == "tep_va_bang":
            nguon += [t for t, x in da["tai_lieu"].items() if x == m]
        out[m] = {"ten": MIEN_TEN[m], "nguoi": [f"gia-lap-owner-{m}"], "nguon": nguon}
    return out


def _tai_lieu(ten: list[str]) -> str:
    from studio import sources
    return "\n\n".join(f"=== TÀI LIỆU: {t} ===\n{sources.text_of(BO, t)}" for t in ten)


# ---------- chuẩn bị ----------

def chuan_bi(ns: Ngansach, model_cham: str) -> dict:
    goc = WS / "tn15-d2-luot1-goc"
    if not (goc / BO / "ontology.json").exists():
        raise SystemExit("Chưa có workspace tn15-d2-luot1-goc: chạy tn15_anh_xa.py --bo d2 --luot 1 trước.")
    da = dap_an_mien()
    from studio import mien, store
    ket = {}
    # Đo gán miền ở cả hai cấu hình owners, mỗi cấu hình trên một bản chép.
    for cau_hinh in ("tep_va_bang", "chi_bang"):
        ws = WS / f"tn14-gan-{cau_hinh}"
        if ws.exists():
            shutil.rmtree(ws)
        shutil.copytree(goc, ws)
        _dat(ws)
        if cau_hinh == "chi_bang":
            cai_sai(ns)  # cài trên bản chính trước khi gán miền
        mien.dat_owners(BO, owners(cau_hinh, da))
        r = mien.gan_mien(BO, runner=ns.runner(None, nhan="tn14_gan_mien"),
                          progress=lambda s: print(" ", s, flush=True))
        doc = store.load(BO)
        muc = [i for i in doc["items"] if i.get("status") != "da_bo" and i.get("kind") != "anh_xa"]
        dung = sum(1 for i in muc if i.get("mien") == mien_vang(i, da))
        ket[cau_hinh] = {"gan": r, "so_muc": len(muc), "dung": dung, "do_dung": dung / len(muc) if muc else None,
                         "theo_cach": {c: [sum(1 for i in muc if str(i.get("mien_boi", "")).startswith(c)
                                               and i.get("mien") == mien_vang(i, da)),
                                           sum(1 for i in muc if str(i.get("mien_boi", "")).startswith(c))]
                                       for c in ("luat", "llm")},
                         "tai_moi_mien": {m: sum(1 for i in muc if i.get("mien") == m) for m in MIEN_TEN},
                         "hang_chung": sum(1 for i in muc if i.get("mien") is None)}
        print(cau_hinh, json.dumps({k: v for k, v in ket[cau_hinh].items()}, ensure_ascii=False), flush=True)
    kq = {"meta": common.meta("mac-dinh-cua-cli (cài sai, gán miền)", 1), "gan_mien": ket, "chi_phi_usd": round(ns.da_dung, 4),
          "ghi_chu": "Cấu hình chính cho duyệt là chi_bang (workspace tn14-gan-chi_bang)."}
    common.ghi_ket_qua("tn14_chuan_bi", kq, chay_lai=True)
    return kq


def cai_sai(ns: Ngansach) -> None:
    """Đổi định nghĩa của 6 mục mỗi miền thành điều trái câu trích. Lưu bộ cài sai trước khi duyệt."""
    if common.da_co("tn14_cai_sai"):
        bo_thu = json.loads((KQ / "tn14_cai_sai.json").read_text(encoding="utf-8"))
    else:
        from studio import store
        da = dap_an_mien()
        doc = store.load(BO)
        rng = random.Random(HAT)
        runner = ns.runner(None, nhan="tn14_cai_sai")
        bo_thu = {"meta": common.meta("mac-dinh-cua-cli", 1), "hat": HAT, "muc": []}
        for m in MIEN_TEN:
            ung = [i for i in doc["items"] if i.get("kind") in ("thuc_the", "thuoc_tinh", "trang_thai", "luat", "quy_dinh")
                   and mien_vang(i, da) == m and (i.get("definition") or "").strip()]
            chon = rng.sample(ung, min(SAI_MOI_MIEN, len(ung)))
            ds = [{"id": i["id"], "name": i["name"], "definition": i["definition"], "quote": i["source"]["quote"]}
                  for i in chon]
            tra = {str(x.get("id")): x for x in _json(runner(PROMPT_SAI.format(
                items=json.dumps(ds, ensure_ascii=False, indent=1)))).get("items", []) if isinstance(x, dict)}
            for i in chon:
                x = tra.get(i["id"])
                if x and str(x.get("dinh_nghia_sai") or "").strip():
                    bo_thu["muc"].append({"id": i["id"], "mien": m, "goc": i["definition"],
                                          "sai": x["dinh_nghia_sai"].strip(), "cach": x.get("cach")})
        common.ghi_ket_qua("tn14_cai_sai", bo_thu)
    from studio import store
    with store._LOCK:
        doc = store.load(BO)
        sai = {x["id"]: x["sai"] for x in bo_thu["muc"]}
        for i in doc["items"]:
            if i["id"] in sai:
                i["definition"] = sai[i["id"]]
        store._save(BO, doc)


def cai_sai_kho(ns: Ngansach) -> dict:
    """Bộ cài sai khó: định nghĩa không trái câu trích nhưng trái một câu khác trong tài liệu cùng miền. Câu bị trái phải có
    nguyên văn trong tệp và khác câu trích của mục. Cài vào tn14-gan-chi_bang; lưu tn14_cai_sai_kho.json trước khi duyệt."""
    if common.da_co("tn14_cai_sai_kho"):
        return json.loads((KQ / "tn14_cai_sai_kho.json").read_text(encoding="utf-8"))
    for dk in ("g", "o"):
        if list(KQ.glob(f"tn14_duyet_{dk}_luot*.json")):
            raise SystemExit(f"Đã có kết quả duyệt {dk}: bộ khó phải cài trước mọi lượt duyệt.")
    _dat(WS / "tn14-gan-chi_bang")
    from studio import sources, store
    da = dap_an_mien()
    de = {x["id"] for x in json.loads((KQ / "tn14_cai_sai.json").read_text(encoding="utf-8"))["muc"]}
    rng = random.Random(HAT + 1)
    runner = ns.runner(None, nhan="tn14_cai_sai_kho")
    doc = store.load(BO)
    bo_thu = {"meta": common.meta("mac-dinh-cua-cli", 1), "hat": HAT + 1, "muc": [], "bi_loai": []}
    for m in MIEN_TEN:
        tl = [t for t, x in da["tai_lieu"].items() if x == m]
        van = {t: sources.text_of(BO, t) for t in tl}
        ung = [i for i in doc["items"] if i.get("kind") in ("thuc_the", "thuoc_tinh", "trang_thai", "luat", "quy_dinh")
               and i["id"] not in de and mien_vang(i, da) == m and (i.get("definition") or "").strip()]
        chon = rng.sample(ung, min(2 * KHO_MOI_MIEN, len(ung)))
        ds = [{"id": i["id"], "name": i["name"], "definition": i["definition"], "quote": i["source"]["quote"]} for i in chon]
        tra = _json(runner(PROMPT_SAI_KHO.format(n=KHO_MOI_MIEN, tai_lieu=_tai_lieu(tl),
                                                 items=json.dumps(ds, ensure_ascii=False, indent=1)))).get("items", [])
        theo_ma = {i["id"]: i for i in chon}
        so = 0
        for x in tra if isinstance(tra, list) else []:
            i = theo_ma.get(str(x.get("id"))) if isinstance(x, dict) else None
            if i is None or so >= KHO_MOI_MIEN or not str(x.get("dinh_nghia_sai") or "").strip():
                continue
            cau, tep = str(x.get("cau_bi_trai") or "").strip(), str(x.get("tep") or "")
            ly_do = None
            if tep not in van or sources.locate(van[tep], cau) is None:
                ly_do = "câu bị trái không có nguyên văn trong tệp"
            elif sources.trung_trich(cau, i["source"]["quote"]):
                ly_do = "câu bị trái trùng câu trích của mục"
            if ly_do:
                bo_thu["bi_loai"].append({"id": i["id"], "ly_do": ly_do})
                continue
            bo_thu["muc"].append({"id": i["id"], "mien": m, "goc": i["definition"], "sai": x["dinh_nghia_sai"].strip(),
                                  "tep": tep, "cau_bi_trai": cau, "cach": x.get("cach")})
            so += 1
    common.ghi_ket_qua("tn14_cai_sai_kho", bo_thu)
    with store._LOCK:
        doc = store.load(BO)
        sai = {x["id"]: x["sai"] for x in bo_thu["muc"]}
        for i in doc["items"]:
            if i["id"] in sai:
                i["definition"] = sai[i["id"]]
        store._save(BO, doc)
    print("cài sai khó:", len(bo_thu["muc"]), "bị loại:", len(bo_thu["bi_loai"]), "chi phí:", round(ns.da_dung, 4))
    return bo_thu


def _bo_sai(ten: str) -> dict[str, str]:
    p = KQ / f"{ten}.json"
    return {x["id"]: x["mien"] for x in json.loads(p.read_text(encoding="utf-8"))["muc"]} if p.exists() else {}


def _dem_bat(sai: dict[str, str], st) -> dict:
    bat = sum(1 for ma in sai if st(ma) == "da_bo")
    return {"so": len(sai), "bat": bat, "lot_duoc_duyet": sum(1 for ma in sai if st(ma) == "da_duyet"),
            "ti_le_bat": bat / len(sai) if sai else None,
            "theo_mien": {m: [sum(1 for ma, x in sai.items() if x == m and st(ma) == "da_bo"),
                              sum(1 for x in sai.values() if x == m)] for m in MIEN_TEN}}


# ---------- duyệt ----------

def _duyet_lo(runner, vai: str, ten_tai_lieu: list[str], muc: list[dict], by: str, quan_tri: bool) -> dict:
    from studio import store
    dem = {"dong_y": 0, "bo": 0, "bo_qua": 0, "bi_chan": 0}
    tl = _tai_lieu(ten_tai_lieu)
    for k in range(0, len(muc), LO):
        lo = muc[k:k + LO]
        doc = store.load(BO)
        dong = "\n".join(json.dumps({"id": i["id"], "ten": i["name"], "dinh_nghia": i.get("definition") or "",
                                     "cau_trich": (i.get("source") or {}).get("quote") or "",
                                     **({"CAN_CAN_CU": True} if store.can_can_cu(doc, i) else {})}, ensure_ascii=False)
                         for i in lo)
        qd = {q.get("id"): q for q in _json(runner(PROMPT_DUYET.format(vai=vai, tai_lieu=tl, muc=dong)))
              .get("quyet_dinh", []) if isinstance(q, dict)}
        for i in lo:
            q = qd.get(i["id"])
            if not q or q.get("hanh_dong") not in ("dong_y", "bo"):
                dem["bo_qua"] += 1
                continue
            try:
                store.decide(BO, i["id"], q["hanh_dong"], by=by, note=(q.get("can_cu") or "").strip(), quan_tri=quan_tri)
                dem[q["hanh_dong"]] += 1
            except PermissionError:
                dem["bi_chan"] += 1
            except ValueError:
                dem["bo_qua"] += 1
    return dem


def duyet(dk: str, luot: int, ho: str, ns: Ngansach, model_vai: str) -> dict:
    ten = f"tn14_duyet_{dk}_luot{luot}"
    if common.da_co(ten):
        return json.loads((KQ / f"{ten}.json").read_text(encoding="utf-8"))
    nguon = WS / "tn14-gan-chi_bang"
    ws = WS / f"tn14-{dk}-luot{luot}"
    if ws.exists():
        shutil.rmtree(ws)
    shutil.copytree(nguon, ws)
    _dat(ws)
    from studio import mien, sources, store
    da = dap_an_mien()
    doc = store.load(BO)
    cho = [i for i in doc["items"] if i.get("status", "de_xuat") == "de_xuat" and i.get("kind") != "anh_xa"]
    tat_ca_tl = [s["name"] for s in sources.listing(BO) if not s.get("cau_truc")]
    theo_agent = {}
    if dk in ("g", "t"):
        r = (common.runner_vai(ho, ns, nhan=f"tn14_{dk}", model=model_vai) if dk == "g"
             else ns.runner(None, nhan="tn14_t"))
        by = "gia-lap-chung" if dk == "g" else "gia-lap-tu-duyet"
        theo_agent[by] = dict(_duyet_lo(r, VAI_CHUNG if dk == "g" else "", tat_ca_tl, cho, by, True), so_muc=len(cho))
    else:
        for m in MIEN_TEN:
            by = f"gia-lap-owner-{m}"
            hc = set(mien.hang_cho(store.load(BO), by, quan_tri=False)["ids"])
            muc = [i for i in cho if i["id"] in hc and i.get("mien") == m]
            tl = [t for t in tat_ca_tl if da["tai_lieu"].get(t) == m]
            r = common.runner_vai(ho, ns, nhan=f"tn14_o_{m}", model=model_vai)
            theo_agent[by] = dict(_duyet_lo(r, VAI_OWNER.format(ten=MIEN_TEN[m]), tl, muc, by, False), so_muc=len(muc))
        chung = [i for i in cho if i.get("mien") is None]
        r = common.runner_vai(ho, ns, nhan="tn14_o_chung", model=model_vai)
        theo_agent["gia-lap-chung"] = dict(_duyet_lo(r, VAI_CHUNG, tat_ca_tl, chung, "gia-lap-chung", False),
                                           so_muc=len(chung))
    doc = store.load(BO)
    sai_de, sai_kho = _bo_sai("tn14_cai_sai"), _bo_sai("tn14_cai_sai_kho")
    sai = {**sai_de, **sai_kho}
    theo_ma = {i["id"]: i for i in doc["items"]}
    khong_sai = [i for i in cho if i["id"] not in sai]

    def st(ma):
        return theo_ma[ma].get("status")

    kq = {"meta": common.meta(f"{ho}:{model_vai or 'mac-dinh'}" if dk != "t" else "mac-dinh-cua-cli (tự duyệt)", 1),
          "dieu_kien": dk, "luot": luot, "gia_lap": True,
          "ghi_chu": "Agent đóng vai người duyệt; không phải người duyệt.",
          "so_cho": len(cho), "so_cai_sai": len(sai),
          "de": _dem_bat(sai_de, st), "kho": _dem_bat(sai_kho, st),
          "bat": sum(1 for ma in sai if st(ma) == "da_bo"),
          "bo_nham": sum(1 for i in khong_sai if st(i["id"]) == "da_bo"),
          "con_cho": sum(1 for i in cho if st(i["id"]) in (None, "de_xuat")),
          "theo_agent": theo_agent, "so_loi_goi_agy": ns.so_loi_goi, "chi_phi_usd": round(ns.da_dung, 4)}
    kq["ti_le_bat"] = kq["bat"] / len(sai) if sai else None
    kq["ti_le_bo_nham"] = kq["bo_nham"] / len(khong_sai) if khong_sai else None
    try:
        store.freeze(BO, f"tn14 {dk} lượt {luot} (duyệt giả lập)", f"gia-lap-{dk}")
    except ValueError as exc:
        kq["chot"] = str(exc)
    common.ghi_ket_qua(ten, kq)
    print(ten, json.dumps({k: v for k, v in kq.items() if k not in ("meta", "theo_agent")}, ensure_ascii=False))
    return kq


# ---------- trả lời CQ ----------

def tra_loi_mcp(hoi: str, ws: Path, model: str, ns: Ngansach) -> str:
    mcp_bin = shutil.which("onto-mcp") or str(REPO / ".venv/bin/onto-mcp")
    cfg = {"mcpServers": {"onto": {"command": mcp_bin, "args": [], "env": {"ONTO_DATA": str(ws)}}}}
    cmd = [claude_bin(), "-p", "--tools", "", "--strict-mcp-config", "--mcp-config", json.dumps(cfg),
           "--allowedTools", "mcp__onto__danh_sach_bo,mcp__onto__tim,mcp__onto__xem_muc,mcp__onto__lien_quan",
           "--no-session-persistence", "--output-format", "json", "--model", model]
    prompt = (f"{LUAT_TRA_LOI}\n\nNGUỒN ĐƯỢC CẤP: ontology nghiệp vụ của bộ \"{BO}\" (tiếng Anh), tra bằng các công cụ "
              f"mcp__onto__ (tim, xem_muc, lien_quan). Tra bằng từ khoá tiếng Anh; thử vài từ khoá nếu lần đầu không ra."
              f"\n\nCÂU HỎI: {hoi}")
    env = {k: v for k, v in os.environ.items() if k not in ("ANTHROPIC_API_KEY", "ANTHROPIC_BASE_URL")}
    t0 = time.time()
    proc = subprocess.run(cmd, input=prompt, capture_output=True, text=True, timeout=600, cwd=os.path.expanduser("~"),
                          env=env)
    if proc.returncode != 0:
        return f"[lỗi gọi: {(proc.stderr or proc.stdout)[-200:]}]"
    out = json.loads(proc.stdout)
    common.SO_GOI.append({"nhan": "tn14_tra_loi", "chi_phi_usd": out.get("total_cost_usd"),
                          "giay": round(time.time() - t0, 1), "so_luot": out.get("num_turns")})
    ns.cong(out.get("total_cost_usd"))
    return out.get("result") or ""


def _danh_dau_co_muc(rows: list[dict], ws: Path) -> None:
    """co_muc: bản chốt có mục đã duyệt mang đúng câu trích của CQ (tách "ontology thiếu" khỏi "trả lời sai")."""
    _dat(ws)
    from studio import sources, store
    trich = [(i.get("source") or {}).get("quote") or "" for i in store.load(BO)["items"] if i.get("status") == "da_duyet"]
    for r in rows:
        r["co_muc"] = bool(r.get("cau_trich")) and any(sources.trung_trich(r["cau_trich"], q) for q in trich)


def tra_loi(dks: list[str], luot: int, model: str, model_cham: str, ns: Ngansach) -> dict:
    cq = json.loads((KQ / "tn14_cq.json").read_text(encoding="utf-8"))["cq"]
    cham = ns.runner(model_cham, nhan="tn14_cham")
    out = {}
    for dk in dks:
        ten = f"tn14_tra_loi_{dk}_luot{luot}"
        if common.da_co(ten):
            out[dk] = json.loads((KQ / f"{ten}.json").read_text(encoding="utf-8"))
            continue
        ws = WS / f"tn14-{dk}-luot{luot}"
        with ThreadPoolExecutor(4) as ex:
            tl = list(ex.map(lambda c: tra_loi_mcp(c["hoi"], ws, model, ns), cq))
        rows = [dict(c, tra_loi=t) for c, t in zip(cq, tl)]
        nhan: dict[int, str] = {}
        for k in range(0, len(rows), 25):
            dong = "\n".join(json.dumps({"k": r["k"], "hoi": r["hoi"], "dap_an": r["dap_an"], "tra_loi": r["tra_loi"]},
                                        ensure_ascii=False) for r in rows[k:k + 25])
            for x in _json(cham(PROMPT_CHAM.format(rows=dong))).get("ket_qua", []):
                if isinstance(x, dict):
                    nhan[x.get("k")] = x.get("nhan")
        for r in rows:
            r["nhan"] = nhan.get(r["k"])
        _danh_dau_co_muc(rows, ws)
        dem = {n: sum(1 for r in rows if r["nhan"] == n) for n in ("dung", "thieu", "sai", "tu_choi")}
        dem["chua_cham"] = sum(1 for r in rows if r["nhan"] is None)
        dem["co_muc"] = {n: sum(1 for r in rows if r["co_muc"] and r["nhan"] == n) for n in ("dung", "thieu", "sai", "tu_choi")}
        dem["so_co_muc"] = sum(1 for r in rows if r["co_muc"])
        kq = {"meta": common.meta(f"{model} (trả lời); {model_cham} (chấm)", 1), "dieu_kien": dk, "luot": luot,
              "dem": dem, "theo_mien": {m: {n: sum(1 for r in rows if r["mien"] == m and r["nhan"] == n)
                                            for n in ("dung", "thieu", "sai", "tu_choi")} for m in MIEN_TEN},
              "chi_phi_usd_cong_don": round(ns.da_dung, 4), "chi_tiet": rows}
        common.ghi_ket_qua(ten, kq)
        out[dk] = kq
        print(ten, json.dumps(dem, ensure_ascii=False), flush=True)
    return out


def tong_hop() -> dict:
    out = {}
    for dk in ("g", "o", "t"):
        ds = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(KQ.glob(f"tn14_duyet_{dk}_luot*.json"))]
        if ds:
            out[dk] = {k: common.tom_tat([d[k] for d in ds if d.get(k) is not None])
                       for k in ("ti_le_bat", "ti_le_bo_nham", "con_cho")}
            for bo in ("de", "kho"):
                out[dk][f"ti_le_bat_{bo}"] = common.tom_tat([d[bo]["ti_le_bat"] for d in ds
                                                             if (d.get(bo) or {}).get("ti_le_bat") is not None])
        tl = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(KQ.glob(f"tn14_tra_loi_{dk}_luot*.json"))]
        if tl:
            out.setdefault(dk, {})["tra_loi"] = {n: common.tom_tat([d["dem"][n] for d in tl])
                                                 for n in ("dung", "thieu", "sai", "tu_choi")}
    cb = KQ / "tn14_chuan_bi.json"
    if cb.exists():
        out["gan_mien"] = {k: {x: v[x] for x in ("do_dung", "so_muc", "hang_chung", "theo_cach")}
                           for k, v in json.loads(cb.read_text(encoding="utf-8"))["gan_mien"].items()}
    common.ghi("tn14_route_owner.json", out)
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--chuan-bi", action="store_true")
    ap.add_argument("--cai-sai-kho", action="store_true")
    ap.add_argument("--dieu-kien", nargs="*", default=[])
    ap.add_argument("--tra-loi", action="store_true")
    ap.add_argument("--tong-hop", action="store_true")
    ap.add_argument("--luot", type=int, default=1)
    ap.add_argument("--ho", choices=("claude", "gemini"), default="gemini")
    ap.add_argument("--model-vai", default="")
    ap.add_argument("--model-cham", default="claude-opus-5-5")
    ap.add_argument("--model-tra-loi", default="claude-sonnet-5-5")
    ap.add_argument("--tran-usd", type=float, default=8.0)
    ap.add_argument("--tran-loi-goi", type=int, default=200)
    a = ap.parse_args(argv)
    ns = Ngansach(a.tran_usd, a.tran_loi_goi)
    if a.chuan_bi:
        chuan_bi(ns, a.model_cham)
    if a.cai_sai_kho:
        cai_sai_kho(ns)
    for dk in a.dieu_kien:
        duyet(dk, a.luot, a.ho, ns, a.model_vai)
    if a.tra_loi:
        tra_loi(a.dieu_kien or ["g", "o", "t"], a.luot, a.model_tra_loi, a.model_cham, ns)
    if a.tong_hop:
        print(json.dumps(tong_hop(), ensure_ascii=False, indent=1))
    print(f"chi phí: {ns.da_dung:.4f} USD, lời gọi agy: {ns.so_loi_goi}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
