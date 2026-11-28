import pytest
import yaml

from studio import store


def _items():
    return [
        {"id": "ho_so", "kind": "thuc_the", "name": "Hồ sơ", "definition": "Một lần làm việc", "certainty": "chac",
         "note": "", "source": {"file": "a.md", "line": 3, "quote": "q"}},
        {"id": "ho", "kind": "thuc_the", "name": "Hộ kinh doanh", "definition": "Khách", "certainty": "chac",
         "note": "", "source": {"file": "a.md", "line": 1, "quote": "q"}},
        {"id": "ho_so_cua_ho", "kind": "quan_he", "name": "Hồ sơ thuộc Hộ", "definition": "", "certainty": "chac",
         "note": "", "source": {"file": "a.md", "line": 4, "quote": "q"}, "from": "ho_so", "to": "ho"},
        {"id": "nguong", "kind": "quy_dinh", "name": "Ngưỡng", "definition": "500 triệu hay 1 tỷ",
         "certainty": "mau_thuan", "note": "", "source": {"file": "b.md", "line": 9, "quote": "q"}},
    ]


@pytest.fixture
def bo():
    store.create("thu", "Thử")
    store.add_items("thu", _items())
    return "thu"


def test_create_and_list(bo):
    assert store.domains() == [{"domain": "thu", "title": "Thử"}]
    with pytest.raises(ValueError):
        store.create("thu", "lại")
    with pytest.raises(ValueError):
        store.create("../x", "x")


def test_add_items_never_overwrites_reviewed(bo):
    store.decide(bo, "ho", "sua", by="po", changes={"name": "Hộ cá thể"})
    res = store.add_items(bo, [dict(_items()[1], name="Bị ghi đè")])
    assert res == {"added": 0, "skipped": 1}
    assert next(i for i in store.load(bo)["items"] if i["id"] == "ho")["name"] == "Hộ cá thể"


def test_decisions(bo):
    assert store.decide(bo, "ho_so", "dong_y", by="po")["status"] == "da_duyet"
    item = store.decide(bo, "ho", "sua", by="po", changes={"name": "Hộ cá thể", "definition": "Khách trả phí"})
    assert item["status"] == "da_duyet" and item["history"][-1]["before"]["name"] == "Hộ kinh doanh"
    with pytest.raises(ValueError):
        store.decide(bo, "ho", "sua", by="po", changes={"source": "x"})
    with pytest.raises(ValueError):
        store.decide(bo, "ho", "sua", by="po", changes={"name": " "})
    assert store.decide(bo, "nguong", "bo", by="po")["status"] == "da_bo"
    assert store.decide(bo, "nguong", "mo_lai", by="po")["status"] == "de_xuat"
    with pytest.raises(ValueError):
        store.decide(bo, "khong_co", "dong_y", by="po")
    with pytest.raises(ValueError):
        store.decide(bo, "ho", "xoa", by="po")
    assert store.summary(bo) == {"de_xuat": 2, "da_duyet": 2, "da_bo": 0}


def test_contradiction_needs_basis(bo):
    with pytest.raises(ValueError):
        store.decide(bo, "nguong", "dong_y", by="po")
    assert store.decide(bo, "nguong", "dong_y", by="po", note="NĐ 141/2026 Điều 2, đại lý X")["status"] == "da_duyet"


def test_export_relation_needs_both_ends(bo, data):
    store.decide(bo, "ho_so", "dong_y", by="po")
    store.decide(bo, "ho_so_cua_ho", "dong_y", by="po")
    assert yaml.safe_load(store.export_yaml(bo))["relations"] == []
    store.decide(bo, "ho", "dong_y", by="po")
    out = yaml.safe_load((data / "thu" / "approved.yaml").read_text(encoding="utf-8"))
    assert out["relations"][0]["from"] == "ho_so"
    assert "Ngưỡng" not in str(out)


def test_versions_and_diff(bo):
    with pytest.raises(ValueError):
        store.freeze(bo, "trống", "po")
    store.decide(bo, "ho_so", "dong_y", by="po")
    store.decide(bo, "ho", "dong_y", by="po")
    v1 = store.freeze(bo, "đợt 1", "po")
    assert v1["version"] == 1 and v1["items"] == 2
    with pytest.raises(ValueError):
        store.freeze(bo, "không đổi", "po")
    store.decide(bo, "ho", "sua", by="po", changes={"name": "Hộ cá thể"})
    store.decide(bo, "ho_so", "bo", by="po")
    store.decide(bo, "nguong", "dong_y", by="po", note="căn cứ")
    d = store.diff(bo, 1)
    assert [x["id"] for x in d["added"]] == ["nguong"]
    assert [x["id"] for x in d["removed"]] == ["ho_so"]
    assert d["changed"] == [{"id": "ho", "fields": {"name": ["Hộ kinh doanh", "Hộ cá thể"]}}]
    v2 = store.freeze(bo, "đợt 2", "po")
    assert store.diff(bo, 1, 2)["added"][0]["id"] == "nguong"
    assert "Hộ cá thể" in store.version_yaml(bo, 2) and "Hộ cá thể" not in store.version_yaml(bo, 1)
    assert [v["version"] for v in store.versions(bo)] == [1, 2] and v2["note"] == "đợt 2"
