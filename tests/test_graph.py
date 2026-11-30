import json

import pytest
from fastapi.testclient import TestClient

from studio import graph, store
from studio.app import app


def _item(id: str, kind: str, name: str, **kw) -> dict:
    return {
        "id": id,
        "kind": kind,
        "name": name,
        "definition": kw.pop("definition", ""),
        "certainty": "chac",
        "note": kw.pop("note", ""),
        "source": {"file": "a.md", "line": 1, "quote": "q"},
        **kw,
    }


@pytest.fixture
def bo():
    store.create("thue", "Thuế hộ")
    store.add_items("thue", [
        _item("ho_so", "thuc_the", "Hồ sơ", definition="Tập tài liệu."),
        _item("ho", "thuc_the", "Hộ kinh doanh"),
        _item("ma_ho_so", "thuoc_tinh", "Mã hồ sơ", note="Thuộc Hồ sơ."),
        _item("mo_coi", "thuoc_tinh", "Mồ côi", note="Thuộc Kho."),
        _item("ho_so_cua_ho", "quan_he", "Của hộ", **{"from": "ho_so", "to": "ho"}),
        _item("khong_nop", "luat", "Không tự nộp"),
        _item("to_khai", "thuc_the", "Tờ khai"),
    ])
    for i in ("ho_so", "ho", "ma_ho_so", "mo_coi", "ho_so_cua_ho", "khong_nop"):
        store.decide("thue", i, "dong_y", by="t")
    return "thue"


def test_hien_tai_chi_da_duyet(bo):
    d = graph.du_lieu(bo)
    assert d["bo"] == bo
    assert d["phien_ban"] is None
    nut_ma = {n["ma"]: n for n in d["nut"]}
    assert set(nut_ma) == {"ho_so", "ho"}
    assert [a["ma"] for a in nut_ma["ho_so"]["thuoc_tinh"]] == ["ma_ho_so"]
    assert [a["ma"] for a in d["thuoc_tinh_le"]] == ["mo_coi"]
    assert [c["ma"] for c in d["canh"]] == ["ho_so_cua_ho"]
    assert d["khac"] == {"trang_thai": 0, "luat": 1, "quy_dinh": 0}


def test_hien_tai_co_chua_duyet(bo):
    store.add_items(bo, [_item("bi_bo", "thuc_the", "Bị bỏ")])
    store.decide(bo, "bi_bo", "bo", by="t")

    d = graph.du_lieu(bo, chua_duyet=True)
    nut_ma = {n["ma"]: n for n in d["nut"]}
    assert set(nut_ma) == {"ho_so", "ho", "to_khai"}
    assert nut_ma["to_khai"]["trang_thai"] == "de_xuat"
    assert "bi_bo" not in nut_ma


def test_ban_chot(bo):
    store.freeze(bo, "v1", by="t")
    store.decide(bo, "to_khai", "dong_y", by="t")

    d = graph.du_lieu(bo, 1)
    assert d["phien_ban"] == 1
    assert {n["ma"] for n in d["nut"]} == {"ho_so", "ho"}
    assert all(n["trang_thai"] == "da_duyet" for n in d["nut"])

    for bad in (True, False, 0, -1, 99):
        with pytest.raises(ValueError, match="Không có phiên bản"):
            graph.du_lieu(bo, bad)


def test_ban_cu_thieu_note():
    store.create("cu", "Bản cũ")
    store.add_items("cu", [_item("ho_so", "thuc_the", "Hồ sơ")])
    store.decide("cu", "ho_so", "dong_y", by="t")
    store.freeze("cu", "v1", by="t")

    # Ghi đè v1.json như bản chốt cũ không có trường note
    vd = store._vdir("cu")
    snap = {
        "ho_so": {"kind": "thuc_the", "name": "Hồ sơ", "definition": ""},
        "ma_hs": {"kind": "thuoc_tinh", "name": "Mã hồ sơ", "definition": ""},
    }
    (vd / "v1.json").write_text(json.dumps(snap, ensure_ascii=False), encoding="utf-8")

    d = graph.du_lieu("cu", 1)
    assert [n["ma"] for n in d["nut"]] == ["ho_so"]
    assert d["thuoc_tinh_le"] == [{"ma": "ma_hs", "ten": "Mã hồ sơ", "note": ""}]


def test_trung_ten_khong_gan_bua():
    store.create("trung", "Trùng")
    store.add_items("trung", [
        _item("kho_1", "thuc_the", "Kho"),
        _item("kho_2", "thuc_the", "Kho"),
        _item("ten_kho", "thuoc_tinh", "Tên kho", note="Thuộc Kho."),
    ])
    for i in ("kho_1", "kho_2", "ten_kho"):
        store.decide("trung", i, "dong_y", by="t")

    d = graph.du_lieu("trung")
    assert all(n["thuoc_tinh"] == [] for n in d["nut"])
    assert [a["ma"] for a in d["thuoc_tinh_le"]] == ["ten_kho"]


def test_ten_ngan_khop_dau_tu():
    store.create("ngan", "Ngắn")
    store.add_items("ngan", [
        _item("ho_so_thue", "thuc_the", "Hồ sơ thuế"),
        _item("ho", "thuc_the", "Hộ kinh doanh (khách)"),
        _item("ma_hs", "thuoc_tinh", "Mã hồ sơ", note="Thuộc Hồ sơ."),
    ])
    for i in ("ho_so_thue", "ho", "ma_hs"):
        store.decide("ngan", i, "dong_y", by="t")

    d = graph.du_lieu("ngan")
    nut_ma = {n["ma"]: n for n in d["nut"]}
    assert [a["ma"] for a in nut_ma["ho_so_thue"]["thuoc_tinh"]] == ["ma_hs"]
    assert d["thuoc_tinh_le"] == []

    store.add_items("ngan", [_item("ho_so_goc", "thuc_the", "Hồ sơ gốc")])
    store.decide("ngan", "ho_so_goc", "dong_y", by="t")

    d2 = graph.du_lieu("ngan")
    assert all(n["thuoc_tinh"] == [] for n in d2["nut"])
    assert [a["ma"] for a in d2["thuoc_tinh_le"]] == ["ma_hs"]


def test_quan_he_mot_dau_chua_duyet(bo):
    store.add_items(bo, [
        _item("ho_so_to_khai", "quan_he", "Có tờ khai", **{"from": "ho_so", "to": "to_khai"}),
    ])
    store.decide(bo, "ho_so_to_khai", "dong_y", by="t")

    d1 = graph.du_lieu(bo, chua_duyet=False)
    assert [c["ma"] for c in d1["canh"]] == ["ho_so_cua_ho"]
    assert d1["quan_he_le"] == [{"ma": "ho_so_to_khai", "ten": "Có tờ khai"}]

    d2 = graph.du_lieu(bo, chua_duyet=True)
    assert {c["ma"] for c in d2["canh"]} == {"ho_so_cua_ho", "ho_so_to_khai"}
    assert d2["quan_he_le"] == []


def test_khong_co_thuc_the():
    store.create("luat-only", "Chỉ luật")
    store.add_items("luat-only", [_item("l1", "luat", "Luật 1")])
    store.decide("luat-only", "l1", "dong_y", by="t")

    d = graph.du_lieu("luat-only")
    assert d["nut"] == []
    assert d["canh"] == []
    assert d["khac"]["luat"] == 1


def test_api_graph(bo):
    c = TestClient(app, base_url="http://127.0.0.1:8030")
    r = c.get(f"/api/{bo}/graph")
    assert r.status_code == 200
    assert {n["ma"] for n in r.json()["nut"]} == {"ho_so", "ho"}

    r_miss = c.get(f"/api/{bo}/graph?version=99")
    assert r_miss.status_code == 400
    assert r_miss.json()["detail"] == "Không có phiên bản 99."

    for bad in ("abc", "0", "-1"):
        r_bad = c.get(f"/api/{bo}/graph?version={bad}")
        assert r_bad.status_code == 400
        assert r_bad.json()["detail"] == "Phiên bản phải là số nguyên dương."

    evil = TestClient(app, base_url="http://evil.example.com")
    assert evil.get(f"/api/{bo}/graph").status_code == 403
