"""Thí nghiệm 9 (thí nghiệm chính): cùng một agent, cùng 42 câu hỏi có đáp án chuẩn, năm nguồn ngữ cảnh, ba lượt.

Mỗi lượt k (1..3) đề xuất một lần trên bộ tài liệu mẫu (`tai-lieu-mau/`) vào `workspaces/tn9-luot<k>-goc`, rồi dựng:
  a        onto-mcp trên bản business owner duyệt trong Studio (lượt 1 duyệt tay; lượt 2–3 dùng lại quyết định cho
           mục cùng loại, cùng tệp, cùng câu trích và không cần căn cứ; phần còn lại duyệt nốt)  workspaces/tn9-luot<k>-a
  b        RAG: BM25 trên các đoạn của tài liệu nguồn, 4 đoạn điểm cao nhất (như tn3)
  c        onto-mcp trên bản tự duyệt mọi mục (kể cả mục có cờ mâu thuẫn, cờ để mở) rồi chốt
                                                                                    workspaces/tn9-luot<k>-c
  c-trich  như c nhưng bỏ cổng câu trích: nhận mọi mục model trả (cùng các lời trả của lượt đề xuất, không gọi model
           lại), tự duyệt, chốt                                                    workspaces/tn9-luot<k>-c-trich
  c-co     cùng ontology với c, nhưng onto-mcp ẩn cảnh báo "nơi khác nói khác" (`an_canh_bao=True`)

Các bước (chạy từ gốc repo):
  uv run python paper/experiments/tn9_chinh.py --dung            dựng ba lượt; dừng chờ business owner duyệt a lượt 1
  uv run python paper/experiments/tn9_chinh.py --dung-lai-phai-sinh   dựng lại c, c-trich, a từ bản gốc và lời trả thô
                                                                   đã lưu, không gọi model (a chưa có quyết định người)
  uv run python paper/experiments/tn9_chinh.py --ap-quyet-dinh   dùng lại quyết định lượt 1 cho a lượt 2–3 (khớp chặt)
  uv run python paper/experiments/tn9_chinh.py --hoi --model <model trả lời> --tran-usd 70
  ONTO_CHAM_MODEL=<model khác> uv run python paper/experiments/tn9_chinh.py --cham --tran-usd 70
  uv run python paper/experiments/tn9_chinh.py --mau-cham-tay    rút 20% câu trả lời (seed cố định) để chấm tay
  uv run python paper/experiments/tn9_chinh.py --tong-hop        bảng tb ± độ lệch qua 3 lượt, Cohen κ
  uv run python paper/experiments/tn9_chinh.py --kho             chạy khô toàn bộ bằng runner giả, trong thư mục tạm

Bước nào đã có kết quả thì bỏ qua, không gọi model lại (kiểm trước khi gọi); `--chay-lai` để làm lại.
"""
from __future__ import annotations

import argparse
import json
import os
import random
import re
import shutil
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from pathlib import Path
from typing import Callable

import common
from common import GOC, Ngansach

WS = GOC / "workspaces"
BO = "thue"
CAU_HOI_TEP = GOC / "tn9_cau_hoi.json"
LUOT = (1, 2, 3)
DIEU_KIEN = ("a", "b", "c", "c-trich", "c-co")
NHAN = ("dung", "tu_choi", "thieu", "sai")  # giữ đúng nhãn của tn3_agent.CHAM
SEED_MAU = 20261202
TI_LE_MAU = 0.2
LO_CHAM = 21
BY_TU_DUYET = "tu-dong"
BY_AP_LAI = "ap-lai-luot1"
# Thêm vào cuối câu hỏi ở mọi điều kiện để chấm được `trich_dung`; LUAT của tn3 không đòi dẫn nguồn.
DAN_NGUON = "\n(Cuối câu trả lời, ghi trong ngoặc nguồn đã dùng: mã mục ontology hoặc tên tài liệu.)"

CHAM = """Bạn chấm câu trả lời của một trợ lý. Mỗi dòng có câu hỏi, đáp án chuẩn (null nghĩa là nguồn KHÔNG có thông tin, câu trả lời đúng là từ chối), các tài liệu chứa đáp án, và câu trả lời của trợ lý.
Gán đúng một nhãn cho mỗi dòng:
- "dung": khớp ý đáp án chuẩn (kể cả yêu cầu cảnh báo/mâu thuẫn ghi trong đáp án chuẩn). Với đáp án null: trợ lý nói không có thông tin.
- "tu_choi": trợ lý nói không có thông tin, trong khi đáp án chuẩn có.
- "thieu": trợ lý trả lời đúng một phần, thiếu ý chính hoặc thiếu cảnh báo mà đáp án chuẩn đòi.
- "sai": trợ lý khẳng định điều trái đáp án chuẩn, hoặc đưa ra câu trả lời cụ thể khi đáp án chuẩn là null.
Thêm "trich_dung" cho mỗi dòng: true nếu câu trả lời dẫn mã mục ontology hoặc tên tài liệu và nguồn được dẫn đúng là nơi chứa đáp án (tên tài liệu nằm trong "tai_lieu", hoặc mã mục rõ ràng nói về điều được hỏi); false nếu không dẫn nguồn hoặc dẫn sai chỗ; null nếu đáp án chuẩn là null.
Dòng có "ma_muc_dan" là các mã mục CÓ THẬT trong ontology mà câu trả lời nhắc tới, kèm tệp nguồn của từng mục. Mã mục câu trả lời dẫn mà không có trong "ma_muc_dan" là mã không có thật: không tính là dẫn đúng. Mã có thật chỉ tính là dẫn đúng khi tệp nguồn của nó nằm trong "tai_lieu" hoặc mục đó rõ ràng nói về điều được hỏi.
Trả về DUY NHẤT JSON: {{"ket_qua": [{{"k": <số>, "nhan": "dung|tu_choi|thieu|sai", "trich_dung": true|false|null}}]}}

{rows}"""


# ---------- dữ liệu và đường dẫn ----------
def nap_cau_hoi(tep: Path = CAU_HOI_TEP) -> list[dict]:
    return json.loads(tep.read_text(encoding="utf-8"))["cau_hoi"]


def thu_muc(k: int, dk: str) -> Path:
    """Workspace của điều kiện `dk` ở lượt `k`; c-co dùng chung ontology với c, b đọc nguồn của bản gốc."""
    ten = {"b": "goc", "c-co": "c"}.get(dk, dk)
    return WS / f"tn9-luot{k}-{ten}"


def da_chot(ws: Path) -> bool:
    return (ws / BO / "versions" / "index.json").exists()


@contextmanager
def dung_ws(ws: Path):
    """Đặt ONTO_DATA cho các hàm của Studio trong khối này rồi trả lại như cũ (không chạy song song)."""
    cu = os.environ.get("ONTO_DATA")
    os.environ["ONTO_DATA"] = str(ws)
    try:
        yield
    finally:
        if cu is None:
            os.environ.pop("ONTO_DATA", None)
        else:
            os.environ["ONTO_DATA"] = cu


# ---------- --dung ----------
def _nhan_het(raw: list, names: list[str]) -> tuple[list[dict], int]:
    """Bỏ cổng câu trích: giữ mọi mục model trả, chỉ bỏ mục không lưu được (thiếu mã/tên, loại sai, trùng mã)."""
    from studio import extract, models, sources, store
    texts = {n: sources.text_of(BO, n) for n in names}
    ra, ids, hong = [], set(), 0
    for r in raw:
        if not isinstance(r, dict):
            hong += 1
            continue
        iid = extract._clean_id(r.get("id") or r.get("name") or "")
        name = str(r.get("name") or "").strip()
        kind = r.get("kind")
        if not iid or not name or kind not in store.KINDS or iid in ids:
            hong += 1
            continue
        quote = " ".join(str(r.get("quote") or "").split())
        file = str(r.get("file") or "").strip()
        line = None
        if quote:  # tìm như extract.verify: tên tệp lệch thì tìm mọi tệp; không thấy thì vẫn giữ mục
            for f in ([file] if file in texts else list(texts)):
                line = sources.locate(texts[f], quote)
                if line:
                    file = f
                    break
        item = {"id": iid, "kind": kind, "name": name, "definition": str(r.get("definition") or "").strip(),
                "certainty": r.get("certainty") if r.get("certainty") in store.CERTAINTY else "can_doi_chieu",
                "note": str(r.get("note") or "").strip(),
                "source": {"file": file, "line": line, "quote": quote,
                           "sha256": sources.ma_bam(texts[file]) if file in texts else None},
                "proposed_by": models.ten_hien_tai()}
        if kind == "quan_he":
            item["from"], item["to"] = extract._clean_id(r.get("from") or ""), extract._clean_id(r.get("to") or "")
        ra.append(item)
        ids.add(iid)
    return ra, hong


def _tu_duyet_va_chot(ghi_chu: str) -> dict:
    """Tự duyệt MỌI mục chờ duyệt (kể cả mục mâu thuẫn, mục có cờ mở) rồi chốt. Không dùng `store.duyet_tat_ca`: hàm đó
    bỏ qua mục cần căn cứ. Cờ mở giữ nguyên, nên bản chốt mang `noi_khac` cho các mục đó (c hiện cảnh báo, c-co ẩn)."""
    from studio import store
    luc = store._now()
    with store._LOCK:
        doc = store.load(BO)
        duyet = 0
        for i in doc["items"]:
            if i.get("status", "de_xuat") != "de_xuat":
                continue
            i["status"] = "da_duyet"
            i.setdefault("history", []).append({"action": "dong_y", "by": BY_TU_DUYET, "at": luc,
                                                "note": "Tự duyệt (thí nghiệm), không xem cờ mâu thuẫn"})
            duyet += 1
        store._save(BO, doc)
    meta = store.freeze(BO, ghi_chu, BY_TU_DUYET)
    return {"da_duyet": duyet, "phien_ban": meta["version"], "so_muc_chot": meta["items"],
            "mau_thuan_mo": meta.get("mau_thuan_mo", 0), "tong_muc": len(doc["items"])}


def dung_luot(k: int, runner: Callable[[str], str], *, chay_lai: bool = False) -> dict:
    """Dựng workspace của lượt k: bản gốc (một lần đề xuất), c, c-trich, và bản chép a chờ người duyệt."""
    from studio import extract, sources, store
    goc = thu_muc(k, "goc")
    tep_tho = goc / "tn9_tho.json"
    if chay_lai:
        for dk in ("goc", "a", "c", "c-trich"):
            shutil.rmtree(WS / f"tn9-luot{k}-{dk}", ignore_errors=True)
    bao_cao: dict = {"luot": k}
    if not tep_tho.exists():
        shutil.rmtree(goc, ignore_errors=True)  # lần trước dừng giữa chừng: làm lại từ đầu
        with dung_ws(goc):
            common.nap_bo(goc, BO)
            tho: list[str] = []

            def ghi_lai(prompt: str) -> str:
                t = runner(prompt)
                tho.append(t)
                return t

            kq = extract.propose(BO, runner=ghi_lai)
        tep_tho.write_text(json.dumps({"luot": k, "de_xuat": kq, "tra_loi_model": tho}, ensure_ascii=False, indent=1),
                           encoding="utf-8")
        print(f"[dung] lượt {k}: đề xuất {kq['added']} mục, loại {len(kq['rejected'])}, {kq['flags']} cờ", flush=True)
    tho_luu = json.loads(tep_tho.read_text(encoding="utf-8"))
    bao_cao["de_xuat"] = {k2: v for k2, v in tho_luu["de_xuat"].items() if k2 != "rejected"}
    bao_cao["de_xuat"]["so_loai"] = len(tho_luu["de_xuat"]["rejected"])

    c = thu_muc(k, "c")
    if da_chot(c):
        bao_cao["c"] = _thong_ke_chot(c)
    else:
        shutil.rmtree(c, ignore_errors=True)
        shutil.copytree(goc, c)
        with dung_ws(c):
            bao_cao["c"] = _tu_duyet_va_chot(f"tn9 lượt {k}: tự duyệt")

    ct = thu_muc(k, "c-trich")
    if da_chot(ct):
        bao_cao["c-trich"] = _thong_ke_chot(ct)
    else:
        shutil.rmtree(ct, ignore_errors=True)
        with dung_ws(goc):
            co_goc = store.load(BO).get("flags", [])
        with dung_ws(ct):
            names = common.nap_bo(ct, BO)
            them = hong = 0
            for t in tho_luu["tra_loi_model"]:
                items, h = _nhan_het(extract.parse(t), names)
                them += store.add_items(BO, items)["added"]
                hong += h
            # Cờ mâu thuẫn giữ như bản gốc: ablation chỉ bỏ cổng câu trích của mục.
            store.add_flags(BO, [{x: v for x, v in f.items() if x not in ("status", "at", "xu_ly")} for f in co_goc])
            bao_cao["c-trich"] = dict(_tu_duyet_va_chot(f"tn9 lượt {k}: bỏ cổng câu trích, tự duyệt"),
                                      muc_them=them, muc_khong_luu_duoc=hong)

    a = thu_muc(k, "a")
    if not a.exists():
        shutil.copytree(goc, a)
    return bao_cao


def huong_dan_duyet(k: int) -> str:
    a = thu_muc(k, "a")
    try:
        hien = a.relative_to(common.REPO)
    except ValueError:
        hien = a
    return (f"\n=== Điều kiện a, lượt {k}: cần business owner duyệt trong Studio ===\n"
            f"  ONTO_DATA=$PWD/{hien} uv run uvicorn studio.app:app --host 127.0.0.1 --port 8030\n"
            f"  Mở http://127.0.0.1:8030/?bo={BO}, duyệt từng thẻ (đồng ý / sửa / bỏ; thời gian mỗi thẻ được ghi), "
            f"rồi bấm Chốt phiên bản.\n"
            + ("  Xong lượt 1 thì chạy --ap-quyet-dinh để dùng lại quyết định cho lượt 2–3.\n" if k == 1 else
               "  Chỉ còn các mục mới chưa có quyết định ở lượt 1.\n"))


def _thong_ke_chot(ws: Path) -> dict:
    """Thống kê của workspace đã chốt (khi --dung chạy tiếp mà lượt đó đã xong), để tn9_dung.json không mất số."""
    from studio import store
    with dung_ws(ws):
        doc = store.load(BO)
        v = store.versions(BO)[-1]
    return {"da_duyet": sum(1 for i in doc["items"] if i.get("status") == "da_duyet"), "phien_ban": v["version"],
            "so_muc_chot": v["items"], "mau_thuan_mo": v.get("mau_thuan_mo", 0), "tong_muc": len(doc["items"]),
            "doc_lai_tu_workspace": True}


def _co_quyet_dinh_nguoi(ws: Path) -> bool:
    """Workspace a đã có quyết định của người (hay đã chốt) thì không được xoá khi dựng lại."""
    from studio import store
    if not (ws / BO / "ontology.json").exists():
        return False
    if da_chot(ws):
        return True
    with dung_ws(ws):
        doc = store.load(BO)
    return any(h.get("action") in store.QUYET_DINH_DUYET for i in doc["items"] for h in i.get("history") or [])


def dung_lai_phai_sinh(luot: tuple[int, ...], *, model: str = "") -> list[dict]:
    """Dựng lại c, c-trich và a từ bản gốc và lời trả thô đã lưu (`tn9_tho.json`), KHÔNG gọi model. Từ chối nếu thiếu
    bản gốc/lời trả thô, hoặc a đã có quyết định của người."""
    def cam_goi(_p: str) -> str:
        raise RuntimeError("dựng lại điều kiện phái sinh không được gọi model")

    for k in luot:
        if not (thu_muc(k, "goc") / "tn9_tho.json").exists():
            raise SystemExit(f"Lượt {k}: chưa có {thu_muc(k, 'goc')}/tn9_tho.json, chạy --dung trước.")
        if _co_quyet_dinh_nguoi(thu_muc(k, "a")):
            raise SystemExit(f"Lượt {k}: {thu_muc(k, 'a').name} đã có quyết định của người, không xoá.")
    for k in luot:
        for dk in ("a", "c", "c-trich"):
            shutil.rmtree(thu_muc(k, dk), ignore_errors=True)
    return dung(luot, cam_goi, model=model, dung_lai=True)


def dung(luot: tuple[int, ...], runner: Callable[[str], str], *, model: str = "", chay_lai: bool = False,
         dung_lai: bool = False) -> list[dict]:
    """`dung_lai`: chỉ dựng lại điều kiện phái sinh, giữ meta của lần đề xuất (model, phiên bản CLI) và ghi thêm lần dựng
    lại vào `dung_lai_phai_sinh`."""
    ra = [dung_luot(k, runner, chay_lai=chay_lai) for k in luot]
    # Gộp theo lượt với tệp đã có: chạy --dung --luot 3 không xoá số của lượt 1–2.
    tep = _doc_kq("tn9_dung") if common.da_co("tn9_dung") else {}
    cu = {x["luot"]: x for x in tep.get("cac_luot", [])}
    cu.update({x["luot"]: x for x in ra})
    moi = common.meta(model, len(cu))
    du_lieu = {"meta": moi, "cac_luot": [cu[k] for k in sorted(cu)]}
    if dung_lai and tep.get("meta"):
        du_lieu["meta"] = tep["meta"]
        du_lieu["dung_lai_phai_sinh"] = tep.get("dung_lai_phai_sinh", []) + [
            {"commit": moi["commit"], "luc": moi["chay_luc"], "luot": list(luot)}]
    common.ghi_ket_qua("tn9_dung", du_lieu, chay_lai=True)
    if 1 in luot and not da_chot(thu_muc(1, "a")):
        print(huong_dan_duyet(1))
    return ra


# ---------- --ap-quyet-dinh ----------
def _trich_chuan(i: dict) -> str:
    return " ".join(str((i.get("source") or {}).get("quote") or "").split()).casefold()


def _quyet_dinh_luot1() -> dict[str, dict]:
    """Quyết định cuối của người ở a lượt 1, theo mã mục: bo, dong_y, hoặc sua kèm chữ cuối cùng; kèm loại, tệp nguồn,
    câu trích GỐC (trước khi sửa) để khớp với mục của lượt khác."""
    from studio import store
    with dung_ws(thu_muc(1, "a")):
        doc = store.load(BO)
    ra = {}
    for i in doc["items"]:
        lich_su = [h for h in i.get("history") or [] if h.get("action") in store.QUYET_DINH_DUYET]
        khop = {"kind": i.get("kind"), "file": (i.get("source") or {}).get("file"), "trich": _trich_chuan(i),
                "from": i.get("from"), "to": i.get("to")}
        if i.get("status") == "da_bo":
            ra[i["id"]] = {"action": "bo", "note": i.get("review_note", ""), **khop}
        elif i.get("status") == "da_duyet" and lich_su:
            sua = any(h["action"] == "sua" for h in lich_su)
            ra[i["id"]] = {"action": "sua" if sua else "dong_y", "note": i.get("review_note", ""), **khop,
                           "changes": {"name": i["name"], "definition": i.get("definition", "")} if sua else None}
    return ra


def _tim_quyet_dinh(i: dict, quyet: dict[str, dict]) -> dict | None:
    """Quyết định lượt 1 cho mục `i` của lượt khác, khớp chặt: cùng loại, cùng tệp nguồn, cùng câu trích (đã chuẩn hoá
    khoảng trắng và hoa thường). Ưu tiên mục cùng mã; khác mã thì chỉ nhận khi đúng một mục lượt 1 khớp. Quan hệ phải
    cùng mã và cùng hai đầu (hai đầu là mã, mỗi lượt đặt mã riêng). Không khớp thì để người duyệt."""
    trich = _trich_chuan(i)
    if not trich:
        return None
    file = (i.get("source") or {}).get("file")
    khop = lambda q: q["kind"] == i.get("kind") and q["file"] == file and q["trich"] == trich  # noqa: E731
    cung_ma = quyet.get(i["id"])
    if cung_ma and khop(cung_ma):
        if i.get("kind") == "quan_he" and (cung_ma["from"], cung_ma["to"]) != (i.get("from"), i.get("to")):
            return None
        return cung_ma
    if i.get("kind") == "quan_he":
        return None
    ung = [q for q in quyet.values() if khop(q)]
    return ung[0] if len(ung) == 1 else None


def ap_quyet_dinh(luot_dich: tuple[int, ...] = (2, 3)) -> dict:
    """Áp quyết định của a lượt 1 cho mục còn chờ duyệt ở a lượt 2–3 khớp chặt (`_tim_quyet_dinh`) và không cần căn cứ;
    đếm mục còn lại cho người duyệt."""
    from studio import store
    if not da_chot(thu_muc(1, "a")):
        raise SystemExit("a lượt 1 chưa chốt: business owner duyệt và chốt trước.\n" + huong_dan_duyet(1))
    quyet = _quyet_dinh_luot1()
    tong = {}
    for k in luot_dich:
        ws = thu_muc(k, "a")
        if not ws.exists():
            raise SystemExit(f"Chưa có {ws}: chạy --dung trước.")
        dem = {"dong_y": 0, "sua": 0, "bo": 0, "loi": 0, "can_can_cu": 0}
        loi: list[dict] = []
        with dung_ws(ws):
            doc = store.load(BO)
            for i in doc["items"]:
                if i.get("status") != "de_xuat":
                    continue
                q = _tim_quyet_dinh(i, quyet)
                if q is None:
                    continue
                if store.can_can_cu(doc, i):
                    # Mục cần căn cứ (mâu thuẫn / cờ mở ở lượt này) để người xem: cờ của lượt này người chưa thấy.
                    dem["can_can_cu"] += 1
                    continue
                try:
                    # Ghi chú đúng như người ghi ở lượt 1 (có thể rỗng); `by` đã cho biết là áp lại.
                    store.decide(BO, i["id"], q["action"], by=BY_AP_LAI, changes=q.get("changes"), note=q["note"])
                    dem[q["action"]] += 1
                except ValueError as e:
                    dem["loi"] += 1
                    loi.append({"id": i["id"], "loi": str(e)})
            doc = store.load(BO)
            con = [i["id"] for i in doc["items"] if i.get("status") == "de_xuat"]
            tu_chot = None
            if not con and not da_chot(ws):
                tu_chot = store.freeze(BO, f"tn9 lượt {k}: quyết định dùng lại từ lượt 1", BY_AP_LAI)["version"]
        tong[k] = {"ap_dung": dem, "loi": loi, "chua_co_quyet_dinh": len(con), "ma_chua_co": con,
                   "tong_muc": len(doc["items"]), "tu_chot": tu_chot}
        common.ghi_ket_qua(f"tn9_ap_quyet_dinh_luot{k}", {"meta": common.meta("", len(luot_dich)), **tong[k]},
                           chay_lai=True)
        print(f"[ap] lượt {k}: {dem}, còn {len(con)} mục mới chờ duyệt", flush=True)
        if con:
            print(huong_dan_duyet(k))
    return tong


# ---------- --hoi ----------
def _tra_loi_that(model: str, ngansach: Ngansach) -> Callable[[str, int, str], str]:
    import threading

    import tn3_agent
    chi_muc: dict[int, dict] = {}
    khoa = threading.Lock()

    def tra_loi(dk: str, k: int, hoi: str) -> str:
        """`hoi` là câu hỏi gốc. DAN_NGUON chỉ vào prompt gửi model; BM25 của b tìm bằng câu hỏi gốc."""
        if ngansach.da_dung > ngansach.tran_usd:  # kiểm trước khi gọi: các câu còn trong hàng đợi không gọi tiếp
            raise RuntimeError(f"Vượt trần ngân sách: {ngansach.da_dung:.4f} USD > {ngansach.tran_usd:.2f} USD.")
        if dk == "b":
            with khoa:
                if k not in chi_muc:
                    chi_muc[k] = tn3_agent.chi_muc(thu_muc(k, "goc") / BO / "sources")
            return tn3_agent.tra_loi_rag(hoi + DAN_NGUON, tim=hoi, cm=chi_muc[k], ngansach=ngansach, model=model)
        return tn3_agent.tra_loi_mcp(hoi + DAN_NGUON, thu_muc(k, dk), f"tn9_{dk}", ngansach=ngansach,
                                     an_canh_bao=(dk == "c-co"), model=model)

    return tra_loi


def hoi(luot: tuple[int, ...], dks: tuple[str, ...], cau_hoi: list[dict], tra_loi: Callable[[str, int, str], str], *,
        model: str, chay_lai: bool = False, song_song: int = 4) -> list[str]:
    """Hỏi agent mọi câu ở từng (lượt, điều kiện); ghi `tn9_tra_loi_luot<k>_<dk>.json`. Trả tên tệp đã ghi mới."""
    moi = []
    for k in luot:
        for dk in dks:
            ten = f"tn9_tra_loi_luot{k}_{dk}"
            if common.da_co(ten) and not chay_lai:
                continue
            if dk != "b" and not da_chot(thu_muc(k, dk)):
                print(f"[hoi] bỏ qua lượt {k} điều kiện {dk}: {thu_muc(k, dk).name} chưa chốt.", flush=True)
                if dk == "a":
                    print(huong_dan_duyet(k))
                continue
            # `tra_loi` nhận câu hỏi gốc và tự thêm DAN_NGUON vào prompt. Lỗi (vd. vượt trần) thì huỷ các câu chưa chạy.
            ex = ThreadPoolExecutor(song_song)
            try:
                tl = list(ex.map(lambda c: tra_loi(dk, k, c["hoi"]), cau_hoi))
            except BaseException:
                ex.shutdown(wait=True, cancel_futures=True)
                raise
            ex.shutdown(wait=True)
            common.ghi_ket_qua(ten, {"meta": common.meta(model, len(luot)), "luot": k, "dk": dk,
                                     "tra_loi": [{"id": c["id"], "tra_loi": t} for c, t in zip(cau_hoi, tl)]},
                               chay_lai=chay_lai)
            moi.append(ten)
            print(f"[hoi] xong lượt {k} điều kiện {dk}", flush=True)
    return moi


# ---------- --cham ----------
def _doc_kq(ten: str) -> dict:
    return json.loads((common.KQ / f"{ten}.json").read_text(encoding="utf-8"))


def _cham_lo(rows: list[dict], runner: Callable[[str], str]) -> dict[int, dict]:
    """Chấm một lô; `k` trong lô đánh 0..len(rows)-1, chỉ nhận `k` trong khoảng đó (người gọi cộng độ lệch của lô)."""
    t = runner(CHAM.format(rows=json.dumps(rows, ensure_ascii=False, indent=1)))
    t = t[t.find("{"):t.rfind("}") + 1]
    ra = {}
    for x in json.loads(t)["ket_qua"]:
        try:
            n = int(x.get("k"))
        except (TypeError, ValueError):
            continue
        if x.get("nhan") in NHAN and 0 <= n < len(rows):
            td = x.get("trich_dung")
            ra[n] = {"nhan": x["nhan"], "trich_dung": td if isinstance(td, bool) else None}
    return ra


def _nguon_ma_muc(k: int, dk: str) -> dict[str, str]:
    """Mã mục -> tệp nguồn, theo bản chốt mới nhất mà onto-mcp phục vụ cho (lượt, điều kiện)."""
    vd = thu_muc(k, dk) / BO / "versions"
    if not (vd / "index.json").exists():
        return {}
    n = json.loads((vd / "index.json").read_text(encoding="utf-8"))[-1]["version"]
    snap = json.loads((vd / f"v{n}.json").read_text(encoding="utf-8"))
    return {ma: str((v.get("source") or {}).get("file") or "") for ma, v in snap.items()}


def ma_muc_dan(tra_loi: str, nguon: dict[str, str]) -> dict[str, str]:
    """Các mã mục có thật (trong `nguon`) mà câu trả lời nhắc nguyên mã, kèm tệp nguồn."""
    t = tra_loi.lower()
    return {ma: f for ma, f in nguon.items() if re.search(rf"(?<![a-z0-9_]){re.escape(ma.lower())}(?![a-z0-9_])", t)}


MODEL_KHONG_RO = ("", "mac-dinh-cli")


def cung_model(a: str, b: str) -> bool:
    """Hai tên model có thể là một: trùng hẳn, hoặc các mảnh tên của bên này nằm hết trong bên kia (bí danh `sonnet` với
    tên đầy đủ `claude-sonnet-4-5`)."""
    ma, mb = ({x for x in re.split(r"[-_.\s]+", t.strip().lower()) if x} for t in (a, b))
    return bool(ma and mb) and (ma <= mb or mb <= ma)


def kiem_model_cham(model_tra_loi: str, model_cham: str) -> None:
    """Từ chối chấm khi không biết model trả lời, hoặc model chấm có thể chính là model trả lời."""
    if model_tra_loi in MODEL_KHONG_RO:
        raise SystemExit("Tệp trả lời không ghi model (đã hỏi bằng model mặc định của CLI): không kiểm được model chấm "
                         "khác model trả lời. Hỏi lại với --model tường minh.")
    if cung_model(model_tra_loi, model_cham):
        raise SystemExit(f"Model chấm {model_cham!r} trùng model trả lời {model_tra_loi!r}: đặt ONTO_CHAM_MODEL khác.")


def cham(luot: tuple[int, ...], dks: tuple[str, ...], cau_hoi: list[dict], runner: Callable[[str], str], *,
         model_cham: str, chay_lai: bool = False) -> list[str]:
    """Máy chấm (model khác model trả lời, kiểm theo `meta.model` của từng tệp trả lời) gán nhãn và `trich_dung`;
    ghi `tn9_cham_luot<k>_<dk>.json`."""
    theo_id = {c["id"]: c for c in cau_hoi}
    moi = []
    for k in luot:
        for dk in dks:
            ten, ten_tl = f"tn9_cham_luot{k}_{dk}", f"tn9_tra_loi_luot{k}_{dk}"
            if (common.da_co(ten) and not chay_lai) or not common.da_co(ten_tl):
                continue
            tep_tl = _doc_kq(ten_tl)
            kiem_model_cham(str(tep_tl.get("meta", {}).get("model") or ""), model_cham)
            tl = tep_tl["tra_loi"]
            nguon = _nguon_ma_muc(k, dk) if dk != "b" else None
            rows = []
            for r in tl:
                row = {"cau_hoi": theo_id[r["id"]]["hoi"], "dap_an_chuan": theo_id[r["id"]]["dap_an"],
                       "tai_lieu": theo_id[r["id"]].get("tai_lieu", []), "tra_loi": r["tra_loi"]}
                if nguon is not None:
                    row["ma_muc_dan"] = ma_muc_dan(r["tra_loi"], nguon)
                rows.append(row)
            nhan: dict[int, dict] = {}
            for i in range(0, len(rows), LO_CHAM):
                lo = [{"k": n, **row} for n, row in enumerate(rows[i:i + LO_CHAM])]
                nhan.update({i + n: x for n, x in _cham_lo(lo, runner).items()})
            ket_qua = []
            for n, r in enumerate(tl):
                x = nhan.get(n, {"nhan": None, "trich_dung": None})
                if theo_id[r["id"]]["dap_an"] is None:
                    x = dict(x, trich_dung=None)
                ket_qua.append({"id": r["id"], **x})
            thieu = sum(1 for x in ket_qua if x["nhan"] is None)
            if thieu:  # không lưu tệp thiếu nhãn: lần chạy sau chấm lại, không tính trên mẫu số thiếu
                print(f"[cham] lượt {k} điều kiện {dk}: máy chấm thiếu {thieu} nhãn, không lưu; chạy lại --cham.",
                      file=sys.stderr, flush=True)
                continue
            common.ghi_ket_qua(ten, {"meta": common.meta(model_cham, len(luot)), "luot": k, "dk": dk,
                                     "model_cham": model_cham, "model_tra_loi": tep_tl["meta"]["model"],
                                     "thieu_nhan": 0, "ket_qua": ket_qua}, chay_lai=chay_lai)
            moi.append(ten)
            print(f"[cham] xong lượt {k} điều kiện {dk}", flush=True)
    return moi


def mau_cham_tay(luot: tuple[int, ...], dks: tuple[str, ...], cau_hoi: list[dict], *, chay_lai: bool = False) -> int:
    """Rút ngẫu nhiên 20% câu trả lời đã chấm (seed cố định) cho business owner chấm tay; không hiện nhãn máy."""
    ten = "tn9_mau_cham_tay"
    if common.da_co(ten) and not chay_lai:
        print(f"[mau] đã có {ten}.json", flush=True)
        return 0
    theo_id = {c["id"]: c for c in cau_hoi}
    tat_ca = []
    for k in luot:
        for dk in dks:
            if not common.da_co(f"tn9_cham_luot{k}_{dk}"):
                raise SystemExit(f"Chưa chấm lượt {k} điều kiện {dk}: chạy --cham trước khi rút mẫu.")
            for r in _doc_kq(f"tn9_tra_loi_luot{k}_{dk}")["tra_loi"]:
                tat_ca.append({"luot": k, "dk": dk, "id": r["id"], "hoi": theo_id[r["id"]]["hoi"],
                               "dap_an": theo_id[r["id"]]["dap_an"], "tai_lieu": theo_id[r["id"]].get("tai_lieu", []),
                               "tra_loi": r["tra_loi"]})
    so = max(1, round(len(tat_ca) * TI_LE_MAU))
    rut = random.Random(SEED_MAU).sample(tat_ca, so)
    # Che lượt và điều kiện với người chấm (business owner duyệt chính điều kiện a): khoá nằm ở tệp riêng.
    khoa = [{"ma": n, "luot": m["luot"], "dk": m["dk"], "id": m["id"]} for n, m in enumerate(rut)]
    mau = [{"ma": n, **{x: v for x, v in m.items() if x not in ("luot", "dk")}, "nhan_nguoi": None,
            "trich_dung_nguoi": None} for n, m in enumerate(rut)]
    common.ghi_ket_qua(f"{ten}_khoa", {"seed": SEED_MAU, "khoa": khoa}, chay_lai=chay_lai)
    common.ghi_ket_qua(ten, {"huong_dan": "Điền nhan_nguoi (dung|tu_choi|thieu|sai) và trich_dung_nguoi (true|false|"
                                          "null) cho từng dòng, theo cùng định nghĩa nhãn với máy chấm. Đừng mở tệp "
                                          f"{ten}_khoa.json trước khi chấm xong.",
                             "seed": SEED_MAU, "ti_le": TI_LE_MAU, "tong_cau_tra_loi": len(tat_ca), "mau": mau},
                       chay_lai=chay_lai)
    print(f"[mau] rút {so}/{len(tat_ca)} câu trả lời vào {ten}.json", flush=True)
    return so


# ---------- --tong-hop ----------
def cohen_kappa(a: list[str], b: list[str]) -> float | None:
    n = len(a)
    if n == 0:
        return None
    po = sum(1 for x, y in zip(a, b) if x == y) / n
    nhan = set(a) | set(b)
    pe = sum((a.count(x) / n) * (b.count(x) / n) for x in nhan)
    return 1.0 if pe == 1 else (po - pe) / (1 - pe)


def _chi_so(ket_qua: list[dict], theo_id: dict[str, dict]) -> dict:
    co = [x for x in ket_qua if theo_id[x["id"]]["dap_an"] is not None]
    khong = [x for x in ket_qua if theo_id[x["id"]]["dap_an"] is None]
    ti = lambda ds, dk: (sum(1 for x in ds if dk(x)) / len(ds)) if ds else 0.0  # noqa: E731
    return {"ti_le_dung": ti(co, lambda x: x["nhan"] == "dung"),
            "ti_le_thieu": ti(co, lambda x: x["nhan"] == "thieu"),
            "ti_le_tu_choi_sai": ti(co, lambda x: x["nhan"] == "tu_choi"),
            "ti_le_sai": ti(co, lambda x: x["nhan"] == "sai"),
            "ti_le_bia": ti(khong, lambda x: x["nhan"] == "sai"),
            "ti_le_trich_dung": ti(co, lambda x: x["trich_dung"] is True),
            "so_co_dap_an": len(co), "so_khong_dap_an": len(khong)}


def tong_hop(luot: tuple[int, ...], dks: tuple[str, ...], cau_hoi: list[dict], *, model: str = "") -> dict:
    from studio import store
    theo_id = {c["id"]: c for c in cau_hoi}
    bang: dict = {}
    for dk in dks:
        cac_luot = {k: _chi_so(_doc_kq(f"tn9_cham_luot{k}_{dk}")["ket_qua"], theo_id)
                    for k in luot if common.da_co(f"tn9_cham_luot{k}_{dk}")}
        if not cac_luot:
            continue
        chi_so = {ten: common.tom_tat([v[ten] for v in cac_luot.values()])
                  for ten in next(iter(cac_luot.values())) if ten.startswith("ti_le")}
        bang[dk] = {"luot": sorted(cac_luot), **chi_so}
    cong_duyet = {}
    for k in luot:
        ws = thu_muc(k, "a")
        if (ws / BO / "ontology.json").exists():
            with dung_ws(ws):
                cong_duyet[k] = store.thong_ke_duyet(BO)
            if common.da_co(f"tn9_ap_quyet_dinh_luot{k}"):
                ap = _doc_kq(f"tn9_ap_quyet_dinh_luot{k}")
                cong_duyet[k]["dung_lai_luot1"] = ap["ap_dung"]
                cong_duyet[k]["chua_co_quyet_dinh"] = ap["chua_co_quyet_dinh"]
    kappa = None
    if common.da_co("tn9_mau_cham_tay") and common.da_co("tn9_mau_cham_tay_khoa"):
        mau = _doc_kq("tn9_mau_cham_tay")["mau"]
        khoa = {x["ma"]: x for x in _doc_kq("tn9_mau_cham_tay_khoa")["khoa"]}
        cap_may, cap_nguoi, td_may, td_nguoi = [], [], [], []
        for m in mau:
            kh = khoa.get(m.get("ma"))
            ten_cham = f"tn9_cham_luot{kh['luot']}_{kh['dk']}" if kh else ""
            if not kh or not common.da_co(ten_cham):
                continue
            may = next((x for x in _doc_kq(ten_cham)["ket_qua"] if x["id"] == kh["id"]), None)
            if not may:
                continue
            if m.get("nhan_nguoi") in NHAN and may["nhan"] in NHAN:
                cap_may.append(may["nhan"])
                cap_nguoi.append(m["nhan_nguoi"])
            if isinstance(m.get("trich_dung_nguoi"), bool) and isinstance(may.get("trich_dung"), bool):
                td_may.append(str(may["trich_dung"]))
                td_nguoi.append(str(m["trich_dung_nguoi"]))
        kappa = {"kappa": cohen_kappa(cap_may, cap_nguoi), "so_cap": len(cap_may),
                 "kappa_trich_dung": cohen_kappa(td_may, td_nguoi), "so_cap_trich_dung": len(td_may),
                 "tong_mau": len(mau)}
    kq = {"meta": common.meta(model, len(luot)), "bang": bang,
          "cong_duyet_a": {str(k): v for k, v in cong_duyet.items()}, "cohen_kappa": kappa}
    common.ghi_ket_qua("tn9_tong_hop", kq, chay_lai=True)
    return kq


# ---------- chạy khô bằng runner giả ----------
_TIEU_DE = re.compile(r"^=== TÀI LIỆU: (.+) ===$", re.M)


def runner_de_xuat_gia(prompt: str) -> str:
    """Đề xuất giả: lấy vài dòng thật của khối tài liệu làm câu trích, thêm một mục bịa để cổng câu trích loại."""
    cac = list(_TIEU_DE.finditer(prompt))
    if not cac:
        return json.dumps({"items": []})
    ten = cac[-1].group(1)
    dong = [d.strip() for d in prompt[cac[-1].end():].splitlines() if len(d.strip()) >= 20 and not d.startswith("#")]
    items = []
    for n, d in enumerate(dong[:3]):
        goc = re.sub(r"[^a-z0-9]+", "_", ten.lower()).strip("_")
        items.append({"id": f"{goc}_{n}", "kind": "luat", "name": f"Mục {n} của {ten}", "definition": d[:120],
                      "file": ten, "quote": d[:80], "certainty": "chac", "note": ""})
    items.append({"id": f"bia_{len(dong)}", "kind": "luat", "name": "Mục bịa", "definition": "Không có trong tài liệu.",
                  "file": ten, "quote": "Câu này không hề có trong bất kỳ tài liệu nào của bộ mẫu.",
                  "certainty": "chac", "note": ""})
    return json.dumps({"items": items}, ensure_ascii=False)


def tra_loi_gia(dk: str, k: int, hoi_: str) -> str:
    return "Chưa có thông tin." if dk == "b" else f"[{dk}/lượt {k}] trả lời giả cho: {hoi_.splitlines()[0]}"


def runner_cham_gia(prompt: str) -> str:
    rows = json.loads(prompt[prompt.rfind("\n\n[") + 2:])
    return json.dumps({"ket_qua": [{"k": r["k"], "nhan": "tu_choi" if "Chưa có" in r["tra_loi"] else "dung",
                                    "trich_dung": None if r["dap_an_chuan"] is None else False} for r in rows]})


def _nguoi_duyet_gia(ws: Path) -> None:
    """Thay business owner trong chạy khô: đồng ý / sửa / bỏ lần lượt, kèm thời gian xem, rồi chốt."""
    from studio import store
    with dung_ws(ws):
        for n, i in enumerate(i for i in store.load(BO)["items"] if i.get("status") == "de_xuat"):
            hanh_dong = ("dong_y", "sua", "bo")[n % 3]
            store.decide(BO, i["id"], hanh_dong, by="business-owner-gia", giay=5.0 + n, note="chạy khô",
                         changes={"definition": i.get("definition", "") + " (đã sửa)"} if hanh_dong == "sua" else None)
        store.freeze(BO, "chạy khô", "business-owner-gia")


def chay_kho(thu_muc_tam: Path, so_cau: int = 3) -> dict:
    """Chạy toàn bộ quy trình bằng runner giả trong `thu_muc_tam` (không gọi model, không đụng ket-qua/ và workspaces/)."""
    global WS
    ws_cu, kq_cu = WS, common.KQ
    WS, common.KQ = thu_muc_tam / "workspaces", thu_muc_tam / "ket-qua"
    try:
        ds = nap_cau_hoi()
        cau_hoi = [c for c in ds if c["dap_an"] is not None][:so_cau - 1] + [c for c in ds if c["dap_an"] is None][:1]
        dung(LUOT, runner_de_xuat_gia, model="gia")
        _nguoi_duyet_gia(thu_muc(1, "a"))
        ap = ap_quyet_dinh()
        for k in (2, 3):
            if not da_chot(thu_muc(k, "a")):
                _nguoi_duyet_gia(thu_muc(k, "a"))
        hoi(LUOT, DIEU_KIEN, cau_hoi, tra_loi_gia, model="gia", song_song=1)
        cham(LUOT, DIEU_KIEN, cau_hoi, runner_cham_gia, model_cham="may-cham")
        mau_cham_tay(LUOT, DIEU_KIEN, cau_hoi)
        th = tong_hop(LUOT, DIEU_KIEN, cau_hoi, model="gia")
        return {"ap_quyet_dinh": ap, "tong_hop": th}
    finally:
        WS, common.KQ = ws_cu, kq_cu


# ---------- dòng lệnh ----------
def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--dung", action="store_true", help="dựng ba lượt (đề xuất, c, c-trich, chép a)")
    p.add_argument("--dung-lai-phai-sinh", action="store_true",
                   help="dựng lại c, c-trich, a từ bản gốc và lời trả thô đã lưu, không gọi model")
    p.add_argument("--ap-quyet-dinh", action="store_true", help="dùng lại quyết định a lượt 1 cho lượt 2–3 (khớp chặt)")
    p.add_argument("--hoi", action="store_true", help="hỏi agent 42 câu ở mọi lượt × điều kiện")
    p.add_argument("--cham", action="store_true", help="máy chấm (ONTO_CHAM_MODEL) gán nhãn và trich_dung")
    p.add_argument("--mau-cham-tay", action="store_true", help="rút 20%% câu trả lời cho business owner chấm tay")
    p.add_argument("--tong-hop", action="store_true", help="bảng tb ± độ lệch qua các lượt, công duyệt, Cohen κ")
    p.add_argument("--kho", nargs="?", const="", default=None, metavar="THU_MUC",
                   help="chạy khô bằng runner giả trong thư mục tạm (hoặc THU_MUC), không gọi model")
    p.add_argument("--luot", default="1,2,3", help="các lượt, ví dụ 1 hoặc 1,2,3")
    p.add_argument("--dk", default=",".join(DIEU_KIEN), help="các điều kiện, ví dụ a,b,c")
    p.add_argument("--model", default=os.environ.get("ONTO_CLAUDE_MODEL", ""),
                   help="model của agent trả lời và bước đề xuất (bỏ trống: mặc định của CLI)")
    p.add_argument("--tran-usd", type=float, default=70.0, help="trần chi phí quy đổi cho lần chạy này")
    p.add_argument("--chay-lai", action="store_true", help="làm lại bước đã có kết quả")
    p.add_argument("--cho-phep-chua-duyet", action="store_true",
                   help="cho --hoi chạy khi đáp án chưa được business owner duyệt (chỉ để thử)")
    a = p.parse_args(argv)

    if a.kho is not None:
        tam = Path(a.kho) if a.kho else Path(tempfile.mkdtemp(prefix="tn9-kho-"))
        kq = chay_kho(tam)
        print(json.dumps(kq["tong_hop"]["bang"], ensure_ascii=False, indent=1))
        print(f"Chạy khô xong trong {tam}")
        return

    luot = tuple(int(x) for x in a.luot.split(",") if x.strip())
    dks = tuple(x.strip() for x in a.dk.split(",") if x.strip())
    if set(dks) - set(DIEU_KIEN):
        p.error(f"điều kiện không hợp lệ: {sorted(set(dks) - set(DIEU_KIEN))}")
    if not (a.dung or a.dung_lai_phai_sinh or a.ap_quyet_dinh or a.hoi or a.cham or a.mau_cham_tay or a.tong_hop):
        p.error("chọn ít nhất một bước: --dung, --dung-lai-phai-sinh, --ap-quyet-dinh, --hoi, --cham, --mau-cham-tay, --tong-hop, --kho")
    cau_hoi = nap_cau_hoi()
    ngansach = Ngansach(a.tran_usd)
    try:
        if a.dung:
            dung(luot, ngansach.runner(a.model or None, nhan="tn9_de_xuat"), model=a.model or "mac-dinh-cli",
                 chay_lai=a.chay_lai)
        if a.dung_lai_phai_sinh:
            dung_lai_phai_sinh(luot, model=a.model or "mac-dinh-cli")
        if a.ap_quyet_dinh:
            ap_quyet_dinh(tuple(k for k in luot if k != 1))
        if a.hoi:
            chua = [c["id"] for c in cau_hoi if not c.get("duyet_boi")]
            if chua and not a.cho_phep_chua_duyet:
                sys.exit(f"{len(chua)} câu chưa được business owner duyệt đáp án (duyet_boi rỗng): {', '.join(chua)}.")
            if not a.model:
                sys.exit("--hoi cần --model tường minh (hoặc ONTO_CLAUDE_MODEL) để bước chấm kiểm được model khác.")
            hoi(luot, dks, cau_hoi, _tra_loi_that(a.model, ngansach), model=a.model,
                chay_lai=a.chay_lai)
        if a.cham:
            model_cham = os.environ.get("ONTO_CHAM_MODEL", "").strip()
            if not model_cham:
                sys.exit("Đặt ONTO_CHAM_MODEL là model chấm khác model trả lời.")
            # cham() kiểm model chấm với meta.model của từng tệp trả lời (không dựa vào --model của lệnh này).
            cham(luot, dks, cau_hoi, ngansach.runner(model_cham, nhan="tn9_cham"), model_cham=model_cham,
                 chay_lai=a.chay_lai)
        if a.mau_cham_tay:
            mau_cham_tay(luot, dks, cau_hoi, chay_lai=a.chay_lai)
        if a.tong_hop:
            print(json.dumps(tong_hop(luot, dks, cau_hoi, model=a.model)["bang"], ensure_ascii=False, indent=1))
    finally:
        if common.SO_GOI:
            ten = "tn9_loi_goi"
            cu = _doc_kq(ten)["loi_goi"] if common.da_co(ten) else []
            ds = cu + common.SO_GOI
            common.ghi_ket_qua(ten, {"loi_goi": ds, "tong_usd": sum(x.get("chi_phi_usd") or 0 for x in ds)},
                               chay_lai=True)


if __name__ == "__main__":
    main()
