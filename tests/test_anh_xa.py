"""T2: mục `anh_xa` nối một mục nghiệp vụ với một bảng/cột, có hai căn cứ (câu trích tài liệu + dòng cấu trúc)."""
import json

import pytest

from studio import cau_truc, extract, query, rdf, sources, store

SQL = """CREATE TABLE tbl_HKD (MaHKD INT PRIMARY KEY, TenHKD NVARCHAR(200) NOT NULL, GoiDV VARCHAR(10));
CREATE TABLE tbl_HS (MaHS INT PRIMARY KEY, MaHKD INT REFERENCES tbl_HKD(MaHKD),
  TrangThai VARCHAR(10) CHECK (TrangThai IN ('Nhap','DaNop')));"""
TL = ("# Quy trình\n\nHộ kinh doanh đăng ký gói dịch vụ khi ký hợp đồng.\n"
      "Mỗi hồ sơ thuế của hộ đi qua các trạng thái nháp và đã nộp.\n")


def _runner(items):
    return lambda prompt: json.dumps({"items": items}, ensure_ascii=False)


@pytest.fixture
def bo():
    store.create("thu", "Thử")
    sources.add("thu", "qt.md", TL.encode())
    cau_truc.luu("thu", "he-thong", cau_truc.doc_sql("he-thong.sql", SQL.encode()))
    extract.propose("thu", ["qt.md"], runner=_runner([
        {"id": "ho_kinh_doanh", "kind": "thuc_the", "name": "Hộ kinh doanh", "definition": "Khách hàng",
         "file": "qt.md", "quote": "Hộ kinh doanh đăng ký gói dịch vụ khi ký hợp đồng.", "certainty": "chac"},
        {"id": "goi_dich_vu", "kind": "thuoc_tinh", "name": "Gói dịch vụ", "definition": "Gói hộ đăng ký",
         "file": "qt.md", "quote": "Hộ kinh doanh đăng ký gói dịch vụ khi ký hợp đồng.", "certainty": "chac"},
    ]))
    return "thu"


def _ax(muc="ho_kinh_doanh", cot="tbl_HKD", quote="Hộ kinh doanh đăng ký gói dịch vụ", **kw):
    return dict({"muc": muc, "cot": cot, "file": "qt.md", "quote": quote}, **kw)


def _them(bo, raw):
    return extract.them_anh_xa(bo, raw)


def test_nhan_anh_xa_bang_va_cot(bo):
    kq = _them(bo, [_ax(), _ax(muc="goi_dich_vu", cot="tbl_HKD.GoiDV")])
    assert kq["added"] == 2 and kq["rejected"] == []
    doc = store.load(bo)
    a = next(i for i in doc["items"] if i["kind"] == "anh_xa" and i["cot"] == "tbl_HKD")
    assert a["muc"] == "ho_kinh_doanh" and a["status"] == "de_xuat"
    assert a["source"]["file"] == "qt.md" and a["source"]["line"] == 3
    assert a["source_ct"]["file"] == "he-thong.cau-truc"
    assert a["source_ct"]["quote"] == "BẢNG tbl_HKD"
    assert a["source_ct"]["sha256"] == sources.ma_bam(sources.text_of(bo, "he-thong.cau-truc"))
    c = next(i for i in doc["items"] if i["kind"] == "anh_xa" and i["cot"] == "tbl_HKD.GoiDV")
    assert c["source_ct"]["quote"] == "CỘT tbl_HKD.GoiDV: VARCHAR(10)"
    # bản tài liệu cấu trúc được ghim, để lần cập nhật sau so được vùng đổi
    assert sources.ban_ghim(bo, c["source_ct"]["sha256"]) is not None


@pytest.mark.parametrize("raw,ly_do", [
    (_ax(muc="khong_co"), "mục không có"),
    (_ax(cot="tbl_KhongCo"), "không có trong cấu trúc"),
    (_ax(cot="tbl_HKD.KhongCo"), "không có trong cấu trúc"),
    (_ax(quote="câu này không có trong tài liệu nào"), "câu trích không có"),
    (_ax(cot="tbl_HKD.GoiDV", quote_ct="CỘT tbl_HKD.GoiDV"), "dòng cấu trúc"),
    (_ax(cot="tbl_HKD.GoiDV", quote_ct="CỘT tbl_HKD.TenHKD: NVARCHAR(200), không rỗng"), "dòng cấu trúc"),
])
def test_loai(bo, raw, ly_do):
    kq = _them(bo, [raw])
    assert kq["added"] == 0
    assert ly_do in kq["rejected"][0]["reason"]


def test_quote_ct_dung_nguyen_dong_thi_nhan(bo):
    kq = _them(bo, [_ax(cot="tbl_HKD.GoiDV", quote_ct="CỘT tbl_HKD.GoiDV: VARCHAR(10)")])
    assert kq["added"] == 1


def test_khong_anh_xa_toi_anh_xa_hay_muc_tu_cau_truc(bo):
    _them(bo, [_ax()])
    ma = next(i["id"] for i in store.load(bo)["items"] if i["kind"] == "anh_xa")
    kq = _them(bo, [_ax(muc=ma)])
    assert kq["added"] == 0 and "không ánh xạ được" in kq["rejected"][0]["reason"]


def test_propose_thuong_khong_tao_duoc_anh_xa(bo):
    extract.propose(bo, ["qt.md"], runner=_runner([
        {"id": "ax", "kind": "anh_xa", "name": "x", "file": "qt.md",
         "quote": "Hộ kinh doanh đăng ký gói dịch vụ khi ký hợp đồng."}]))
    assert all(i["kind"] != "anh_xa" for i in store.load(bo)["items"])


def _chot(bo):
    doc = store.load(bo)
    store.duyet_tat_ca(bo, [i["id"] for i in doc["items"]], by="po")
    return store.freeze(bo, "v", "po")["version"]


def test_ban_chot_va_mcp(bo):
    _them(bo, [_ax(), _ax(muc="goi_dich_vu", cot="tbl_HKD.GoiDV")])
    n = _chot(bo)
    snap = store._snapshot(bo, n)
    a = next(v for v in snap.values() if v["kind"] == "anh_xa" and v["cot"] == "tbl_HKD")
    assert a["muc"] == "ho_kinh_doanh" and a["source_ct"]["quote"] == "BẢNG tbl_HKD"
    # mục thường không có thêm khoá rỗng (giữ dạng bản chốt cũ)
    assert "muc" not in snap["ho_kinh_doanh"] and "source_ct" not in snap["ho_kinh_doanh"]
    r = query.xem_muc(bo, "ho_kinh_doanh")["ket_qua"]
    assert [x["cot"] for x in r["anh_xa"]] == ["tbl_HKD"]
    assert r["anh_xa"][0]["nguon_cau_truc"]["trich"] == "BẢNG tbl_HKD"
    # tìm theo từ khoá không trả mục ánh xạ (đã có trong xem_muc của mục nghiệp vụ)
    assert all(x["loai"] != "anh_xa" for x in query.tim(bo, "hộ kinh doanh")["ket_qua"])
    y = store.version_yaml(bo, n)
    assert "mappings:" in y and "tbl_HKD.GoiDV" in y


def test_yaml_khong_doi_khi_khong_co_anh_xa(bo):
    assert "mappings" not in store.export_yaml(bo)


def test_anh_xa_treo_khi_muc_bi_bo(bo):
    _them(bo, [_ax(), _ax(muc="goi_dich_vu", cot="tbl_HKD.GoiDV")])
    doc = store.load(bo)
    store.duyet_tat_ca(bo, [i["id"] for i in doc["items"] if i["id"] != "goi_dich_vu"], by="po")
    store.decide(bo, "goi_dich_vu", "bo", by="po")
    n = store.freeze(bo, "v", "po")["version"]
    snap = store._snapshot(bo, n)
    assert [v["cot"] for v in snap.values() if v["kind"] == "anh_xa"] == ["tbl_HKD"]
    _, ban = query.ban_chot(bo, n)
    assert all(v.get("muc") != "goi_dich_vu" for v in ban.values())


def test_anh_xa_treo_trong_ban_chot_cu_bi_an(bo):
    # bản chốt ghi tay có anh_xa trỏ tới mục không có: query và rdf đều ẩn
    _them(bo, [_ax()])
    n = _chot(bo)
    f = store._vdir(bo) / f"v{n}.json"
    snap = json.loads(f.read_text(encoding="utf-8"))
    snap.pop("ho_kinh_doanh")
    f.write_text(json.dumps(snap, ensure_ascii=False), encoding="utf-8")
    _, ban = query.ban_chot(bo, n)
    assert all(v["kind"] != "anh_xa" for v in ban.values())


def test_rdf_mapsto_qua_shacl(bo):
    pytest.importorskip("pyshacl")
    _them(bo, [_ax(), _ax(muc="goi_dich_vu", cot="tbl_HKD.GoiDV")])
    n = _chot(bo)
    ttl = rdf.version_ttl(bo, n)
    assert "mapsTo" in ttl and '"tbl_HKD.GoiDV"' in ttl
    assert "anh_xa_" not in ttl  # node ánh xạ riêng không xuất
    dat, bao_cao = rdf.kiem_shacl(ttl)
    assert dat, bao_cao


def test_diff_so_cot(bo):
    _them(bo, [_ax(muc="goi_dich_vu", cot="tbl_HKD.GoiDV")])
    n = _chot(bo)
    doc = store.load(bo)
    a = next(i for i in doc["items"] if i["kind"] == "anh_xa")
    a["cot"] = "tbl_HKD.TenHKD"
    store._save(bo, doc)
    ch = store.diff(bo, n)["changed"]
    assert ch and "cot" in ch[0]["fields"]


def test_dong_cua_cot_bang_co_dau_cham_va_tien_to():
    vb = ("BẢNG ban.kh (bảng, 1 cột)\nCỘT ban.kh.id: int\nBẢNG kh (bảng, 2 cột)\nCỘT kh.id: int\n"
          "CỘT kh.id2: int")
    assert extract.dong_cua_cot(vb, "ban.kh") == (1, "BẢNG ban.kh")
    assert extract.dong_cua_cot(vb, "ban.kh.id") == (2, "CỘT ban.kh.id: int")
    assert extract.dong_cua_cot(vb, "kh") == (3, "BẢNG kh")
    assert extract.dong_cua_cot(vb, "kh.id") == (4, "CỘT kh.id: int")  # không nhầm sang kh.id2
