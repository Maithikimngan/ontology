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
    assert all(c["soan_boi"] == "claude" and c["duyet_boi"] is None for c in ds)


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
