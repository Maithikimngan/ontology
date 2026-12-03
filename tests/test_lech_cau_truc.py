"""T4: phát hiện lệch giữa tài liệu nghiệp vụ và cấu trúc database qua mục `anh_xa`."""
import json
import time

from fastapi.testclient import TestClient
import pytest

from studio import cau_truc, extract, jobs, query, rdf, sources, store
from studio.app import app


def _runner_items(items):
    return lambda prompt: json.dumps({"items": items}, ensure_ascii=False)


def _cho_xong(domain: str) -> dict:
    for _ in range(200):
        st = jobs.status(domain)
        if st.get("state") != "dang_chay":
            return st
        time.sleep(0.02)
    raise AssertionError("việc rà lệch cấu trúc không xong")


def _tao_bo(domain: str, tl: str, sql: str, items: list[dict], anh_xa: list[dict], ten_tl: str = "qt.md") -> str:
    store.create(domain, domain)
    sources.add(domain, ten_tl, tl.encode("utf-8"))
    cau_truc.luu(domain, "he-thong", cau_truc.doc_sql("he-thong.sql", sql.encode("utf-8")))
    extract.propose(domain, [ten_tl], runner=_runner_items(items))
    kq = extract.them_anh_xa(domain, anh_xa)
    assert kq["added"] == len(anh_xa), kq["rejected"]
    return domain


# --- Luật bat_buoc (tiếng Việt & tiếng Anh, dương & âm) ---

def test_luat_bat_buoc_tieng_viet_duong_va_am():
    tl = (
        "# Quy định hồ sơ\n"
        "Gói dịch vụ là tuỳ chọn khi hộ kinh doanh mới mở tài khoản.\n"
        "Mã số thuế là bắt buộc khi đăng ký hộ kinh doanh.\n"
        "Tên hộ kinh doanh là bắt buộc theo giấy phép.\n"
        "Ghi chú hồ sơ có thể để trống nếu không có yêu cầu riêng.\n"
    )
    sql = """CREATE TABLE tbl_HKD (
        MaHKD INT PRIMARY KEY,
        GoiDV VARCHAR(20) NOT NULL,
        MST VARCHAR(13),
        TenHKD NVARCHAR(200) NOT NULL,
        GhiChu NVARCHAR(200)
    );"""
    bo = _tao_bo(
        "bb-vi", tl, sql,
        items=[
            {"id": "goi_dv", "kind": "thuoc_tinh", "name": "Gói dịch vụ", "definition": "Gói đăng ký",
             "file": "qt.md", "quote": "Gói dịch vụ là tuỳ chọn khi hộ kinh doanh mới mở tài khoản.", "certainty": "chac"},
            {"id": "mst", "kind": "thuoc_tinh", "name": "Mã số thuế", "definition": "Mã thuế",
             "file": "qt.md", "quote": "Mã số thuế là bắt buộc khi đăng ký hộ kinh doanh.", "certainty": "chac"},
            {"id": "ten_ho", "kind": "thuoc_tinh", "name": "Tên hộ kinh doanh", "definition": "Tên hộ",
             "file": "qt.md", "quote": "Tên hộ kinh doanh là bắt buộc theo giấy phép.", "certainty": "chac"},
            {"id": "ghi_chu", "kind": "thuoc_tinh", "name": "Ghi chú hồ sơ", "definition": "Ghi chú",
             "file": "qt.md", "quote": "Ghi chú hồ sơ có thể để trống nếu không có yêu cầu riêng.", "certainty": "chac"},
        ],
        anh_xa=[
            {"muc": "goi_dv", "cot": "tbl_HKD.GoiDV", "file": "qt.md",
             "quote": "Gói dịch vụ là tuỳ chọn khi hộ kinh doanh mới mở tài khoản."},
            {"muc": "mst", "cot": "tbl_HKD.MST", "file": "qt.md",
             "quote": "Mã số thuế là bắt buộc khi đăng ký hộ kinh doanh."},
            {"muc": "ten_ho", "cot": "tbl_HKD.TenHKD", "file": "qt.md",
             "quote": "Tên hộ kinh doanh là bắt buộc theo giấy phép."},
            {"muc": "ghi_chu", "cot": "tbl_HKD.GhiChu", "file": "qt.md",
             "quote": "Ghi chú hồ sơ có thể để trống nếu không có yêu cầu riêng."},
        ],
    )
    kq = extract.ra_soat_lech_cau_truc(bo, dung_llm=False)
    assert kq == {"cap": 4, "luat": 2, "llm": 0, "co_moi": 2, "bi_loai": 0}
    co = store.load(bo)["flags"]
    assert {c["item"] for c in co} == {"goi_dv", "mst"}
    assert all(c["loai"] == "lech_cau_truc" and c["kieu"] == "bat_buoc" and c["by"] == "luat" for c in co)
    # ten_ho (cả hai bắt buộc) và ghi_chu (cả hai tuỳ chọn) không bị báo
    assert not any(c["item"] in ("ten_ho", "ghi_chu") for c in co)


def test_luat_bat_buoc_tieng_anh_duong_va_am():
    tl = (
        "# Checkout Spec\n"
        "Phone number is optional for guest checkout.\n"
        "Email address is mandatory for every customer account.\n"
        "Customer name is required on the invoice.\n"
        "Middle name can be left empty during signup.\n"
    )
    sql = """CREATE TABLE customers (
        id INT PRIMARY KEY,
        phone VARCHAR(20) NOT NULL,
        email VARCHAR(120),
        customer_name VARCHAR(100) NOT NULL,
        middle_name VARCHAR(100)
    );"""
    bo = _tao_bo(
        "bb-en", tl, sql,
        items=[
            {"id": "phone", "kind": "thuoc_tinh", "name": "Phone number", "definition": "Phone",
             "file": "qt.md", "quote": "Phone number is optional for guest checkout.", "certainty": "chac"},
            {"id": "email", "kind": "thuoc_tinh", "name": "Email address", "definition": "Email",
             "file": "qt.md", "quote": "Email address is mandatory for every customer account.", "certainty": "chac"},
            {"id": "customer_name", "kind": "thuoc_tinh", "name": "Customer name", "definition": "Name",
             "file": "qt.md", "quote": "Customer name is required on the invoice.", "certainty": "chac"},
            {"id": "middle_name", "kind": "thuoc_tinh", "name": "Middle name", "definition": "Middle",
             "file": "qt.md", "quote": "Middle name can be left empty during signup.", "certainty": "chac"},
        ],
        anh_xa=[
            {"muc": "phone", "cot": "customers.phone", "file": "qt.md",
             "quote": "Phone number is optional for guest checkout."},
            {"muc": "email", "cot": "customers.email", "file": "qt.md",
             "quote": "Email address is mandatory for every customer account."},
            {"muc": "customer_name", "cot": "customers.customer_name", "file": "qt.md",
             "quote": "Customer name is required on the invoice."},
            {"muc": "middle_name", "cot": "customers.middle_name", "file": "qt.md",
             "quote": "Middle name can be left empty during signup."},
        ],
    )
    kq = extract.ra_soat_lech_cau_truc(bo, dung_llm=False)
    assert kq == {"cap": 4, "luat": 2, "llm": 0, "co_moi": 2, "bi_loai": 0}
    co = store.load(bo)["flags"]
    assert {c["item"] for c in co} == {"phone", "email"}
    assert all(c["kieu"] == "bat_buoc" for c in co)


# --- Luật dinh_dang (tiếng Việt & tiếng Anh, dương & âm) ---

def test_luat_dinh_dang_tieng_viet_duong_va_am():
    tl = (
        "# Định dạng dữ liệu\n"
        "Mã số thuế của hộ kinh doanh gồm 10 hoặc 13 chữ số.\n"
        "Số điện thoại liên hệ gồm 10 chữ số theo quy định mới.\n"
        "Mã hồ sơ có độ dài tối đa 12 ký tự.\n"
        "Mã bưu chính gồm 6 chữ số.\n"
    )
    sql = """CREATE TABLE tbl_HKD (
        MaHKD INT PRIMARY KEY,
        MST VARCHAR(10),
        SDT INT,
        MaHS VARCHAR(12),
        MaBuuChinh INT
    );"""
    bo = _tao_bo(
        "dd-vi", tl, sql,
        items=[
            {"id": "mst", "kind": "thuoc_tinh", "name": "Mã số thuế", "definition": "MST",
             "file": "qt.md", "quote": "Mã số thuế của hộ kinh doanh gồm 10 hoặc 13 chữ số.", "certainty": "chac"},
            {"id": "sdt", "kind": "thuoc_tinh", "name": "Số điện thoại", "definition": "SDT",
             "file": "qt.md", "quote": "Số điện thoại liên hệ gồm 10 chữ số theo quy định mới.", "certainty": "chac"},
            {"id": "ma_hs", "kind": "thuoc_tinh", "name": "Mã hồ sơ", "definition": "Mã HS",
             "file": "qt.md", "quote": "Mã hồ sơ có độ dài tối đa 12 ký tự.", "certainty": "chac"},
            {"id": "ma_buu_chinh", "kind": "thuoc_tinh", "name": "Mã bưu chính", "definition": "Mã BC",
             "file": "qt.md", "quote": "Mã bưu chính gồm 6 chữ số.", "certainty": "chac"},
        ],
        anh_xa=[
            {"muc": "mst", "cot": "tbl_HKD.MST", "file": "qt.md",
             "quote": "Mã số thuế của hộ kinh doanh gồm 10 hoặc 13 chữ số."},
            {"muc": "sdt", "cot": "tbl_HKD.SDT", "file": "qt.md",
             "quote": "Số điện thoại liên hệ gồm 10 chữ số theo quy định mới."},
            {"muc": "ma_hs", "cot": "tbl_HKD.MaHS", "file": "qt.md",
             "quote": "Mã hồ sơ có độ dài tối đa 12 ký tự."},
            {"muc": "ma_buu_chinh", "cot": "tbl_HKD.MaBuuChinh", "file": "qt.md",
             "quote": "Mã bưu chính gồm 6 chữ số."},
        ],
    )
    kq = extract.ra_soat_lech_cau_truc(bo, dung_llm=False)
    assert kq == {"cap": 4, "luat": 2, "llm": 0, "co_moi": 2, "bi_loai": 0}
    co = store.load(bo)["flags"]
    assert {c["item"] for c in co} == {"mst", "sdt"}
    assert all(c["kieu"] == "dinh_dang" and c["by"] == "luat" for c in co)


def test_luat_dinh_dang_tieng_anh_duong_va_am():
    tl = (
        "# Data Spec\n"
        "Tax ID must contain 13 digits for branch offices.\n"
        "Account number has 12 digits assigned by the bank.\n"
        "Postal code is up to 10 characters long.\n"
        "Short code has 8 digits.\n"
    )
    sql = """CREATE TABLE accounts (
        id INT PRIMARY KEY,
        tax_id CHAR(10),
        account_no INTEGER,
        postal_code VARCHAR(10),
        short_code INT
    );"""
    bo = _tao_bo(
        "dd-en", tl, sql,
        items=[
            {"id": "tax_id", "kind": "thuoc_tinh", "name": "Tax ID", "definition": "Tax ID",
             "file": "qt.md", "quote": "Tax ID must contain 13 digits for branch offices.", "certainty": "chac"},
            {"id": "account_no", "kind": "thuoc_tinh", "name": "Account number", "definition": "Acc",
             "file": "qt.md", "quote": "Account number has 12 digits assigned by the bank.", "certainty": "chac"},
            {"id": "postal_code", "kind": "thuoc_tinh", "name": "Postal code", "definition": "Postal",
             "file": "qt.md", "quote": "Postal code is up to 10 characters long.", "certainty": "chac"},
            {"id": "short_code", "kind": "thuoc_tinh", "name": "Short code", "definition": "Short",
             "file": "qt.md", "quote": "Short code has 8 digits.", "certainty": "chac"},
        ],
        anh_xa=[
            {"muc": "tax_id", "cot": "accounts.tax_id", "file": "qt.md",
             "quote": "Tax ID must contain 13 digits for branch offices."},
            {"muc": "account_no", "cot": "accounts.account_no", "file": "qt.md",
             "quote": "Account number has 12 digits assigned by the bank."},
            {"muc": "postal_code", "cot": "accounts.postal_code", "file": "qt.md",
             "quote": "Postal code is up to 10 characters long."},
            {"muc": "short_code", "cot": "accounts.short_code", "file": "qt.md",
             "quote": "Short code has 8 digits."},
        ],
    )
    kq = extract.ra_soat_lech_cau_truc(bo, dung_llm=False)
    assert kq == {"cap": 4, "luat": 2, "llm": 0, "co_moi": 2, "bi_loai": 0}
    assert {c["item"] for c in store.load(bo)["flags"]} == {"tax_id", "account_no"}


# --- Lớp model (gia_tri): 1 câu trích thật + 1 câu bịa -> nhận 1, loại 1 ---

def test_lop_model_gia_tri_nhan_mot_loai_mot():
    tl = (
        "# Trạng thái hồ sơ\n"
        "Hồ sơ thuế đi qua bốn trạng thái: Nháp, Đã nộp, Bị trả lại và Đã huỷ.\n"
        "Mã số thuế của hộ kinh doanh gồm 10 hoặc 13 chữ số.\n"
    )
    sql = """CREATE TABLE tbl_HS (
        MaHS INT PRIMARY KEY,
        TrangThai VARCHAR(20) CHECK (TrangThai IN ('Nhap','DaNop','BiTraLai')),
        MST VARCHAR(10)
    );"""
    bo = _tao_bo(
        "gt-llm", tl, sql,
        items=[
            {"id": "trang_thai_hs", "kind": "trang_thai", "name": "Trạng thái hồ sơ", "definition": "4 trạng thái",
             "file": "qt.md", "quote": "Hồ sơ thuế đi qua bốn trạng thái: Nháp, Đã nộp, Bị trả lại và Đã huỷ.",
             "certainty": "chac"},
            {"id": "mst", "kind": "thuoc_tinh", "name": "Mã số thuế", "definition": "MST",
             "file": "qt.md", "quote": "Mã số thuế của hộ kinh doanh gồm 10 hoặc 13 chữ số.", "certainty": "chac"},
        ],
        anh_xa=[
            {"muc": "trang_thai_hs", "cot": "tbl_HS.TrangThai", "file": "qt.md",
             "quote": "Hồ sơ thuế đi qua bốn trạng thái: Nháp, Đã nộp, Bị trả lại và Đã huỷ."},
            {"muc": "mst", "cot": "tbl_HS.MST", "file": "qt.md",
             "quote": "Mã số thuế của hộ kinh doanh gồm 10 hoặc 13 chữ số."},
        ],
    )
    prompts: list[str] = []

    def runner_gia(prompt: str) -> str:
        prompts.append(prompt)
        return json.dumps({
            "lech": [
                {
                    "anh_xa": "anh_xa_trang_thai_hs__tbl_hs_trangthai",
                    "loai": "gia_tri",
                    "quote": "Hồ sơ thuế đi qua bốn trạng thái: Nháp, Đã nộp, Bị trả lại và Đã huỷ.",
                    "note": "Tài liệu có thêm trạng thái Đã huỷ nhưng cột CHECK chỉ có 3 giá trị.",
                },
                {
                    "anh_xa": "anh_xa_trang_thai_hs__tbl_hs_trangthai",
                    "loai": "gia_tri",
                    "quote": "Câu trích bịa hoàn toàn không có trong tài liệu này.",
                    "note": "Bịa câu trích",
                },
            ]
        }, ensure_ascii=False)

    kq = extract.ra_soat_lech_cau_truc(bo, runner=runner_gia, dung_llm=True)
    assert len(prompts) == 1
    # mst đã bị luật bắt và không có ", giá trị: " nên không gửi cho LLM
    assert "anh_xa_mst__tbl_hs_mst" not in prompts[0]
    assert "anh_xa_trang_thai_hs__tbl_hs_trangthai" in prompts[0]
    assert kq == {"cap": 2, "luat": 1, "llm": 1, "co_moi": 2, "bi_loai": 1}

    co_gt = next(c for c in store.load(bo)["flags"] if c["item"] == "trang_thai_hs")
    assert co_gt["loai"] == "lech_cau_truc"
    assert co_gt["kieu"] == "gia_tri"
    assert co_gt["qua"] == "anh_xa_trang_thai_hs__tbl_hs_trangthai"
    assert co_gt["source"]["file"] == "qt.md" and co_gt["source"]["line"] == 2
    assert co_gt["source_ct"]["file"] == "he-thong.cau-truc"
    assert co_gt["source_ct"]["quote"] == "CỘT tbl_HS.TrangThai: VARCHAR(20), giá trị: Nhap | DaNop | BiTraLai"


# --- Cờ gắn vào mục nghiệp vụ -> bắt buộc ghi căn cứ mới duyệt được ---

def test_co_gan_vao_muc_nghiep_vu_bat_buoc_can_cu():
    tl = "Gói dịch vụ là tuỳ chọn khi đăng ký mới.\n"
    sql = "CREATE TABLE tbl_HKD (MaHKD INT PRIMARY KEY, GoiDV VARCHAR(20) NOT NULL);"
    bo = _tao_bo(
        "can-cu", tl, sql,
        items=[
            {"id": "goi_dv", "kind": "thuoc_tinh", "name": "Gói dịch vụ", "definition": "Gói",
             "file": "qt.md", "quote": "Gói dịch vụ là tuỳ chọn khi đăng ký mới.", "certainty": "chac"},
        ],
        anh_xa=[
            {"muc": "goi_dv", "cot": "tbl_HKD.GoiDV", "file": "qt.md",
             "quote": "Gói dịch vụ là tuỳ chọn khi đăng ký mới."},
        ],
    )
    kq = extract.ra_soat_lech_cau_truc(bo, dung_llm=False)
    assert kq["co_moi"] == 1
    doc = store.load(bo)
    muc = next(i for i in doc["items"] if i["id"] == "goi_dv")
    assert store.can_can_cu(doc, muc) is True

    # Duyệt không có căn cứ -> ValueError
    with pytest.raises(ValueError, match="căn cứ"):
        store.decide(bo, "goi_dv", "dong_y", by="po")

    # Ghi căn cứ -> duyệt được và đóng cờ
    store.decide(bo, "goi_dv", "dong_y", by="po", note="Xác nhận với IT: sẽ sửa DB cho phép NULL.")
    doc2 = store.load(bo)
    assert not store.co_mo(doc2, "goi_dv")
    assert doc2["flags"][0]["status"] == "da_xu_ly"


# --- add_flags: 2 chỗ lệch khác nhau trên cùng mục cùng tài liệu -> 2 cờ; đổi sha256 -> không mở lại ---

def test_add_flags_chong_trung_va_khong_mo_lai_khi_doi_sha256():
    tl = (
        "# Quy định MST\n"
        "Mã số thuế của hộ kinh doanh gồm 10 hoặc 13 chữ số.\n"
        "Mã số thuế là tuỳ chọn đối với hộ mới thành lập.\n"
        "Đoạn cuối mô tả quy trình lưu trữ hồ sơ.\n"
    )
    sql = "CREATE TABLE tbl_HKD (MaHKD INT PRIMARY KEY, MST VARCHAR(10) NOT NULL);"
    bo = _tao_bo(
        "trung", tl, sql,
        items=[
            {"id": "mst", "kind": "thuoc_tinh", "name": "Mã số thuế", "definition": "MST",
             "file": "qt.md", "quote": "Mã số thuế của hộ kinh doanh gồm 10 hoặc 13 chữ số.", "certainty": "chac"},
        ],
        anh_xa=[
            {"muc": "mst", "cot": "tbl_HKD.MST", "file": "qt.md",
             "quote": "Mã số thuế của hộ kinh doanh gồm 10 hoặc 13 chữ số."},
        ],
    )
    # Cả hai luật (bat_buoc ở dòng 3, dinh_dang ở dòng 2) cùng bắn trên mục mst, cùng tài liệu -> 2 cờ
    kq = extract.ra_soat_lech_cau_truc(bo, dung_llm=False)
    assert kq["luat"] == 2 and kq["co_moi"] == 2
    assert len(store.load(bo)["flags"]) == 2

    # Người duyệt xử lý mục (đóng cả 2 cờ)
    store.decide(bo, "mst", "dong_y", by="po", note="Đã ghi nhận hai điểm lệch với DB.")
    assert not store.co_mo(store.load(bo), "mst")

    # Sửa tài liệu ở đoạn khác (đổi sha256) rồi chạy lại rà soát -> không thêm cờ, không mở lại cờ đã xử lý
    tl_moi = tl.replace("Đoạn cuối mô tả quy trình lưu trữ hồ sơ.",
                        "Đoạn cuối mô tả quy trình lưu trữ hồ sơ điện tử mới.")
    sources.add(bo, "qt.md", tl_moi.encode("utf-8"))
    kq2 = extract.ra_soat_lech_cau_truc(bo, dung_llm=False)
    assert kq2["luat"] == 2 and kq2["co_moi"] == 0
    doc2 = store.load(bo)
    assert len(doc2["flags"]) == 2
    assert all(f["status"] == "da_xu_ly" for f in doc2["flags"])


# --- Bản chốt (snapshot), query.xem_muc, và RDF (qua SHACL) ---

def test_ban_chot_xem_muc_va_rdf_co_dong_cau_truc():
    pytest.importorskip("pyshacl")
    tl = (
        "# Quy định\n"
        "Mã số thuế của hộ kinh doanh gồm 10 hoặc 13 chữ số.\n"
        "Tên hộ kinh doanh viết theo giấy phép đăng ký.\n"
    )
    sql = "CREATE TABLE tbl_HKD (MaHKD INT PRIMARY KEY, MST VARCHAR(10), TenHKD NVARCHAR(200));"
    bo = _tao_bo(
        "hien-thi", tl, sql,
        items=[
            {"id": "mst", "kind": "thuoc_tinh", "name": "Mã số thuế", "definition": "MST",
             "file": "qt.md", "quote": "Mã số thuế của hộ kinh doanh gồm 10 hoặc 13 chữ số.", "certainty": "chac"},
            {"id": "ten_ho", "kind": "thuoc_tinh", "name": "Tên hộ", "definition": "Tên",
             "file": "qt.md", "quote": "Tên hộ kinh doanh viết theo giấy phép đăng ký.", "certainty": "chac"},
        ],
        anh_xa=[
            {"muc": "mst", "cot": "tbl_HKD.MST", "file": "qt.md",
             "quote": "Mã số thuế của hộ kinh doanh gồm 10 hoặc 13 chữ số."},
        ],
    )
    # Duyệt trước rồi mới phát sinh cờ lệch (giống tình huống cờ đến sau khi duyệt)
    store.duyet_tat_ca(bo, [i["id"] for i in store.load(bo)["items"]], by="po")
    # Thêm một cờ mâu thuẫn thường (không source_ct) cho ten_ho để kiểm bản chốt không thêm khoá thừa
    store.add_flags(bo, [{
        "item": "ten_ho", "note": "Khác nguồn", "by": "ra-soat",
        "source": {"file": "qt.md", "line": 2, "quote": "Mã số thuế của hộ kinh doanh gồm 10 hoặc 13 chữ số.",
                   "sha256": sources.ma_bam_hien_tai(bo, "qt.md")},
    }])
    kq = extract.ra_soat_lech_cau_truc(bo, dung_llm=False)
    assert kq["co_moi"] == 1

    v = store.freeze(bo, "v1", "po")["version"]
    snap = store._snapshot(bo, v)
    # mst có source_ct trong noi_khac
    nk_mst = snap["mst"]["noi_khac"][0]
    assert nk_mst["source_ct"] == {
        "file": "he-thong.cau-truc",
        "line": 3,
        "quote": "CỘT tbl_HKD.MST: VARCHAR(10)",
    }
    # ten_ho có cờ thường -> không có khoá source_ct
    assert "source_ct" not in snap["ten_ho"]["noi_khac"][0]

    # onto-mcp xem_muc
    xm_mst = query.xem_muc(bo, "mst", v)["ket_qua"]
    assert xm_mst["noi_khac"][0]["dong_cau_truc"] == {
        "tep": "he-thong.cau-truc",
        "dong": 3,
        "trich": "CỘT tbl_HKD.MST: VARCHAR(10)",
    }
    xm_ten = query.xem_muc(bo, "ten_ho", v)["ket_qua"]
    assert "dong_cau_truc" not in xm_ten["noi_khac"][0]

    # RDF có 2 os:conflictingExcerpt cho mst (tài liệu + dòng cấu trúc) và qua SHACL
    ttl = rdf.version_ttl(bo, v)
    assert "CỘT tbl_HKD.MST: VARCHAR(10)" in ttl
    assert ttl.count("conflictingExcerpt") >= 2
    dat, bao_cao = rdf.kiem_shacl(ttl)
    assert dat, bao_cao


# --- Route POST /api/{domain}/anh-xa/ra-soat-lech ---

def test_route_ra_soat_lech():
    same = {"sec-fetch-site": "same-origin"}
    with TestClient(app, base_url="http://127.0.0.1:8030") as c:
        # Bộ chưa có -> 400
        assert c.post("/api/khong-co/anh-xa/ra-soat-lech", json={"dung_llm": False}, headers=same).status_code == 400

        # Bộ chưa có ánh xạ -> 400
        store.create("rong", "Rỗng")
        assert c.post("/api/rong/anh-xa/ra-soat-lech", json={"dung_llm": False}, headers=same).status_code == 400

        # Bộ có ánh xạ -> chạy job nền
        tl = "Gói dịch vụ là tuỳ chọn khi đăng ký mới.\n"
        sql = "CREATE TABLE tbl_HKD (MaHKD INT PRIMARY KEY, GoiDV VARCHAR(20) NOT NULL);"
        bo = _tao_bo(
            "api-lech", tl, sql,
            items=[
                {"id": "goi_dv", "kind": "thuoc_tinh", "name": "Gói dịch vụ", "definition": "Gói",
                 "file": "qt.md", "quote": "Gói dịch vụ là tuỳ chọn khi đăng ký mới.", "certainty": "chac"},
            ],
            anh_xa=[
                {"muc": "goi_dv", "cot": "tbl_HKD.GoiDV", "file": "qt.md",
                 "quote": "Gói dịch vụ là tuỳ chọn khi đăng ký mới."},
            ],
        )
        r = c.post(f"/api/{bo}/anh-xa/ra-soat-lech", json={"dung_llm": False}, headers=same)
        assert r.status_code == 200, r.text
        assert r.json() == {"state": "dang_chay"}
        st = _cho_xong(bo)
        assert st["state"] == "xong"
        assert st["loai"] == "ra_soat_lech"
        assert st["result"] == {"cap": 1, "luat": 1, "llm": 0, "co_moi": 1, "bi_loai": 0}
        assert st["by"] == "nguoi-duyet"
