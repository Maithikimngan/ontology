import json
import unicodedata

import pytest
from fastapi.testclient import TestClient
from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.namespace import PROV, RDF, SKOS

from studio import rdf, store
from studio.app import app

OS = Namespace("urn:onto:vocab#")
SHA = "a" * 64


def _items():
    return [
        {"id": "ho_so", "kind": "thuc_the", "name": "Hồ sơ", "definition": "Một lần làm việc", "certainty": "chac",
         "note": "", "source": {"file": "a.md", "line": 3, "quote": "Hồ sơ là một lần làm việc", "sha256": SHA}},
        {"id": "ho", "kind": "thuc_the", "name": "Hộ kinh doanh", "definition": "Khách", "certainty": "chac",
         "note": "", "source": {"file": "a.md", "line": 1, "quote": "Hộ kinh doanh là khách", "sha256": SHA}},
        {"id": "ho_so_cua_ho", "kind": "quan_he", "name": "Hồ sơ thuộc Hộ", "definition": "", "certainty": "chac",
         "note": "", "source": {"file": "a.md", "line": 4, "quote": "Hồ sơ của hộ", "sha256": SHA},
         "from": "ho_so", "to": "ho"},
    ]


def _chot(bo, items, by="po"):
    store.create(bo, "Thử")
    store.add_items(bo, items)
    store.duyet_tat_ca(bo, [i["id"] for i in items], by=by)
    return store.freeze(bo, "v1", by)["version"]


def _g(ttl):
    g = Graph()
    g.parse(data=ttl, format="turtle")
    return g


def test_ttl_parse_lai():
    n = _chot("thu", _items())
    g = _g(rdf.version_ttl("thu", n))
    c = URIRef("urn:onto:thu/muc/ho_so")
    assert (c, RDF.type, SKOS.Concept) in g
    assert (c, SKOS.prefLabel, Literal("Hồ sơ", lang="vi")) in g
    assert (c, SKOS.inScheme, URIRef("urn:onto:thu/ban-chot/v1")) in g
    ex = g.value(c, PROV.wasDerivedFrom)
    assert g.value(ex, OS.quote) == Literal("Hồ sơ là một lần làm việc")
    assert g.value(ex, OS.sha256) == Literal(SHA)
    assert int(g.value(ex, OS.line)) == 3
    r = URIRef("urn:onto:thu/muc/ho_so_cua_ho")
    assert (r, RDF.type, OS.Relation) in g
    assert g.value(r, OS["from"]) == c
    assert g.value(URIRef("urn:onto:thu/ban-chot/v1"), PROV.wasAttributedTo) is not None


def test_ttl_qua_shacl():
    n = _chot("thu", _items())
    ok, bao_cao = rdf.kiem_shacl(rdf.version_ttl("thu", n))
    assert ok, bao_cao


def test_ttl_ky_tu_kho():
    ten_nfd = unicodedata.normalize("NFD", 'Hồ "sơ" <đặc biệt>')
    items = [{"id": "a/b c", "kind": "thuc_the", "name": ten_nfd, "definition": "dòng 1\ndòng 2 \"x\" <y>",
              "certainty": "chac", "note": "",
              "source": {"file": "tệp có dấu.md", "line": 2, "quote": 'câu "trích" <x>\nhai', "sha256": SHA}}]
    n = _chot("thu", items)
    ttl = rdf.version_ttl("thu", n)
    g = _g(ttl)
    c = URIRef("urn:onto:thu/muc/a%2Fb%20c")
    assert str(g.value(c, SKOS.prefLabel)) == unicodedata.normalize("NFC", ten_nfd)
    ok, bao_cao = rdf.kiem_shacl(ttl)
    assert ok, bao_cao


def test_ttl_quan_he_toi_quan_he():
    items = _items() + [{"id": "qh2", "kind": "quan_he", "name": "Quan hệ của quan hệ", "definition": "",
                         "certainty": "chac", "note": "", "from": "ho_so_cua_ho", "to": "ho",
                         "source": {"file": "a.md", "line": 5, "quote": "quan hệ lồng", "sha256": SHA}}]
    n = _chot("thu", items)
    ttl = rdf.version_ttl("thu", n)
    g = _g(ttl)
    assert g.value(URIRef("urn:onto:thu/muc/qh2"), OS["from"]) == URIRef("urn:onto:thu/muc/ho_so_cua_ho")
    ok, bao_cao = rdf.kiem_shacl(ttl)
    assert ok, bao_cao


def test_shacl_bat_loi():
    n = _chot("thu", _items())
    g = _g(rdf.version_ttl("thu", n))
    for ex in list(g.subjects(RDF.type, OS.Excerpt))[:1]:
        g.remove((ex, OS.file, None))
    ok, _ = rdf.kiem_shacl(g.serialize(format="turtle"))
    assert not ok
    g2 = _g(rdf.version_ttl("thu", n))
    ex = next(g2.subjects(RDF.type, OS.Excerpt))
    g2.set((ex, OS.sha256, Literal("khong-phai-sha")))
    ok, _ = rdf.kiem_shacl(g2.serialize(format="turtle"))
    assert not ok


def test_iri_khong_va_cham():
    """Mã mục trùng tên bản chốt hoặc tên người chốt không gộp node."""
    items = [dict(_items()[0], id="v1"), dict(_items()[1], id="po")]
    n = _chot("thu", items, by="po")
    g = _g(rdf.version_ttl("thu", n))
    assert (URIRef("urn:onto:thu/ban-chot/v1"), RDF.type, SKOS.Concept) not in g
    assert len(set(g.subjects(RDF.type, SKOS.Concept))) == 2
    assert g.value(URIRef("urn:onto:thu/ban-chot/v1"), PROV.wasAttributedTo) != URIRef("urn:onto:thu/muc/po")


def test_shacl_bat_nguon_xau():
    """Tệp rỗng, dòng là bool hoặc 0, mục không có câu trích: xuất được, nhưng SHACL không cho qua."""
    khong_nguon = {k: v for k, v in _items()[0].items() if k != "source"}
    for bo, it in (("tep-rong", dict(_items()[0], source={"file": "", "line": 1, "quote": "abc"})),
                   ("khong-nguon", khong_nguon)):
        n = _chot(bo, [it])
        ok, _ = rdf.kiem_shacl(rdf.version_ttl(bo, n))
        assert not ok, bo
    bo = "dong"
    n = _chot(bo, [dict(_items()[0], source=dict(_items()[0]["source"], line=True))])
    g = _g(rdf.version_ttl(bo, n))
    assert not list(g.objects(None, OS.line))  # bool không thành số dòng


def test_ttl_du_lieu_cu():
    """Bản chốt trước 65def14: câu trích không có sha256, câu trích ngắn."""
    items = [dict(i, source={k: v for k, v in i["source"].items() if k != "sha256"} | {"quote": "q"})
             for i in _items()]
    n = _chot("thu", items)
    ttl = rdf.version_ttl("thu", n)
    ok, bao_cao = rdf.kiem_shacl(ttl)
    assert ok, bao_cao


def test_ttl_ban_chot_co_noi_khac():
    """Bản chốt có mục mang noi_khac (cờ mở): vẫn xuất được, chỗ nói khác thành Excerpt riêng."""
    n = _chot("thu", _items())
    f = store._vdir("thu") / f"v{n}.json"
    snap = json.loads(f.read_text(encoding="utf-8"))
    snap["ho"]["noi_khac"] = [{"file": "b.md", "line": 9, "quote": "Hộ là đối tác", "note": "khác"}]
    f.write_text(json.dumps(snap, ensure_ascii=False), encoding="utf-8")
    ttl = rdf.version_ttl("thu", n)
    g = _g(ttl)
    assert g.value(URIRef("urn:onto:thu/muc/ho"), OS.conflictingExcerpt) is not None
    ok, bao_cao = rdf.kiem_shacl(ttl)
    assert ok, bao_cao


def test_ttl_khong_co_phien_ban():
    store.create("thu", "Thử")
    with pytest.raises(ValueError):
        rdf.version_ttl("thu", 3)


def test_api_ttl():
    n = _chot("thu", _items())
    c = TestClient(app, base_url="http://127.0.0.1:8030")
    r = c.get(f"/api/thu/versions/{n}.ttl")
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/turtle")
    _g(r.text)
    assert c.get("/api/thu/versions/9.ttl").status_code == 400
