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
    assert got["ho_so"]["source"] == {"file": "Quy-trinh.md", "line": 3, "quote": "Mỗi hồ sơ có một mã riêng",
                                      "sha256": sources.ma_bam(DOC)}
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


# ── Cờ mâu thuẫn với mục đã có ───────────────────────────────────────────────

HAN_5 = "# Quy trình\nChủ hộ gửi hoá đơn chậm nhất vào ngày 5 của tháng sau.\n"
HAN_10 = "# Chính sách\nChủ hộ gửi hoá đơn chậm nhất vào ngày 10 của tháng sau.\n"


@pytest.fixture
def bo_han():
    store.create("han", "Hạn")
    sources.add("han", "a.md", HAN_5.encode())
    extract.propose("han", runner=fake([{"id": "han_gui", "kind": "luat", "name": "Hạn gửi hoá đơn",
                                         "definition": "Gửi chậm nhất ngày 5.", "file": "a.md",
                                         "quote": "Chủ hộ gửi hoá đơn chậm nhất vào ngày 5", "certainty": "chac"}]))
    sources.add("han", "b.md", HAN_10.encode())
    return "han"


def fake_co(conflicts, items=()):
    return lambda prompt: json.dumps({"items": list(items), "conflicts": conflicts}, ensure_ascii=False)


def test_prompt_lan_sau_co_dinh_nghia_va_huong_dan_mau_thuan(bo_han):
    seen = []

    def runner(prompt):
        seen.append(prompt)
        return json.dumps({"items": []})

    extract.propose(bo_han, ["b.md"], runner=runner)
    assert "han_gui (Hạn gửi hoá đơn): Gửi chậm nhất ngày 5." in seen[0]
    assert '"conflicts"' in seen[0]


def test_prompt_lan_dau_khong_co_huong_dan_mau_thuan(bo):
    seen = []
    extract.propose(bo, runner=lambda p: (seen.append(p), json.dumps({"items": []}))[1])
    assert '"conflicts"' not in seen[0]


def test_co_mau_thuan_gan_vao_muc_da_co_khong_doi_muc(bo_han):
    truoc = store.load(bo_han)["items"][0]
    res = extract.propose(bo_han, ["b.md"], runner=fake_co([
        {"id": "han_gui", "file": "b.md", "quote": "Chủ hộ gửi hoá đơn chậm nhất vào ngày 10", "note": "ngày 10, không phải ngày 5"},
        {"id": "han_gui", "file": "b.md", "quote": "Hạn là ngày 15 hằng tháng", "note": "bịa"},
        {"id": "khong_co", "file": "b.md", "quote": "Chủ hộ gửi hoá đơn chậm nhất vào ngày 10"},
    ]))
    doc = store.load(bo_han)
    assert doc["items"][0] == truoc  # B2: không trường nào của mục đổi
    assert res["flags"] == 1
    (co,) = doc["flags"]
    assert co["item"] == "han_gui" and co["status"] == "mo" and co["note"] == "ngày 10, không phải ngày 5"
    assert co["source"] == {"file": "b.md", "line": 2, "quote": "Chủ hộ gửi hoá đơn chậm nhất vào ngày 10",
                            "sha256": sources.ma_bam(HAN_10)}
    assert {r["reason"] for r in res["rejected"]} == {"cờ mâu thuẫn: câu trích không có trong tài liệu",
                                                      "cờ mâu thuẫn trỏ tới mục không có"}


def test_co_trung_chinh_cau_trich_cua_muc_bi_loai(bo_han):
    res = extract.propose(bo_han, runner=fake_co(
        [{"id": "han_gui", "file": "a.md", "quote": "hoá đơn chậm nhất vào ngày 5"}]))  # nằm trong câu trích của mục
    assert res["flags"] == 0
    assert [r["reason"] for r in res["rejected"]] == ["cờ mâu thuẫn trùng chính câu trích của mục"]


def test_co_mau_thuan_chay_lai_khong_them_trung_khong_mo_lai(bo_han):
    co = [{"id": "han_gui", "file": "b.md", "quote": "Chủ hộ gửi hoá đơn chậm nhất vào ngày 10"}]
    extract.propose(bo_han, ["b.md"], runner=fake_co(co))
    store.decide(bo_han, "han_gui", "dong_y", by="po", note="Theo chính sách 2026: ngày 10")
    assert extract.propose(bo_han, ["b.md"], runner=fake_co(co))["flags"] == 0
    assert [f["status"] for f in store.load(bo_han)["flags"]] == ["da_xu_ly"]


def test_co_toi_luc_muc_dang_bi_bo_van_duoc_giu(bo_han):
    store.decide(bo_han, "han_gui", "bo", by="po")
    res = extract.propose(bo_han, ["b.md"], runner=fake_co(
        [{"id": "han_gui", "file": "b.md", "quote": "Chủ hộ gửi hoá đơn chậm nhất vào ngày 10"}]))
    assert res["flags"] == 1
    store.decide(bo_han, "han_gui", "mo_lai", by="po")
    with pytest.raises(ValueError):
        store.decide(bo_han, "han_gui", "dong_y", by="po")   # mở lại rồi duyệt vẫn phải ghi căn cứ


def test_muc_moi_trich_dung_cho_noi_khac_thi_ke_thua_co(bo_han):
    """Model vừa báo cờ vừa đề xuất chính câu nói khác thành một mục mới ở mức chắc: mục mới cũng phải có căn cứ."""
    moi = {"id": "han_gui_10", "kind": "luat", "name": "Hạn gửi ngày 10", "definition": "Gửi chậm nhất ngày 10.",
           "file": "b.md", "quote": "gửi hoá đơn chậm nhất vào ngày 10 của tháng sau", "certainty": "chac"}
    res = extract.propose(bo_han, ["b.md"], runner=fake_co(
        [{"id": "han_gui", "file": "b.md", "quote": "Chủ hộ gửi hoá đơn chậm nhất vào ngày 10 của tháng sau."}], [moi]))
    assert res["flags"] == 2
    ke_thua = [f for f in store.load(bo_han)["flags"] if f["item"] == "han_gui_10"]
    assert ke_thua[0]["source"]["file"] == "a.md" and "han_gui" in ke_thua[0]["note"]
    assert store.duyet_tat_ca(bo_han, ["han_gui_10"], by="po") == {"da_duyet": 0, "bo_qua_mau_thuan": 1}
    assert extract.propose(bo_han, ["b.md"], runner=fake_co([], []))["flags"] == 0   # chạy lại không thêm
    # Mục thứ ba trích câu của tệp a.md (nguồn của cờ kế thừa): cờ kế thừa không kéo tiếp thành chuỗi.
    ba = {"id": "han_gui_cu", "kind": "luat", "name": "Hạn cũ", "file": "a.md", "quote": "gửi hoá đơn chậm nhất vào ngày 5"}
    assert extract.propose(bo_han, ["a.md"], runner=fake_co([], [ba]))["flags"] == 0


def test_cham_khong_ghi_cho_muc_bi_sua_trong_luc_cho_model(bo_han):
    def runner(prompt):
        store.decide(bo_han, "han_gui", "sua", by="po", changes={"definition": "Gửi chậm nhất ngày 5 tháng sau."})
        store.decide(bo_han, "han_gui", "mo_lai", by="po")
        return json.dumps({"verdicts": [{"id": "han_gui", "ok": False, "reason": "về chữ cũ"}]})

    extract.cham(bo_han, runner=runner)
    assert "han_gui" not in store.load(bo_han).get("cham", {})


# ── Ghim bản tài liệu, kiểm lại câu trích ────────────────────────────────────

def test_ghim_giu_ban_chu_luc_de_xuat(bo_han):
    sha = store.load(bo_han)["items"][0]["source"]["sha256"]
    assert sha == sources.ma_bam(HAN_5) and sources.ban_ghim(bo_han, sha) == HAN_5
    assert sources.ban_ghim(bo_han, "../../etc/passwd") is None
    assert [s["name"] for s in sources.listing(bo_han)] == ["a.md", "b.md"]  # thư mục ghim không lẫn vào danh sách


def test_kiem_lai_bao_khi_tai_lieu_doi(bo_han):
    assert extract.kiem_lai(bo_han) == []
    sources.add(bo_han, "a.md", ("Dòng mới.\n" + HAN_5).encode())  # thêm một dòng ở đầu: câu trích còn, đổi dòng
    assert extract.kiem_lai(bo_han) == [{"id": "han_gui", "tinh_trang": "doi_dong", "file": "a.md", "dong_moi": 3,
                                         "con_ban_ghim": True}]
    sources.add(bo_han, "a.md", "# Quy trình\nHạn gửi hoá đơn đã bỏ.\n".encode())
    assert extract.kiem_lai(bo_han) == [{"id": "han_gui", "tinh_trang": "mat_cau_trich", "file": "a.md",
                                         "con_ban_ghim": True}]
    sources.remove(bo_han, "a.md")
    assert extract.kiem_lai(bo_han) == [{"id": "han_gui", "tinh_trang": "tai_lieu_da_xoa", "file": "a.md",
                                         "con_ban_ghim": True}]
    assert sources.ban_ghim(bo_han, sources.ma_bam(HAN_5)) == HAN_5  # bản lúc đề xuất vẫn còn để đối chiếu


def test_kiem_lai_muc_cu_khong_co_ma_bam(bo_han):
    doc = store.load(bo_han)
    del doc["items"][0]["source"]["sha256"]
    store._save(bo_han, doc)
    assert extract.kiem_lai(bo_han) == []  # câu trích còn đúng dòng: không báo


# ── Máy chấm ─────────────────────────────────────────────────────────────────

def test_cham_ghi_nhan_xet_khong_doi_muc(bo_han):
    truoc = store.load(bo_han)["items"]
    seen = []

    def runner(prompt):
        seen.append(prompt)
        return json.dumps({"verdicts": [{"id": "han_gui", "ok": False, "reason": "Tài liệu ghi ngày 5."},
                                        {"id": "la", "ok": False, "reason": "mục không có"}]}, ensure_ascii=False)

    res = extract.cham(bo_han, runner=runner)
    doc = store.load(bo_han)
    assert res == {"da_cham": 1, "nghi_ngo": 1, "khong_tra_loi": 0}
    assert doc["items"] == truoc
    assert doc["cham"]["han_gui"]["nghi_ngo"] is True and doc["cham"]["han_gui"]["ly_do"] == "Tài liệu ghi ngày 5."
    assert "Chủ hộ gửi hoá đơn chậm nhất vào ngày 5 của tháng sau." in seen[0] and "han_gui" in seen[0]
    assert extract.cham(bo_han, runner=runner)["da_cham"] == 0 and len(seen) == 1  # đã chấm rồi thì không gọi lại


def test_cham_chi_muc_cho_duyet_va_bo_qua_tra_loi_hong(bo_han):
    assert extract.cham(bo_han, runner=lambda p: json.dumps({"verdicts": [{"id": "han_gui", "ok": "co"}]})) == {
        "da_cham": 0, "nghi_ngo": 0, "khong_tra_loi": 1}
    store.decide(bo_han, "han_gui", "dong_y", by="po")
    goi = []
    extract.cham(bo_han, runner=lambda p: (goi.append(p), "{}")[1])
    assert goi == []  # không còn mục chờ duyệt: không gọi model


def test_cham_mot_lo_hong_khong_lam_mat_lo_khac(bo_han, monkeypatch):
    monkeypatch.setattr(extract, "CHAM_MOI_LOT", 1)
    sources.add(bo_han, "c.md", "Kế toán phụ trách lập bảng kê doanh thu.\n".encode())
    extract.propose(bo_han, ["c.md"], runner=fake([{"id": "bang_ke", "kind": "thuc_the", "name": "Bảng kê", "file": "c.md",
                                                    "quote": "Kế toán phụ trách lập bảng kê doanh thu."}]))
    goi = []

    def runner(prompt):
        goi.append(prompt)
        return "không phải JSON" if len(goi) == 1 else json.dumps({"verdicts": [{"id": "bang_ke", "ok": True}]})

    assert extract.cham(bo_han, runner=runner) == {"da_cham": 1, "nghi_ngo": 0, "khong_tra_loi": 1}
    assert list(store.load(bo_han)["cham"]) == ["bang_ke"]


def test_locate_chu_viet_to_hop_va_dung_san():
    import unicodedata
    doc = unicodedata.normalize("NFD", "Dòng đầu.\nChủ hộ gửi hoá đơn trước ngày 5.\n")
    assert sources.locate(doc, unicodedata.normalize("NFC", "Chủ hộ gửi hoá đơn trước ngày 5.")) == 2


def test_ngu_canh_tai_lieu_dai_chi_lay_quanh_cau_trich():
    text = "\n".join(f"dòng {i} " + "x" * 200 for i in range(1, 401))
    out = extract._ngu_canh(text, [200])
    assert "dòng 200 " in out and "dòng 170 " in out and "dòng 230 " in out
    assert "dòng 169 " not in out and "dòng 231 " not in out


def test_muc_co_truoc_co_cung_ke_thua(bo_han):
    """Chiều ngược: mục trích câu "ngày 10" đã có sẵn, sau đó model mới báo câu đó nói khác mục han_gui."""
    moi = {"id": "han_gui_10", "kind": "luat", "name": "Hạn gửi ngày 10", "file": "b.md",
           "quote": "Chủ hộ gửi hoá đơn chậm nhất vào ngày 10", "certainty": "chac"}
    assert extract.propose(bo_han, ["b.md"], runner=fake_co([], [moi]))["flags"] == 0
    res = extract.propose(bo_han, ["b.md"], runner=fake_co(
        [{"id": "han_gui", "file": "b.md", "quote": "Chủ hộ gửi hoá đơn chậm nhất vào ngày 10 của tháng sau."}]))
    assert res["flags"] == 2
    assert store.duyet_tat_ca(bo_han, ["han_gui_10"], by="po") == {"da_duyet": 0, "bo_qua_mau_thuan": 1}


def test_muc_de_xuat_lai_duoi_ma_cu_khong_keo_co(bo_han):
    """Model đề xuất lại mã đã có với một câu trích khác: mục cũ giữ nguyên, không nhận cờ theo câu trích nó không mang."""
    lai = {"id": "han_gui", "kind": "luat", "name": "Hạn gửi", "file": "b.md",
           "quote": "Chủ hộ gửi hoá đơn chậm nhất vào ngày 10", "certainty": "chac"}
    khac = {"id": "muc_khac", "kind": "luat", "name": "Mục khác", "file": "a.md", "quote": "# Quy trình"}
    extract.propose(bo_han, ["a.md"], runner=fake_co([], [khac]))
    extract.propose(bo_han, ["b.md"], runner=fake_co([{"id": "muc_khac", "file": "b.md",
                                                       "quote": "Chủ hộ gửi hoá đơn chậm nhất vào ngày 10 của tháng sau."}], [lai]))
    assert [f["item"] for f in store.load(bo_han)["flags"]] == ["muc_khac"]


# ── Chọn mục đã có theo độ liên quan ─────────────────────────────────────────

def test_chon_muc_lien_quan_vuot_nguong():
    known = {f"muc_{i}": (f"Mục thứ {i}", f"Mô tả chung số {i}.") for i in range(295)}
    known["muc_250"] = ("Hạn mức tín dụng", "Giới hạn tối đa được cấp.")
    da_bo = {f"bo_{i}": f"Mục bỏ {i}" for i in range(5)}
    da_bo["bo_4"] = "Hạn mức bảo lãnh"
    van_ban = "Quy định mới về hạn mức tín dụng và hạn mức bảo lãnh áp dụng từ quý sau."
    chon = extract.chon_muc_da_co(van_ban, known, da_bo)
    assert len(chon) == extract.MUC_DA_CO_TOI_DA == 200
    assert "muc_250" in chon
    assert "bo_4" in chon
    assert chon[0] == "muc_250"
    # Các mục cùng 0 điểm giữ nguyên thứ tự lưu.
    khong_diem = [m for m in chon if m not in ("muc_250", "bo_4")]
    assert khong_diem == [f"muc_{i}" for i in range(len(khong_diem))]


def test_chon_muc_it_giu_thu_tu():
    known = {
        "a": ("Hồ sơ", "Tập giấy tờ."),
        "b": ("Biểu mẫu", "Mẫu khai."),
        "c": ("Hạn mức tín dụng", "Giới hạn vay."),
    }
    da_bo = {"d": "Tài sản bảo đảm"}
    chon = extract.chon_muc_da_co("Điều chỉnh hạn mức tín dụng.", known, da_bo, toi_da=10)
    assert chon == ["a", "b", "c", "d"]


def test_propose_prompt_co_muc_lien_quan():
    store.create("lq", "Liên quan")
    sources.add("lq", "goc.md", "Tài liệu gốc về các quy tắc nghiệp vụ.\n".encode())
    muc = [
        {"id": f"muc_{i}", "kind": "thuc_the", "name": f"Thực thể {i}", "definition": f"Khái niệm số {i}.",
         "certainty": "chac", "note": "",
         "source": {"file": "goc.md", "line": 1, "quote": "Tài liệu gốc về các quy tắc nghiệp vụ."}}
        for i in range(10)
    ]
    muc[8]["name"] = "Hạn mức tín dụng"
    muc[8]["definition"] = "Tối đa 500 triệu đồng mỗi khách hàng."
    store.add_items("lq", muc)

    sources.add("lq", "moi.md", "Chính sách mới: hạn mức tín dụng nâng lên 1 tỷ đồng.\n".encode())
    seen = []

    def runner(prompt: str) -> str:
        seen.append(prompt)
        return json.dumps({"items": []})

    res = extract.propose("lq", ["moi.md"], runner=runner, toi_da_da_co=3)
    assert res["muc_da_co_dua_vao"] == 3
    assert "muc_8 (Hạn mức tín dụng)" in seen[0]
    assert "muc_9 (Thực thể 9)" not in seen[0]


def test_chon_muc_trong_so_ten_va_bo_tu_ngan():
    known = {
        "tu_ngan": ("A B C", "x y z"),
        "khop_dn": ("Không liên quan", "hạn mức tối đa"),  # 2 từ khớp định nghĩa -> 2 điểm
        "khop_ten": ("Hạn", "không trùng gì"),             # 1 từ khớp tên -> 3 điểm
    }
    chon = extract.chon_muc_da_co("A B C x y z hạn mức", known, {}, toi_da=2)
    assert chon == ["khop_ten", "khop_dn"]


# ── Rà mâu thuẫn toàn ontology ───────────────────────────────────────────────

def _tao_bo_hai_muc_trai_nhau(ten_bo: str) -> str:
    store.create(ten_bo, "Rà soát")
    sources.add(ten_bo, "a.md", HAN_5.encode())
    sources.add(ten_bo, "b.md", HAN_10.encode())
    extract.propose(ten_bo, ["a.md"], runner=fake([
        {"id": "han_gui_5", "kind": "luat", "name": "Hạn gửi ngày 5", "definition": "Gửi chậm nhất ngày 5.",
         "file": "a.md", "quote": "Chủ hộ gửi hoá đơn chậm nhất vào ngày 5", "certainty": "chac"},
    ]))
    extract.propose(ten_bo, ["b.md"], runner=fake([
        {"id": "han_gui_10", "kind": "luat", "name": "Hạn gửi ngày 10", "definition": "Gửi chậm nhất ngày 10.",
         "file": "b.md", "quote": "Chủ hộ gửi hoá đơn chậm nhất vào ngày 10", "certainty": "chac"},
    ]))
    return ten_bo


def test_ra_soat_tao_co():
    bo = _tao_bo_hai_muc_trai_nhau("ra-soat")
    # Thêm một mục đã bỏ để chắc chắn không bị đưa vào lô rà.
    sources.add(bo, "c.md", "Quy định phụ đã hết hiệu lực từ năm ngoái.\n".encode())
    extract.propose(bo, ["c.md"], runner=fake([
        {"id": "muc_bo", "kind": "luat", "name": "Mục bỏ", "definition": "Đã bỏ.",
         "file": "c.md", "quote": "Quy định phụ đã hết hiệu lực từ năm ngoái."}
    ]))
    store.decide(bo, "muc_bo", "bo", by="po")

    prompts: list[str] = []

    def runner(prompt: str) -> str:
        prompts.append(prompt)
        if len(prompts) == 1:
            return json.dumps({"conflicts": [
                {"id": "han_gui_10", "file": "a.md",
                 "quote": "Chủ hộ gửi hoá đơn chậm nhất vào ngày 5", "note": "ngày 5 trái với ngày 10"}
            ]}, ensure_ascii=False)
        return json.dumps({"conflicts": []})

    kq = extract.ra_soat_mau_thuan(bo, runner=runner, lo=1)
    assert len(prompts) == 2
    assert "muc_bo" not in prompts[0] and "muc_bo" not in prompts[1]
    assert "han_gui_5" in prompts[0] and "han_gui_10" in prompts[0]
    assert kq["lo"] == 2
    assert kq["co_moi"] == 1
    assert kq["co_ke_thua"] == 1
    assert kq["bi_loai"] == 0
    co = store.load(bo)["flags"]
    assert {f["item"] for f in co} == {"han_gui_5", "han_gui_10"}
    assert all(f["by"] == "ra-soat" and f["status"] == "mo" for f in co)


def test_ra_soat_muc_lien_quan_ngoai_nguong():
    store.create("ra-soat-lq", "Rà liên quan")
    sources.add("ra-soat-lq", "goc.md", (
        "Tài liệu nghiệp vụ chung của đơn vị.\n"
        "Hạn mức tín dụng tối đa là 500 triệu đồng.\n"
        "Hạn mức tín dụng tối đa là 1 tỷ đồng.\n"
    ).encode())
    muc = [
        {"id": "hm_500", "kind": "quy_dinh", "name": "Hạn mức tín dụng",
         "definition": "Tối đa 500 triệu đồng.", "certainty": "chac", "note": "",
         "source": {"file": "goc.md", "line": 2, "quote": "Hạn mức tín dụng tối đa là 500 triệu đồng."}},
    ] + [
        {"id": f"phu_{i}", "kind": "thuc_the", "name": f"Khái niệm {i}",
         "definition": f"Giải thích chung thứ {i}.", "certainty": "chac", "note": "",
         "source": {"file": "goc.md", "line": 1, "quote": "Tài liệu nghiệp vụ chung của đơn vị."}}
        for i in range(8)
    ] + [
        {"id": "hm_1ty", "kind": "quy_dinh", "name": "Hạn mức tín dụng mới",
         "definition": "Tối đa 1 tỷ đồng.", "certainty": "chac", "note": "",
         "source": {"file": "goc.md", "line": 3, "quote": "Hạn mức tín dụng tối đa là 1 tỷ đồng."}},
    ]
    store.add_items("ra-soat-lq", muc)
    prompts: list[str] = []

    def runner(prompt: str) -> str:
        prompts.append(prompt)
        return json.dumps({"conflicts": []})

    extract.ra_soat_mau_thuan("ra-soat-lq", runner=runner, lo=2, toi_da_da_co=2)
    assert "hm_1ty" in prompts[0]


def test_ra_soat_bo_nho():
    store.create("bo-nho", "Bộ nhỏ")
    van_ban = (
        "Mỗi hồ sơ có một mã định danh duy nhất.\n"
        "Nhân viên tiếp nhận kiểm tra chữ ký số.\n"
        "Thời hạn phản hồi khách hàng là 3 ngày làm việc.\n"
        "Biểu mẫu kê khai lưu dưới dạng điện tử.\n"
        "Thời hạn phản hồi khách hàng là 7 ngày làm việc.\n"
    )
    sources.add("bo-nho", "quy-trinh.md", van_ban.encode())
    dong = van_ban.splitlines()
    muc = [
        {"id": f"muc_{i}", "kind": "luat", "name": f"Quy tắc {i + 1}", "definition": dong[i],
         "file": "quy-trinh.md", "quote": dong[i]}
        for i in range(5)
    ]
    extract.propose("bo-nho", runner=fake(muc))
    prompts: list[str] = []

    def runner(prompt: str) -> str:
        prompts.append(prompt)
        return json.dumps({"conflicts": [
            {"id": "muc_2", "file": "quy-trinh.md",
             "quote": "Thời hạn phản hồi khách hàng là 7 ngày làm việc.", "note": "3 ngày vs 7 ngày"}
        ]}, ensure_ascii=False)

    kq = extract.ra_soat_mau_thuan("bo-nho", runner=runner)
    assert len(prompts) == 1
    assert kq["lo"] == 1 and kq["co_moi"] == 1 and kq["co_ke_thua"] == 1
    co = store.load("bo-nho")["flags"]
    assert {f["item"] for f in co} == {"muc_2", "muc_4"}
    assert all(f["by"] == "ra-soat" for f in co)


def test_ra_soat_khong_trung():
    bo = _tao_bo_hai_muc_trai_nhau("khong-trung")
    tra_loi = json.dumps({"conflicts": [
        {"id": "han_gui_5", "file": "b.md",
         "quote": "Chủ hộ gửi hoá đơn chậm nhất vào ngày 10", "note": "trái ngày"}
    ]}, ensure_ascii=False)
    lan_1 = extract.ra_soat_mau_thuan(bo, runner=lambda p: tra_loi)
    assert lan_1["co_moi"] == 1 and lan_1["co_ke_thua"] == 1
    so_co = len(store.load(bo)["flags"])

    lan_2 = extract.ra_soat_mau_thuan(bo, runner=lambda p: tra_loi)
    assert lan_2["co_moi"] == 0 and lan_2["co_ke_thua"] == 0
    assert len(store.load(bo)["flags"]) == so_co

    # Đã xử lý cờ rồi rà lại cũng không mở lại hay tạo cờ trùng.
    store.decide(bo, "han_gui_5", "dong_y", by="po", note="Theo văn bản mới")
    lan_3 = extract.ra_soat_mau_thuan(bo, runner=lambda p: tra_loi)
    assert lan_3["co_moi"] == 0 and lan_3["co_ke_thua"] == 0


def test_ra_soat_cau_trich_bia():
    bo = _tao_bo_hai_muc_trai_nhau("trich-bia")
    tra_loi = json.dumps({"conflicts": [
        {"id": "han_gui_5", "file": "b.md", "quote": "Câu này hoàn toàn bịa không có trong tệp.", "note": "bịa"},
        {"id": "muc_khong_ton_tai", "file": "b.md", "quote": "Chủ hộ gửi hoá đơn chậm nhất vào ngày 10", "note": "lạ"},
        {"id": "han_gui_5", "file": "a.md", "quote": "gửi hoá đơn chậm nhất vào ngày 5", "note": "trùng chính nó"},
    ]}, ensure_ascii=False)
    kq = extract.ra_soat_mau_thuan(bo, runner=lambda p: tra_loi)
    assert kq["co_moi"] == 0 and kq["co_ke_thua"] == 0 and kq["bi_loai"] == 3
    assert store.load(bo).get("flags", []) == []


def test_ra_soat_tai_lieu_da_go():
    bo = _tao_bo_hai_muc_trai_nhau("da-go")
    sources.remove(bo, "a.md")
    tra_loi = json.dumps({"conflicts": [
        {"id": "han_gui_10", "file": "a.md", "quote": "Chủ hộ gửi hoá đơn chậm nhất vào ngày 5", "note": "tệp đã gỡ"},
        {"id": "han_gui_5", "file": "b.md", "quote": "Chủ hộ gửi hoá đơn chậm nhất vào ngày 10", "note": "tệp còn"},
    ]}, ensure_ascii=False)
    kq = extract.ra_soat_mau_thuan(bo, runner=lambda p: tra_loi)
    assert kq["bi_loai"] == 1
    assert kq["co_moi"] == 1
    co = store.load(bo)["flags"]
    assert any(f["item"] == "han_gui_5" and f["by"] == "ra-soat" for f in co)



