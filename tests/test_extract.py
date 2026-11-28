import json

import pytest

from studio import extract, sources, store

DOC = """# Quy trình
Bot không bao giờ tự nộp tờ khai.
Mỗi hồ sơ   có một mã riêng
và một trạng thái.
Ngưỡng là 500 triệu; có nguồn nói 1 tỷ.
"""


@pytest.fixture
def bo():
    store.create("thu", "Thử")
    sources.add("thu", "Quy trình.md", DOC.encode())
    return "thu"


def fake(items):
    return lambda prompt: "```json\n" + json.dumps({"items": items}, ensure_ascii=False) + "\n```"


def test_safe_name_and_locate():
    assert sources.safe_name("../Quy trình thuế.md") == "Quy-trinh-thue.md"
    assert sources.locate(DOC, "Bot không bao giờ tự nộp tờ khai.") == 2
    assert sources.locate(DOC, "Mỗi hồ sơ có một mã riêng và một trạng thái") == 3  # khác khoảng trắng, xuống dòng
    assert sources.locate(DOC, "Bot tự nộp tờ khai luôn") is None
    assert sources.locate(DOC, "Bot") is None  # quá ngắn


def test_reject_bad_types(bo):
    with pytest.raises(ValueError):
        sources.add(bo, "x.exe", b"abc")
    with pytest.raises(ValueError):
        sources.add(bo, "rong.txt", b"   ")


def test_propose_keeps_only_real_quotes(bo):
    items = [
        {"id": "Hồ sơ", "kind": "thuc_the", "name": "Hồ sơ", "definition": "Có mã", "file": "Quy-trinh.md",
         "quote": "Mỗi hồ sơ có một mã riêng", "certainty": "chac"},
        {"id": "luat_khong_nop", "kind": "luat", "name": "Không tự nộp", "file": "Quy-trinh.md",
         "quote": "Bot không bao giờ tự nộp tờ khai.", "certainty": "chac"},
        {"id": "bia", "kind": "luat", "name": "Bịa", "file": "Quy-trinh.md", "quote": "Bot được nộp thay khách hàng"},
        {"id": "nguong", "kind": "quy_dinh", "name": "Ngưỡng", "quote": "Ngưỡng là 500 triệu; có nguồn nói 1 tỷ.",
         "certainty": "mau_thuan", "note": "500 triệu hay 1 tỷ"},
        {"id": "rel", "kind": "quan_he", "name": "Hồ sơ của hộ", "quote": "Mỗi hồ sơ có một mã riêng",
         "from": "ho_so", "to": "ho_kinh_doanh"},
        {"id": "x", "kind": "loai_la", "name": "X", "quote": "Bot không bao giờ tự nộp tờ khai."},
    ]
    res = extract.propose(bo, runner=fake(items))
    got = {i["id"]: i for i in store.load(bo)["items"]}
    assert set(got) == {"ho_so", "luat_khong_nop", "nguong"}
    assert got["ho_so"]["source"] == {"file": "Quy-trinh.md", "line": 3, "quote": "Mỗi hồ sơ có một mã riêng"}
    assert got["nguong"]["certainty"] == "mau_thuan" and got["nguong"]["status"] == "de_xuat"
    reasons = {r["id"]: r["reason"] for r in res["rejected"]}
    assert reasons == {"bia": "câu trích không có trong tài liệu", "rel": "quan hệ trỏ tới thực thể không có",
                       "x": "loại không hợp lệ: loai_la"}
    assert res["added"] == 3


def test_second_run_sees_known_ids_and_skips(bo):
    first = [{"id": "ho_so", "kind": "thuc_the", "name": "Hồ sơ", "quote": "Mỗi hồ sơ có một mã riêng"}]
    extract.propose(bo, runner=fake(first))
    store.decide(bo, "ho_so", "dong_y", by="po")
    seen = {}

    def runner(prompt):
        seen["prompt"] = prompt
        return json.dumps({"items": first + [{"id": "trang_thai", "kind": "trang_thai", "name": "Trạng thái",
                                              "quote": "và một trạng thái."}]})
    res = extract.propose(bo, runner=runner)
    assert "ho_so (Hồ sơ)" in seen["prompt"]
    assert res["added"] == 1 and res["skipped"] == 1
    assert store.load(bo)["items"][0]["status"] == "da_duyet"


def test_bad_output_raises(bo):
    with pytest.raises(ValueError):
        extract.propose(bo, runner=lambda p: "xin lỗi, không làm được")


def test_chunks_split_long_docs(bo, monkeypatch):
    monkeypatch.setattr(extract, "CHUNK_CHARS", 40)
    parts = extract.chunks(bo, ["Quy-trinh.md"])
    assert len(parts) > 1 and all(p.startswith("=== TÀI LIỆU: Quy-trinh.md ===") for p in parts)
