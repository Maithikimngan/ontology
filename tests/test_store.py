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
    assert res == {"added": 0, "skipped": 1, "thay": 0}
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


def _v1(data) -> dict:
    import json
    return json.loads((data / "thu" / "versions" / "v1.json").read_text(encoding="utf-8"))


def test_snapshot_has_certainty_and_note(bo, data):
    store.add_items(bo, [{"id": "ma_ho_so", "kind": "thuoc_tinh", "name": "Mã hồ sơ", "definition": "Số hiệu",
                          "certainty": "can_doi_chieu", "note": "Thuộc Hồ sơ.",
                          "source": {"file": "a.md", "line": 5, "quote": "q"}}])
    store.decide(bo, "ho_so", "dong_y", by="po")
    store.decide(bo, "ma_ho_so", "dong_y", by="po")
    store.freeze(bo, "đợt 1", "po")
    snap = _v1(data)
    assert snap["ho_so"]["certainty"] == "chac" and snap["ho_so"]["note"] == ""
    assert snap["ma_ho_so"]["certainty"] == "can_doi_chieu" and snap["ma_ho_so"]["note"] == "Thuộc Hồ sơ."


def test_freeze_drops_dangling_relation(bo, data):
    import json
    # Thiếu đầu "to" (ho chưa duyệt).
    store.decide(bo, "ho_so", "dong_y", by="po")
    store.decide(bo, "ho_so_cua_ho", "dong_y", by="po")
    store.freeze(bo, "đợt 1", "po")
    assert "ho_so_cua_ho" not in _v1(data)
    # Thiếu đầu "from" (ho_so bị bỏ, ho đã duyệt).
    store.decide(bo, "ho_so", "bo", by="po")
    store.decide(bo, "ho", "dong_y", by="po")
    store.freeze(bo, "đợt 2", "po")
    v2 = json.loads((data / "thu" / "versions" / "v2.json").read_text(encoding="utf-8"))
    assert "ho_so_cua_ho" not in v2 and "ho" in v2
    # Đối chứng: đủ hai đầu thì quan hệ vào bản chốt.
    store.decide(bo, "ho_so", "dong_y", by="po")
    store.freeze(bo, "đợt 3", "po")
    v3 = json.loads((data / "thu" / "versions" / "v3.json").read_text(encoding="utf-8"))
    assert v3["ho_so_cua_ho"]["from"] == "ho_so" and v3["ho_so_cua_ho"]["to"] == "ho"


def test_bo_quan_he_treo_fixed_point():
    snap = {"ho_so": {"kind": "thuc_the"},
            "q1": {"kind": "quan_he", "from": "ho_so", "to": "khong_co"},
            "q2": {"kind": "quan_he", "from": "ho_so", "to": "q1"}}
    assert store.bo_quan_he_treo(snap) == {"ho_so": {"kind": "thuc_the"}}


def test_diff_old_versions_ignore_dangling(bo, data):
    import json
    vd = data / "thu" / "versions"
    treo = {"kind": "quan_he", "name": "Hồ sơ thuộc Hộ", "definition": "", "from": "ho_so", "to": "ho",
            "review_note": None, "source": {"file": "a.md", "line": 4, "quote": "q"}}
    store.decide(bo, "ho_so", "dong_y", by="po")
    store.freeze(bo, "đợt 1", "po")
    # Bản chốt cũ (trước khi lọc) có thể chứa quan hệ treo: viết tay vào v1.json.
    snap = _v1(data)
    snap["ho_so_cua_ho"] = treo
    (vd / "v1.json").write_text(json.dumps(snap, ensure_ascii=False), encoding="utf-8")
    store.decide(bo, "ho", "dong_y", by="po")
    store.freeze(bo, "đợt 2", "po")
    # Phía b: viết tay vào v2.json một quan hệ treo khác (đầu "to" không có trong bản).
    v2 = json.loads((vd / "v2.json").read_text(encoding="utf-8"))
    v2["treo_moi"] = dict(treo, to="khong_co")
    (vd / "v2.json").write_text(json.dumps(v2, ensure_ascii=False), encoding="utf-8")
    d = store.diff(bo, 1, 2)
    assert "ho_so_cua_ho" not in [x["id"] for x in d["removed"]]
    assert [x["id"] for x in d["added"]] == ["ho"]


def test_diff_current_ignores_dangling_relation(bo):
    store.decide(bo, "ho_so", "dong_y", by="po")
    store.freeze(bo, "đợt 1", "po")
    store.decide(bo, "ho_so_cua_ho", "dong_y", by="po")
    assert store.diff(bo, 1)["added"] == []
    with pytest.raises(ValueError, match="Không có gì thay đổi so với bản trước."):
        store.freeze(bo, "lại", "po")


def test_duyet_tat_ca_chi_muc_trong_ids_bo_qua_mau_thuan():
    store.create("dtc", "Duyệt tất cả")
    store.add_items("dtc", [
        {"id": "a", "kind": "thuc_the", "name": "A", "quote": "a", "certainty": "chac"},
        {"id": "b", "kind": "thuc_the", "name": "B", "quote": "b", "certainty": "can_doi_chieu"},
        {"id": "c", "kind": "luat", "name": "C", "quote": "c", "certainty": "mau_thuan"},
        {"id": "d", "kind": "luat", "name": "D", "quote": "d", "certainty": "chac"},
        {"id": "e", "kind": "luat", "name": "E", "quote": "e", "certainty": "chac"},
        {"id": "moi", "kind": "luat", "name": "Mới phát sinh", "quote": "m", "certainty": "chac"},
    ])
    store.decide("dtc", "e", "bo", by="x")
    store.decide("dtc", "d", "dong_y", by="x", note="đã xem")
    kq = store.duyet_tat_ca("dtc", ["a", "b", "c", "d", "e", "khong-co"], by="nguoi-duyet")
    assert kq == {"da_duyet": 2, "bo_qua_mau_thuan": 1}
    doc = store.load("dtc")
    st = {i["id"]: i["status"] for i in doc["items"]}
    # "moi" không nằm trong ids (người duyệt chưa thấy) nên vẫn chờ duyệt
    assert st == {"a": "da_duyet", "b": "da_duyet", "c": "de_xuat", "d": "da_duyet", "e": "da_bo", "moi": "de_xuat"}
    by_id = {i["id"]: i for i in doc["items"]}
    cuoi = by_id["a"]["history"][-1]
    assert {k: cuoi[k] for k in ("action", "by", "note")} == {"action": "dong_y", "by": "nguoi-duyet",
                                                              "note": "Duyệt tất cả"}
    assert cuoi["at"] == by_id["b"]["history"][-1]["at"]  # một mốc cho cả lần duyệt
    so_a = len(by_id["a"]["history"])
    assert by_id["d"]["history"][-1]["note"] == "đã xem"  # không ghi thêm vào mục đã duyệt
    so_d = len(by_id["d"]["history"])
    assert store.duyet_tat_ca("dtc", ["a", "b", "c", "d"], by="nguoi-duyet") == {"da_duyet": 0, "bo_qua_mau_thuan": 1}
    sau = {i["id"]: i for i in store.load("dtc")["items"]}
    assert len(sau["a"]["history"]) == so_a and len(sau["d"]["history"]) == so_d


# ── Cờ mâu thuẫn và căn cứ ───────────────────────────────────────────────────

CO = {"item": "ho", "note": "khác", "source": {"file": "b.md", "line": 2, "quote": "câu nói khác"}, "by": "may"}


def test_sua_muc_mau_thuan_cung_phai_co_can_cu(bo):
    with pytest.raises(ValueError):
        store.decide(bo, "nguong", "sua", by="po", changes={"name": "Ngưỡng mới"})
    assert store.decide(bo, "nguong", "sua", by="po", changes={"name": "Ngưỡng mới"}, note="Theo NĐ")["status"] == "da_duyet"


def test_co_mo_doi_can_cu_va_dong_khi_quyet_dinh(bo):
    assert store.add_flags(bo, [CO, CO, dict(CO, item="khong_co")]) == {"added": 1, "skipped": 2}
    with pytest.raises(ValueError):
        store.decide(bo, "ho", "dong_y", by="po")
    with pytest.raises(ValueError):
        store.decide(bo, "ho", "sua", by="po", changes={"name": "Hộ"})
    store.decide(bo, "ho", "dong_y", by="po", note="Đã hỏi kế toán trưởng")
    (co,) = store.load(bo)["flags"]
    assert co["status"] == "da_xu_ly" and co["xu_ly"]["by"] == "po" and co["xu_ly"]["action"] == "dong_y"
    store.decide(bo, "ho", "mo_lai", by="po")
    store.decide(bo, "ho", "dong_y", by="po")  # cờ đã xử lý: không đòi căn cứ lần nữa


def test_bo_roi_mo_lai_khong_ne_duoc_can_cu(bo):
    store.add_flags(bo, [CO])
    store.decide(bo, "ho", "bo", by="po")          # bỏ không đòi căn cứ và không đóng cờ
    store.decide(bo, "ho", "mo_lai", by="po")
    with pytest.raises(ValueError):
        store.decide(bo, "ho", "dong_y", by="po")
    assert store.load(bo)["flags"][0]["status"] == "mo"


def test_co_trung_theo_cau_trich_khong_theo_dong(bo):
    store.add_flags(bo, [CO])
    store.decide(bo, "ho", "dong_y", by="po", note="Đã hỏi")
    ngan = dict(CO, source=dict(CO["source"], quote="nói khác"))    # model trích ngắn hơn cùng câu đó
    assert store.add_flags(bo, [ngan]) == {"added": 0, "skipped": 1}
    lech_dong = dict(CO, source=dict(CO["source"], line=7))          # tài liệu tải lại, câu đó chuyển dòng
    assert store.add_flags(bo, [lech_dong]) == {"added": 0, "skipped": 1}
    cau_khac = dict(CO, source=dict(CO["source"], quote="một câu khác hẳn"))   # cùng dòng, câu khác: là cờ mới
    assert store.add_flags(bo, [cau_khac]) == {"added": 1, "skipped": 0}


def test_sua_xoa_nhan_xet_may_cham_cu(bo):
    store.set_cham(bo, {"ho": {"nghi_ngo": True, "ly_do": "x", "by": "may"}})
    store.decide(bo, "ho", "sua", by="po", changes={"definition": "Mới"})
    assert "ho" not in store.load(bo)["cham"]


def test_ban_chot_mang_cho_noi_khac_cho_agent(bo):
    from studio import query
    store.decide(bo, "ho", "dong_y", by="po")
    store.add_flags(bo, [CO])
    store.freeze(bo, "", "po")
    r = query.xem_muc(bo, "ho")["ket_qua"]
    assert "canh_bao" in r and r["noi_khac"] == [{"tep": "b.md", "dong": 2, "trich": "câu nói khác", "ghi_chu": "khác"}]
    store.decide(bo, "ho_so", "dong_y", by="po")
    store.freeze(bo, "", "po")
    assert "canh_bao" not in query.xem_muc(bo, "ho_so")["ket_qua"]


def test_co_toi_sau_khi_da_duyet_giu_trang_thai_va_bao_khi_chot(bo):
    store.decide(bo, "ho", "dong_y", by="po")
    store.add_flags(bo, [CO])
    assert store.load(bo)["items"][1]["status"] == "da_duyet"
    assert store.freeze(bo, "", "po")["mau_thuan_mo"] == 1
    assert store.duyet_tat_ca(bo, ["ho"], by="po") == {"da_duyet": 0, "bo_qua_mau_thuan": 0}  # đã duyệt: không đụng


def test_duyet_tat_ca_bo_qua_muc_co_co_mo(bo):
    store.add_flags(bo, [CO])
    assert store.duyet_tat_ca(bo, ["ho"], by="po") == {"da_duyet": 0, "bo_qua_mau_thuan": 1}


def test_so_hai_ban_thay_canh_bao_doi(bo):
    store.decide(bo, "ho", "dong_y", by="po")
    store.freeze(bo, "", "po")
    store.add_flags(bo, [CO])
    d = store.diff(bo, 1)   # cờ tới sau khi chốt: bản agent đang đọc chưa có cảnh báo, phải thấy là có thay đổi
    assert d["changed"] == [{"id": "ho", "fields": {"cảnh báo": ["không có", "1 chỗ tài liệu khác nói khác, chưa ai xem"]}}]
    store.freeze(bo, "", "po")
    assert store.diff(bo, 2)["changed"] == []
    store.decide(bo, "ho", "dong_y", by="po", note="Đã hỏi")   # xử lý xong: bản 2 còn cảnh báo cũ
    assert store.diff(bo, 2)["changed"][0]["fields"]["cảnh báo"][1] == "không có"
