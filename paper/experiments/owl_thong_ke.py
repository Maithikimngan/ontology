"""Số đo cho bản xuất OWL: bao nhiêu lớp, thuộc tính, và bao nhiêu thuộc tính có domain/range.

Không workspace nào có sẵn vừa bản chốt vừa ánh xạ đã duyệt, nên script chép workspace ánh xạ của tn15 (lượt 1, cấu hình
luat_llm) cho hai bộ Sao Mai và D2 rồi duyệt **theo đáp án lưu trước** (paper/du-lieu/<bo>/dap_an_anh_xa.json):
- mục nghiệp vụ (không phải ánh xạ) đang chờ: đồng ý hết;
- mọi ánh xạ, kể cả ánh xạ đã duyệt: đồng ý nếu khớp đáp án (cùng hàm `_khop` mà tn15 dùng để chấm), bỏ nếu không.
Workspace nguồn đã qua bước 3 của tn15 ("schema đổi"): mọi mục được duyệt giả lập (by = tn15, đồng ý hết) rồi cấu trúc bị
sửa 5 chỗ. Vì vậy script quyết lại mọi ánh xạ theo đáp án; mục nghiệp vụ giữ trạng thái đồng ý, trùng với cách duyệt
theo đáp án. Câu trích cấu trúc của ánh xạ là dòng lúc đề xuất, nên kiểu cột dùng cho range là kiểu trước khi sửa.
Người duyệt ghi là "theo-dap-an"; đây không phải người duyệt thật. Sau đó chốt một bản, gọi `rdf.owl_thong_ke`, và kiểm
tệp OWL parse được bằng rdflib, mọi domain/range kiểu đối tượng trỏ tới một owl:Class đã khai.

Không gọi model.

    uv run python paper/experiments/owl_thong_ke.py
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common  # noqa: E402
import tn15_anh_xa as tn15  # noqa: E402

BY = "theo-dap-an"
NGUON = {"sao-mai": "tn15-sao-mai-luot1-luat_llm", "d2": "tn15-d2-luot1-luat_llm"}


def _kiem_owl(ttl: str) -> dict:
    from rdflib import Graph
    from rdflib.namespace import OWL, RDF, RDFS
    g = Graph().parse(data=ttl, format="turtle")
    lop = set(g.subjects(RDF.type, OWL.Class))
    op = set(g.subjects(RDF.type, OWL.ObjectProperty))
    treo = [str(o) for p in op for k in (RDFS.domain, RDFS.range) for o in g.objects(p, k) if o not in lop]
    return {"bo_ba": len(g), "so_ontology": len(set(g.subjects(RDF.type, OWL.Ontology))), "domain_range_treo": treo}


def chay_bo(bo: str) -> dict:
    from studio import rdf, store
    ws = tn15.chep(tn15.WS / NGUON[bo], f"owl-{bo}-theo-dap-an")
    domain = tn15.TEN_BO[bo]
    gold = tn15.dap_an(bo)
    doc = store.load(domain)
    theo_ma = {i["id"]: i for i in doc["items"]}
    dem = {"muc_dong_y": 0, "anh_xa_dong_y": 0, "anh_xa_bo": 0}
    # Mục nghiệp vụ trước, ánh xạ sau: ánh xạ trỏ tới mục.
    for i in sorted(doc["items"], key=lambda x: x.get("kind") == "anh_xa"):
        if i.get("kind") == "anh_xa":
            khop = any(tn15._khop(g, i, theo_ma.get(i["muc"])) for g in gold)
            dich = "da_duyet" if khop else "da_bo"
            if i.get("status") != dich:
                store.decide(domain, i["id"], "dong_y" if khop else "bo", by=BY, note="duyệt theo đáp án lưu trước")
            dem["anh_xa_dong_y" if khop else "anh_xa_bo"] += 1
        elif i.get("status") == "de_xuat":
            store.decide(domain, i["id"], "dong_y", by=BY, note="duyệt theo đáp án lưu trước")
            dem["muc_dong_y"] += 1
    v = store.freeze(domain, note="owl_thong_ke: duyệt theo đáp án", by=BY)["version"]
    tk = rdf.owl_thong_ke(domain, v)
    kiem = _kiem_owl(rdf.version_owl(domain, v))
    print(f"  {bo}: v{v}, duyệt {dem}, OWL {tk}, kiểm {kiem}", flush=True)
    return {"workspace": str(ws.relative_to(common.REPO)), "nguon": NGUON[bo], "phien_ban": v,
            "duyet": dem, "owl": tk, "kiem": kiem}


def main() -> int:
    kq = {"meta": common.meta("không gọi model", 1),
          "ghi_chu": "Duyệt theo đáp án ánh xạ lưu trước (by = theo-dap-an), không phải người duyệt.",
          "bo": {bo: chay_bo(bo) for bo in NGUON}}
    common.ghi_ket_qua("owl_thong_ke", kq, chay_lai=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
