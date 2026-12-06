"""T1: Xuất bản chốt ra OWL 2 tối thiểu (lớp, thuộc tính, domain/range) và thống kê."""
import json

import pytest
from fastapi.testclient import TestClient
from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.namespace import OWL, RDF, RDFS, SKOS, XSD

from studio import auth, cau_truc, extract, rdf, sources, store, tai_khoan
from studio.app import app

OS = Namespace("urn:onto:vocab#")

SQL = """CREATE TABLE tbl_HKD (
    MaHKD INT PRIMARY KEY,
    MST VARCHAR(13) NOT NULL,
    DoanhThu DECIMAL(18,2)
);"""

TL = (
    "# Quy định hộ kinh doanh\n\n"
    "Hộ kinh doanh có mã số thuế và doanh thu hằng năm.\n"
    "Nhân viên làm việc tại hộ kinh doanh.\n"
    "Hộ kinh doanh có trạng thái hoạt động.\n"
    "Luật thuế áp dụng cho hộ kinh doanh.\n"
)


def _runner(items):
    return lambda prompt: json.dumps({"items": items}, ensure_ascii=False)


def _g(ttl: str) -> Graph:
    g = Graph()
    g.parse(data=ttl, format="turtle")
    return g


def _chot(bo: str) -> int:
    doc = store.load(bo)
    store.duyet_tat_ca(bo, [i["id"] for i in doc["items"]], by="po")
    return store.freeze(bo, "v1", "po")["version"]


def _dung_bo_nho(bo: str = "thu") -> int:
    """Dựng bộ nhỏ theo khuôn test_anh_xa: 2 thực thể, 2 quan hệ, 3 thuộc tính, trạng thái, luật, ánh xạ."""
    store.create(bo, "Thử OWL")
    sources.add(bo, "qt.md", TL.encode())
    cau_truc.luu(bo, "he-thong", cau_truc.doc_sql("he-thong.sql", SQL.encode()))
    extract.propose(bo, ["qt.md"], runner=_runner([
        {"id": "ho_kinh_doanh", "kind": "thuc_the", "name": "Hộ kinh doanh", "definition": "Đơn vị kinh doanh cá thể",
         "file": "qt.md", "quote": "Hộ kinh doanh có mã số thuế và doanh thu hằng năm.", "certainty": "chac"},
        {"id": "nhan_vien", "kind": "thuc_the", "name": "Nhân viên", "definition": "Người lao động",
         "file": "qt.md", "quote": "Nhân viên làm việc tại hộ kinh doanh.", "certainty": "chac"},
        {"id": "lam_viec_tai", "kind": "quan_he", "name": "Làm việc tại", "definition": "Nhân viên làm tại hộ",
         "from": "nhan_vien", "to": "ho_kinh_doanh",
         "file": "qt.md", "quote": "Nhân viên làm việc tại hộ kinh doanh.", "certainty": "chac"},
        {"id": "trang_thai_hoat_dong", "kind": "trang_thai", "name": "Hoạt động", "definition": "Đang kinh doanh",
         "file": "qt.md", "quote": "Hộ kinh doanh có trạng thái hoạt động.", "certainty": "chac"},
        {"id": "co_trang_thai", "kind": "quan_he", "name": "Có trạng thái", "definition": "",
         "from": "ho_kinh_doanh", "to": "trang_thai_hoat_dong",
         "file": "qt.md", "quote": "Hộ kinh doanh có trạng thái hoạt động.", "certainty": "chac"},
        {"id": "luat_thue", "kind": "luat", "name": "Luật thuế", "definition": "Quy tắc tính thuế",
         "file": "qt.md", "quote": "Luật thuế áp dụng cho hộ kinh doanh.", "certainty": "chac"},
        {"id": "ap_dung_luat", "kind": "quan_he", "name": "Áp dụng luật", "definition": "",
         "from": "ho_kinh_doanh", "to": "luat_thue",
         "file": "qt.md", "quote": "Luật thuế áp dụng cho hộ kinh doanh.", "certainty": "chac"},
        {"id": "mst", "kind": "thuoc_tinh", "name": "Mã số thuế", "definition": "Mã định danh thuế",
         "file": "qt.md", "quote": "Hộ kinh doanh có mã số thuế và doanh thu hằng năm.", "certainty": "chac"},
        {"id": "doanh_thu", "kind": "thuoc_tinh", "name": "Doanh thu", "definition": "Tổng thu hằng năm",
         "file": "qt.md", "quote": "Hộ kinh doanh có mã số thuế và doanh thu hằng năm.", "certainty": "chac"},
        {"id": "ghi_chu", "kind": "thuoc_tinh", "name": "Ghi chú", "definition": "Thuộc tính không ánh xạ",
         "file": "qt.md", "quote": "Hộ kinh doanh có mã số thuế và doanh thu hằng năm.", "certainty": "chac"},
        {"id": "lien_quan_tt", "kind": "quan_he", "name": "Liên quan thuộc tính", "definition": "",
         "from": "ho_kinh_doanh", "to": "mst",
         "file": "qt.md", "quote": "Hộ kinh doanh có mã số thuế và doanh thu hằng năm.", "certainty": "chac"},
    ]))
    kq = extract.them_anh_xa(bo, [
        {"muc": "ho_kinh_doanh", "cot": "tbl_HKD", "file": "qt.md",
         "quote": "Hộ kinh doanh có mã số thuế và doanh thu hằng năm."},
        {"muc": "mst", "cot": "tbl_HKD.MST", "file": "qt.md",
         "quote": "Hộ kinh doanh có mã số thuế và doanh thu hằng năm."},
        {"muc": "doanh_thu", "cot": "tbl_HKD.DoanhThu", "file": "qt.md",
         "quote": "Hộ kinh doanh có mã số thuế và doanh thu hằng năm."},
    ])
    assert kq["added"] == 3 and kq["rejected"] == []
    return _chot(bo)


def test_owl_co_ban_lop_thuoc_tinh_domain_range():
    n = _dung_bo_nho()
    ttl = rdf.version_owl("thu", n)
    g = _g(ttl)

    # Đúng một owl:Ontology
    onts = list(g.subjects(RDF.type, OWL.Ontology))
    assert onts == [URIRef("urn:onto:thu/owl/v1")]
    assert g.value(onts[0], OWL.versionInfo) == Literal("v1")
    assert g.value(onts[0], RDFS.seeAlso) == URIRef("urn:onto:thu/ban-chot/v1")

    # Đúng hai owl:Class
    hkd = URIRef("urn:onto:thu/muc/ho_kinh_doanh")
    nv = URIRef("urn:onto:thu/muc/nhan_vien")
    classes = set(g.subjects(RDF.type, OWL.Class))
    assert classes == {hkd, nv}
    assert g.value(hkd, RDFS.label) == Literal("Hộ kinh doanh", lang="vi")
    assert g.value(hkd, RDFS.comment) == Literal("Đơn vị kinh doanh cá thể", lang="vi")
    assert g.value(hkd, OS.quote) == Literal("Hộ kinh doanh có mã số thuế và doanh thu hằng năm.")
    assert g.value(hkd, OS.sourceFile) == Literal("qt.md")
    assert (OS.quote, RDF.type, OWL.AnnotationProperty) in g
    assert (OS.sourceFile, RDF.type, OWL.AnnotationProperty) in g

    # Quan hệ thực thể–thực thể có domain và range là hai lớp đó
    qh = URIRef("urn:onto:thu/muc/lam_viec_tai")
    assert (qh, RDF.type, OWL.ObjectProperty) in g
    assert g.value(qh, RDFS.domain) == nv
    assert g.value(qh, RDFS.range) == hkd

    # Quan hệ tới trang_thai, luat, thuoc_tinh không có domain/range và có rdfs:comment ghi lý do
    for ma in ("co_trang_thai", "ap_dung_luat", "lien_quan_tt"):
        p = URIRef(f"urn:onto:thu/muc/{ma}")
        assert (p, RDF.type, OWL.ObjectProperty) in g
        assert list(g.objects(p, RDFS.domain)) == []
        assert list(g.objects(p, RDFS.range)) == []
        assert list(g.objects(p, RDFS.comment))

    # Thuộc tính: mst (domain hkd, range xsd:string), doanh_thu (domain hkd, range xsd:decimal), ghi_chu (không)
    mst = URIRef("urn:onto:thu/muc/mst")
    dt = URIRef("urn:onto:thu/muc/doanh_thu")
    gc = URIRef("urn:onto:thu/muc/ghi_chu")
    for p in (mst, dt, gc):
        assert (p, RDF.type, OWL.DatatypeProperty) in g
    assert g.value(mst, RDFS.domain) == hkd
    assert g.value(mst, RDFS.range) == XSD.string
    assert g.value(dt, RDFS.domain) == hkd
    assert g.value(dt, RDFS.range) == XSD.decimal
    assert list(g.objects(gc, RDFS.domain)) == []
    assert list(g.objects(gc, RDFS.range)) == []

    # Không có tài nguyên nào là luat / trang_thai
    assert (URIRef("urn:onto:thu/muc/trang_thai_hoat_dong"), None, None) not in g
    assert (URIRef("urn:onto:thu/muc/luat_thue"), None, None) not in g

    # Mọi rdfs:domain / rdfs:range của ObjectProperty và rdfs:domain của DatatypeProperty đều trỏ tới owl:Class đã khai
    for p in g.subjects(RDF.type, OWL.ObjectProperty):
        for o in list(g.objects(p, RDFS.domain)) + list(g.objects(p, RDFS.range)):
            assert o in classes
    for p in g.subjects(RDF.type, OWL.DatatypeProperty):
        for o in g.objects(p, RDFS.domain):
            assert o in classes


def test_hai_thuc_the_cung_anh_xa_mot_bang_khong_ghi_domain():
    store.create("trung", "Thử")
    sources.add("trung", "qt.md", TL.encode())
    cau_truc.luu("trung", "he-thong", cau_truc.doc_sql("he-thong.sql", SQL.encode()))
    extract.propose("trung", ["qt.md"], runner=_runner([
        {"id": "ho_kinh_doanh", "kind": "thuc_the", "name": "Hộ kinh doanh", "definition": "",
         "file": "qt.md", "quote": "Hộ kinh doanh có mã số thuế và doanh thu hằng năm.", "certainty": "chac"},
        {"id": "nhan_vien", "kind": "thuc_the", "name": "Nhân viên", "definition": "",
         "file": "qt.md", "quote": "Nhân viên làm việc tại hộ kinh doanh.", "certainty": "chac"},
        {"id": "mst", "kind": "thuoc_tinh", "name": "Mã số thuế", "definition": "",
         "file": "qt.md", "quote": "Hộ kinh doanh có mã số thuế và doanh thu hằng năm.", "certainty": "chac"},
    ]))
    extract.them_anh_xa("trung", [
        {"muc": "ho_kinh_doanh", "cot": "tbl_HKD", "file": "qt.md",
         "quote": "Hộ kinh doanh có mã số thuế và doanh thu hằng năm."},
        {"muc": "nhan_vien", "cot": "tbl_HKD", "file": "qt.md",
         "quote": "Nhân viên làm việc tại hộ kinh doanh."},
        {"muc": "mst", "cot": "tbl_HKD.MST", "file": "qt.md",
         "quote": "Hộ kinh doanh có mã số thuế và doanh thu hằng năm."},
    ])
    n = _chot("trung")
    g = _g(rdf.version_owl("trung", n))
    mst = URIRef("urn:onto:trung/muc/mst")
    assert list(g.objects(mst, RDFS.domain)) == []
    assert g.value(mst, RDFS.range) == XSD.string


def test_iri_lop_trung_skos_concept():
    n = _dung_bo_nho()
    g_owl = _g(rdf.version_owl("thu", n))
    g_skos = _g(rdf.version_ttl("thu", n))
    lop_owl = set(g_owl.subjects(RDF.type, OWL.Class))
    concepts = set(g_skos.subjects(RDF.type, SKOS.Concept))
    assert lop_owl and lop_owl <= concepts


@pytest.mark.parametrize("cot,dong,ky_vong", [
    ("t.c", "CỘT t.c: NVARCHAR(30), không rỗng", XSD.string),
    ("t.c", "CỘT t.c: DECIMAL(18,2)", XSD.decimal),
    ("t.c", "CỘT t.c: numeric(10,2), giá trị: 1 | 2", XSD.decimal),
    ("t.c", "CỘT t.c: TIMESTAMP(6) WITHOUT TIME ZONE", XSD.dateTime),
    ("t.c", "CỘT t.c: bit — chú thích, có phẩy", XSD.boolean),
    ("t.c", "CỘT t.c: chuỗi", XSD.string),
    ("t.c", "CỘT t.c: DATE", None),
    ("t.c", "CỘT t.c: GEOGRAPHY", None),
])
def test_bang_tra_kieu(cot, dong, ky_vong):
    assert rdf._kieu_xsd(cot, dong) == ky_vong


def test_bang_co_schema_khong_lan():
    sql = (
        "CREATE TABLE \"ban.kh\" (id INT PRIMARY KEY);\n"
        "CREATE TABLE kh (id INT PRIMARY KEY);\n"
    )
    store.create("sc", "Thử")
    sources.add("sc", "qt.md", TL.encode())
    cau_truc.luu("sc", "he-thong", cau_truc.doc_sql("he-thong.sql", sql.encode()))
    extract.propose("sc", ["qt.md"], runner=_runner([
        {"id": "kh_ban", "kind": "thuc_the", "name": "Khách bán", "definition": "",
         "file": "qt.md", "quote": "Hộ kinh doanh có mã số thuế và doanh thu hằng năm.", "certainty": "chac"},
        {"id": "kh_thuong", "kind": "thuc_the", "name": "Khách thường", "definition": "",
         "file": "qt.md", "quote": "Nhân viên làm việc tại hộ kinh doanh.", "certainty": "chac"},
        {"id": "ma_ban", "kind": "thuoc_tinh", "name": "Mã khách bán", "definition": "",
         "file": "qt.md", "quote": "Hộ kinh doanh có mã số thuế và doanh thu hằng năm.", "certainty": "chac"},
        {"id": "ma_thuong", "kind": "thuoc_tinh", "name": "Mã khách thường", "definition": "",
         "file": "qt.md", "quote": "Nhân viên làm việc tại hộ kinh doanh.", "certainty": "chac"},
    ]))
    kq = extract.them_anh_xa("sc", [
        {"muc": "kh_ban", "cot": "ban.kh", "file": "qt.md",
         "quote": "Hộ kinh doanh có mã số thuế và doanh thu hằng năm."},
        {"muc": "kh_thuong", "cot": "kh", "file": "qt.md",
         "quote": "Nhân viên làm việc tại hộ kinh doanh."},
        {"muc": "ma_ban", "cot": "ban.kh.id", "file": "qt.md",
         "quote": "Hộ kinh doanh có mã số thuế và doanh thu hằng năm."},
        {"muc": "ma_thuong", "cot": "kh.id", "file": "qt.md",
         "quote": "Nhân viên làm việc tại hộ kinh doanh."},
    ])
    assert kq["added"] == 4
    n = _chot("sc")
    g = _g(rdf.version_owl("sc", n))
    assert g.value(URIRef("urn:onto:sc/muc/ma_ban"), RDFS.domain) == URIRef("urn:onto:sc/muc/kh_ban")
    assert g.value(URIRef("urn:onto:sc/muc/ma_thuong"), RDFS.domain) == URIRef("urn:onto:sc/muc/kh_thuong")
    assert g.value(URIRef("urn:onto:sc/muc/ma_ban"), RDFS.range) == XSD.integer


def test_domain_va_range_nhieu_bang_nhieu_cot():
    sql = (
        "CREATE TABLE b1 (c_str VARCHAR(20), c_mix VARCHAR(20));\n"
        "CREATE TABLE b2 (c_str VARCHAR(20), c_mix INT);\n"
        "CREATE TABLE b3 (c_str VARCHAR(20));\n"
    )
    store.create("nb", "Thử")
    sources.add("nb", "qt.md", TL.encode())
    cau_truc.luu("nb", "he-thong", cau_truc.doc_sql("he-thong.sql", sql.encode()))
    extract.propose("nb", ["qt.md"], runner=_runner([
        {"id": "lop_a", "kind": "thuc_the", "name": "Lớp A", "definition": "",
         "file": "qt.md", "quote": "Hộ kinh doanh có mã số thuế và doanh thu hằng năm.", "certainty": "chac"},
        {"id": "tt_cung_lop", "kind": "thuoc_tinh", "name": "Cùng lớp", "definition": "",
         "file": "qt.md", "quote": "Hộ kinh doanh có mã số thuế và doanh thu hằng năm.", "certainty": "chac"},
        {"id": "tt_mot_khong_lop", "kind": "thuoc_tinh", "name": "Một không lớp", "definition": "",
         "file": "qt.md", "quote": "Hộ kinh doanh có mã số thuế và doanh thu hằng năm.", "certainty": "chac"},
        {"id": "tt_lech_kieu", "kind": "thuoc_tinh", "name": "Lệch kiểu", "definition": "",
         "file": "qt.md", "quote": "Hộ kinh doanh có mã số thuế và doanh thu hằng năm.", "certainty": "chac"},
    ]))
    kq = extract.them_anh_xa("nb", [
        {"muc": "lop_a", "cot": "b1", "file": "qt.md",
         "quote": "Hộ kinh doanh có mã số thuế và doanh thu hằng năm."},
        {"muc": "lop_a", "cot": "b2", "file": "qt.md",
         "quote": "Hộ kinh doanh có mã số thuế và doanh thu hằng năm."},
        # Hai bảng cùng một lớp → có domain và range
        {"muc": "tt_cung_lop", "cot": "b1.c_str", "file": "qt.md",
         "quote": "Hộ kinh doanh có mã số thuế và doanh thu hằng năm."},
        {"muc": "tt_cung_lop", "cot": "b2.c_str", "file": "qt.md",
         "quote": "Hộ kinh doanh có mã số thuế và doanh thu hằng năm."},
        # Một bảng có lớp (b1), một bảng không có lớp (b3) → không domain
        {"muc": "tt_mot_khong_lop", "cot": "b1.c_str", "file": "qt.md",
         "quote": "Hộ kinh doanh có mã số thuế và doanh thu hằng năm."},
        {"muc": "tt_mot_khong_lop", "cot": "b3.c_str", "file": "qt.md",
         "quote": "Hộ kinh doanh có mã số thuế và doanh thu hằng năm."},
        # Hai cột VARCHAR và INT → không range (nhưng cùng lớp nên có domain)
        {"muc": "tt_lech_kieu", "cot": "b1.c_mix", "file": "qt.md",
         "quote": "Hộ kinh doanh có mã số thuế và doanh thu hằng năm."},
        {"muc": "tt_lech_kieu", "cot": "b2.c_mix", "file": "qt.md",
         "quote": "Hộ kinh doanh có mã số thuế và doanh thu hằng năm."},
    ])
    assert kq["added"] == 8
    n = _chot("nb")
    g = _g(rdf.version_owl("nb", n))
    lop_a = URIRef("urn:onto:nb/muc/lop_a")
    assert g.value(URIRef("urn:onto:nb/muc/tt_cung_lop"), RDFS.domain) == lop_a
    assert g.value(URIRef("urn:onto:nb/muc/tt_cung_lop"), RDFS.range) == XSD.string
    assert list(g.objects(URIRef("urn:onto:nb/muc/tt_mot_khong_lop"), RDFS.domain)) == []
    assert g.value(URIRef("urn:onto:nb/muc/tt_mot_khong_lop"), RDFS.range) == XSD.string
    assert g.value(URIRef("urn:onto:nb/muc/tt_lech_kieu"), RDFS.domain) == lop_a
    assert list(g.objects(URIRef("urn:onto:nb/muc/tt_lech_kieu"), RDFS.range)) == []


def test_muc_thieu_truong_khong_sinh_literal_rong():
    store.create("thieu", "Thử")
    store.add_items("thieu", [
        {"id": "e1", "kind": "thuc_the", "name": "", "definition": "", "certainty": "chac", "note": ""},
        {"id": "a1", "kind": "thuoc_tinh", "name": "tạm", "certainty": "chac", "note": "",
         "source": {"file": "", "quote": ""}},
    ])
    n = _chot("thieu")
    # Bỏ hẳn các khoá definition, name, source trong ảnh chụp bản chốt
    f = store._vdir("thieu") / f"v{n}.json"
    snap = json.loads(f.read_text(encoding="utf-8"))
    snap["e1"].pop("definition", None)
    snap["e1"].pop("source", None)
    snap["a1"].pop("name", None)
    snap["a1"].pop("definition", None)
    f.write_text(json.dumps(snap, ensure_ascii=False), encoding="utf-8")

    g = _g(rdf.version_owl("thieu", n))
    e1 = URIRef("urn:onto:thieu/muc/e1")
    a1 = URIRef("urn:onto:thieu/muc/a1")
    assert g.value(e1, RDFS.label) == Literal("e1", lang="vi")
    assert g.value(a1, RDFS.label) == Literal("a1", lang="vi")
    for s in (e1, a1):
        assert list(g.objects(s, RDFS.comment)) == []
        assert list(g.objects(s, OS.quote)) == []
        assert list(g.objects(s, OS.sourceFile)) == []
    for _, _, o in g:
        if isinstance(o, Literal):
            assert str(o) != ""


def test_owl_thong_ke():
    n = _dung_bo_nho()
    tk = rdf.owl_thong_ke("thu", n)
    assert tk == {
        "lop": 2,
        "object_prop": 4,
        "co_domain_range": 1,
        "datatype_prop": 3,
        "dp_co_domain": 2,
        "dp_co_range": 2,
    }
    with pytest.raises(ValueError):
        rdf.owl_thong_ke("thu", 9)


def test_api_owl_va_quyen(monkeypatch):
    n = _dung_bo_nho()
    c = TestClient(app, base_url="http://127.0.0.1:8030")

    # GET và HEAD 200, content-type text/turtle
    r = c.get(f"/api/thu/versions/{n}.owl.ttl")
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/turtle")
    g = _g(r.text)
    assert (URIRef("urn:onto:thu/owl/v1"), RDF.type, OWL.Ontology) in g

    rh = c.head(f"/api/thu/versions/{n}.owl.ttl")
    assert rh.status_code == 200
    assert rh.headers["content-type"].startswith("text/turtle")
    assert rh.content == b""

    # Bản chốt không có → 400
    assert c.get("/api/thu/versions/9.owl.ttl").status_code == 400

    # Route SKOS cũ vẫn trả SKOS (không bị route OWL nuốt)
    r_skos = c.get(f"/api/thu/versions/{n}.ttl")
    assert r_skos.status_code == 200
    g_skos = _g(r_skos.text)
    assert (URIRef("urn:onto:thu/ban-chot/v1"), RDF.type, SKOS.ConceptScheme) in g_skos
    assert not list(g_skos.subjects(RDF.type, OWL.Ontology))

    # Chế độ server: người quyền xem nhận 200 cho cả GET và HEAD
    url = "https://studio.example.com"
    monkeypatch.setenv("ONTO_MODE", "server")
    monkeypatch.setenv("ONTO_SECRET_KEY", "k" * 40)
    monkeypatch.setenv("ONTO_PUBLIC_URL", url + "/")
    monkeypatch.setenv("ONTO_MODEL_PROVIDER", "anthropic")
    tai_khoan.them("xem1", "MatKhauThu123!", "xem")
    with TestClient(app, base_url=url) as sc:
        assert sc.get(f"/api/thu/versions/{n}.owl.ttl").status_code == 401
        login = sc.post("/api/dang-nhap", json={"ten": "xem1", "mat_khau": "MatKhauThu123!"},
                        headers={"origin": url})
        assert login.status_code == 200
        assert sc.get(f"/api/thu/versions/{n}.owl.ttl").status_code == 200
        assert sc.head(f"/api/thu/versions/{n}.owl.ttl").status_code == 200
    assert ("GET", "/api/{domain}/versions/{n}.owl.ttl") in auth.QUYEN
    assert auth.QUYEN[("GET", "/api/{domain}/versions/{n}.owl.ttl")] == "xem"
