"""Xuất một bản chốt ra Turtle để công cụ web ngữ nghĩa đọc được, mỗi mục mang theo truy nguồn.

Từ vựng: mục không phải quan hệ là `skos:Concept` trong một `skos:ConceptScheme` (một scheme cho mỗi bản chốt). Quan hệ
là node `os:Relation` riêng (không dùng RDF-star) để quan hệ cũng gắn được truy nguồn và quan hệ trỏ được tới quan hệ.
Truy nguồn theo PROV-O: mục `prov:wasDerivedFrom` một `os:Excerpt` (tệp, dòng, câu trích, mã băm bản tài liệu). Bản chốt
không lưu ai duyệt từng mục, nên `prov:wasAttributedTo` chỉ gắn ở scheme: người chốt bản đó.

Mọi chuỗi chuẩn hoá NFC trước khi ghi: so khớp câu trích ở `sources` cũng làm vậy, và công cụ đọc Turtle so chuỗi theo
từng điểm mã nên NFD với NFC là hai nhãn khác nhau.
"""
from __future__ import annotations

import re
import unicodedata
from pathlib import Path
from urllib.parse import quote

from rdflib import BNode, Graph, Literal, Namespace, URIRef
from rdflib.namespace import DCTERMS, OWL, PROV, RDF, RDFS, SKOS, XSD

from . import store

SHAPES = Path(__file__).with_name("shapes.ttl")
VOCAB_MAC_DINH = "urn:onto:vocab#"  # namespace `os:` mà shapes.ttl viết sẵn


def _nfc(s) -> str:
    return unicodedata.normalize("NFC", str(s))


def _excerpt(g: Graph, os: Namespace, src: dict, ghi_chu: str | None = None) -> BNode:
    ex = BNode()
    g.add((ex, RDF.type, os.Excerpt))
    if src.get("file"):
        g.add((ex, os.file, Literal(_nfc(src["file"]))))
    if type(src.get("line")) is int and src["line"] >= 1:  # bool cũng là int trong Python
        g.add((ex, os.line, Literal(src["line"], datatype=XSD.integer)))
    if src.get("quote"):
        g.add((ex, os.quote, Literal(_nfc(src["quote"]))))
    if src.get("sha256"):
        g.add((ex, os.sha256, Literal(src["sha256"])))
    if ghi_chu:
        g.add((ex, SKOS.note, Literal(_nfc(ghi_chu), lang="vi")))
    return ex


def version_ttl(domain: str, n: int, *, co_so: str = "urn:onto:") -> str:
    """Turtle của bản chốt `n`. Không có bản đó → ValueError (route trả 400)."""
    snap = store.bo_quan_he_treo(store._snapshot(domain, n))
    meta = next((v for v in store.versions(domain) if v.get("version") == n), {})
    os = Namespace(f"{co_so}vocab#")
    g = Graph()
    g.bind("os", os)
    g.bind("skos", SKOS)
    g.bind("prov", PROV)
    g.bind("dcterms", DCTERMS)

    # Mỗi loại tài nguyên một nhánh đường dẫn, để mã mục "v1" không trùng scheme, mã "po" không trùng người chốt.
    bo = quote(domain, safe="")

    def iri(ma: str) -> URIRef:
        return URIRef(f"{co_so}{bo}/muc/{quote(ma, safe='')}")

    scheme = URIRef(f"{co_so}{bo}/ban-chot/v{n}")
    g.add((scheme, RDF.type, SKOS.ConceptScheme))
    g.add((scheme, DCTERMS.identifier, Literal(f"{domain} v{n}")))
    if meta.get("by"):
        g.add((scheme, PROV.wasAttributedTo, URIRef(f"{co_so}nguoi/{quote(_nfc(meta['by']), safe='')}")))
    if meta.get("at"):
        g.add((scheme, PROV.generatedAtTime, Literal(meta["at"], datatype=XSD.dateTime)))
    if meta.get("note"):
        g.add((scheme, SKOS.note, Literal(_nfc(meta["note"]), lang="vi")))

    for ma, v in snap.items():
        if v.get("kind") == "anh_xa":
            # Ánh xạ thành một thuộc tính của mục nghiệp vụ (bo_quan_he_treo đã bảo đảm mục đó có trong bản). Dòng cấu
            # trúc làm căn cứ không xuất ra RDF; YAML và MCP có.
            g.add((iri(v["muc"]), os.mapsTo, Literal(_nfc(v.get("cot") or ""), datatype=XSD.string)))
            continue
        s = iri(ma)
        if v.get("kind") == "quan_he":
            g.add((s, RDF.type, os.Relation))
            g.add((s, os["from"], iri(v["from"])))
            g.add((s, os.to, iri(v["to"])))
            g.add((s, RDFS.label, Literal(_nfc(v.get("name") or ma), lang="vi")))
        else:
            g.add((s, RDF.type, SKOS.Concept))
            g.add((s, SKOS.prefLabel, Literal(_nfc(v.get("name") or ma), lang="vi")))
        g.add((s, SKOS.inScheme, scheme))
        g.add((s, os.kind, Literal(_nfc(v.get("kind") or ""))))
        if v.get("certainty"):
            g.add((s, os.certainty, Literal(_nfc(v["certainty"]))))
        if v.get("definition"):
            g.add((s, SKOS.definition, Literal(_nfc(v["definition"]), lang="vi")))
        if v.get("review_note"):
            g.add((s, SKOS.editorialNote, Literal(_nfc(v["review_note"]), lang="vi")))
        # Mục không có câu trích vẫn xuất được, nhưng không có prov:wasDerivedFrom nên shapes.ttl báo không đạt:
        # đó là điều shapes cần bắt.
        if isinstance(v.get("source"), dict) and v["source"]:
            g.add((s, PROV.wasDerivedFrom, _excerpt(g, os, v["source"])))
        for k in v.get("noi_khac") or []:
            if isinstance(k, dict):
                g.add((s, os.conflictingExcerpt, _excerpt(g, os, k, k.get("note"))))
                if isinstance(k.get("source_ct"), dict) and k["source_ct"]:
                    g.add((s, os.conflictingExcerpt, _excerpt(g, os, k["source_ct"], k.get("note"))))
    return g.serialize(format="turtle")



def kiem_shacl(ttl: str, *, co_so: str = "urn:onto:") -> tuple[bool, str]:
    """Kiểm Turtle theo shapes.ttl. Trả (đạt, báo cáo chữ). pyshacl chỉ có ở nhóm dev."""
    try:
        from pyshacl import validate
    except ImportError as exc:
        raise RuntimeError("Chưa cài pyshacl (uv sync --group dev).") from exc
    shapes = SHAPES.read_text(encoding="utf-8").replace(VOCAB_MAC_DINH, f"{co_so}vocab#")
    dat, _, bao_cao = validate(Graph().parse(data=ttl, format="turtle"),
                               shacl_graph=Graph().parse(data=shapes, format="turtle"))
    return bool(dat), str(bao_cao)


_KIEU_XSD: dict[str, URIRef] = {
    **{k: XSD.string for k in (
        "CHAR", "VARCHAR", "VARCHAR2", "NCHAR", "NVARCHAR", "NVARCHAR2",
        "TEXT", "NTEXT", "CHARACTER VARYING", "STRING", "CHUỖI",
    )},
    **{k: XSD.integer for k in (
        "INT", "INTEGER", "SMALLINT", "MEDIUMINT", "BIGINT", "TINYINT", "SERIAL", "BIGSERIAL",
    )},
    **{k: XSD.decimal for k in ("DECIMAL", "NUMERIC", "MONEY", "SMALLMONEY")},
    **{k: XSD.double for k in ("FLOAT", "REAL", "DOUBLE", "DOUBLE PRECISION")},
    **{k: XSD.dateTime for k in (
        "DATETIME", "DATETIME2", "SMALLDATETIME", "TIMESTAMP",
        "TIMESTAMP WITHOUT TIME ZONE", "TIMESTAMP WITH TIME ZONE", "TIMESTAMPTZ", "DATETIMEOFFSET",
    )},
    **{k: XSD.boolean for k in ("BIT", "BOOLEAN", "BOOL", "ĐÚNG/SAI")},
}


def _kieu_xsd(cot: str, quote_ct: str) -> URIRef | None:
    """Tách kiểu SQL từ dòng `CỘT <cot>: <kieu>, ...` và tra sang kiểu XSD hợp lệ trong OWL 2 DL."""
    cot_nfc = _nfc(cot)
    q_nfc = _nfc(quote_ct)
    m = re.match(rf"^CỘT {re.escape(cot_nfc)}: (.*)$", q_nfc)
    if not m:
        return None
    s = m.group(1).split(" — ", 1)[0]
    s = re.sub(r"\([^)]*\)", "", s)
    s = s.split(",", 1)[0]
    kieu = " ".join(s.split()).upper()
    return _KIEU_XSD.get(kieu)


def _owl_graph(domain: str, n: int, co_so: str = "urn:onto:") -> tuple[Graph, dict]:
    """Dựng đồ thị OWL 2 tối thiểu (lớp, thuộc tính, domain/range) và số đếm đi kèm."""
    snap = store.bo_quan_he_treo(store._snapshot(domain, n))
    os = Namespace(f"{co_so}vocab#")
    g = Graph()
    g.bind("os", os)
    g.bind("owl", OWL)
    g.bind("rdfs", RDFS)
    g.bind("xsd", XSD)

    bo = quote(domain, safe="")

    def iri(ma: str) -> URIRef:
        return URIRef(f"{co_so}{bo}/muc/{quote(ma, safe='')}")

    ont = URIRef(f"{co_so}{bo}/owl/v{n}")
    g.add((ont, RDF.type, OWL.Ontology))
    g.add((ont, OWL.versionInfo, Literal(f"v{n}")))
    g.add((ont, RDFS.seeAlso, URIRef(f"{co_so}{bo}/ban-chot/v{n}")))
    g.add((os.quote, RDF.type, OWL.AnnotationProperty))
    g.add((os.sourceFile, RDF.type, OWL.AnnotationProperty))

    thuc_the = {ma for ma, v in snap.items() if v.get("kind") == "thuc_the"}

    # Gom ánh xạ cấp bảng (BẢNG ...) và cấp cột (CỘT ...) để suy domain/range cho thuoc_tinh.
    tap_bang: set[str] = set()
    bang_lop: dict[str, set[str]] = {}
    cot_cua_muc: dict[str, list[tuple[str, str]]] = {}
    for v in snap.values():
        if v.get("kind") != "anh_xa":
            continue
        src_ct = v.get("source_ct")
        q_ct = _nfc(src_ct.get("quote") or "") if isinstance(src_ct, dict) else ""
        cot_nfc = _nfc(v.get("cot") or "")
        muc = v.get("muc")
        if q_ct.startswith("BẢNG ") and cot_nfc:
            b = cot_nfc.casefold()
            tap_bang.add(b)
            if muc in thuc_the:
                bang_lop.setdefault(b, set()).add(muc)
        elif q_ct.startswith("CỘT ") and cot_nfc and muc:
            cot_cua_muc.setdefault(muc, []).append((cot_nfc, q_ct))

    def _lop_cua_cot(cot_nfc: str) -> str | None:
        cot_cf = cot_nfc.casefold()
        khop = [b for b in tap_bang if cot_cf.startswith(b + ".")]
        if not khop:
            return None
        bang = max(khop, key=len)
        cac_lop = bang_lop.get(bang, set())
        return next(iter(cac_lop)) if len(cac_lop) == 1 else None

    tk = {
        "lop": 0,
        "object_prop": 0,
        "co_domain_range": 0,
        "datatype_prop": 0,
        "dp_co_domain": 0,
        "dp_co_range": 0,
    }

    for ma, v in snap.items():
        kind = v.get("kind")
        if kind not in ("thuc_the", "quan_he", "thuoc_tinh"):
            continue
        s = iri(ma)
        g.add((s, RDFS.label, Literal(_nfc(v.get("name") or ma), lang="vi")))
        if v.get("definition"):
            g.add((s, RDFS.comment, Literal(_nfc(v["definition"]), lang="vi")))
        src = v.get("source")
        if isinstance(src, dict):
            if src.get("quote"):
                g.add((s, os.quote, Literal(_nfc(src["quote"]))))
            if src.get("file"):
                g.add((s, os.sourceFile, Literal(_nfc(src["file"]))))

        if kind == "thuc_the":
            g.add((s, RDF.type, OWL.Class))
            tk["lop"] += 1
        elif kind == "quan_he":
            g.add((s, RDF.type, OWL.ObjectProperty))
            tk["object_prop"] += 1
            fr, to = v.get("from"), v.get("to")
            if fr in thuc_the and to in thuc_the:
                g.add((s, RDFS.domain, iri(fr)))
                g.add((s, RDFS.range, iri(to)))
                tk["co_domain_range"] += 1
            else:
                g.add((s, RDFS.comment,
                       Literal("Không đặt domain/range vì đầu quan hệ không phải thực thể.", lang="vi")))
        elif kind == "thuoc_tinh":
            g.add((s, RDF.type, OWL.DatatypeProperty))
            tk["datatype_prop"] += 1
            ds_cot = cot_cua_muc.get(ma, [])
            if ds_cot:
                ds_lop = [_lop_cua_cot(c) for c, _ in ds_cot]
                if all(x is not None for x in ds_lop) and len(set(ds_lop)) == 1:
                    g.add((s, RDFS.domain, iri(ds_lop[0])))
                    tk["dp_co_domain"] += 1
                ds_kieu = [_kieu_xsd(c, q) for c, q in ds_cot]
                if all(x is not None for x in ds_kieu) and len(set(ds_kieu)) == 1:
                    g.add((s, RDFS.range, ds_kieu[0]))
                    tk["dp_co_range"] += 1

    return g, tk


def version_owl(domain: str, n: int, *, co_so: str = "urn:onto:") -> str:
    """Turtle OWL 2 tối thiểu của bản chốt `n`. Không có bản đó → ValueError (route trả 400)."""
    g, _ = _owl_graph(domain, n, co_so=co_so)
    return g.serialize(format="turtle")


def owl_thong_ke(domain: str, n: int) -> dict:
    """Số đếm lớp, thuộc tính và tỉ lệ có domain/range của bản chốt `n`."""
    _, tk = _owl_graph(domain, n)
    return tk
