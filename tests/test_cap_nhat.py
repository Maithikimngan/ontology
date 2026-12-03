import json
import time

import pytest
from fastapi.testclient import TestClient

from studio import extract, jobs, sources, store
from studio.app import app

SAME = {"sec-fetch-site": "same-origin"}

DONG = [f"Dòng số {k} của tài liệu quy trình mẫu." for k in range(1, 21)]
DONG[2] = "Chủ hộ gửi hoá đơn chậm nhất ngày 10 của tháng sau."
DONG[9] = "Nhân viên kiểm tra hồ sơ trong hai ngày làm việc."


def _van_ban(dong):
    return "\n".join(dong) + "\n"


def _runner(items=None, ghi=None):
    """Runner giả: ghi lại prompt, trả các mục cho sẵn."""
    def chay(prompt):
        if ghi is not None:
            ghi.append(prompt)
        return json.dumps({"items": items or []}, ensure_ascii=False)
    return chay


@pytest.fixture
def bo():
    store.create("thu", "Thử")
    sources.add("thu", "qt.md", _van_ban(DONG).encode())
    items = [
        {"id": "han_hoa_don", "kind": "quy_dinh", "name": "Hạn gửi hoá đơn", "definition": "Ngày 10 tháng sau",
         "file": "qt.md", "quote": "Chủ hộ gửi hoá đơn chậm nhất ngày 10 của tháng sau.", "certainty": "chac"},
        {"id": "kiem_tra", "kind": "luat", "name": "Kiểm tra hồ sơ", "definition": "Trong hai ngày",
         "file": "qt.md", "quote": "Nhân viên kiểm tra hồ sơ trong hai ngày làm việc.", "certainty": "chac"},
    ]
    extract.propose("thu", ["qt.md"], runner=_runner(items))
    store.duyet_tat_ca("thu", ["han_hoa_don", "kiem_tra"], by="po")
    return "thu"


def _muc(bo, ma):
    return next(i for i in store.load(bo)["items"] if i["id"] == ma)


def _tai_lai(bo, dong):
    sources.add(bo, "qt.md", _van_ban(dong).encode())


def test_vung_doi_sua_mot_dong():
    cu = [f"d{k}" for k in range(1, 21)]
    moi = list(cu)
    moi[5] = "khác"
    assert extract.vung_doi("\n".join(cu), "\n".join(moi), le=2) == [(4, 9)]
    moi[7] = "khác nữa"
    assert extract.vung_doi("\n".join(cu), "\n".join(moi), le=2) == [(4, 11)]
    assert extract.vung_doi("\n".join(cu), "\n".join(cu), le=2) == []


def test_vung_doi_chen_va_xoa():
    cu = [f"d{k}" for k in range(1, 11)]
    chen = cu[:3] + ["mới 1", "mới 2"] + cu[3:]
    assert extract.vung_doi("\n".join(cu), "\n".join(chen), le=1) == [(3, 7)]
    xoa = cu[:4] + cu[6:]
    assert extract.vung_doi("\n".join(cu), "\n".join(xoa), le=1) == [(4, 6)]


def test_cap_nhat_mo_lai_muc_mat_trich(bo):
    dong = list(DONG)
    dong[2] = "Chủ hộ gửi hoá đơn chậm nhất ngày 15 của tháng sau."
    _tai_lai(bo, dong)
    kq = extract.cap_nhat(bo, "qt.md", runner=_runner())
    assert kq["muc_mat_trich"] == 1 and kq["muc_doi_dong"] == 0
    m = _muc(bo, "han_hoa_don")
    assert m["status"] == "de_xuat"
    assert m["history"][-1]["action"] == "mo_lai" and m["history"][-1]["by"] == "cap-nhat"
    co = store.co_mo(store.load(bo), "han_hoa_don")
    assert len(co) == 1 and co[0]["loai"] == "tai_lieu_doi"
    with pytest.raises(ValueError):
        store.decide(bo, "han_hoa_don", "dong_y", by="po")
    store.decide(bo, "han_hoa_don", "dong_y", by="po", note="Đã hỏi lại kế toán")
    assert _muc(bo, "kiem_tra")["status"] == "da_duyet"  # mục không đổi giữ nguyên


def test_cap_nhat_hai_lan_khong_trung(bo):
    dong = list(DONG)
    dong[2] = "Chủ hộ gửi hoá đơn chậm nhất ngày 15 của tháng sau."
    _tai_lai(bo, dong)
    extract.cap_nhat(bo, "qt.md", runner=_runner())
    kq = extract.cap_nhat(bo, "qt.md", runner=_runner())
    assert kq["flags"] == 0
    assert len([f for f in store.load(bo)["flags"] if f["item"] == "han_hoa_don"]) == 1
    assert sum(1 for h in _muc(bo, "han_hoa_don")["history"] if h["action"] == "mo_lai") == 1


def test_cap_nhat_doi_dong(bo):
    _tai_lai(bo, ["Mở đầu 1.", "Mở đầu 2.", "Mở đầu 3."] + DONG)
    kq = extract.cap_nhat(bo, "qt.md", runner=_runner())
    assert kq["muc_doi_dong"] == 2 and kq["muc_mat_trich"] == 0
    m = _muc(bo, "han_hoa_don")
    assert m["source"]["line"] == 6 and m["status"] == "da_duyet"
    assert m["source"]["sha256"] == sources.ma_bam_hien_tai(bo, "qt.md")
    assert not store.co_mo(store.load(bo), "han_hoa_don")
    assert extract.kiem_lai(bo) == []


def test_cap_nhat_chi_gui_vung_doi(bo):
    dong = list(DONG)
    dong[15] = "Từ tháng 7, hồ sơ nộp qua cổng điện tử."
    _tai_lai(bo, dong)
    ghi = []
    kq = extract.cap_nhat(bo, "qt.md", runner=_runner(ghi=ghi))
    assert kq["vung"] == 1 and len(ghi) == 1
    assert "cổng điện tử" in ghi[0]
    assert "Dòng số 1 của" not in ghi[0] and "kiểm tra hồ sơ trong hai ngày" not in ghi[0]


def test_cap_nhat_thay_muc_cung_ma(bo):
    dong = list(DONG)
    dong[2] = "Chủ hộ gửi hoá đơn chậm nhất ngày 15 của tháng sau."
    _tai_lai(bo, dong)
    ghi = []
    moi = [{"id": "han_hoa_don", "kind": "quy_dinh", "name": "Hạn gửi hoá đơn", "definition": "Ngày 15 tháng sau",
            "file": "qt.md", "quote": "Chủ hộ gửi hoá đơn chậm nhất ngày 15 của tháng sau.", "certainty": "chac"}]
    kq = extract.cap_nhat(bo, "qt.md", runner=_runner(moi, ghi))
    assert kq["thay"] == 1 and kq["added"] == 0
    assert "cần đề xuất lại" in ghi[0].lower() and "han_hoa_don" in ghi[0]
    m = _muc(bo, "han_hoa_don")
    assert m["definition"] == "Ngày 15 tháng sau" and m["status"] == "de_xuat"
    assert m["source"]["quote"].endswith("ngày 15 của tháng sau.")
    assert m["history"][-1]["action"] == "de_xuat_lai"
    # Câu trích mới có trong tài liệu: cờ "câu trích không còn" đã xử lý, duyệt lại không cần căn cứ.
    assert not store.co_mo(store.load(bo), "han_hoa_don")
    store.decide(bo, "han_hoa_don", "dong_y", by="po")


def test_add_items_thay_the_khong_dung_muc_da_duyet(bo):
    moi = dict(_muc(bo, "kiem_tra"), definition="Bị ghi đè")
    res = store.add_items(bo, [moi], thay_the={"kiem_tra"})
    assert res["thay"] == 0 and _muc(bo, "kiem_tra")["definition"] == "Trong hai ngày"


def test_cap_nhat_tai_lieu_xoa(bo):
    sources.remove(bo, "qt.md")
    kq = extract.cap_nhat(bo, "qt.md", runner=_runner(ghi=(ghi := [])))
    assert ghi == [] and kq["muc_mat_trich"] == 2
    for ma in ("han_hoa_don", "kiem_tra"):
        assert _muc(bo, ma)["status"] == "de_xuat"
        (co,) = store.co_mo(store.load(bo), ma)
        assert co["note"] == "Tài liệu đã xoá." and co["source"]["sha256"] is None


def test_co_tai_lieu_doi_khong_ke_thua(bo):
    """Mục khác trích cùng câu không nhận cờ kế thừa từ cờ "tài liệu đổi"."""
    store.add_items(bo, [dict(_muc(bo, "han_hoa_don"), id="han_ban_sao", name="Bản sao")])
    dong = list(DONG)
    dong[2] = "Chủ hộ gửi hoá đơn chậm nhất ngày 15 của tháng sau."
    _tai_lai(bo, dong)
    extract.cap_nhat(bo, "qt.md", runner=_runner())
    assert not any(f.get("ke_thua") for f in store.load(bo)["flags"])
    assert extract._co_ke_thua(store.load(bo)) == []


def test_freeze_co_tai_lieu_doi(bo):
    dong = list(DONG)
    dong[2] = "Chủ hộ gửi hoá đơn chậm nhất ngày 15 của tháng sau."
    _tai_lai(bo, dong)
    extract.cap_nhat(bo, "qt.md", runner=_runner())
    store.decide(bo, "han_hoa_don", "dong_y", by="po", note="Giữ ngày 10 theo hợp đồng cũ")
    store.add_flags(bo, [{"item": "kiem_tra", "loai": "tai_lieu_doi", "note": "x", "by": "cap-nhat",
                          "source": {"file": "qt.md", "line": None, "quote": "q", "sha256": None}}])
    v = store.freeze(bo, "v1", "po")
    assert v["version"] == 1
    snap = json.loads((store._vdir(bo) / "v1.json").read_text(encoding="utf-8"))
    assert snap["kiem_tra"]["noi_khac"][0]["line"] is None


def test_cap_nhat_khong_co_muc():
    store.create("rong", "Rỗng")
    sources.add("rong", "a.md", b"Noi dung du dai cho mot dong.\n")
    with pytest.raises(ValueError):
        extract.cap_nhat("rong", "a.md", runner=_runner())


def test_co_cu_khong_loai(bo):
    """Cờ kiểu cũ (không có 'loai') vẫn gộp trùng theo câu trích như trước."""
    co = {"item": "kiem_tra", "note": "khác", "by": "may",
          "source": {"file": "qt.md", "line": 3, "quote": "Chủ hộ gửi hoá đơn chậm nhất ngày 10", "sha256": None}}
    assert store.add_flags(bo, [co])["added"] == 1
    assert store.add_flags(bo, [dict(co)])["added"] == 0


def test_cap_nhat_409(bo, monkeypatch):
    monkeypatch.setitem(jobs._STATE, "thu", {"state": "dang_chay", "started_at": "x", "message": "", "by": "po"})
    c = TestClient(app, base_url="http://127.0.0.1:8030")
    assert c.post("/api/thu/sources/qt.md/cap-nhat", json={}, headers=SAME).status_code == 409


def test_api_cap_nhat_chay_nen(bo, monkeypatch):
    dong = list(DONG)
    dong[2] = "Chủ hộ gửi hoá đơn chậm nhất ngày 15 của tháng sau."
    _tai_lai(bo, dong)
    monkeypatch.setattr(extract, "_mac_dinh", lambda: _runner())
    c = TestClient(app, base_url="http://127.0.0.1:8030")
    assert c.post("/api/thu/sources/qt.md/cap-nhat", json={}, headers=SAME).status_code == 200
    for _ in range(100):
        if jobs.status("thu")["state"] != "dang_chay":
            break
        time.sleep(0.05)
    st = jobs.status("thu")
    assert st["state"] == "xong" and st["loai"] == "cap_nhat", st
    assert st["result"]["muc_mat_trich"] == 1


# ---- Theo review Carbon ----

def _ngay_15(bo):
    dong = list(DONG)
    dong[2] = "Chủ hộ gửi hoá đơn chậm nhất ngày 15 của tháng sau."
    _tai_lai(bo, dong)


def test_nguoi_giu_muc_chay_lai_khong_mo_lai(bo):
    """Người đã quyết giữ mục cho bản này: cập nhật lại không hạ mục về chờ duyệt, kiem_lai không báo nữa."""
    _ngay_15(bo)
    extract.cap_nhat(bo, "qt.md", runner=_runner())
    store.decide(bo, "han_hoa_don", "dong_y", by="po", note="Giữ ngày 10 theo hợp đồng cũ")
    kq = extract.cap_nhat(bo, "qt.md", runner=_runner())
    assert kq["flags"] == 0 and kq["mo_lai"] == 0
    assert _muc(bo, "han_hoa_don")["status"] == "da_duyet"
    assert not [x for x in extract.kiem_lai(bo) if x["id"] == "han_hoa_don"]


def test_xoa_hai_lan_khong_mo_lai(bo):
    sources.remove(bo, "qt.md")
    extract.cap_nhat(bo, "qt.md", runner=_runner())
    store.decide(bo, "kiem_tra", "dong_y", by="po", note="Quy định vẫn áp dụng")
    kq = extract.cap_nhat(bo, "qt.md", runner=_runner())
    assert kq["mo_lai"] == 0 and _muc(bo, "kiem_tra")["status"] == "da_duyet"
    assert not store.co_mo(store.load(bo), "kiem_tra")


def test_model_loi_chay_lai_van_thay_vung_doi(bo):
    """Model lỗi giữa chừng: mã băm của mục chưa đổi, chạy lại vẫn so được vùng đổi với bản cũ."""
    dong = list(DONG) + ["Từ tháng 7, hồ sơ nộp qua cổng điện tử."]
    _tai_lai(bo, dong)

    def hong(prompt):
        raise RuntimeError("mạng lỗi")
    with pytest.raises(RuntimeError):
        extract.cap_nhat(bo, "qt.md", runner=hong)
    assert _muc(bo, "kiem_tra")["source"]["sha256"] != sources.ma_bam_hien_tai(bo, "qt.md")
    ghi = []
    kq = extract.cap_nhat(bo, "qt.md", runner=_runner(ghi=ghi))
    assert kq["vung"] == 1 and "cổng điện tử" in ghi[0] and "kiểm tra hồ sơ trong hai ngày" not in ghi[0]
    assert _muc(bo, "kiem_tra")["source"]["sha256"] == sources.ma_bam_hien_tai(bo, "qt.md")


def test_nhieu_khoi_khong_thay_hai_lan(bo):
    _ngay_15(bo)
    extract.cap_nhat(bo, "qt.md", runner=_runner())  # mở lại han_hoa_don, cờ mở
    moi = [{"id": "han_hoa_don", "kind": "quy_dinh", "name": "Hạn gửi hoá đơn", "definition": "Ngày 15",
            "file": "qt.md", "quote": "Chủ hộ gửi hoá đơn chậm nhất ngày 15 của tháng sau.", "certainty": "chac"}]
    ghi = []
    khoi = [("=== TÀI LIỆU: qt.md ===\n" + "\n".join(DONG[:5]), False),
            ("=== TÀI LIỆU: qt.md ===\n" + "\n".join(DONG[5:]), False)]
    res = extract.propose(bo, ["qt.md"], runner=_runner(moi, ghi), khoi=khoi, thay_the={"han_hoa_don"})
    assert res["thay"] == 1
    assert "CẦN ĐỀ XUẤT LẠI" in ghi[0] and "CẦN ĐỀ XUẤT LẠI" not in ghi[1]


def test_thay_bo_can_cu_cu_va_dau_quan_he(bo):
    store.add_items(bo, [{"id": "qh_x", "kind": "quan_he", "name": "X", "definition": "d", "from": "han_hoa_don",
                          "to": "kiem_tra", "certainty": "chac", "note": "",
                          "source": {"file": "qt.md", "line": 3, "quote": DONG[2]}}])
    store.decide(bo, "qh_x", "dong_y", by="po", note="ghi chú cũ")
    store.decide(bo, "qh_x", "mo_lai", by="po")
    doc = store.load(bo)
    it = next(i for i in doc["items"] if i["id"] == "qh_x")
    it["history"].append({"action": "de_xuat_lai", "by": "may", "at": "x"})  # coi như máy đụng cuối
    store._save(bo, doc)
    moi = {"id": "qh_x", "kind": "luat", "name": "X mới", "definition": "d2", "certainty": "chac", "note": "",
           "source": {"file": "qt.md", "line": 10, "quote": DONG[9]}}
    assert store.add_items(bo, [moi], thay_the={"qh_x"})["thay"] == 1
    m = _muc(bo, "qh_x")
    assert "from" not in m and "to" not in m and "review_note" not in m


def test_nguoi_sua_roi_mo_lai_khong_bi_ghi_de(bo):
    store.decide(bo, "kiem_tra", "mo_lai", by="po")
    store.decide(bo, "kiem_tra", "sua", by="po", changes={"definition": "Người sửa"})
    store.decide(bo, "kiem_tra", "mo_lai", by="po")
    moi = dict(_muc(bo, "kiem_tra"), definition="Máy ghi đè")
    assert store.add_items(bo, [moi], thay_the={"kiem_tra"})["thay"] == 0
    assert _muc(bo, "kiem_tra")["definition"] == "Người sửa"


def test_cau_trich_lap_lai_theo_dung_cho(bo):
    """Câu trích có ở hai chỗ; chỗ mục trích bị sửa thì mục mất câu trích dù câu vẫn còn ở chỗ kia."""
    dong = list(DONG)
    dong[14] = DONG[9]  # dòng 15 lặp dòng 10
    _tai_lai(bo, dong)
    extract.cap_nhat(bo, "qt.md", runner=_runner())  # mục kiem_tra vẫn ở dòng 10
    doc = store.load(bo)
    it = next(i for i in doc["items"] if i["id"] == "kiem_tra")
    it["source"]["line"] = 15  # mục trích câu ở dòng 15
    store._save(bo, doc)
    sources.ghim(bo, "qt.md")
    dong2 = list(dong)
    dong2[14] = "Nhân viên kiểm tra hồ sơ trong năm ngày làm việc."
    _tai_lai(bo, dong2)
    kq = extract.cap_nhat(bo, "qt.md", runner=_runner())
    assert kq["muc_mat_trich"] == 1 and _muc(bo, "kiem_tra")["status"] == "de_xuat"


def test_tim_lai_dong_khong_doi():
    cu = "a dòng một khá dài\nb dòng hai khá dài\nc dòng ba khá dài\n"
    moi = "mới chèn ở đầu tệp\n" + cu
    assert extract._tim_lai(cu, moi, "c dòng ba khá dài", 3) == 4
    assert extract._tim_lai(None, moi, "c dòng ba khá dài", None) == 4


def test_tieu_de_bang_cho_tai_lieu_cau_truc():
    dong = ["BẢNG tbl_A: hộ", "CỘT tbl_A.x: INT", "CỘT tbl_A.y: TEXT", "BẢNG tbl_B: tờ khai", "CỘT tbl_B.z: INT"]
    assert "BẢNG tbl_B" in extract._them_tieu_de_bang(dong, 5)
    assert extract._them_tieu_de_bang(dong, 1) == ""


def test_ten_tep_chua_chuan_hoa(bo):
    _ngay_15(bo)
    assert extract.cap_nhat(bo, "./qt.md", runner=_runner())["muc_mat_trich"] == 1


def test_decide_phien_cu_409(bo):
    c = TestClient(app, base_url="http://127.0.0.1:8030")
    n = len(_muc(bo, "kiem_tra")["history"])
    r = c.post("/api/thu/decide", json={"item_id": "kiem_tra", "action": "mo_lai", "phien": n - 1}, headers=SAME)
    assert r.status_code == 409
    r = c.post("/api/thu/decide", json={"item_id": "kiem_tra", "action": "mo_lai", "phien": n}, headers=SAME)
    assert r.status_code == 200
