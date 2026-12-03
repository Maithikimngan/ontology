"""T3: đề xuất ánh xạ mục nghiệp vụ ↔ bảng/cột (lớp luật + lớp LLM), từ điển viết tắt, job nền và route API."""
import json
from pathlib import Path
import time

from fastapi.testclient import TestClient
import pytest

from studio import cau_truc, config, extract, jobs, sources, store
from studio.app import app

SQL_MAU = Path(__file__).resolve().parent.parent / "paper" / "tai-lieu-mau" / "he-thong-cu.sql"
TL = """# Tài liệu nghiệp vụ mẫu

Hộ kinh doanh đăng ký mã số thuế và chọn gói dịch vụ khi làm việc với đại lý.
Nhân viên tiếp nhận hồ sơ, ghi nhận ngày uỷ quyền và theo dõi trạng thái hồ sơ.
Hoá đơn ghi nhận tổng tiền bán hàng trong từng kỳ khai.
Tờ khai thuế có trạng thái xử lý riêng theo từng kỳ khai.
Khách hàng có thể hỏi về mức chiết khấu hoặc mã người đứng tên hộ.
"""


def _runner_items(items):
    return lambda prompt: json.dumps({"items": items}, ensure_ascii=False)


def _cho_xong(domain: str) -> dict:
    for _ in range(200):
        st = jobs.status(domain)
        if st.get("state") != "dang_chay":
            return st
        time.sleep(0.02)
    raise AssertionError("việc đề xuất ánh xạ không xong")


@pytest.fixture
def bo_mau():
    store.create("mau", "Bộ mẫu")
    sources.add("mau", "nghiep-vu.md", TL.encode("utf-8"))
    cau_truc.luu("mau", "he-thong-cu", cau_truc.doc_sql("he-thong-cu.sql", SQL_MAU.read_bytes()))
    extract.propose("mau", ["nghiep-vu.md"], runner=_runner_items([
        {"id": "ho_kinh_doanh", "kind": "thuc_the", "name": "Hộ kinh doanh", "definition": "Khách hàng hộ",
         "file": "nghiep-vu.md", "quote": "Hộ kinh doanh đăng ký mã số thuế và chọn gói dịch vụ khi làm việc với đại lý.",
         "certainty": "chac"},
        {"id": "nhan_vien", "kind": "thuc_the", "name": "Nhân viên", "definition": "Người xử lý",
         "file": "nghiep-vu.md", "quote": "Nhân viên tiếp nhận hồ sơ, ghi nhận ngày uỷ quyền và theo dõi trạng thái hồ sơ.",
         "certainty": "chac"},
        {"id": "ho_so", "kind": "thuc_the", "name": "Hồ sơ", "definition": "Hồ sơ của hộ",
         "file": "nghiep-vu.md", "quote": "Nhân viên tiếp nhận hồ sơ, ghi nhận ngày uỷ quyền và theo dõi trạng thái hồ sơ.",
         "certainty": "chac"},
        {"id": "hoa_don", "kind": "thuc_the", "name": "Hoá đơn", "definition": "Chứng từ bán hàng",
         "file": "nghiep-vu.md", "quote": "Hoá đơn ghi nhận tổng tiền bán hàng trong từng kỳ khai.",
         "certainty": "chac"},
        {"id": "to_khai", "kind": "thuc_the", "name": "Tờ khai", "definition": "Tờ khai thuế",
         "file": "nghiep-vu.md", "quote": "Tờ khai thuế có trạng thái xử lý riêng theo từng kỳ khai.",
         "certainty": "chac"},
        {"id": "ky_khai", "kind": "thuc_the", "name": "Kỳ khai", "definition": "Kỳ kê khai",
         "file": "nghiep-vu.md", "quote": "Hoá đơn ghi nhận tổng tiền bán hàng trong từng kỳ khai.",
         "certainty": "chac"},
        {"id": "ma_so_thue", "kind": "thuoc_tinh", "name": "Mã số thuế", "definition": "Mã thuế của hộ",
         "note": "Thuộc Hộ kinh doanh.",
         "file": "nghiep-vu.md", "quote": "Hộ kinh doanh đăng ký mã số thuế và chọn gói dịch vụ khi làm việc với đại lý.",
         "certainty": "chac"},
        {"id": "goi_dich_vu", "kind": "thuoc_tinh", "name": "Gói dịch vụ", "definition": "Gói đăng ký",
         "note": "Thuộc Hộ kinh doanh.",
         "file": "nghiep-vu.md", "quote": "Hộ kinh doanh đăng ký mã số thuế và chọn gói dịch vụ khi làm việc với đại lý.",
         "certainty": "chac"},
        {"id": "ngay_uy_quyen", "kind": "thuoc_tinh", "name": "Ngày uỷ quyền", "definition": "Ngày ký uỷ quyền",
         "note": "Thuộc Hồ sơ.",
         "file": "nghiep-vu.md", "quote": "Nhân viên tiếp nhận hồ sơ, ghi nhận ngày uỷ quyền và theo dõi trạng thái hồ sơ.",
         "certainty": "chac"},
        {"id": "tong_tien", "kind": "thuoc_tinh", "name": "Tổng tiền", "definition": "Tổng tiền hoá đơn",
         "note": "Thuộc Hoá đơn.",
         "file": "nghiep-vu.md", "quote": "Hoá đơn ghi nhận tổng tiền bán hàng trong từng kỳ khai.",
         "certainty": "chac"},
        {"id": "trang_thai_hs", "kind": "trang_thai", "name": "Trạng thái", "definition": "Trạng thái hồ sơ",
         "note": "Thuộc Hồ sơ.",
         "file": "nghiep-vu.md", "quote": "Nhân viên tiếp nhận hồ sơ, ghi nhận ngày uỷ quyền và theo dõi trạng thái hồ sơ.",
         "certainty": "chac"},
        {"id": "trang_thai_tk", "kind": "trang_thai", "name": "Trạng thái", "definition": "Trạng thái tờ khai",
         "note": "Thuộc Tờ khai.",
         "file": "nghiep-vu.md", "quote": "Tờ khai thuế có trạng thái xử lý riêng theo từng kỳ khai.",
         "certainty": "chac"},
        {"id": "nguoi_dung_ten", "kind": "thuoc_tinh", "name": "Người đứng tên hộ", "definition": "Chủ hộ kinh doanh",
         "note": "Thuộc Hộ kinh doanh.",
         "file": "nghiep-vu.md", "quote": "Khách hàng có thể hỏi về mức chiết khấu hoặc mã người đứng tên hộ.",
         "certainty": "chac"},
        {"id": "muc_chiet_khau", "kind": "thuoc_tinh", "name": "Mức chiết khấu", "definition": "Không có cột",
         "note": "Thuộc Hoá đơn.",
         "file": "nghiep-vu.md", "quote": "Khách hàng có thể hỏi về mức chiết khấu hoặc mã người đứng tên hộ.",
         "certainty": "chac"},
        {"id": "luat_khong_anh_xa", "kind": "luat", "name": "Hộ kinh doanh", "definition": "Mục luật bị bỏ qua",
         "file": "nghiep-vu.md", "quote": "Hộ kinh doanh đăng ký mã số thuế và chọn gói dịch vụ khi làm việc với đại lý.",
         "certainty": "chac"},
    ]))
    return "mau"


def test_chuan_hoa_ten():
    assert extract.chuan_hoa_ten("tbl_HKD") == "ho kinh doanh"
    assert extract.chuan_hoa_ten("tb_KH") == "khach hang"
    assert extract.chuan_hoa_ten("t_HD") == "hoa don"
    assert extract.chuan_hoa_ten("MaSoThue") == "ma so thue"
    assert extract.chuan_hoa_ten("MST") == "ma so thue"
    assert extract.chuan_hoa_ten("Hộ kinh doanh") == "ho kinh doanh"
    assert extract.chuan_hoa_ten("GoiDV") == "goi dich vu"
    assert extract.chuan_hoa_ten("MaNV_PT") == "ma nhan vien phu trach"
    assert extract.chuan_hoa_ten("NgayUQ") == "ngay uy quyen"
    assert extract.chuan_hoa_ten("tbl_KyKhai") == "ky khai"


def test_lop_luat_tren_he_thong_cu(bo_mau):
    mong_doi = {
        "ho_kinh_doanh": "tbl_HKD",
        "nhan_vien": "tbl_NV",
        "ho_so": "tbl_HS",
        "hoa_don": "tbl_HD",
        "to_khai": "tbl_TK",
        "ky_khai": "tbl_KyKhai",
        "ma_so_thue": "tbl_HKD.MST",
        "goi_dich_vu": "tbl_HKD.GoiDV",
        "ngay_uy_quyen": "tbl_HS.NgayUQ",
        "tong_tien": "tbl_HD.TongTien",
        "trang_thai_hs": "tbl_HS.TrangThai",
        "trang_thai_tk": "tbl_TK.TrangThai",
    }
    kq = extract.de_xuat_anh_xa(bo_mau, dung_llm=False)
    assert kq["luat"] == len(mong_doi)
    assert kq["llm"] == 0
    assert kq["added"] == len(mong_doi)
    assert kq["rejected"] == []

    doc = store.load(bo_mau)
    anh_xa = {i["muc"]: i["cot"] for i in doc["items"] if i["kind"] == "anh_xa"}
    assert anh_xa == mong_doi
    for i in doc["items"]:
        if i["kind"] == "anh_xa":
            assert i["note"] == "luat"
            assert i["source"]["file"] == "nghiep-vu.md"
            assert i["source_ct"]["file"] == "he-thong-cu.cau-truc"

    # Chạy lại lần 2: các mục đã có ánh xạ không bị đề xuất lại
    kq2 = extract.de_xuat_anh_xa(bo_mau, dung_llm=False)
    assert kq2 == {"luat": 0, "llm": 0, "added": 0, "skipped": 0, "rejected": []}


def test_bo_qua_muc_tu_cau_truc(bo_mau):
    # Thêm một mục lấy trực tiếp từ tệp .cau-truc
    extract.propose(bo_mau, ["he-thong-cu.cau-truc"], runner=_runner_items([
        {"id": "hkd_tu_ct", "kind": "thuc_the", "name": "Hộ kinh doanh", "definition": "Bảng HKD",
         "file": "he-thong-cu.cau-truc", "quote": "BẢNG tbl_HKD (bảng, 7 cột) — Hộ kinh doanh",
         "certainty": "chac"},
    ]))
    kq = extract.de_xuat_anh_xa(bo_mau, dung_llm=False, ids=["hkd_tu_ct"])
    assert kq == {"luat": 0, "llm": 0, "added": 0, "skipped": 0, "rejected": []}
    doc = store.load(bo_mau)
    assert all(i.get("muc") != "hkd_tu_ct" for i in doc["items"] if i["kind"] == "anh_xa")


def test_lop_llm_nhan_mot_loai_mot(bo_mau):
    # Chạy luật trước để còn lại 2 mục chưa khớp: nguoi_dung_ten và muc_chiet_khau
    extract.de_xuat_anh_xa(bo_mau, dung_llm=False)
    prompts: list[str] = []

    def runner_gia(prompt: str) -> str:
        prompts.append(prompt)
        return json.dumps({
            "anh_xa": [
                {
                    "muc": "nguoi_dung_ten",
                    "cot": "tbl_HKD.TenChuHo",
                    "quote": "Khách hàng có thể hỏi về mức chiết khấu hoặc mã người đứng tên hộ.",
                    "note": "Chủ hộ đứng tên",
                },
                {
                    "muc": "muc_chiet_khau",
                    "cot": "tbl_HD.ChietKhauBia",
                    "quote": "Khách hàng có thể hỏi về mức chiết khấu hoặc mã người đứng tên hộ.",
                    "note": "Bịa cột",
                },
            ]
        }, ensure_ascii=False)

    kq = extract.de_xuat_anh_xa(bo_mau, runner=runner_gia, dung_llm=True)
    assert len(prompts) == 1
    # Mục đã khớp luật không được gửi lại cho LLM
    assert "ho_kinh_doanh" not in prompts[0]
    assert "nguoi_dung_ten" in prompts[0]
    assert "CỘT tbl_HKD.TenChuHo" in prompts[0]
    assert kq["luat"] == 0
    assert kq["llm"] == 2
    assert kq["added"] == 1
    assert len(kq["rejected"]) == 1
    assert "không có trong cấu trúc" in kq["rejected"][0]["reason"]
    doc = store.load(bo_mau)
    ax = {i["muc"]: i["cot"] for i in doc["items"] if i["kind"] == "anh_xa"}
    assert ax["nguoi_dung_ten"] == "tbl_HKD.TenChuHo"
    assert "muc_chiet_khau" not in ax


def test_viet_tat_cua_bo_de_ban_mac_dinh_va_tep_hong(bo_mau):
    tep = config.domain_dir(bo_mau) / "viet_tat.yaml"
    tep.write_text("DV: don vi\nDKKD: dang ky kinh doanh\n", encoding="utf-8")
    vt = extract.doc_viet_tat(bo_mau)
    assert vt["dv"] == "don vi"
    assert vt["dkkd"] == "dang ky kinh doanh"
    assert vt["hkd"] == "ho kinh doanh"
    assert extract.chuan_hoa_ten("GoiDV", vt) == "goi don vi"
    assert extract.chuan_hoa_ten("tbl_DKKD", vt) == "dang ky kinh doanh"

    # Tệp hỏng: bỏ qua bản của bộ, vẫn dùng bản mặc định
    tep.write_text(": [broken yaml\n", encoding="utf-8")
    vt2 = extract.doc_viet_tat(bo_mau)
    assert vt2["dv"] == "dich vu"
    assert "dkkd" not in vt2
    kq = extract.de_xuat_anh_xa(bo_mau, dung_llm=False, ids=["ho_kinh_doanh"])
    assert kq["added"] == 1


def test_route_de_xuat_anh_xa(bo_mau):
    same = {"sec-fetch-site": "same-origin"}
    with TestClient(app, base_url="http://127.0.0.1:8030") as c:
        # Bộ chưa có → 400
        assert c.post("/api/khong-co/anh-xa/de-xuat", json={"dung_llm": False}, headers=same).status_code == 400

        # Bộ chưa có cấu trúc → 400
        store.create("rong", "Rỗng")
        assert c.post("/api/rong/anh-xa/de-xuat", json={"dung_llm": False}, headers=same).status_code == 400

        # Bộ hợp lệ → 200 và chạy job nền
        r = c.post(f"/api/{bo_mau}/anh-xa/de-xuat", json={"dung_llm": False}, headers=same)
        assert r.status_code in (200, 202)
        assert r.json() == {"state": "dang_chay"}
        st = _cho_xong(bo_mau)
        assert st["state"] == "xong"
        assert st["loai"] == "anh_xa"
        assert st["result"]["luat"] == 12
        assert st["result"]["added"] == 12
        assert st["by"] == "nguoi-duyet"
