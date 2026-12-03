"""T1: giá trị cho phép của cột (CHECK ... IN (...), ENUM(...)) và cách in trong văn bản cấu trúc."""
from pathlib import Path

from studio import cau_truc
from studio.cau_truc import Bang, CauTruc, Cot

GOC = Path(__file__).resolve().parent.parent


def _cot(sql: str, ten: str) -> Cot:
    ct = cau_truc.doc_sql("t.sql", sql.encode())
    return next(c for b in ct.bang for c in b.cot if c.ten == ten)


def test_check_in_muc_cot():
    c = _cot("CREATE TABLE t (TrangThai NVARCHAR(30) NOT NULL CHECK (TrangThai IN ('Nhap','DaNop','BiTraLai')));",
             "TrangThai")
    assert c.gia_tri == ["Nhap", "DaNop", "BiTraLai"]
    assert c.kieu == "NVARCHAR(30)" and not c.cho_rong


def test_check_in_muc_bang_co_ten_rang_buoc():
    sql = ("CREATE TABLE t (id INT PRIMARY KEY, TrangThai VARCHAR(10),"
           " CONSTRAINT ck_tt CHECK (TrangThai IN (N'A', N'B')));")
    assert _cot(sql, "TrangThai").gia_tri == ["A", "B"]
    assert _cot(sql, "id").gia_tri == []


def test_check_in_muc_bang_khong_ten_va_ngoac_vuong():
    sql = "CREATE TABLE t ([Loai] VARCHAR(5), CHECK ([Loai] IN ('x','y')));"
    assert _cot(sql, "Loai").gia_tri == ["x", "y"]


def test_enum_mysql():
    c = _cot("CREATE TABLE `t` (`goi` ENUM('co_ban','nang_cao') NOT NULL);", "goi")
    assert c.gia_tri == ["co_ban", "nang_cao"]
    assert c.kieu == "ENUM"


def test_check_khac_khong_lay():
    sql = "CREATE TABLE t (tien INT CHECK (tien > 0), ma VARCHAR(3) CHECK (ma IN ('a') OR ma IS NULL));"
    assert _cot(sql, "tien").gia_tri == []
    assert _cot(sql, "ma").gia_tri == []


def test_van_ban_mau_khong_doi_mot_byte():
    p = GOC / "paper" / "tai-lieu-mau" / "he-thong-cu.sql"
    mong = (GOC / "tests" / "du-lieu" / "he-thong-cu.van-ban.txt").read_text(encoding="utf-8")
    assert cau_truc.van_ban(cau_truc.doc_sql(p.name, p.read_bytes())) == mong


def _vb(cot: Cot) -> str:
    return cau_truc.van_ban(CauTruc([Bang("t", [cot])], [], "sql")).splitlines()[1]


def test_van_ban_in_gia_tri_truoc_chu_thich():
    c = Cot("TrangThai", "NVARCHAR(30)", False, False, "trạng thái hồ sơ", ["Nhap", "DaNop", "BiTraLai"])
    assert _vb(c) == "CỘT t.TrangThai: NVARCHAR(30), không rỗng, giá trị: Nhap | DaNop | BiTraLai — trạng thái hồ sơ"


def test_van_ban_gioi_han_20_gia_tri_va_mot_dong():
    c = Cot("x", "INT", True, False, "", [str(i) for i in range(25)])
    assert _vb(c).endswith("giá trị: " + " | ".join(str(i) for i in range(20)) + " | …(+5)")
    c = Cot("x", "INT", True, False, "", ["a\nb", "c"])
    assert _vb(c) == "CỘT t.x: INT, giá trị: a b | c"
