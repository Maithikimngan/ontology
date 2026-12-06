"""Chạy khô tn9 (`paper/experiments/tn9_chinh.py`) bằng runner giả: không gọi model, không đụng ket-qua/ và workspaces/."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

THU_MUC_TN = Path(__file__).resolve().parents[1] / "paper" / "experiments"
if str(THU_MUC_TN) not in sys.path:
    sys.path.insert(0, str(THU_MUC_TN))

import common  # noqa: E402
import tn9_chinh as tn9  # noqa: E402


@pytest.fixture(autouse=True)
def cam_goi_model(monkeypatch):
    def cam(*_a, **_kw):
        raise AssertionError("chạy khô không được gọi model")
    monkeypatch.setattr(common, "goi_claude", cam)
    monkeypatch.setattr(common, "claude_bin", lambda: "/khong/co/claude")


def test_bo_cau_hoi():
    ds = tn9.nap_cau_hoi()
    assert len(ds) == 42 and len({c["id"] for c in ds}) == 42
    co = [c for c in ds if c["dap_an"] is not None]
    assert len(co) == 32 and all(c["tai_lieu"] for c in co)
    tn3 = {c["id"]: c for c in json.loads((THU_MUC_TN / "tn3_cau_hoi.json").read_text(encoding="utf-8"))}
    assert all(tn3[c["id"]]["hoi"] == c["hoi"] and tn3[c["id"]]["dap_an"] == c["dap_an"] for c in co)
    assert all(c["soan_boi"] == "claude" and c["duyet_boi"] in (None, "gia-lap-bo") for c in ds)


def test_chay_kho_ba_cau(tmp_path):
    kq = tn9.chay_kho(tmp_path, so_cau=3)
    ws, kqd = tmp_path / "workspaces", tmp_path / "ket-qua"
    for k in (1, 2, 3):
        for dk in ("goc", "a", "c", "c-trich"):
            assert (ws / f"tn9-luot{k}-{dk}" / "thue" / "ontology.json").exists()
        for dk in tn9.DIEU_KIEN:
            tl = json.loads((kqd / f"tn9_tra_loi_luot{k}_{dk}.json").read_text(encoding="utf-8"))
            assert len(tl["tra_loi"]) == 3 and set(tl["meta"]) == {"commit", "model", "claude_version", "chay_luc", "so_luot"}
            ch = json.loads((kqd / f"tn9_cham_luot{k}_{dk}.json").read_text(encoding="utf-8"))
            assert ch["thieu_nhan"] == 0
    # Cổng câu trích: c loại mục bịa, c-trich giữ.
    c = json.loads((ws / "tn9-luot1-c" / "thue" / "ontology.json").read_text(encoding="utf-8"))
    ct = json.loads((ws / "tn9-luot1-c-trich" / "thue" / "ontology.json").read_text(encoding="utf-8"))
    assert not any(i["id"].startswith("bia_") for i in c["items"])
    assert any(i["id"].startswith("bia_") for i in ct["items"])
    # Lượt 2–3 dùng lại quyết định lượt 1, không còn mục chờ.
    for k in (2, 3):
        assert kq["ap_quyet_dinh"][k]["chua_co_quyet_dinh"] == 0
        assert sum(kq["ap_quyet_dinh"][k]["ap_dung"].values()) > 0
    bang = kq["tong_hop"]["bang"]
    assert set(bang) == set(tn9.DIEU_KIEN)
    assert bang["b"]["ti_le_tu_choi_sai"]["tb"] == 1.0 and bang["b"]["ti_le_bia"]["tb"] == 0.0
    assert bang["c"]["ti_le_dung"]["n"] == 3
    assert kq["tong_hop"]["cong_duyet_a"]["1"]["so_the"] > 0
    mau = json.loads((kqd / "tn9_mau_cham_tay.json").read_text(encoding="utf-8"))
    assert len(mau["mau"]) == round(3 * 5 * 3 * tn9.TI_LE_MAU)
    # Chạy lại không làm lại gì (kết quả đã có), runner giả cấm gọi sẽ không bị đụng.
    tn9.WS, common.KQ = ws, kqd
    try:
        assert tn9.hoi(tn9.LUOT, tn9.DIEU_KIEN, [], tn9.tra_loi_gia, model="gia") == []
        assert tn9.cham(tn9.LUOT, tn9.DIEU_KIEN, [], tn9.runner_cham_gia, model_cham="x") == []
    finally:
        tn9.WS, common.KQ = tn9.GOC / "workspaces", tn9.GOC / "ket-qua"


def test_ap_quyet_dinh_dem_muc_moi(tmp_path, monkeypatch):
    monkeypatch.setattr(tn9, "WS", tmp_path / "workspaces")
    monkeypatch.setattr(common, "KQ", tmp_path / "ket-qua")
    tn9.dung((1, 2), tn9.runner_de_xuat_gia, model="gia")
    from studio import store
    with tn9.dung_ws(tn9.thu_muc(2, "a")):
        store.add_items(tn9.BO, [{"id": "muc_moi", "kind": "luat", "name": "Mục mới", "definition": "",
                                  "certainty": "chac", "note": "", "source": {"file": "x", "line": None, "quote": "y"}}])
    with pytest.raises(SystemExit):
        tn9.ap_quyet_dinh((2,))  # lượt 1 chưa chốt
    tn9._nguoi_duyet_gia(tn9.thu_muc(1, "a"))
    kq = tn9.ap_quyet_dinh((2,))[2]
    assert kq["ma_chua_co"] == ["muc_moi"] and kq["tu_chot"] is None
    with tn9.dung_ws(tn9.thu_muc(2, "a")):
        doc = store.load(tn9.BO)
    sua = [i for i in doc["items"] if any(h["action"] == "sua" for h in i["history"])]
    assert sua and all(i["definition"].endswith("(đã sửa)") for i in sua)
    assert store.thong_ke_duyet(tn9.BO, doc)["so_the"] == 0  # quyết định áp lại không tính vào công duyệt


def test_kappa():
    assert tn9.cohen_kappa(["dung", "sai"], ["dung", "sai"]) == 1.0
    assert tn9.cohen_kappa([], []) is None


@pytest.fixture
def ws_tam(tmp_path, monkeypatch):
    monkeypatch.setattr(tn9, "WS", tmp_path / "workspaces")
    monkeypatch.setattr(common, "KQ", tmp_path / "ket-qua")
    return tmp_path


def _gan_co(ws, so_muc=2):
    """Gắn cờ mâu thuẫn mở cho vài mục của bản gốc, như bước rà mâu thuẫn thật."""
    from studio import store
    with tn9.dung_ws(ws):
        muc = [i for i in store.load(tn9.BO)["items"] if i["kind"] != "quan_he"][:so_muc]
        store.add_flags(tn9.BO, [{"item": i["id"], "note": "nơi khác nói khác", "by": "claude",
                                  "source": {"file": "quy-trinh-tiep-nhan.md", "line": 1, "quote": f"câu khác {n}"}}
                                 for n, i in enumerate(muc)])
    return [i["id"] for i in muc]


def test_c_tu_duyet_ca_muc_co_co_va_giu_noi_khac(ws_tam):
    tn9.dung((1,), tn9.runner_de_xuat_gia, model="gia")
    co = _gan_co(tn9.thu_muc(1, "goc"))
    kq = tn9.dung_lai_phai_sinh((1,), model="gia")[0]  # không gọi model: runner cấm gọi
    from studio import store
    for dk in ("c", "c-trich"):
        ws = tn9.thu_muc(dk=dk, k=1)
        with tn9.dung_ws(ws):
            doc = store.load(tn9.BO)
            v = store.versions(tn9.BO)[-1]
        assert all(i["status"] == "da_duyet" for i in doc["items"])
        assert all(f["status"] == "mo" for f in doc["flags"]) and len(doc["flags"]) == len(co)
        snap = json.loads((ws / tn9.BO / "versions" / "v1.json").read_text(encoding="utf-8"))
        assert {k for k, x in snap.items() if x.get("noi_khac")} == set(co)
        assert v["mau_thuan_mo"] == len(co) and kq[dk]["mau_thuan_mo"] == len(co)
    with tn9.dung_ws(tn9.thu_muc(1, "a")):
        assert all(i["status"] == "de_xuat" for i in store.load(tn9.BO)["items"])
    # tn9_dung.json gộp theo lượt, đọc lại số của lượt đã chốt.
    tn9.dung((1,), tn9.runner_de_xuat_gia, model="gia")
    d = json.loads((common.KQ / "tn9_dung.json").read_text(encoding="utf-8"))
    assert [x["luot"] for x in d["cac_luot"]] == [1] and d["cac_luot"][0]["c"]["mau_thuan_mo"] == len(co)


def test_dung_lai_phai_sinh_khong_xoa_a_da_duyet(ws_tam):
    from studio import store
    tn9.dung((1,), tn9.runner_de_xuat_gia, model="gia")
    with tn9.dung_ws(tn9.thu_muc(1, "a")):
        i = store.load(tn9.BO)["items"][0]
        store.decide(tn9.BO, i["id"], "dong_y", by="nguoi", giay=3.0)
    with pytest.raises(SystemExit):
        tn9.dung_lai_phai_sinh((1,))
    assert tn9.thu_muc(1, "c").exists()


def test_b_tim_bang_cau_hoi_goc(monkeypatch):
    import tn3_agent
    ghi = {}
    monkeypatch.setattr(tn3_agent, "chi_muc", lambda _p: {})
    monkeypatch.setattr(tn3_agent, "bm25", lambda hoi, cm=None: ghi.setdefault("tim", hoi) and [("x.md", "đoạn")])
    monkeypatch.setattr(tn3_agent, "goi_claude", lambda p, **_kw: ghi.setdefault("prompt", p))
    tn9._tra_loi_that("m", common.Ngansach(1.0))("b", 1, "Tờ khai bổ sung là gì?")
    assert ghi["tim"] == "Tờ khai bổ sung là gì?"
    assert ghi["prompt"].endswith("Tờ khai bổ sung là gì?" + tn9.DAN_NGUON)


def test_tra_loi_dung_khi_vuot_tran(monkeypatch):
    ns = common.Ngansach(1.0)
    ns.da_dung = 2.0
    with pytest.raises(RuntimeError):
        tn9._tra_loi_that("m", ns)("c", 1, "x")


def test_ap_quyet_dinh_khop_chat_va_de_muc_can_can_cu(ws_tam):
    from studio import store
    tn9.dung((1, 2), tn9.runner_de_xuat_gia, model="gia")
    with tn9.dung_ws(tn9.thu_muc(2, "a")):
        doc = store.load(tn9.BO)
        muc = [i for i in doc["items"] if i["kind"] != "quan_he"]
        doi_trich, co_co = muc[0]["id"], muc[1]["id"]
        muc[0]["source"]["quote"] = "Một câu khác hẳn, cùng mã với lượt 1."
        store._save(tn9.BO, doc)
    _gan_co(tn9.thu_muc(2, "a"), so_muc=2)  # muc[0], muc[1] có cờ ở lượt 2
    with tn9.dung_ws(tn9.thu_muc(2, "a")):  # bỏ cờ của muc[0] để chỉ còn lý do lệch câu trích
        doc = store.load(tn9.BO)
        doc["flags"] = [f for f in doc["flags"] if f["item"] != doi_trich]
        store._save(tn9.BO, doc)
    with tn9.dung_ws(tn9.thu_muc(1, "a")):  # người đồng ý mọi mục, không ghi chú
        for i in store.load(tn9.BO)["items"]:
            store.decide(tn9.BO, i["id"], "dong_y", by="nguoi", giay=2.0)
        store.freeze(tn9.BO, "x", "nguoi")
    kq = tn9.ap_quyet_dinh((2,))[2]
    assert set(kq["ma_chua_co"]) == {doi_trich, co_co} and kq["ap_dung"]["can_can_cu"] == 1
    with tn9.dung_ws(tn9.thu_muc(2, "a")):
        doc = store.load(tn9.BO)
    ap = [i for i in doc["items"] if i["status"] == "da_duyet"]
    assert ap and all("review_note" not in i for i in ap)  # không bịa ghi chú
    assert all(f["status"] == "mo" for f in doc["flags"])


def test_ap_quyet_dinh_khop_khac_ma_cung_trich():
    q = {"cu": {"action": "dong_y", "note": "", "kind": "luat", "file": "a.md", "trich": "câu một", "from": None,
                "to": None}}
    i = {"id": "moi", "kind": "luat", "source": {"file": "a.md", "quote": "Câu  một"}}
    assert tn9._tim_quyet_dinh(i, q) is q["cu"]
    assert tn9._tim_quyet_dinh(dict(i, kind="thuc_the"), q) is None
    assert tn9._tim_quyet_dinh(dict(i, source={"file": "b.md", "quote": "câu một"}), q) is None
    assert tn9._tim_quyet_dinh(dict(i, kind="quan_he"), dict(cu=dict(q["cu"], kind="quan_he"))) is None


def test_cham_lo_doi_k_va_khong_luu_khi_thieu_nhan(ws_tam):
    rows = [{"k": n, "tra_loi": "x", "dap_an_chuan": "y"} for n in range(3)]
    ra = tn9._cham_lo(rows, lambda _p: json.dumps({"ket_qua": [{"k": 0, "nhan": "dung"}, {"k": 25, "nhan": "sai"}]}))
    assert set(ra) == {0}
    common.ghi_ket_qua("tn9_tra_loi_luot1_b", {"meta": {"model": "sonnet"}, "tra_loi": [
        {"id": "c01", "tra_loi": "a"}, {"id": "c02", "tra_loi": "b"}]})
    cau = tn9.nap_cau_hoi()
    thieu = lambda _p: json.dumps({"ket_qua": [{"k": 0, "nhan": "dung"}]})  # noqa: E731
    assert tn9.cham((1,), ("b",), cau, thieu, model_cham="opus") == []
    assert not common.da_co("tn9_cham_luot1_b")


def test_model_cham_phai_khac_model_tra_loi():
    assert tn9.cung_model("sonnet", "claude-sonnet-4-5") and not tn9.cung_model("sonnet", "claude-opus-4-5")
    for tra_loi, cham in (("mac-dinh-cli", "opus"), ("", "opus"), ("sonnet", "claude-sonnet-4-5")):
        with pytest.raises(SystemExit):
            tn9.kiem_model_cham(tra_loi, cham)
    tn9.kiem_model_cham("sonnet", "opus")


def test_ma_muc_dan():
    nguon = {"to_khai": "a.md", "to_khai_bo_sung": "b.md"}
    assert tn9.ma_muc_dan("Xem (to_khai_bo_sung).", nguon) == {"to_khai_bo_sung": "b.md"}


def test_mau_cham_tay_che_dieu_kien(tmp_path):
    tn9.chay_kho(tmp_path, so_cau=3)
    mau = json.loads((tmp_path / "ket-qua" / "tn9_mau_cham_tay.json").read_text(encoding="utf-8"))["mau"]
    assert all("dk" not in m and "luot" not in m for m in mau)
    assert (tmp_path / "ket-qua" / "tn9_mau_cham_tay_khoa.json").exists()
