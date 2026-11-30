import json

import pytest

from studio import cau_truc, extract, sources, store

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
    assert len(parts) > 1
    assert all(not la_ct and p.startswith("=== TÀI LIỆU: Quy-trinh.md ===") for p, la_ct in parts)


def _luu_mau_cau_truc(bo: str, ten: str = "kho") -> str:
    ct = cau_truc.CauTruc(
        bang=[
            cau_truc.Bang(
                "tbl_KH",
                [
                    cau_truc.Cot("ma_kh", "int", False, True),
                    cau_truc.Cot("ten_kh", "nvarchar(100)", False, False, "Tên khách hàng"),
                ],
                "Khách hàng",
            ),
            cau_truc.Bang(
                "hoa_don",
                [
                    cau_truc.Cot("ma_hd", "int", False, True),
                    cau_truc.Cot("ma_kh", "int", False, False),
                ],
                "Hoá đơn bán lẻ",
            ),
        ],
        khoa_ngoai=[cau_truc.KhoaNgoai("hoa_don", "ma_kh", "tbl_KH", "ma_kh")],
        loai_nguon="sql",
    )
    return cau_truc.luu(bo, ten, ct)["name"]


def test_chunks_cau_truc_300_bang_khong_cat_ngang(bo):
    bang = [
        cau_truc.Bang(f"bang_{i}", [cau_truc.Cot(f"cot_{j}", "int", True, j == 0) for j in range(2 + i % 6)])
        for i in range(300)
    ]
    ten = cau_truc.luu(bo, "db-lon", cau_truc.CauTruc(bang, [], "sql"))["name"]
    parts = extract.chunks(bo, [ten])
    assert len(parts) > 1
    seen_tables: set[str] = set()
    for text, la_ct in parts:
        assert la_ct is True
        lines = text.splitlines()
        assert lines[0] == f"=== TÀI LIỆU: {ten} ==="
        body = lines[1:]
        assert 1 <= len(body) <= 40
        assert body[0].startswith("BẢNG ")
        # Không cắt ngang bảng: mọi cột trong khối đều thuộc một bảng có dòng BẢNG trong cùng khối.
        tables_in_chunk = {ln.split()[1] for ln in body if ln.startswith("BẢNG ")}
        for ln in body:
            if ln.startswith("CỘT "):
                tbl = ln.split()[1].split(".", 1)[0]
                assert tbl in tables_in_chunk
        assert not (seen_tables & tables_in_chunk)
        seen_tables |= tables_in_chunk
    assert len(seen_tables) == 300


def test_chunks_cau_truc_bang_120_cot(bo):
    big = cau_truc.Bang("bang_lon", [cau_truc.Cot(f"c{i}", "varchar(50)", True, i == 0) for i in range(120)])
    small_before = cau_truc.Bang("truoc", [cau_truc.Cot("id", "int", False, True)])
    small_after = cau_truc.Bang("sau", [cau_truc.Cot("id", "int", False, True)])
    ten = cau_truc.luu(bo, "lon", cau_truc.CauTruc([small_before, big, small_after], [], "sql"))["name"]
    parts = extract.chunks(bo, [ten])
    assert all(la_ct is True for _, la_ct in parts)
    big_chunks = []
    for text, _ in parts:
        body = text.splitlines()[1:]
        assert len(body) <= 40
        assert body[0].startswith("BẢNG ")
        if body[0].startswith("BẢNG bang_lon "):
            big_chunks.append(body)
            # Bảng >40 cột thành khối riêng, không trộn bảng khác.
            assert all(ln.startswith("BẢNG bang_lon ") or ln.startswith("CỘT bang_lon.") for ln in body)
    # 120 cột, mỗi khối tối đa 40 dòng cấu trúc (1 dòng BẢNG + tối đa 39 dòng CỘT) -> 4 khối (39+39+39+3).
    assert len(big_chunks) == 4
    cot_lines = [ln for chunk in big_chunks for ln in chunk if ln.startswith("CỘT bang_lon.")]
    assert len(cot_lines) == 120
    assert len(set(cot_lines)) == 120


def test_chunks_khong_tron_cau_truc_va_tai_lieu_thuong(bo):
    ten = _luu_mau_cau_truc(bo)
    parts = extract.chunks(bo, ["Quy-trinh.md", ten])
    assert len(parts) == 2
    (p0, f0), (p1, f1) = parts
    assert f0 is False and "Quy-trinh.md" in p0 and ten not in p0
    assert f1 is True and ten in p1 and "Quy-trinh.md" not in p1


def test_propose_prompt_cau_truc_rieng_voi_tai_lieu_thuong(bo):
    ten = _luu_mau_cau_truc(bo)
    prompts: list[str] = []

    def runner(prompt: str) -> str:
        prompts.append(prompt)
        return json.dumps({"items": []})

    extract.propose(bo, ["Quy-trinh.md", ten], runner=runner)
    assert len(prompts) == 2
    p_thuong, p_ct = prompts
    # Khối cấu trúc có hướng dẫn riêng: bảng->thực thể, cột->thuộc tính, khoá ngoại->quan hệ, note Thuộc <tên nghiệp vụ>.
    assert "thuc_the" in p_ct and "BẢNG" in p_ct
    assert "thuoc_tinh" in p_ct and "CỘT" in p_ct
    assert "quan_he" in p_ct and "KHOÁ NGOẠI" in p_ct
    assert "Thuộc <" in p_ct
    # Khối thường không có đoạn hướng dẫn cấu trúc.
    assert "KHOÁ NGOẠI" not in p_thuong
    assert "Thuộc <" not in p_thuong


def test_propose_cau_truc_giu_trich_that_loai_bia(bo):
    ten = _luu_mau_cau_truc(bo)
    items = [
        {"id": "khach_hang", "kind": "thuc_the", "name": "Khách hàng", "definition": "Khách mua hàng",
         "file": ten, "quote": "BẢNG tbl_KH (bảng, 2 cột) — Khách hàng", "certainty": "chac"},
        {"id": "hoa_don", "kind": "thuc_the", "name": "Hoá đơn", "definition": "Hoá đơn bán lẻ",
         "file": ten, "quote": "BẢNG hoa_don (bảng, 2 cột) — Hoá đơn bán lẻ", "certainty": "chac"},
        {"id": "ten_kh", "kind": "thuoc_tinh", "name": "Tên khách hàng", "definition": "Tên đầy đủ của khách",
         "file": ten, "quote": "CỘT tbl_KH.ten_kh: nvarchar(100), không rỗng — Tên khách hàng",
         "certainty": "chac", "note": "Thuộc Khách hàng."},
        {"id": "hd_cua_kh", "kind": "quan_he", "name": "Hoá đơn của khách", "definition": "Liên kết hoá đơn với khách",
         "file": ten, "quote": "KHOÁ NGOẠI hoa_don.ma_kh -> tbl_KH.ma_kh",
         "from": "hoa_don", "to": "khach_hang", "certainty": "chac"},
        {"id": "cot_bia", "kind": "thuoc_tinh", "name": "Số điện thoại", "definition": "Bịa ra",
         "file": ten, "quote": "CỘT tbl_KH.so_dien_thoai: varchar(20)", "certainty": "chac", "note": "Thuộc Khách hàng."},
    ]
    res = extract.propose(bo, [ten], runner=fake(items))
    got = {i["id"]: i for i in store.load(bo)["items"]}
    assert set(got) == {"khach_hang", "hoa_don", "ten_kh", "hd_cua_kh"}
    assert got["ten_kh"]["source"]["file"] == ten
    assert got["ten_kh"]["source"]["line"] == 3
    assert res["added"] == 4
    assert [(r["id"], r["reason"]) for r in res["rejected"]] == [("cot_bia", "câu trích không có trong tài liệu")]


def test_propose_doc_lai_cau_truc_giu_muc_da_duyet(bo):
    ten = _luu_mau_cau_truc(bo, "kho")
    first = [
        {"id": "khach_hang", "kind": "thuc_the", "name": "Khách hàng", "definition": "Khách",
         "file": ten, "quote": "BẢNG tbl_KH (bảng, 2 cột) — Khách hàng", "certainty": "chac"},
    ]
    extract.propose(bo, [ten], runner=fake(first))
    store.decide(bo, "khach_hang", "dong_y", by="po")

    # Đọc lại cùng tên với cột mới
    ct2 = cau_truc.CauTruc(
        bang=[cau_truc.Bang("tbl_KH", [
            cau_truc.Cot("ma_kh", "int", False, True),
            cau_truc.Cot("ten_kh", "nvarchar(100)", False, False, "Tên khách hàng"),
            cau_truc.Cot("dia_chi", "nvarchar(200)", True, False, "Địa chỉ"),
        ], "Khách hàng")],
        khoa_ngoai=[],
        loai_nguon="sql",
    )
    cau_truc.luu(bo, "kho", ct2)

    seen = {}

    def runner(prompt: str) -> str:
        seen["prompt"] = prompt
        return json.dumps({"items": [
            {"id": "khach_hang", "kind": "thuc_the", "name": "Khách hàng", "definition": "Khách",
             "file": ten, "quote": "BẢNG tbl_KH (bảng, 3 cột) — Khách hàng", "certainty": "chac"},
            {"id": "dia_chi", "kind": "thuoc_tinh", "name": "Địa chỉ", "definition": "Địa chỉ khách",
             "file": ten, "quote": "CỘT tbl_KH.dia_chi: nvarchar(200) — Địa chỉ",
             "certainty": "chac", "note": "Thuộc Khách hàng."},
        ]})

    res = extract.propose(bo, [ten], runner=runner)
    assert "khach_hang (Khách hàng)" in seen["prompt"]
    assert res["added"] == 1 and res["skipped"] == 1
    got = {i["id"]: i for i in store.load(bo)["items"]}
    assert got["khach_hang"]["status"] == "da_duyet"
    assert got["dia_chi"]["status"] == "de_xuat"
