"""Cấu trúc dữ liệu: dạng chung, bộ đọc file, lưu như tài liệu.

Ưu tiên số một: không giá trị dữ liệu nào của khách (ở đây là số điện thoại SDT) lọt vào văn bản cấu trúc,
giá trị trả về, hay bất kỳ file nào dưới ONTO_DATA.
"""
import io
import json
import os
from pathlib import Path

import pytest

from studio import cau_truc, sources
from studio.cau_truc import Bang, CauTruc, Cot, KhoaNgoai

SDT = "0912345678"


def _quet(goc, gia_tri: str = SDT) -> int:
    """Quét mọi file dưới ONTO_DATA (cả tên file): không được chứa giá trị. Trả số file đã quét."""
    dem = 0
    can = [gia_tri.encode("utf-8"), gia_tri.encode("utf-16-le")]
    for thu_muc, _, ten_cac_file in os.walk(goc):
        for ten in ten_cac_file:
            assert gia_tri not in ten
            noi_dung = Path(thu_muc, ten).read_bytes()
            for c in can:
                assert c not in noi_dung, f"{ten} chứa dữ liệu khách"
            dem += 1
    return dem


def _khong_lo(ct: CauTruc, data, ten: str = "mau") -> dict:
    """Kiểm CauTruc, văn bản cấu trúc, kết quả lưu và mọi file đã ghi đều không chứa SDT."""
    assert SDT not in repr(ct)
    assert SDT not in cau_truc.van_ban(ct)
    muc = cau_truc.luu("bo", ten, ct)
    assert SDT not in json.dumps(muc, ensure_ascii=False)
    assert SDT not in json.dumps(sources.listing("bo"), ensure_ascii=False)
    assert _quet(data) >= 3  # có ghi thật: cặp file + meta
    return muc


# ---------- văn bản cấu trúc ----------

def _hoa_don() -> CauTruc:
    return CauTruc(
        bang=[
            Bang("hoa_don", [Cot("ma_hd", "int", False, True), Cot("ma_kh", "int", False, False)],
                 "Hoá đơn bán lẻ"),
            Bang("khach_hang", [Cot("ma_kh", "int", False, True),
                                Cot("ten", "nvarchar(100)", True, False, "Tên\nkhách")]),
        ],
        khoa_ngoai=[KhoaNgoai("hoa_don", "ma_kh", "khach_hang", "ma_kh")],
        loai_nguon="sql",
    )


def test_van_ban_dung_dinh_dang():
    assert cau_truc.van_ban(_hoa_don()) == (
        "BẢNG hoa_don (bảng, 2 cột) — Hoá đơn bán lẻ\n"
        "CỘT hoa_don.ma_hd: int, khoá chính\n"
        "CỘT hoa_don.ma_kh: int, không rỗng\n"
        "BẢNG khach_hang (bảng, 2 cột)\n"
        "CỘT khach_hang.ma_kh: int, khoá chính\n"
        "CỘT khach_hang.ten: nvarchar(100) — Tên khách\n"
        "KHOÁ NGOẠI hoa_don.ma_kh -> khach_hang.ma_kh"
    )


def test_van_ban_cat_chu_thich_150_va_moi_dong_du_8_ky_tu():
    dai = "x" * 300
    ct = CauTruc([Bang("a", [Cot("b", "", True, False, dai + "\r\nthêm")], "dòng 1\ndòng 2 " + dai)],
                 [KhoaNgoai("a", "b", "a", "b")], "sql")
    vb = cau_truc.van_ban(ct)
    dong = vb.split("\n")
    assert len(dong) == 3
    assert all(len(d) >= 8 for d in dong)
    assert dong[0].startswith("BẢNG a (bảng, 1 cột) — dòng 1 dòng 2 x")
    assert len(dong[0].split(" — ", 1)[1]) == 150
    assert len(dong[1].split(" — ", 1)[1]) == 150
    assert dong[1].startswith("CỘT a.b: chưa rõ")
    assert sources.locate(vb, dong[1]) == 2


# ---------- CSV ----------

class LuongDem:
    """Luồng 100 MB giả, sinh dần (không giữ trong RAM): dòng đầu rồi các dòng dữ liệu chứa SDT tới đủ `tong` byte.

    Có `read` và `readline` (đúng như luồng thật: readline chỉ dừng ở \\n). Đếm số byte đã trả ra."""

    def __init__(self, dau: bytes, tong: int = 100 * 1024 * 1024, het_dong: bytes = b"\n"):
        self.dau = dau
        self.dong = f"1,Nguyen Van A,{SDT}".encode() + het_dong
        self.tong = tong
        self.da_doc = 0

    def _byte(self, p: int) -> bytes:
        if p < len(self.dau):
            return self.dau[p:p + 1]
        q = (p - len(self.dau)) % len(self.dong)
        return self.dong[q:q + 1]

    def read(self, size: int = -1) -> bytes:
        assert 0 < size <= 65536, "phải giới hạn số byte mỗi lần đọc"
        het = min(self.da_doc + size, self.tong)
        ra = b"".join(self._byte(p) for p in range(self.da_doc, het))
        self.da_doc = het
        return ra

    def readline(self, size: int = -1) -> bytes:
        assert 0 < size <= 65536, "phải giới hạn readline"
        ra = bytearray()
        while len(ra) < size and self.da_doc < self.tong:
            b = self.read(1)
            ra += b
            if b == b"\n":
                break
        return bytes(ra)

    def __getattr__(self, ten):
        raise AssertionError(f"không được gọi luong.{ten}")


DAU = "ma_kh,ho_ten,so_dien_thoai"


@pytest.mark.parametrize("het_dong", [b"\n", b"\r\n", b"\r"])
def test_doc_csv_chi_doc_dong_dau_cua_luong_100mb(data, het_dong):
    # \r: tệp CSV kiểu Excel/Mac cũ; readline sẽ đọc tới 64 KB dòng dữ liệu.
    luong = LuongDem(DAU.encode() + het_dong, het_dong=het_dong)
    ct = cau_truc.doc_csv("khach_hang.csv", luong)
    assert luong.da_doc <= len(DAU) + 1
    assert ct.loai_nguon == "csv"
    assert [b.ten for b in ct.bang] == ["khach_hang"]
    assert [c.ten for c in ct.bang[0].cot] == ["ma_kh", "ho_ten", "so_dien_thoai"]
    assert all(c.cho_rong and not c.khoa_chinh for c in ct.bang[0].cot)
    _khong_lo(ct, data)


def test_doc_csv_dong_dau_qua_dai_bao_loi(data):
    luong = io.BytesIO(b"a" * 200_000)
    with pytest.raises(ValueError):
        cau_truc.doc_csv("t.csv", luong)
    assert luong.tell() <= 65536


def test_doc_csv_lech_ngoac_kep_bao_loi_khong_lo(data):
    luong = LuongDem(b'ma,"ten\n')
    with pytest.raises(ValueError) as e:
        cau_truc.doc_csv("kh.csv", luong)
    assert SDT not in str(e.value)
    assert luong.da_doc <= 65536
    assert _quet(data) == 0


def test_doc_csv_ngoac_kep_hop_le_co_xuong_dong():
    luong = LuongDem(b'ma,"ten\nkhach",dia_chi\r\n')
    ct = cau_truc.doc_csv("kh.csv", luong)
    assert [c.ten for c in ct.bang[0].cot] == ["ma", "ten khach", "dia_chi"]
    assert luong.da_doc <= len(b'ma,"ten\nkhach",dia_chi\r')


def test_doc_csv_ma_hoa_va_dau_phan_cach():
    ct = cau_truc.doc_csv("kh.csv", io.BytesIO("﻿mã;tên khách;địa chỉ\r\n".encode("utf-8")))
    assert [c.ten for c in ct.bang[0].cot] == ["mã", "tên khách", "địa chỉ"]
    ct = cau_truc.doc_csv("kh.csv", io.BytesIO("Đơn\tGiá\n".encode("cp1258")))
    assert [c.ten for c in ct.bang[0].cot] == ["Đơn", "Giá"]
    ct = cau_truc.doc_csv("kh.csv", io.BytesIO(b"\x81\xe9,\"cot b\"\n"))
    assert [c.ten for c in ct.bang[0].cot][1:] == ["cot b"]  # latin-1


def test_doc_csv_dong_dau_giong_du_lieu_bi_tu_choi(data):
    with pytest.raises(ValueError) as e:
        cau_truc.doc_csv("kh.csv", io.BytesIO(f"1,Nguyen Van A,{SDT}\n".encode()))
    assert SDT not in str(e.value)
    with pytest.raises(ValueError):
        cau_truc.doc_csv("kh.csv", io.BytesIO(b"a@b.vn,ten\n"))
    with pytest.raises(ValueError):
        cau_truc.doc_csv("kh.csv", io.BytesIO(b"1,2,ten\n"))
    with pytest.raises(ValueError):
        cau_truc.doc_csv("kh.csv", io.BytesIO(b"ten,dia_chi,ma,0912 345 678\n"))
    with pytest.raises(ValueError):
        cau_truc.doc_csv("kh.csv", io.BytesIO(b""))
    assert _quet(data) == 0


# ---------- JSON ----------

def test_doc_json_mang_chi_giu_khoa_va_kieu(data):
    mau = [{
        "ma_kh": 1, "ho_ten": "Nguyễn Văn A", "so_dt": SDT, "vip": True, "ghi_chu": None,
        "the": [SDT, "x"], "dia_chi": {"tinh": "Hà Nội", "sau": {"ba": {"bon": SDT}}, "rong": {}},
        "diem": 1.5,
    }, {"khac": SDT}]
    ct = cau_truc.doc_json("khach_hang.json", json.dumps(mau, ensure_ascii=False).encode())
    assert ct.loai_nguon == "json"
    b = ct.bang[0]
    assert b.ten == "khach_hang"
    assert [(c.ten, c.kieu) for c in b.cot] == [
        ("ma_kh", "số"), ("ho_ten", "chuỗi"), ("so_dt", "chuỗi"), ("vip", "đúng/sai"),
        ("ghi_chu", "chưa rõ"), ("the", "danh sách"), ("dia_chi.tinh", "chuỗi"),
        ("dia_chi.sau.ba", "đối tượng"), ("dia_chi.rong", "đối tượng"), ("diem", "số"),
    ]
    assert all(c.cho_rong and not c.khoa_chinh for c in b.cot)
    assert ct.khoa_ngoai == []
    _khong_lo(ct, data)


def test_doc_json_goc_la_object():
    ct = cau_truc.doc_json("don.json", b'{"ma": "A1", "tong": 10}')
    assert [(c.ten, c.kieu) for c in ct.bang[0].cot] == [("ma", "chuỗi"), ("tong", "số")]


def test_doc_json_10000_ban_ghi_bi_tu_choi(data):
    du_lieu = json.dumps([{"ten": "Nguyen Van A", "so_dt": SDT}] * 10_000).encode()
    assert len(du_lieu) > 256 * 1024
    with pytest.raises(ValueError, match="Chỉ cần một bản ghi mẫu, không tải cả bản dữ liệu."):
        cau_truc.doc_json("kh.json", du_lieu)
    assert _quet(data) == 0


@pytest.mark.parametrize("du_lieu", [b"[]", b"5", b'"x"', b"[1, 2]", b"{khong hop le", b"\xff\xfe\x00"])
def test_doc_json_sai_dang_bao_loi(du_lieu):
    with pytest.raises(ValueError):
        cau_truc.doc_json("x.json", du_lieu)


def test_doc_json_khoa_giong_du_lieu_bi_tu_choi():
    with pytest.raises(ValueError) as e:
        cau_truc.doc_json("x.json", json.dumps({SDT: {"ten": "A"}}).encode())
    assert SDT not in str(e.value)


# ---------- SQL ----------

SQL_SERVER = """
SET ANSI_NULLS ON
GO
CREATE TABLE [dbo].[tbl_KH](
    [MaKH] [int] IDENTITY(1,1) NOT NULL,
    [TenKH] [nvarchar](100) NULL,
    [SoDT] [varchar](20) NULL DEFAULT ('0000000000'),
    [GhiChu] nvarchar(max) NULL,
 CONSTRAINT [PK_tbl_KH] PRIMARY KEY CLUSTERED ([MaKH] ASC)
) ON [PRIMARY]
GO
CREATE TABLE [dbo].[tbl_HD](
    [MaHD] [int] NOT NULL PRIMARY KEY,
    [MaKH] [int] NOT NULL,
    [TongTien] [decimal](18, 2) NULL
)
GO
ALTER TABLE [dbo].[tbl_HD]  WITH CHECK ADD  CONSTRAINT [FK_HD_KH] FOREIGN KEY([MaKH])
REFERENCES [dbo].[tbl_KH] ([MaKH])
GO
CREATE NONCLUSTERED INDEX [IX_KH] ON [dbo].[tbl_KH] ([TenKH])
GO
EXEC sys.sp_addextendedproperty @name=N'MS_Description', @value=N'Khách hàng' ,
  @level0type=N'SCHEMA',@level0name=N'dbo', @level1type=N'TABLE',@level1name=N'tbl_KH'
GO
EXEC sys.sp_addextendedproperty @name=N'MS_Description', @value=N'Số điện thoại' , @level0type=N'SCHEMA',
  @level0name=N'dbo', @level1type=N'TABLE',@level1name=N'tbl_KH', @level2type=N'COLUMN',@level2name=N'SoDT'
GO
INSERT [dbo].[tbl_KH] ([TenKH], [SoDT]) VALUES (N'Nguyễn; Văn A', N'0912345678')
GO
"""


def test_doc_sql_sql_server(data):
    ct = cau_truc.doc_sql("kho.sql", SQL_SERVER.encode("utf-8"))
    assert ct.loai_nguon == "sql"
    kh, hd = ct.bang
    assert (kh.ten, kh.chu_thich) == ("tbl_KH", "Khách hàng")
    assert [(c.ten, c.kieu, c.cho_rong, c.khoa_chinh) for c in kh.cot] == [
        ("MaKH", "int", False, True), ("TenKH", "nvarchar(100)", True, False),
        ("SoDT", "varchar(20)", True, False), ("GhiChu", "nvarchar(max)", True, False),
    ]
    assert kh.cot[2].chu_thich == "Số điện thoại"
    assert [(c.ten, c.kieu, c.khoa_chinh) for c in hd.cot] == [
        ("MaHD", "int", True), ("MaKH", "int", False), ("TongTien", "decimal(18,2)", False)]
    assert ct.khoa_ngoai == [KhoaNgoai("tbl_HD", "MaKH", "tbl_KH", "MaKH")]
    assert ct.cau_bo_qua == {"SET": 1, "CREATE INDEX": 1, "INSERT": 1}
    _khong_lo(ct, data)


def test_doc_sql_sql_server_utf16():
    ct = cau_truc.doc_sql("kho.sql", SQL_SERVER.encode("utf-16"))
    assert [b.ten for b in ct.bang] == ["tbl_KH", "tbl_HD"]
    assert SDT not in repr(ct)


SQL_POSTGRES = """
-- pg_dump
SET statement_timeout = 0;
CREATE TABLE public.khach_hang (
    ma_kh integer NOT NULL,
    ho_ten character varying(100),
    tao_luc timestamp with time zone DEFAULT now()
);
COMMENT ON TABLE public.khach_hang IS 'Khách hàng ''thân thiết''';
COMMENT ON COLUMN public.khach_hang.ho_ten IS 'Họ và tên';
CREATE TABLE public.don_hang (ma_dh integer NOT NULL, ma_kh integer);
CREATE FUNCTION public.f() RETURNS trigger AS $$ BEGIN RETURN NEW; END; $$ LANGUAGE plpgsql;
COPY public.khach_hang (ma_kh, ho_ten, tao_luc) FROM stdin;
1	O'Brien; CREATE TABLE bia (x int);	0912345678
\\.
ALTER TABLE ONLY public.khach_hang ADD CONSTRAINT khach_hang_pkey PRIMARY KEY (ma_kh);
ALTER TABLE ONLY public.don_hang
    ADD CONSTRAINT don_hang_ma_kh_fkey FOREIGN KEY (ma_kh) REFERENCES public.khach_hang(ma_kh);
"""


def test_doc_sql_postgres(data):
    ct = cau_truc.doc_sql("pg.sql", SQL_POSTGRES.encode())
    assert [b.ten for b in ct.bang] == ["khach_hang", "don_hang"]
    kh = ct.bang[0]
    assert kh.chu_thich == "Khách hàng 'thân thiết'"
    assert [(c.ten, c.kieu, c.cho_rong, c.khoa_chinh, c.chu_thich) for c in kh.cot] == [
        ("ma_kh", "integer", False, True, ""),
        ("ho_ten", "character varying(100)", True, False, "Họ và tên"),
        ("tao_luc", "timestamp with time zone", True, False, ""),
    ]
    assert ct.khoa_ngoai == [KhoaNgoai("don_hang", "ma_kh", "khach_hang", "ma_kh")]
    assert ct.cau_bo_qua == {"SET": 1, "CREATE FUNCTION": 1, "COPY": 1}
    assert "bia" not in cau_truc.van_ban(ct)
    _khong_lo(ct, data)


SQL_MYSQL = """
/*!40101 SET NAMES utf8 */;
DROP TABLE IF EXISTS `khach_hang`;
CREATE TABLE `khach_hang` (
  `id` int(11) NOT NULL AUTO_INCREMENT,
  `ten` varchar(100) DEFAULT NULL COMMENT 'Tên khách',
  `loai` enum('le','si') NOT NULL,
  `key` int unsigned,
  PRIMARY KEY (`id`),
  KEY `idx_ten` (`ten`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='Danh mục khách';
CREATE TABLE IF NOT EXISTS `don` (
  `id` int NOT NULL,
  `kh_id` int,
  PRIMARY KEY (`id`),
  CONSTRAINT `fk_kh` FOREIGN KEY (`kh_id`) REFERENCES `khach_hang` (`id`),
  CONSTRAINT `fk_ngoai` FOREIGN KEY (`kh_id`) REFERENCES `khong_co` (`id`)
);
LOCK TABLES `khach_hang` WRITE;
INSERT INTO `khach_hang` VALUES (1,'O\\'Brien; DROP','le',0912345678),(2,'B','si',NULL);
UNLOCK TABLES;
"""


def test_doc_sql_mysql(data):
    ct = cau_truc.doc_sql("my.sql", SQL_MYSQL.encode())
    kh, don = ct.bang
    assert kh.chu_thich == "Danh mục khách"
    assert [(c.ten, c.kieu, c.cho_rong, c.khoa_chinh, c.chu_thich) for c in kh.cot] == [
        ("id", "int(11)", False, True, ""),
        ("ten", "varchar(100)", True, False, "Tên khách"),
        ("loai", "enum", False, False, ""),
        ("key", "int unsigned", True, False, ""),
    ]
    assert [c.ten for c in don.cot] == ["id", "kh_id"]
    # khoá ngoại tới bảng không có trong file bị bỏ (không bịa bảng)
    assert ct.khoa_ngoai == [KhoaNgoai("don", "kh_id", "khach_hang", "id")]
    assert ct.cau_bo_qua == {"DROP TABLE": 1, "LOCK": 1, "INSERT": 1, "UNLOCK": 1}
    _khong_lo(ct, data)


def test_doc_sql_insert_chi_dem_khong_luu(data):
    ct = cau_truc.doc_sql("kh.sql", f"CREATE TABLE kh (sdt varchar(20));\nINSERT INTO kh VALUES ('{SDT}');".encode())
    assert ct.cau_bo_qua == {"INSERT": 1}
    muc = _khong_lo(ct, data)
    assert muc["cau_bo_qua"] == {"INSERT": 1}


def test_doc_sql_cau_la_dem_la_khac_khong_lo_tu_du_lieu():
    ct = cau_truc.doc_sql("x.sql", f"CREATE TABLE a (b int);\nNguyen Van A {SDT};\n{SDT};".encode())
    assert ct.cau_bo_qua == {"KHÁC": 2}


def test_doc_sql_qua_5mb_va_khong_co_bang():
    with pytest.raises(ValueError):
        cau_truc.doc_sql("x.sql", b"-- " + b"x" * (5 * 1024 * 1024))
    with pytest.raises(ValueError):
        cau_truc.doc_sql("x.sql", f"INSERT INTO kh VALUES ('{SDT}');".encode())


# ---------- lưu như tài liệu ----------

def test_luu_va_listing_co_meta(data):
    muc = cau_truc.luu("bo", "kho ban le", _hoa_don())
    assert muc["name"] == "kho-ban-le.cau-truc"
    assert muc["cau_truc"] is True
    assert (muc["loai_nguon"], muc["so_bang"], muc["so_cot"], muc["cau_bo_qua"]) == ("sql", 2, 4, {})
    assert muc["doc_luc"]
    assert sources.listing("bo") == [muc]
    d = data / "bo" / "sources"
    vb = cau_truc.van_ban(_hoa_don())
    assert (d / "kho-ban-le.cau-truc").read_text(encoding="utf-8") == vb
    assert sources.text_of("bo", "kho-ban-le.cau-truc") == vb
    assert sources.locate(vb, "KHOÁ NGOẠI hoa_don.ma_kh -> khach_hang.ma_kh") == 7


def test_tai_lieu_thuong_khong_co_cau_truc():
    sources.add("bo", "a.md", "Một tài liệu thường.".encode())
    cau_truc.luu("bo", "kho", _hoa_don())
    ds = {m["name"]: m for m in sources.listing("bo")}
    assert "cau_truc" not in ds["a.md"]
    assert ds["kho.cau-truc"]["cau_truc"] is True


def test_luu_hai_lan_cung_ten_thay_noi_dung():
    cau_truc.luu("bo", "kho", _hoa_don())
    moi = CauTruc([Bang("san_pham", [Cot("ma_sp", "int", False, True)])], [], "csv")
    muc = cau_truc.luu("bo", "kho.cau-truc", moi)
    assert [m["name"] for m in sources.listing("bo")] == ["kho.cau-truc"]
    assert muc["so_bang"] == 1 and muc["loai_nguon"] == "csv"
    assert "hoa_don" not in sources.text_of("bo", "kho.cau-truc")


def test_luu_chon_loc_bang_va_khoa_ngoai():
    ct = _hoa_don()
    muc = cau_truc.luu("bo", "kho", ct, chon=["hoa_don", "khong_co"])
    vb = sources.text_of("bo", "kho.cau-truc")
    assert "khach_hang" not in vb and "KHOÁ NGOẠI" not in vb
    assert (muc["so_bang"], muc["so_cot"]) == (1, 2)
    assert len(ct.bang) == 2  # không sửa CauTruc gốc
    with pytest.raises(ValueError):
        cau_truc.luu("bo", "kho2", ct, chon=[])


def test_remove_xoa_ca_meta(data):
    cau_truc.luu("bo", "kho", _hoa_don())
    sources.remove("bo", "kho.cau-truc")
    assert sources.listing("bo") == []
    assert list((data / "bo" / "sources").iterdir()) == []


def test_onto_db_sources_nam_trong_tmp(tmp_path):
    assert os.environ["ONTO_DB_SOURCES"].startswith(str(tmp_path))


# ---------- sửa theo review ----------

def test_doc_csv_vai_tieu_de_dang_so_van_nhan():
    ct = cau_truc.doc_csv("dt.csv", io.BytesIO(b"ma,ten,2024,01/2026,ghi_chu\n"))
    assert [c.ten for c in ct.bang[0].cot] == ["ma", "ten", "2024", "01/2026", "ghi_chu"]


def test_doc_json_khoa_long_dang_so_van_nhan_khoa_goc_thi_kiem():
    ct = cau_truc.doc_json("dt.json", b'{"ma": 1, "ten": "A", "doanh_thu": {"2024": 100, "2025": 200}}')
    assert [c.ten for c in ct.bang[0].cot] == ["ma", "ten", "doanh_thu.2024", "doanh_thu.2025"]
    ct = cau_truc.doc_json("dt.json", b'{"ma": 1, "ten": "A", "2024": 5}')
    assert len(ct.bang[0].cot) == 3
    with pytest.raises(ValueError) as e:
        cau_truc.doc_json("dt.json", json.dumps({"ten": "A", SDT: 1}).encode())
    assert SDT not in str(e.value)


def test_doc_json_bo_cot_trung_ten():
    ct = cau_truc.doc_json("x.json", b'{"ma kh": 1, "ma  kh": 2, "ma\\nkh": 3}')
    assert [c.ten for c in ct.bang[0].cot] == ["ma kh"]


SQL_GACH_CHEO = f"""CREATE TABLE kh (id int PRIMARY KEY, ten varchar(50), ghi_chu varchar(50), sdt varchar(20));
INSERT INTO kh VALUES (1, 'O\\'Brien; CREATE TABLE gia (x int)', "Anh \\"A\\"; '", '{SDT}');
INSERT INTO kh VALUES (2, 'D\\'Arcy', 'a', '{SDT}');
CREATE TABLE don (id int, kh_id int REFERENCES kh(id));
"""


def test_doc_sql_chuoi_co_gach_cheo_khong_backtick(data):
    ct = cau_truc.doc_sql("my.sql", SQL_GACH_CHEO.encode())
    assert [b.ten for b in ct.bang] == ["kh", "don"]
    assert ct.khoa_ngoai == [KhoaNgoai("don", "kh_id", "kh", "id")]
    assert ct.cau_bo_qua == {"INSERT": 2}
    _khong_lo(ct, data)


def test_doc_sql_kieu_sql_server_gach_cheo_cuoi_chuoi():
    sql = f"""CREATE TABLE a (id int);
INSERT INTO a VALUES ('O''Brien', 'C:\\', N'D:\\tam\\', '{SDT}')
GO
CREATE TABLE b (id int)
GO
"""
    ct = cau_truc.doc_sql("ss.sql", sql.encode())
    assert [x.ten for x in ct.bang] == ["a", "b"]
    assert ct.cau_bo_qua == {"INSERT": 1}
    assert SDT not in repr(ct)


def test_doc_sql_khoa_chinh_khong_phan_biet_hoa_thuong():
    ct = cau_truc.doc_sql("x.sql", b"CREATE TABLE t (MaKH int, Ten nvarchar(10), CONSTRAINT pk PRIMARY KEY (makh));")
    assert [(c.ten, c.khoa_chinh) for c in ct.bang[0].cot] == [("MaKH", True), ("Ten", False)]


def test_doc_sql_cot_trung_tu_khoa_rang_buoc():
    sql = b"""CREATE TABLE t (
  period int NOT NULL,
  key varchar(10),
  index int,
  check bit,
  KEY idx_a (period),
  UNIQUE (key),
  UNIQUE KEY uq_b (index),
  CHECK (period > 0),
  INDEX ix (index),
  CONSTRAINT ck CHECK (index > 0)
);"""
    ct = cau_truc.doc_sql("x.sql", sql)
    assert [(c.ten, c.kieu) for c in ct.bang[0].cot] == [
        ("period", "int"), ("key", "varchar(10)"), ("index", "int"), ("check", "bit")]


def test_doc_sql_references_khong_ghi_cot_tro_khoa_chinh():
    sql = b"""CREATE TABLE don (id int, kh_id int REFERENCES kh, x int, y int);
CREATE TABLE kh (ID int PRIMARY KEY);
CREATE TABLE khong_khoa (a int);
ALTER TABLE don ADD FOREIGN KEY (x) REFERENCES kh;
ALTER TABLE don ADD CONSTRAINT f FOREIGN KEY (y) REFERENCES khong_khoa;
"""
    ct = cau_truc.doc_sql("x.sql", sql)
    assert ct.khoa_ngoai == [KhoaNgoai("don", "kh_id", "kh", "ID"), KhoaNgoai("don", "x", "kh", "ID")]
    assert ct.cau_bo_qua == {}


def test_doc_sql_foreign_key_co_ten_chi_muc_va_primary_key_ten_trong_ngoac():
    sql = b"""CREATE TABLE kh (`id` int, PRIMARY KEY `pk_kh` (`id`));
CREATE TABLE d (`id` int, `kh` int, PRIMARY KEY ("id"),
  CONSTRAINT `f` FOREIGN KEY `idx_kh` (`kh`) REFERENCES `kh` (`id`));
CREATE TABLE e ([id] int, [kh] int, CONSTRAINT [PK_e] PRIMARY KEY CLUSTERED ([id] ASC));
ALTER TABLE e ADD CONSTRAINT [FK_e] FOREIGN KEY [ix] ([kh]) REFERENCES kh ([id]);
"""
    ct = cau_truc.doc_sql("x.sql", sql)
    assert [[c.ten for c in b.cot if c.khoa_chinh] for b in ct.bang] == [["id"], ["id"], ["id"]]
    assert ct.khoa_ngoai == [KhoaNgoai("d", "kh", "kh", "id"), KhoaNgoai("e", "kh", "kh", "id")]
    assert ct.cau_bo_qua == {}


def test_doc_sql_kieu_co_schema_va_mang():
    sql = b"CREATE TABLE t (a public.trang_thai NOT NULL, b [dbo].[TienTe], c text[], d int[3], e varchar(5));"
    ct = cau_truc.doc_sql("x.sql", sql)
    assert [(c.ten, c.kieu, c.cho_rong) for c in ct.bang[0].cot] == [
        ("a", "public.trang_thai", False), ("b", "dbo.TienTe", True), ("c", "text[]", True),
        ("d", "int[3]", True), ("e", "varchar(5)", True)]


def test_doc_sql_trung_ten_bang_khac_schema():
    sql = b"""CREATE TABLE ban.kh (id int PRIMARY KEY);
CREATE TABLE mua.kh (id int PRIMARY KEY, ten int);
CREATE TABLE mua.don (id int, kh_id int REFERENCES kh(id));
CREATE TABLE ban.don2 (kh_id int REFERENCES ban.kh(id));
COMMENT ON TABLE mua.kh IS 'Khach mua';
ALTER TABLE ONLY ban.kh ADD CONSTRAINT f FOREIGN KEY (id) REFERENCES mua.kh (id);
"""
    ct = cau_truc.doc_sql("x.sql", sql)
    assert [b.ten for b in ct.bang] == ["ban.kh", "mua.kh", "don", "don2"]
    assert [b.chu_thich for b in ct.bang] == ["", "Khach mua", "", ""]
    assert len(ct.bang[1].cot) == 2
    assert ct.khoa_ngoai == [
        KhoaNgoai("don", "kh_id", "mua.kh", "id"), KhoaNgoai("don2", "kh_id", "ban.kh", "id"),
        KhoaNgoai("ban.kh", "id", "mua.kh", "id")]
    assert "CỘT mua.kh.ten: int" in cau_truc.van_ban(ct)


def test_sources_muc_di_qua_safe_name(data):
    (data / "bo" / "sources").mkdir(parents=True)
    (data / "bo" / "bi-mat.txt").write_text("không được đọc", encoding="utf-8")
    with pytest.raises(FileNotFoundError):
        sources.muc("bo", "../bi-mat")


def test_sources_add_xoa_meta_cu(data):
    d = data / "bo" / "sources"
    d.mkdir(parents=True)
    (d / "a.md.meta.json").write_text('{"so_bang": 3}', encoding="utf-8")
    sources.add("bo", "a.md", "Tài liệu thường.".encode())
    assert not (d / "a.md.meta.json").exists()
    assert "cau_truc" not in sources.listing("bo")[0]
