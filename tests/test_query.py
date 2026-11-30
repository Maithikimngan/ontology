import json
import unicodedata

import pytest

from studio import query, store
from studio.config import domain_dir
from studio.query import KhongTraLoi


def _muc(ma, ten, dinh_nghia="", kind="thuc_the", **them):
    return dict({"id": ma, "kind": kind, "name": ten, "definition": dinh_nghia, "certainty": "chac", "note": "",
                 "source": {"file": "a.md", "line": 1, "quote": "q"}}, **them)


@pytest.fixture
def bo():
    """Bộ `thu`: chốt v1 gồm dai_ly_thue, ho, quan hệ ho_so_cua_ho (treo vì ho_so chưa duyệt); sau đó duyệt `moi` mà không chốt."""
    store.create("thu", "Thử")
    store.add_items("thu", [
        _muc("dai_ly_thue", "Đại lý thuế", "Tổ chức làm thủ tục thuế thay cho hộ kinh doanh."),
        _muc("ho", "Hộ kinh doanh", "Khách trả phí"),
        _muc("ho_so", "Hồ sơ", "Một lần làm việc"),
        _muc("ho_so_cua_ho", "Hồ sơ thuộc Hộ", kind="quan_he", **{"from": "ho_so", "to": "ho"}),
    ])
    for ma in ("dai_ly_thue", "ho", "ho_so_cua_ho"):
        store.decide("thu", ma, "dong_y", by="po")
    store.freeze("thu", "bản đầu", by="po")
    store.add_items("thu", [_muc("moi", "Mục mới", "Chưa chốt")])
    store.decide("thu", "moi", "dong_y", by="po")
    return "thu"


def _viet_ban(bo, snap, items=None, title=None):
    """Viết tay một bản chốt v1 (giả lập bản cũ)."""
    store.create(bo, title or bo)
    vd = domain_dir(bo) / "versions"
    vd.mkdir(parents=True, exist_ok=True)
    (vd / "v1.json").write_text(json.dumps(snap, ensure_ascii=False), encoding="utf-8")
    meta = [{"version": 1, "note": "", "by": "po", "at": "2026-01-01T00:00:00+00:00",
             "items": len(snap) if items is None else items}]
    (vd / "index.json").write_text(json.dumps(meta, ensure_ascii=False), encoding="utf-8")


def _ma(res):
    return [r["ma"] for r in res["ket_qua"]]


def test_chuan_hoa():
    assert query.chuan_hoa("  Đại   LÝ ") == "dai ly"
    assert query.chuan_hoa("Hộ kinh doanh (khách)") == "ho kinh doanh khach"
    assert query.chuan_hoa("dai_ly_thue") == "dai ly thue"
    nfc = unicodedata.normalize("NFC", "Hộ")
    nfd = unicodedata.normalize("NFD", "Hộ")
    assert nfc != nfd
    assert query.chuan_hoa(nfc) == query.chuan_hoa(nfd) == "ho"


def test_tim_khong_dau_hoa_thuong(bo):
    for tu in ("dai ly", "ĐẠI LÝ", unicodedata.normalize("NFD", "đại lý"), unicodedata.normalize("NFC", "đại lý")):
        res = query.tim(bo, tu)
        assert "dai_ly_thue" in _ma(res)
        assert res["bo"] == "thu" and res["phien_ban"] == 1
    assert query.tim(bo, unicodedata.normalize("NFD", "Hộ kinh")) == query.tim(bo, unicodedata.normalize("NFC", "Hộ kinh"))


def test_tim_cac_chu_khong_lien_nhau(bo):
    res = query.tim(bo, "đại lý thuế hộ")
    assert _ma(res) == ["dai_ly_thue"]
    r = res["ket_qua"][0]
    assert r == {"ma": "dai_ly_thue", "loai": "thuc_the", "ten": "Đại lý thuế",
                 "dinh_nghia": "Tổ chức làm thủ tục thuế thay cho hộ kinh doanh."}
    # Khớp theo đầu từ, không theo chuỗi con thô: "inh" nằm giữa "kinh" (tên "Hộ kinh doanh") nhưng không khớp.
    assert query.tim(bo, "inh")["ket_qua"] == []
    assert query.tim(bo, "kinh")["ket_qua"] != []


def test_tim_thu_tu_uu_tien(bo):
    # "Đại lý thuế" xếp trước "Hộ kinh doanh" theo tên, nhưng chỉ khớp qua định nghĩa nên phải đứng sau.
    assert _ma(query.tim(bo, "hộ kinh doanh")) == ["ho", "dai_ly_thue"]
    snap = {
        "c": {"kind": "thuc_the", "name": "Chỉ trong định nghĩa", "definition": "nói về thuế"},
        "thue_ma": {"kind": "thuc_the", "name": "Khác", "definition": ""},
        "am": {"kind": "thuc_the", "name": "Thuế môn bài", "definition": ""},
        "a": {"kind": "thuc_the", "name": "Thuế", "definition": ""},
        "ap": {"kind": "thuc_the", "name": "Áp thuế", "definition": ""},
    }
    _viet_ban("xep", snap)
    # "Áp thuế" xếp trước "Thuế" theo tên nhưng bậc 0 (trùng tên) vẫn thắng; cùng bậc 1 thì xếp theo tên.
    assert _ma(query.tim("xep", "thuế")) == ["a", "ap", "am", "thue_ma", "c"]


def test_tim_toi_da_10():
    snap = {f"m{i:02d}": {"kind": "thuc_the", "name": f"Thuế số {i:02d}", "definition": ""} for i in range(15)}
    _viet_ban("nhieu", snap)
    res = query.tim("nhieu", "thuế")
    assert len(res["ket_qua"]) == 10
    assert _ma(res) == [f"m{i:02d}" for i in range(10)]


def test_khong_lo_muc_chua_chot(bo):
    res = query.tim(bo, "moi")
    assert res == {"bo": "thu", "phien_ban": 1, "ket_qua": [], "thong_bao": "Chưa có trong ontology bản v1."}
    assert query.xem_muc(bo, "moi")["ket_qua"] == []
    res = query.xem_muc(bo, "ho_so")
    assert res["ket_qua"] == [] and res["thong_bao"] == "Chưa có trong ontology bản v1."
    # Quan hệ treo (ho_so chưa duyệt) không lộ ra ở đâu.
    assert "ho_so_cua_ho" not in _ma(query.tim(bo, "hồ sơ"))
    assert query.xem_muc(bo, "ho_so_cua_ho")["ket_qua"] == []
    assert query.lien_quan(bo, "ho")["ket_qua"] == []
    assert "ho_so_cua_ho" not in query.ban_chot(bo)[1]


def test_quan_he_treo_trong_ban_cu():
    src = {"file": "a.md", "line": 4, "quote": "hồ sơ của hộ"}
    snap = {
        "ho": {"kind": "thuc_the", "name": "Hộ kinh doanh", "definition": "Khách", "source": src},
        "ho_so": {"kind": "thuc_the", "name": "Hồ sơ", "definition": "", "source": src},
        "ho_so_cua_ho": {"kind": "quan_he", "name": "Hồ sơ thuộc Hộ", "definition": "", "from": "ho_so",
                         "to": "ho", "source": src},
        "treo": {"kind": "quan_he", "name": "Treo", "definition": "", "from": "ho", "to": "khong_co", "source": src},
    }
    _viet_ban("cu", snap, items=4, title="Bộ cũ")
    store.create("chua-chot", "Chưa chốt")
    assert query.danh_sach_bo() == {"ket_qua": [{"bo": "cu", "ten": "Bộ cũ", "phien_ban": 1, "so_muc": 3}]}
    res = query.lien_quan("cu", "ho")
    assert res["bo"] == "cu" and res["phien_ban"] == 1
    assert res["ket_qua"] == [{"ma": "ho_so_cua_ho", "ten": "Hồ sơ thuộc Hộ",
                               "tu": {"ma": "ho_so", "ten": "Hồ sơ"}, "den": {"ma": "ho", "ten": "Hộ kinh doanh"},
                               "nguon": {"tep": "a.md", "dong": 4, "trich": "hồ sơ của hộ"}}]
    assert query.xem_muc("cu", "treo")["ket_qua"] == []
    qh = query.xem_muc("cu", "ho_so_cua_ho")["ket_qua"]
    assert qh["loai"] == "quan_he" and qh["ten"] == "Hồ sơ thuộc Hộ"
    assert qh["tu"] == {"ma": "ho_so", "ten": "Hồ sơ"} and qh["den"] == {"ma": "ho", "ten": "Hộ kinh doanh"}
    assert _ma(query.tim("cu", "treo")) == []
    r = query.tim("cu", "hồ sơ thuộc")["ket_qua"][0]
    assert r["tu"] == {"ma": "ho_so", "ten": "Hồ sơ"} and r["den"] == {"ma": "ho", "ten": "Hộ kinh doanh"}
    lq = query.lien_quan("cu", "khong_co")
    assert lq["ket_qua"] == [] and lq["thong_bao"] == "Chưa có trong ontology bản v1."


def test_quan_he_treo_day_chuyen():
    # q1 treo vì trỏ tới mã không có; q2 trỏ tới q1 nên cũng phải bị ẩn.
    snap = {"ho": {"kind": "thuc_the", "name": "Hộ", "definition": ""},
            "q1": {"kind": "quan_he", "name": "Một", "definition": "", "from": "ho", "to": "khong_co"},
            "q2": {"kind": "quan_he", "name": "Hai", "definition": "", "from": "ho", "to": "q1"}}
    _viet_ban("chuoi", snap)
    assert set(query.ban_chot("chuoi")[1]) == {"ho"}
    assert query.lien_quan("chuoi", "ho")["ket_qua"] == []
    assert query.tim("chuoi", "hai")["ket_qua"] == []
    assert query.danh_sach_bo()["ket_qua"][0]["so_muc"] == 1


def test_nhieu_phien_ban(bo):
    assert query.con_truot(bo, "mục mới") is True
    store.freeze(bo, "thêm mục mới", by="po")
    assert query.tim(bo, "mục mới", 1)["ket_qua"] == []
    assert query.xem_muc(bo, "moi", 1)["ket_qua"] == []
    res = query.tim(bo, "mục mới")
    assert res["phien_ban"] == 2 and _ma(res) == ["moi"]
    assert query.xem_muc(bo, "moi")["ket_qua"]["ten"] == "Mục mới"
    assert query.tim(bo, "mục mới", 2)["phien_ban"] == 2
    assert query.con_truot(bo, "mục mới") is False
    assert query.danh_sach_bo()["ket_qua"][0]["phien_ban"] == 2


def test_ban_cu_thieu_certainty():
    snap = {"ho": {"kind": "thuc_the", "name": "Hộ", "definition": "Dòng một\nDòng hai", "review_note": "ok",
                   "source": {"file": "a.md", "line": 2, "quote": "hộ"}},
            "dai": {"kind": "thuc_the", "name": "Dài", "definition": "x" * 200, "certainty": "can_doi_chieu",
                    "note": "Thuộc Hộ.", "source": {"file": "b.md", "line": 5, "quote": "dài"}}}
    _viet_ban("cu", snap)
    res = query.xem_muc("cu", "ho")
    assert res["bo"] == "cu" and res["phien_ban"] == 1
    assert res["ket_qua"] == {"ma": "ho", "loai": "thuc_the", "ten": "Hộ", "dinh_nghia": "Dòng một\nDòng hai",
                              "do_chac": "khong_ro", "note": "", "review_note": "ok",
                              "nguon": {"tep": "a.md", "dong": 2, "trich": "hộ"}}
    dai = query.xem_muc("cu", "dai")["ket_qua"]
    assert dai["do_chac"] == "can_doi_chieu" and dai["note"] == "Thuộc Hộ."
    # Một dòng định nghĩa: dòng đầu, cắt ở 160 ký tự kèm "…".
    assert query.tim("cu", "hộ")["ket_qua"][0]["dinh_nghia"] == "Dòng một"
    assert query.tim("cu", "dài")["ket_qua"][0]["dinh_nghia"] == "x" * 160 + "…"


def test_chua_chot():
    store.create("trong", "Trống")
    for goi in (lambda: query.tim("trong", "x"), lambda: query.xem_muc("trong", "x"),
                lambda: query.lien_quan("trong", "x"), lambda: query.ban_chot("trong")):
        with pytest.raises(KhongTraLoi, match="^Bộ này chưa chốt phiên bản nào.$"):
            goi()
    assert query.danh_sach_bo() == {"ket_qua": []}
    assert query.con_truot("trong", "x") is False


def test_tham_so_xau(bo, data):
    for tu in ("", "   ", "  ,. ", "???"):
        with pytest.raises(KhongTraLoi, match="^Từ khoá trống.$"):
            query.tim(bo, tu)
        assert query.con_truot(bo, tu) is False
    assert query.con_truot(bo, "khong co gi") is True
    assert query.con_truot(bo, "đại lý") is False
    for n in (0, -1, 99):
        for goi in (lambda: query.tim(bo, "ho", n), lambda: query.xem_muc(bo, "ho", n),
                    lambda: query.lien_quan(bo, "ho", n), lambda: query.ban_chot(bo, n)):
            with pytest.raises(KhongTraLoi, match=f"^Không có phiên bản {n}.$"):
                goi()
    for n in (True, False):
        with pytest.raises(KhongTraLoi, match=f"^Không có phiên bản {n}.$"):
            query.tim(bo, "ho", n)
    assert query.tim(bo, "đại lý", 1)["phien_ban"] == 1
    # Bản chốt nằm ngoài ONTO_DATA không được đọc.
    ngoai = data.parent / "x"
    (ngoai / "versions").mkdir(parents=True)
    (ngoai / "ontology.json").write_text('{"items": []}', encoding="utf-8")
    (ngoai / "versions" / "v1.json").write_text('{"lo": {"kind": "thuc_the", "name": "Lộ"}}', encoding="utf-8")
    (ngoai / "versions" / "index.json").write_text('[{"version": 1}]', encoding="utf-8")
    for ten in ("../x", "THU", ""):
        for goi in (lambda: query.tim(ten, "lộ"), lambda: query.xem_muc(ten, "lo"),
                    lambda: query.lien_quan(ten, "lo"), lambda: query.ban_chot(ten)):
            with pytest.raises(KhongTraLoi, match="^Tên bộ không hợp lệ"):
                goi()
        assert query.con_truot(ten, "lộ") is False
    with pytest.raises(KhongTraLoi, match="^Chưa có bộ khong-co.$"):
        query.tim("khong-co", "x")
    assert query.con_truot("khong-co", "x") is False
