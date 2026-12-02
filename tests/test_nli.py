import time

import pytest
from fastapi.testclient import TestClient

from studio import jobs, nli, store
from studio.app import app

SAME = {"sec-fetch-site": "same-origin"}


def _items():
    return [
        {"id": "ho", "kind": "thuc_the", "name": "Hộ kinh doanh", "definition": "Khách của Sao Mai", "certainty": "chac",
         "note": "", "source": {"file": "a.md", "line": 1, "quote": "Hộ kinh doanh là khách của Sao Mai"}},
        {"id": "han", "kind": "quy_dinh", "name": "Hạn gửi hoá đơn", "definition": "Ngày 20 tháng sau",
         "certainty": "chac", "note": "", "source": {"file": "a.md", "line": 2, "quote": "Chậm nhất ngày 10 tháng sau"}},
        {"id": "ho_gui_han", "kind": "quan_he", "name": "Hộ theo hạn", "definition": "Hộ phải gửi theo hạn",
         "certainty": "chac", "note": "", "from": "ho", "to": "han",
         "source": {"file": "a.md", "line": 2, "quote": "Chủ hộ gửi hoá đơn chậm nhất ngày 10"}},
    ]


def _gia(ghi_lai=None):
    """Mô hình giả: giả thuyết có '20' thì mâu thuẫn, còn lại kéo theo."""
    def mo_hinh(cap):
        if ghi_lai is not None:
            ghi_lai.extend(cap)
        return [{"nhan": "mau_thuan" if "20" in gt else "keo_theo", "diem": 0.9} for _, gt in cap]
    return mo_hinh


@pytest.fixture
def bo():
    store.create("thu", "Thử")
    store.add_items("thu", _items())
    return "thu"


def _muc(bo, ma):
    return next(i for i in store.load(bo)["items"] if i["id"] == ma)


def test_gan_nli_mo_hinh_gia(bo):
    kq = nli.gan_nli(bo, mo_hinh=_gia())
    assert kq == {"da_gan": 3, "mau_thuan": 1, "trung_lap": 0}
    han = _muc(bo, "han")
    assert han["nli"]["nhan"] == "mau_thuan" and han["nli"]["mo_hinh"] == nli.MO_HINH
    assert han["status"] == "de_xuat"
    # Chỉ là nhãn: duyệt không cần căn cứ, không đổi độ chắc.
    store.decide(bo, "han", "dong_y", by="po")
    assert _muc(bo, "han")["status"] == "da_duyet"
    # Chạy lại không gắn lại mục đã có nhãn.
    assert nli.gan_nli(bo, mo_hinh=_gia())["da_gan"] == 0


def test_gia_thuyet_quan_he_dung_ten(bo):
    cap = []
    nli.gan_nli(bo, ids=["ho_gui_han"], mo_hinh=_gia(cap))
    assert len(cap) == 1
    tien_de, gt = cap[0]
    assert tien_de == "Chủ hộ gửi hoá đơn chậm nhất ngày 10"
    assert "Hộ kinh doanh" in gt and "Hạn gửi hoá đơn" in gt and "ho_gui_han" not in gt and " ho " not in f" {gt} "


def test_set_nli_bo_qua_khi_da_sua(bo):
    """Mục bị sửa trong lúc NLI chạy: nhãn là về chữ cũ, không ghi."""
    theo_ma = {i["id"]: i for i in store.load(bo)["items"]}
    cu_ho, cu_qh = nli.chu(theo_ma["ho"], theo_ma), nli.chu(theo_ma["ho_gui_han"], theo_ma)
    store.decide(bo, "ho", "sua", by="po", changes={"name": "Hộ cá thể"})
    store.decide(bo, "ho", "mo_lai", by="po")
    kq = {"nhan": "keo_theo", "diem": 0.8, "mo_hinh": "m"}
    da_ghi = store.set_nli(bo, {"ho": dict(kq, chu=cu_ho), "ho_gui_han": dict(kq, chu=cu_qh)}, nli.chu)
    assert da_ghi == [] and "nli" not in _muc(bo, "ho")  # quan hệ cũng cũ: tên đầu "ho" đã đổi


def test_doi_ten_dau_xoa_nli_quan_he(bo):
    nli.gan_nli(bo, mo_hinh=_gia())
    assert "nli" in _muc(bo, "ho_gui_han")
    store.decide(bo, "ho", "sua", by="po", changes={"name": "Hộ cá thể"})
    assert "nli" not in _muc(bo, "ho_gui_han")
    assert "nli" in _muc(bo, "han")


def test_sua_xoa_nli(bo):
    nli.gan_nli(bo, mo_hinh=_gia())
    store.decide(bo, "han", "sua", by="po", changes={"definition": "Ngày 10 tháng sau"})
    assert "nli" not in _muc(bo, "han")


def test_du_lieu_cu_khong_nli(bo):
    store.duyet_tat_ca(bo, ["ho", "han", "ho_gui_han"], by="po")
    assert store.summary(bo)
    assert store.export_yaml(bo)
    assert store.freeze(bo, "v1", "po")["version"] == 1


def test_bo_qua_tai_lieu_cau_truc(bo):
    store.add_items(bo, [{"id": "ma_hkd", "kind": "thuoc_tinh", "name": "Mã hộ", "definition": "Khoá chính",
                          "certainty": "chac", "note": "",
                          "source": {"file": "he-thong.sql.cau-truc", "line": 3, "quote": "CỘT tbl_HKD.MaHKD: INT, khoá chính"}}])
    nli.gan_nli(bo, mo_hinh=_gia())
    assert "nli" not in _muc(bo, "ma_hkd")
    assert "nli" in _muc(bo, "ho")


def test_phan_loai_rong():
    assert nli.phan_loai([], mo_hinh=_gia()) == []


def test_api_nli_chua_cai(bo, monkeypatch):
    monkeypatch.setattr(nli, "san_sang", lambda: False)
    c = TestClient(app, base_url="http://127.0.0.1:8030")
    assert c.get("/api/thu").json()["nli_san_sang"] is False
    r = c.post("/api/thu/nli", json={}, headers=SAME)
    assert r.status_code == 400 and "uv sync --extra nli" in r.json()["detail"]


def test_api_nli_bo_rong(monkeypatch):
    monkeypatch.setattr(nli, "san_sang", lambda: True)
    store.create("rong", "Rỗng")
    c = TestClient(app, base_url="http://127.0.0.1:8030")
    assert c.post("/api/rong/nli", json={}, headers=SAME).status_code == 400
    assert jobs.status("rong")["state"] == "chua_chay"


def test_api_nli_409_khi_dang_chay(bo, monkeypatch):
    monkeypatch.setattr(nli, "san_sang", lambda: True)
    monkeypatch.setitem(jobs._STATE, "thu", {"state": "dang_chay", "started_at": "x", "message": "", "by": "po"})
    c = TestClient(app, base_url="http://127.0.0.1:8030")
    assert c.post("/api/thu/nli", json={}, headers=SAME).status_code == 409


def test_api_nli_chay_nen(bo, monkeypatch):
    monkeypatch.setattr(nli, "san_sang", lambda: True)
    monkeypatch.setattr(nli, "_mo_hinh_mac_dinh", lambda: _gia())
    c = TestClient(app, base_url="http://127.0.0.1:8030")
    assert c.post("/api/thu/nli", json={}, headers=SAME).status_code == 200
    for _ in range(100):
        if jobs.status("thu")["state"] != "dang_chay":
            break
        time.sleep(0.05)
    st = jobs.status("thu")
    assert st["state"] == "xong", st
    assert st["result"]["nli"]["da_gan"] == 3
    assert _muc("thu", "han")["nli"]["nhan"] == "mau_thuan"
