"""Đo công duyệt: thời gian kèm quyết định, thống kê công duyệt, đoạn bằng chứng theo quyền."""
from __future__ import annotations

import math

import pytest
from fastapi.testclient import TestClient

from studio import auth, sources, store, tai_khoan
from studio.app import app

SAME = {"sec-fetch-site": "same-origin"}
URL = "https://studio.example.com"
MK = "mat-khau-du-dai-12"
KHOA_BI_MAT = "k" * 40
NGOAI = {"origin": URL}


def _them_muc(domain: str, iid: str, *, certainty: str = "chac", source: dict | None = None) -> None:
    store.add_items(domain, [{
        "id": iid,
        "kind": "thuc_the",
        "name": f"Mục {iid}",
        "definition": f"Định nghĩa {iid}.",
        "certainty": certainty,
        "source": source or {"file": "a.md", "line": 1, "quote": f"Câu trích cho mục {iid}."},
    }])


def test_giay_ghi_khi_thanh_cong():
    store.create("cong-duyet", "Công duyệt")
    _them_muc("cong-duyet", "m1")
    it = store.decide("cong-duyet", "m1", "dong_y", by="an", giay=12.5)
    cuoi = it["history"][-1]
    assert cuoi["giay"] == pytest.approx(12.5)
    assert "kep" not in cuoi


def test_giay_khong_ghi_khi_thieu_can_cu():
    store.create("cong-duyet", "Công duyệt")
    _them_muc("cong-duyet", "m1", certainty="mau_thuan")
    with pytest.raises(ValueError, match="căn cứ"):
        store.decide("cong-duyet", "m1", "dong_y", by="an", giay=15.0)
    doc = store.load("cong-duyet")
    hist = doc["items"][0]["history"]
    assert len(hist) == 1 and hist[0]["action"] == "de_xuat"
    assert store.thong_ke_duyet("cong-duyet")["so_the"] == 0

    # Gửi lại kèm căn cứ thì mới ghi thời gian của lần thành công
    it = store.decide("cong-duyet", "m1", "dong_y", by="an", note="Theo NĐ 126", giay=22.0)
    assert it["history"][-1]["giay"] == pytest.approx(22.0)
    tk = store.thong_ke_duyet("cong-duyet")
    assert tk["so_the"] == 1
    assert tk["giay_tb"] == pytest.approx(22.0)


@pytest.mark.parametrize("xau", [0, -1, -0.5, float("nan"), float("inf"), float("-inf")])
def test_giay_xau_bo_qua(xau):
    store.create("cong-duyet", "Công duyệt")
    _them_muc("cong-duyet", "m1")
    it = store.decide("cong-duyet", "m1", "dong_y", by="an", giay=xau)
    cuoi = it["history"][-1]
    assert "giay" not in cuoi
    assert "kep" not in cuoi
    assert store.thong_ke_duyet("cong-duyet")["so_the"] == 0


def test_giay_kep():
    store.create("cong-duyet", "Công duyệt")
    _them_muc("cong-duyet", "m1")
    it = store.decide("cong-duyet", "m1", "dong_y", by="an", giay=5000.0)
    cuoi = it["history"][-1]
    assert cuoi["giay"] == store.XEM_TOI_DA_GIAY == 3600
    assert cuoi["kep"] is True


def test_duyet_tat_ca_khong_ghi_giay():
    store.create("cong-duyet", "Công duyệt")
    _them_muc("cong-duyet", "m1")
    _them_muc("cong-duyet", "m2")
    store.duyet_tat_ca("cong-duyet", ["m1", "m2"], by="an")
    for it in store.load("cong-duyet")["items"]:
        assert "giay" not in it["history"][-1]
    assert store.thong_ke_duyet("cong-duyet")["so_the"] == 0


def test_thong_ke():
    store.create("cong-duyet", "Công duyệt")
    for iid in ("m1", "m2", "m3", "m4"):
        _them_muc("cong-duyet", iid)
    store.decide("cong-duyet", "m1", "dong_y", by="an", giay=10.0)
    store.decide("cong-duyet", "m2", "dong_y", by="an", giay=20.0)
    store.decide("cong-duyet", "m3", "sua", by="binh", changes={"definition": "Đã sửa."}, giay=30.0)
    # Quyết định không có giay không làm lệch thống kê
    store.decide("cong-duyet", "m4", "bo", by="binh")

    tk = store.thong_ke_duyet("cong-duyet")
    assert tk["so_the"] == 3
    assert tk["giay_tb"] == pytest.approx(20.0)
    assert tk["giay_trung_vi"] == pytest.approx(20.0)
    assert tk["ti_le"]["dong_y"] == pytest.approx(2 / 3)
    assert tk["ti_le"]["sua"] == pytest.approx(1 / 3)
    assert tk["ti_le"]["bo"] == pytest.approx(0.0)
    assert set(tk["theo_nguoi"]) == {"an", "binh"}
    assert tk["theo_nguoi"]["an"]["so_the"] == 2
    assert tk["theo_nguoi"]["an"]["giay_tb"] == pytest.approx(15.0)
    assert tk["theo_nguoi"]["binh"]["so_the"] == 1
    assert tk["theo_nguoi"]["binh"]["ti_le"]["sua"] == pytest.approx(1.0)


def test_api_decide_va_thong_ke_local():
    store.create("cong-duyet", "Công duyệt")
    _them_muc("cong-duyet", "m1")
    _them_muc("cong-duyet", "m2")
    with TestClient(app, base_url="http://127.0.0.1:8030") as c:
        r1 = c.post("/api/cong-duyet/decide", json={"item_id": "m1", "action": "dong_y", "giay": 12.0}, headers=SAME)
        assert r1.status_code == 200
        assert r1.json()["item"]["history"][-1]["giay"] == pytest.approx(12.0)

        # Gửi NaN qua JSON thô vẫn không lỗi và bị bỏ qua
        r2 = c.post(
            "/api/cong-duyet/decide",
            content=b'{"item_id": "m2", "action": "bo", "giay": NaN}',
            headers={**SAME, "content-type": "application/json"},
        )
        assert r2.status_code == 200
        assert "giay" not in r2.json()["item"]["history"][-1]

        tk = c.get("/api/cong-duyet/thong-ke-duyet")
        assert tk.status_code == 200
        assert tk.json()["so_the"] == 1
        assert tk.json()["giay_tb"] == pytest.approx(12.0)


def test_bang_chung_chi_cho_duyet(monkeypatch):
    monkeypatch.setenv("ONTO_MODE", "server")
    monkeypatch.setenv("ONTO_SECRET_KEY", KHOA_BI_MAT)
    monkeypatch.setenv("ONTO_PUBLIC_URL", URL + "/")
    monkeypatch.setenv("ONTO_MODEL_PROVIDER", "anthropic")
    tai_khoan.them("quan-tri", MK, "quan_tri")
    tai_khoan.them("duyet1", MK, "duyet")
    tai_khoan.them("xem1", MK, "xem")

    store.create("bo-bc", "Bộ bằng chứng")
    noi_dung = "\n".join([f"Dòng số {i} của tài liệu quy định." for i in range(1, 11)]) + "\n"
    sources.add("bo-bc", "quy-dinh.md", noi_dung.encode("utf-8"))
    sha = sources.ghim("bo-bc", "quy-dinh.md")
    _them_muc("bo-bc", "m1", source={
        "file": "quy-dinh.md",
        "line": 5,
        "quote": "Dòng số 5 của tài liệu quy định.",
        "sha256": sha,
    })
    # Mục cũ không có sha256 vẫn đọc bình thường
    _them_muc("bo-bc", "m_cu", source={
        "file": "cu.md",
        "line": 1,
        "quote": "Câu trích cũ không có mã băm.",
    })

    def _hdr(ten: str) -> dict:
        v = auth.tao_cookie(tai_khoan.lay(ten))
        return {**NGOAI, "cookie": f"{auth.COOKIE}={v}"}

    with TestClient(app, base_url=URL) as c:
        # Người chỉ có quyền xem: không có bang_chung
        r_xem = c.get("/api/bo-bc", headers=_hdr("xem1"))
        assert r_xem.status_code == 200
        for it in r_xem.json()["items"]:
            assert "bang_chung" not in it

        # Người có quyền duyệt: có bang_chung ±2 dòng (dòng 3..7) cho m1, không lỗi ở m_cu
        r_duyet = c.get("/api/bo-bc", headers=_hdr("duyet1"))
        assert r_duyet.status_code == 200
        items = {i["id"]: i for i in r_duyet.json()["items"]}
        bc = items["m1"]["bang_chung"]
        assert bc["tu_dong"] == 3 and bc["den_dong"] == 7
        assert "Dòng số 3" in bc["doan"]
        assert "Dòng số 5 của tài liệu quy định." in bc["doan"]
        assert "Dòng số 7" in bc["doan"]
        assert "Dòng số 2" not in bc["doan"]
        assert "Dòng số 8" not in bc["doan"]
        assert items["m_cu"].get("bang_chung") is None

        # Route thong-ke-duyet mở cho quyền xem
        assert c.get("/api/bo-bc/thong-ke-duyet", headers=_hdr("xem1")).status_code == 200
