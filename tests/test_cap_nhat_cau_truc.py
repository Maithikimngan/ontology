"""T5: schema đổi (hay tài liệu đổi) thì mở lại đúng các ánh xạ và mục bị ảnh hưởng, giữ quyết định của phần còn lại."""
import json

import pytest
from fastapi.testclient import TestClient

from studio import cau_truc, extract, sources, store
from studio.app import app

SQL = """CREATE TABLE tbl_HKD (MaHKD INT PRIMARY KEY, TenHKD NVARCHAR(200) NOT NULL, GoiDV VARCHAR(10));
CREATE TABLE tbl_HS (MaHS INT PRIMARY KEY, TrangThai VARCHAR(10) CHECK (TrangThai IN ('Nhap','DaNop')),
  TongTien INT);"""
SQL_MOI = """CREATE TABLE tbl_HKD (MaHKD INT PRIMARY KEY, TenHKD NVARCHAR(200) NOT NULL);
CREATE TABLE tbl_HS (MaHS INT PRIMARY KEY, TrangThai VARCHAR(10) CHECK (TrangThai IN ('Nhap','DaNop','BiTraLai')),
  TongTien DECIMAL(18,2));"""
TL = ("# Quy trình\n\nHộ kinh doanh đăng ký gói dịch vụ khi ký hợp đồng.\n"
      "Mỗi hộ kinh doanh có tên đăng ký theo giấy phép.\n"
      "Mỗi hồ sơ thuế của hộ đi qua các trạng thái nháp và đã nộp.\n"
      "Tổng tiền thuế của hồ sơ tính bằng đồng.\n")
CT = "he-thong.cau-truc"


def _runner(items=()):
    return lambda prompt: json.dumps({"items": list(items)}, ensure_ascii=False)


def _muc(ma, kind, ten, quote, file="qt.md"):
    return {"id": ma, "kind": kind, "name": ten, "definition": ten, "file": file, "quote": quote, "certainty": "chac"}


@pytest.fixture
def bo():
    store.create("thu", "Thử")
    sources.add("thu", "qt.md", TL.encode())
    cau_truc.luu("thu", "he-thong", cau_truc.doc_sql("he-thong.sql", SQL.encode()))
    extract.propose("thu", ["qt.md"], runner=_runner([
        _muc("ho_kinh_doanh", "thuc_the", "Hộ kinh doanh", "Hộ kinh doanh đăng ký gói dịch vụ khi ký hợp đồng."),
        _muc("goi_dich_vu", "thuoc_tinh", "Gói dịch vụ", "Hộ kinh doanh đăng ký gói dịch vụ khi ký hợp đồng."),
        _muc("ten_ho", "thuoc_tinh", "Tên hộ", "Mỗi hộ kinh doanh có tên đăng ký theo giấy phép."),
        _muc("trang_thai_hs", "trang_thai", "Trạng thái hồ sơ",
             "Mỗi hồ sơ thuế của hộ đi qua các trạng thái nháp và đã nộp."),
        _muc("tong_tien", "thuoc_tinh", "Tổng tiền", "Tổng tiền thuế của hồ sơ tính bằng đồng."),
    ]))
    # mục thường lấy thẳng từ tài liệu cấu trúc, trích nguyên dòng bảng (có số cột)
    extract.propose("thu", [CT], runner=_runner([
        _muc("bang_hkd", "thuc_the", "Bảng hộ", "BẢNG tbl_HKD (bảng, 3 cột)", file=CT)]))
    kq = extract.them_anh_xa("thu", [
        {"muc": "ho_kinh_doanh", "cot": "tbl_HKD", "file": "qt.md", "quote": "Hộ kinh doanh đăng ký gói dịch vụ"},
        {"muc": "goi_dich_vu", "cot": "tbl_HKD.GoiDV", "file": "qt.md", "quote": "đăng ký gói dịch vụ khi ký"},
        {"muc": "ten_ho", "cot": "tbl_HKD.TenHKD", "file": "qt.md", "quote": "có tên đăng ký theo giấy phép"},
        {"muc": "trang_thai_hs", "cot": "tbl_HS.TrangThai", "file": "qt.md", "quote": "các trạng thái nháp và đã nộp"},
        {"muc": "tong_tien", "cot": "tbl_HS.TongTien", "file": "qt.md", "quote": "Tổng tiền thuế của hồ sơ"},
    ])
    assert kq["added"] == 5, kq["rejected"]
    store.duyet_tat_ca("thu", [i["id"] for i in store.load("thu")["items"]], by="po")
    return "thu"


def _i(bo, ma):
    return next(i for i in store.load(bo)["items"] if i["id"] == ma)


def _co_mo(bo, ma):
    return [f for f in store.co_mo(store.load(bo), ma) if f.get("loai") == "tai_lieu_doi"]


AX_HKD, AX_GOI, AX_TEN = "anh_xa_ho_kinh_doanh__tbl_hkd", "anh_xa_goi_dich_vu__tbl_hkd_goidv", \
    "anh_xa_ten_ho__tbl_hkd_tenhkd"
AX_TT, AX_TIEN = "anh_xa_trang_thai_hs__tbl_hs_trangthai", "anh_xa_tong_tien__tbl_hs_tongtien"


def test_kiem_lai_thay_anh_xa_khi_schema_doi(bo):
    cau_truc.luu(bo, "he-thong", cau_truc.doc_sql("he-thong.sql", SQL_MOI.encode()))
    kl = {(x["id"], x.get("truong", "source")): x["tinh_trang"] for x in extract.kiem_lai(bo)}
    assert kl[(AX_GOI, "source_ct")] == "mat_cau_trich"
    assert kl[(AX_TT, "source_ct")] == "mat_cau_trich"
    assert kl[(AX_TIEN, "source_ct")] == "mat_cau_trich"
    assert (AX_HKD, "source_ct") not in kl  # "BẢNG tbl_HKD" vẫn ở dòng 1
    assert kl[("bang_hkd", "source")] == "mat_cau_trich"  # dòng bảng đổi "3 cột" → "2 cột"


def test_cap_nhat_schema_mo_lai_dung_muc(bo):
    cau_truc.luu(bo, "he-thong", cau_truc.doc_sql("he-thong.sql", SQL_MOI.encode()))
    kq = extract.cap_nhat(bo, CT, runner=_runner())
    # cột bị xoá: mở lại, không làm mới được (cột không còn)
    assert _i(bo, AX_GOI)["status"] == "de_xuat" and _co_mo(bo, AX_GOI)
    # cột đổi kiểu / đổi CHECK: mở lại, căn cứ cấu trúc làm mới theo dòng mới, người vẫn phải duyệt lại
    for ma, dong in ((AX_TT, "CỘT tbl_HS.TrangThai: VARCHAR(10), giá trị: Nhap | DaNop | BiTraLai"),
                     (AX_TIEN, "CỘT tbl_HS.TongTien: DECIMAL(18,2)")):
        it = _i(bo, ma)
        assert it["status"] == "de_xuat", ma
        assert it["source_ct"]["quote"] == dong
        assert it["source_ct"]["sha256"] == sources.ma_bam_hien_tai(bo, CT)
        assert not _co_mo(bo, ma)  # cờ đã xử lý bằng bản làm mới
        assert any(h["action"] == "mo_lai" for h in it["history"])
    # mục thường trích nguyên dòng bảng: mở lại (dòng đó đã đổi thật)
    assert _i(bo, "bang_hkd")["status"] == "de_xuat"
    # còn lại giữ quyết định; căn cứ cấu trúc nhận mã băm bản mới
    for ma in (AX_HKD, AX_TEN, "ho_kinh_doanh", "goi_dich_vu", "ten_ho", "trang_thai_hs", "tong_tien"):
        assert _i(bo, ma)["status"] == "da_duyet", ma
    assert _i(bo, AX_TEN)["source_ct"]["sha256"] == sources.ma_bam_hien_tai(bo, CT)
    assert kq["mo_lai"] == 4
    # lưu lại lần hai, cập nhật lại: không thêm cờ, không mở lại thêm
    so_co = len(store.load(bo)["flags"])
    cau_truc.luu(bo, "he-thong", cau_truc.doc_sql("he-thong.sql", SQL_MOI.encode()))
    kq2 = extract.cap_nhat(bo, CT, runner=_runner())
    assert kq2["flags"] == 0 and kq2["mo_lai"] == 0
    assert len(store.load(bo)["flags"]) == so_co
    assert not [x for x in extract.kiem_lai(bo) if x.get("truong") == "source_ct"]


def test_tai_lieu_doi_lam_moi_anh_xa_theo_muc(bo):
    moi = TL.replace("Hộ kinh doanh đăng ký gói dịch vụ khi ký hợp đồng.",
                     "Hộ kinh doanh chọn gói dịch vụ khi ký hợp đồng với công ty.")
    sources.add(bo, "qt.md", moi.encode())
    cau = "Hộ kinh doanh chọn gói dịch vụ khi ký hợp đồng với công ty."
    extract.cap_nhat(bo, "qt.md", runner=_runner([
        _muc("ho_kinh_doanh", "thuc_the", "Hộ kinh doanh", cau)]))
    it = _i(bo, AX_HKD)
    assert it["status"] == "de_xuat"
    assert it["source"]["quote"] == cau and it["source_ct"]["quote"] == "BẢNG tbl_HKD"
    # goi_dich_vu không được đề xuất lại: ánh xạ của nó còn cờ mở, chờ người
    assert _i(bo, AX_GOI)["status"] == "de_xuat" and _co_mo(bo, AX_GOI)
    assert _i(bo, AX_TEN)["status"] == "da_duyet"


def test_route_cap_nhat_nhan_tai_lieu_cau_truc_chi_co_anh_xa(monkeypatch):
    monkeypatch.setattr(extract, "run_claude", _runner())  # job chạy nền: không được gọi model thật
    store.create("thu", "Thử")
    sources.add("thu", "qt.md", TL.encode())
    cau_truc.luu("thu", "he-thong", cau_truc.doc_sql("he-thong.sql", SQL.encode()))
    extract.propose("thu", ["qt.md"], runner=_runner([
        _muc("ho_kinh_doanh", "thuc_the", "Hộ kinh doanh", "Hộ kinh doanh đăng ký gói dịch vụ khi ký hợp đồng.")]))
    extract.them_anh_xa("thu", [{"muc": "ho_kinh_doanh", "cot": "tbl_HKD", "file": "qt.md",
                                 "quote": "Hộ kinh doanh đăng ký gói dịch vụ"}])
    c = TestClient(app, base_url="http://127.0.0.1:8030")
    r = c.post(f"/api/thu/sources/{CT}/cap-nhat", headers={"sec-fetch-site": "same-origin"})
    assert r.status_code == 200, r.text


def test_route_luu_cau_truc_bao_can_cap_nhat(bo):
    from studio import app as app_mod
    c = TestClient(app, base_url="http://127.0.0.1:8030")
    h = {"sec-fetch-site": "same-origin"}
    # Tải qua app thì tên là "<tệp gốc>.cau-truc"; ở đây đặt phiên với đúng tên bộ thử để lưu đè tệp đang được trích.
    for sql, mong in ((SQL, False), (SQL_MOI, True)):
        app_mod._PHIEN_CT["ma-thu"] = ("thu", "he-thong", cau_truc.doc_sql("he-thong.sql", sql.encode()),
                                       app_mod._gio())
        r = c.post("/api/thu/cau-truc/luu", headers=h, json={"ma": "ma-thu", "chon": []})
        assert r.status_code == 200, r.text
        assert r.json()["can_cap_nhat"] is mong


def test_cap_nhat_tep_cau_truc_khong_doi_khong_goi_model(bo):
    # Chỉ ánh xạ trỏ vào tệp cấu trúc (không có mục thường nào trích nó): bản cũ phải lấy theo source_ct, không theo
    # tài liệu .md của ánh xạ. Tệp không đổi thì không có vùng đổi nào gửi cho model.
    goi = []
    extract.cap_nhat(bo, CT, runner=lambda p: goi.append(p) or json.dumps({"items": []}))
    assert goi == []


def test_xoa_hai_tep_cua_mot_anh_xa_deu_gan_co(bo):
    # Ánh xạ có hai căn cứ ở hai tệp: xoá tệp này rồi tệp kia, mỗi tệp một cờ (mã băm cùng là None nhưng khác tệp).
    sources.remove(bo, "qt.md")
    extract.cap_nhat(bo, "qt.md", runner=_runner())
    sources.remove(bo, CT)
    extract.cap_nhat(bo, CT, runner=_runner())
    co = [f for f in store.load(bo)["flags"] if f["item"] == AX_HKD and f.get("loai") == "tai_lieu_doi"]
    assert sorted(f["source"]["file"] for f in co) == sorted(["qt.md", CT])
