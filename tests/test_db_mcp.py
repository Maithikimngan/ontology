"""Kiểm thử đọc cấu trúc database qua máy chủ MCP (`studio/db_mcp.py`).

Bao phủ:
(a) Mọi câu trong `SQL` bắt đầu bằng `SELECT`/`WITH`, không có `;`, không chứa từ khoá ghi/xoá/thực thi.
(b) Đọc đúng `CauTruc` ở mọi `GIA_DANG` hợp lệ (cả SQLite thật); từ chối `la`, cột thừa/thiếu, 30.000 cột, >5 MB,
    giá trị sai quy cách, lỗi công cụ — không dùng một phần và không lộ dữ liệu khách (`0912345678`).
(c) `GIA_LOG` chỉ chứa đúng hai câu SQL cố định của loại đã khai.
(d) Tiến trình con chỉ nhận biến môi trường danh sách trắng + `bien_moi_truong` (không lộ `ANTHROPIC_API_KEY`,
    và gói `mcp` không trộn thêm `LOGNAME`/`SHELL`/`TERM` của tiến trình cha).
(e) Tên kết nối xấu hoặc không có → `ValueError`, không khởi chạy tiến trình con nào.
(f) Máy chủ giả ngủ 5 giây với `het_gio=1` → dừng tiến trình con và báo `RuntimeError`.
"""
from __future__ import annotations

import json
import logging
import os
from pathlib import Path
import re
import sqlite3
import sys
import tempfile
import time

import anyio
from mcp.client import session as mcp_session
from mcp.client.session import ClientSession
from mcp.client.stdio import stdio_client
import mcp_types as types
import pytest

from studio import cau_truc, db_mcp, sources, store

SDT = "0912345678"
MAY_CHU_GIA = str(Path(__file__).with_name("may_chu_db_gia.py").resolve())


def _ghi_nguon(cac_ket_noi: dict) -> Path:
    p = Path(os.environ["ONTO_DB_SOURCES"])
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(cac_ket_noi, ensure_ascii=False), encoding="utf-8")
    return p


def _mot_ket_noi(
    ten: str = "kho-ban-le",
    loai: str = "sqlserver",
    bien: list[str] | None = None,
    cong_cu: str = "execute_sql",
    tham_so_sql: str = "sql",
) -> Path:
    cfg: dict = {
        "loai": loai,
        "lenh": [sys.executable, MAY_CHU_GIA],
        "cong_cu": cong_cu,
        "tham_so_sql": tham_so_sql,
    }
    if bien is not None:
        cfg["bien_moi_truong"] = bien
    return _ghi_nguon({ten: cfg})


def _quet_khong_chua(goc: Path, bi_mat: str = SDT) -> None:
    can = bi_mat.encode("utf-8")
    for thu_muc, _, cac_file in os.walk(goc):
        for f in cac_file:
            assert bi_mat not in f
            assert can not in Path(thu_muc, f).read_bytes(), f"{f} chứa dữ liệu nhạy cảm"


# ---------- (a) Câu SQL cố định ----------

def test_sql_co_dinh_chi_doc_bang_he_thong():
    assert db_mcp.LOAI == ("sqlserver", "postgres", "mysql", "sqlite")
    assert set(db_mcp.SQL.keys()) == set(db_mcp.LOAI)

    cam = re.compile(r"\b(INSERT|UPDATE|DELETE|DROP|ALTER|EXEC|INTO)\b", re.IGNORECASE)
    for loai, cap in db_mcp.SQL.items():
        assert isinstance(cap, tuple) and len(cap) == 2
        sql_cot, sql_kn = cap
        for cau in (sql_cot, sql_kn):
            dau = cau.lstrip().upper()
            assert dau.startswith(("SELECT", "WITH")), f"{loai}: câu SQL không bắt đầu bằng SELECT/WITH"
            assert ";" not in cau, f"{loai}: câu SQL không được chứa dấu chấm phẩy"
            assert not cam.search(cau), f"{loai}: câu SQL chứa từ khoá bị cấm"
            for tu_cam in ("INSERT", "UPDATE", "DELETE", "DROP", "ALTER", "EXEC", "INTO"):
                assert tu_cam not in cau.upper(), f"{loai}: xuất hiện {tu_cam}"

        for bi_danh in ("bang", "cot", "kieu", "cho_rong", "khoa_chinh", "chu_thich_bang", "chu_thich_cot"):
            assert re.search(rf"\bAS\s+{bi_danh}\b", sql_cot, re.IGNORECASE), f"{loai}: thiếu bí danh {bi_danh}"
        for bi_danh in ("bang", "cot", "toi_bang", "toi_cot"):
            assert re.search(rf"\bAS\s+{bi_danh}\b", sql_kn, re.IGNORECASE), f"{loai}: thiếu bí danh {bi_danh}"

    assert "extended_properties" in db_mcp.SQL["sqlserver"][0]
    assert "MS_Description" in db_mcp.SQL["sqlserver"][0]
    assert "pg_description" in db_mcp.SQL["postgres"][0]
    assert "INFORMATION_SCHEMA" in db_mcp.SQL["mysql"][0].upper()
    assert "sqlite_master" in db_mcp.SQL["sqlite"][0] and "pragma_table_info" in db_mcp.SQL["sqlite"][0]
    assert "sqlite_master" in db_mcp.SQL["sqlite"][1] and "pragma_foreign_key_list" in db_mcp.SQL["sqlite"][1]


def test_sql_postgres_khong_dung_information_schema():
    """information_schema của Postgres ẩn bảng mà tài khoản không có quyền SELECT; pg_catalog thì hiện với mọi tài
    khoản, nên tài khoản chỉ đọc metadata (không đọc được dữ liệu) vẫn dùng được. Đã thử trên Postgres 16."""
    for cau in db_mcp.SQL["postgres"]:
        assert "information_schema." not in cau.lower().replace("'information_schema'", "")
    assert "att.atttypid <> 0" in db_mcp.SQL["postgres"][0]  # bỏ cột đã xoá
    # Hai câu cùng bỏ bảng con của partition, để khoá ngoại khớp với danh sách bảng.
    assert "NOT cls.relispartition" in db_mcp.SQL["postgres"][0]
    assert "NOT c1.relispartition" in db_mcp.SQL["postgres"][1] and "NOT c2.relispartition" in db_mcp.SQL["postgres"][1]
    for loai, (sql_cot, sql_kn) in db_mcp.SQL.items():
        bi_danh_cot = re.findall(r"\bAS (\w+)", sql_cot)
        assert [b for b in bi_danh_cot if b in db_mcp.BI_DANH_COT] == list(db_mcp.BI_DANH_COT), loai


def test_sql_postgres_doc_khoa_tu_pg_catalog_va_classoid_pg_description():
    sql_cot, sql_kn = db_mcp.SQL["postgres"]
    for cau in (sql_cot, sql_kn):
        assert cau.lstrip().upper().startswith("SELECT")
        assert ";" not in cau
        thap = cau.lower()
        assert "table_constraints" not in thap
        assert "referential_constraints" not in thap
        assert "key_column_usage" not in thap

    cot_thap = sql_cot.lower()
    assert "pg_constraint" in cot_thap
    assert "'p'" in cot_thap
    assert "conkey" in cot_thap
    assert len(re.findall(r"classoid\s*=\s*'pg_class'::regclass", cot_thap)) >= 2

    kn_thap = sql_kn.lower()
    for thanh_phan in ("pg_constraint", "'f'", "conkey", "confkey", "pg_attribute", "pg_class", "pg_namespace"):
        assert thanh_phan in kn_thap, f"SQL khoá ngoại Postgres thiếu {thanh_phan}"


# ---------- Khai báo kết nối & danh_sach ----------

def test_ket_noi_va_danh_sach_kiem_hop_le_khong_lo_gia_tri(data):
    # Chưa có file nguon-du-lieu.json
    assert db_mcp.ket_noi() == ({}, [])
    assert db_mcp.danh_sach() == {"ket_noi": [], "loi": []}

    # JSON hỏng có chứa dữ liệu nhạy cảm -> thông báo cố định, không lộ nội dung
    p = Path(os.environ["ONTO_DB_SOURCES"])
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(f"{{ hỏng json {SDT}", encoding="utf-8")
    assert db_mcp.ket_noi() == ({}, ["nguon-du-lieu.json không đọc được."])

    # JSON không phải object gốc
    p.write_text('["khong-phai-dict"]', encoding="utf-8")
    assert db_mcp.ket_noi() == ({}, ["nguon-du-lieu.json không đọc được."])

    # Trộn kết nối hợp lệ và nhiều kết nối sai từng trường
    _ghi_nguon({
        "hop-le": {
            "loai": "postgres",
            "lenh": ["npx", "-y", "@mcp/postgres"],
            "bien_moi_truong": ["PG_URL"],
            "cong_cu": "query",
            "tham_so_sql": "sql",
        },
        "khong-bien": {
            "loai": "sqlite",
            "lenh": ["uvx", "mcp-sqlite"],
            "cong_cu": "execute_sql",
            "tham_so_sql": "sql",
        },
        "Ten-Hoa": {"loai": "sqlite", "lenh": ["x"], "cong_cu": "q", "tham_so_sql": "s"},
        f"sqlserver://sa:{SDT}@db": {"loai": "sqlite", "lenh": ["x"], "cong_cu": "q", "tham_so_sql": "s"},
        "../thoat": {"loai": "sqlite", "lenh": ["x"], "cong_cu": "q", "tham_so_sql": "s"},
        "sai-loai": {"loai": f"oracle-{SDT}", "lenh": ["x"], "cong_cu": "q", "tham_so_sql": "s"},
        "sai-lenh-rong": {"loai": "mysql", "lenh": [], "cong_cu": "q", "tham_so_sql": "s"},
        "sai-lenh-chuoi": {"loai": "mysql", "lenh": ["npx", ""], "cong_cu": "q", "tham_so_sql": "s"},
        "sai-cong-cu": {"loai": "mysql", "lenh": ["x"], "cong_cu": "", "tham_so_sql": "s"},
        "sai-tham-so": {"loai": "mysql", "lenh": ["x"], "cong_cu": "q", "tham_so_sql": ""},
        "sai-bien": {
            "loai": "sqlserver",
            "lenh": ["x"],
            "bien_moi_truong": [f"sqlserver://sa:{SDT}@db"],
            "cong_cu": "q",
            "tham_so_sql": "s",
        },
    })
    hop_le, loi = db_mcp.ket_noi()
    assert set(hop_le.keys()) == {"hop-le", "khong-bien"}
    assert len(loi) == 9
    assert any("Ten-Hoa" in c for c in loi)
    for cau_loi in loi:
        assert SDT not in cau_loi
        assert "oracle" not in cau_loi
        assert "sqlserver://" not in cau_loi

    ds = db_mcp.danh_sach()
    assert ds["ket_noi"] == [
        {"ten": "hop-le", "loai": "postgres"},
        {"ten": "khong-bien", "loai": "sqlite"},
    ]
    assert ds["loi"] == loi
    chuoi_ds = json.dumps(ds, ensure_ascii=False)
    assert "npx" not in chuoi_ds and "PG_URL" not in chuoi_ds and SDT not in chuoi_ds


@pytest.mark.parametrize("ten_bien_cam", [
    "ANTHROPIC_API_KEY",
    "ANTHROPIC_AUTH_TOKEN",
    "DEEPSEEK_API_KEY",
    "OPENAI_API_KEY",
    "ONTO_DATA",
    "ONTO_DB_SOURCES",
    "LD_PRELOAD",
    "LD_LIBRARY_PATH",
    "DYLD_INSERT_LIBRARIES",
    "NODE_OPTIONS",
    "PYTHONPATH",
    "PYTHONSTARTUP",
    "PYTHONHOME",
])
def test_tu_choi_bien_moi_truong_bi_mat_hoac_nguy_hiem(ten_bien_cam):
    _ghi_nguon({
        "kn-cam": {
            "loai": "postgres",
            "lenh": ["npx", "@mcp/postgres"],
            "bien_moi_truong": ["PG_URL", ten_bien_cam],
            "cong_cu": "query",
            "tham_so_sql": "sql",
        }
    })
    hop_le, loi = db_mcp.ket_noi()
    assert "kn-cam" not in hop_le
    assert len(loi) == 1
    assert "kn-cam" in loi[0] and "bien_moi_truong" in loi[0]
    assert ten_bien_cam not in loi[0]


# ---------- (b) Các dạng kết quả hợp lệ & từ chối kết quả sai ----------

@pytest.mark.parametrize("dang", ["json", "rows", "rows_dict", "structured", "csv", "markdown", "dbhub"])
def test_doc_cac_dang_ket_qua_hop_le(data, monkeypatch, dang):
    monkeypatch.setenv("GIA_DANG", dang)
    _mot_ket_noi("kho-ban-le", loai="sqlserver", bien=["GIA_DANG"])

    ct = db_mcp.doc("kho-ban-le")
    assert ct.loai_nguon == "sqlserver"
    assert [b.ten for b in ct.bang] == ["hoa_don", "khach_hang"]
    hd, kh = ct.bang
    assert hd.chu_thich == "Hoá đơn bán lẻ"
    assert [(c.ten, c.kieu, c.cho_rong, c.khoa_chinh, c.chu_thich) for c in hd.cot] == [
        ("ma_hd", "int", False, True, "Mã hoá đơn"),
        ("ma_kh", "int", False, False, ""),
    ]
    assert kh.cot[0] == cau_truc.Cot("ma_kh", "int", False, True, "")
    assert kh.cot[1].ten == "ten" and kh.cot[1].cho_rong is True and kh.cot[1].khoa_chinh is False
    assert "\n" not in kh.cot[1].chu_thich and len(kh.cot[1].chu_thich) == 150
    assert ct.khoa_ngoai == [cau_truc.KhoaNgoai("hoa_don", "ma_kh", "khach_hang", "ma_kh")]

    # Lưu vào một bộ ontology: văn bản hợp lệ, mọi dòng >= 8 ký tự, locate tìm được
    store.create("bo-thu", "Bộ thử")
    muc = cau_truc.luu("bo-thu", "kho-ban-le", ct)
    assert muc["cau_truc"] is True and muc["so_bang"] == 2 and muc["so_cot"] == 4
    vb = sources.text_of("bo-thu", muc["name"])
    assert all(len(d) >= 8 for d in vb.splitlines())
    assert sources.locate(vb, "KHOÁ NGOẠI hoa_don.ma_kh -> khach_hang.ma_kh") == 7


def test_doc_sqlite_that_qua_may_chu_gia_khong_lo_du_lieu_khach(data, tmp_path, monkeypatch):
    db_file = tmp_path / "khach.sqlite"
    with sqlite3.connect(db_file) as con:
        con.executescript(f"""
            CREATE TABLE khach_hang (
                ma_kh INTEGER PRIMARY KEY,
                ho_ten TEXT NOT NULL,
                dien_thoai TEXT
            );
            CREATE TABLE don_hang (
                ma_dh INTEGER PRIMARY KEY,
                ma_kh INTEGER NOT NULL REFERENCES khach_hang(ma_kh),
                ghi_chu TEXT
            );
            INSERT INTO khach_hang VALUES (1, 'Nguyen Van A', '{SDT}');
            INSERT INTO don_hang VALUES (10, 1, 'Gọi {SDT} trước khi giao');
        """)
    monkeypatch.setenv("GIA_SQLITE", str(db_file))
    _mot_ket_noi("sqlite-that", loai="sqlite", bien=["GIA_SQLITE"], cong_cu="chay_truy_van", tham_so_sql="query")

    ct = db_mcp.doc("sqlite-that")
    assert ct.loai_nguon == "sqlite"
    assert {b.ten for b in ct.bang} == {"khach_hang", "don_hang"}
    assert ct.khoa_ngoai == [cau_truc.KhoaNgoai("don_hang", "ma_kh", "khach_hang", "ma_kh")]
    assert SDT not in repr(ct) and SDT not in cau_truc.van_ban(ct)

    store.create("bo-sqlite", "SQLite")
    cau_truc.luu("bo-sqlite", "sqlite-that", ct)
    _quet_khong_chua(data, SDT)


def test_doc_chap_nhan_bang_khong_co_khoa_ngoai(monkeypatch):
    monkeypatch.setenv("GIA_DANG", "csv")
    monkeypatch.setenv("GIA_CHE_DO", "khong_khoa_ngoai")
    _mot_ket_noi("khong-kn", loai="mysql", bien=["GIA_DANG", "GIA_CHE_DO"])

    ct = db_mcp.doc("khong-kn")
    assert len(ct.bang) == 2 and ct.khoa_ngoai == []


def test_ket_qua_cot_rong_bao_loi_quyen_database(tmp_path, monkeypatch):
    db_rong = tmp_path / "rong.sqlite"
    sqlite3.connect(db_rong).close()
    monkeypatch.setenv("GIA_SQLITE", str(db_rong))
    _mot_ket_noi("sqlite-rong", loai="sqlite", bien=["GIA_SQLITE"])

    with pytest.raises(ValueError) as exc_info:
        db_mcp.doc("sqlite-rong")
    assert str(exc_info.value) == "Không thấy bảng nào; kiểm tra quyền của tài khoản database."


def test_structured_content_khong_ho_tro_thu_tiep_phan_chu(monkeypatch):
    monkeypatch.setenv("GIA_DANG", "structured_la_kem_csv")
    _mot_ket_noi("sc-fallback", loai="sqlserver", bien=["GIA_DANG"])

    ct = db_mcp.doc("sc-fallback")
    assert [b.ten for b in ct.bang] == ["hoa_don", "khach_hang"]
    assert ct.khoa_ngoai == [cau_truc.KhoaNgoai("hoa_don", "ma_kh", "khach_hang", "ma_kh")]

    kq_ca_hai_sai = types.CallToolResult(
        content=[types.TextContent(type="text", text=f"không đọc được {SDT}")],
        structured_content={"rowCount": 1, "mau": SDT},
    )
    with pytest.raises(ValueError, match="dạng chưa hỗ trợ") as exc_info:
        db_mcp._doc_ket_qua(kq_ca_hai_sai, db_mcp.BI_DANH_COT)
    assert SDT not in str(exc_info.value)


@pytest.mark.parametrize("ky_tu_xau", [
    "\u2028",
    "\u2029",
    "\x85",
    "\v",
    "\f",
    "\x1c",
    "\x1d",
    "\x1e",
    "\t",
    "\x07",
    "\x1b",
    "\u200b",
    "\u202e",
    "\ufeff",
    "\ue000",
])
def test_tu_choi_ten_dinh_danh_chua_splitlines_va_unicode_c(ky_tu_xau):
    dong_cot = [{
        "bang": f"hoa{ky_tu_xau}don",
        "cot": "ma_hd",
        "kieu": "int",
        "cho_rong": 0,
        "khoa_chinh": 1,
        "chu_thich_bang": "",
        "chu_thich_cot": "",
    }]
    with pytest.raises(ValueError):
        db_mcp._dung_cau_truc("postgres", dong_cot, [])


def _kq_chu(obj) -> types.CallToolResult:
    return types.CallToolResult(content=[types.TextContent(type="text", text=json.dumps(obj, ensure_ascii=False))])


def _dong_mau() -> dict:
    return {"bang": "kh", "cot": "ma", "kieu": "int", "cho_rong": 0, "khoa_chinh": 1,
            "chu_thich_bang": "", "chu_thich_cot": ""}


def test_dang_dbhub_ca_hai_bien_the():
    st = {"success": True, "data": {"statements": [{"sql": "x", "rows": [_dong_mau()], "count": 1}], "source_id": "a"}}
    assert db_mcp._doc_ket_qua(_kq_chu(st), db_mcp.BI_DANH_COT) == [_dong_mau()]
    cu = {"success": True, "data": {"rows": [_dong_mau()], "count": 1}}
    assert db_mcp._doc_ket_qua(_kq_chu(cu), db_mcp.BI_DANH_COT) == [_dong_mau()]
    rong = {"success": True, "data": {"statements": [{"sql": "x", "rows": [], "count": 0}]}}
    assert db_mcp._doc_ket_qua(_kq_chu(rong), db_mcp.BI_DANH_KN) == []


@pytest.mark.parametrize("vo", [
    {"success": False, "error": f"permission denied: {SDT}"},
    {"success": True, "data": {"statements": [{"rows": [_dong_mau()]}, {"rows": [_dong_mau()]}]}},
    {"success": True, "data": {"statements": [{"rows": [{**_dong_mau(), "du_lieu": SDT}]}]}},
    {"success": True, "data": {"rows": "khong-phai-mang"}},
    {"success": "true", "data": {"rows": [_dong_mau()]}},
    {"success": True, "data": {"rows": [_dong_mau()]}, "thua": SDT},
    {"success": True, "data": {"rows": [_dong_mau()]}, "error": SDT},
    {"success": True, "data": {"rows": [_dong_mau()], "count": 5}},
    {"success": True, "data": {"rows": [_dong_mau()], "count": "1"}},
    {"success": True, "data": {"statements": []}},
    {"success": True, "data": {}},
    {"success": True, "data": {"statements": [{"rows": [_dong_mau()]}], "rows": [_dong_mau()]}},
    {"success": True, "data": {"statements": [{"rows": [_dong_mau()], "truncated": True}]}},
    {"success": True, "data": {"statements": [{"rows": [_dong_mau()], "error": SDT}]}},
])
def test_dang_dbhub_sai_bi_tu_choi_khong_lo(vo):
    with pytest.raises(ValueError) as exc_info:
        db_mcp._doc_ket_qua(_kq_chu(vo), db_mcp.BI_DANH_COT)
    assert SDT not in str(exc_info.value)


def test_dbhub_bao_loi_thi_noi_loi_may_chu_khong_phai_sai_dang():
    loi = {"success": False, "error": f"permission denied {SDT}"}
    with pytest.raises(ValueError, match="báo lỗi") as e1:
        db_mcp._doc_ket_qua(_kq_chu(loi), db_mcp.BI_DANH_COT)
    # Lỗi nằm ở structured_content: dừng ngay, không đọc tiếp phần chữ dù phần chữ là bảng hợp lệ.
    hop_le = json.dumps([_dong_mau()])
    kq_sc = types.CallToolResult(content=[types.TextContent(type="text", text=hop_le)], structured_content=loi)
    with pytest.raises(ValueError, match="báo lỗi") as e2:
        db_mcp._doc_ket_qua(kq_sc, db_mcp.BI_DANH_COT)
    # Gói lỗi kèm trường phụ vẫn là lỗi máy chủ, không phải "dạng chưa hỗ trợ".
    with pytest.raises(ValueError, match="báo lỗi") as e3:
        db_mcp._doc_ket_qua(_kq_chu({**loi, "code": "EPERM", "source_id": "a"}), db_mcp.BI_DANH_COT)
    assert SDT not in str(e1.value) + str(e2.value) + str(e3.value)


def test_tu_choi_dang_la(monkeypatch):
    monkeypatch.setenv("GIA_DANG", "la")
    _mot_ket_noi("ket-noi-la", bien=["GIA_DANG"])

    with pytest.raises(ValueError, match="dạng chưa hỗ trợ") as exc_info:
        db_mcp.doc("ket-noi-la")
    assert SDT not in str(exc_info.value)


@pytest.mark.parametrize("dang", ["json", "rows", "structured", "csv", "markdown"])
def test_tu_choi_cot_thua_o_moi_dang(monkeypatch, dang):
    monkeypatch.setenv("GIA_DANG", dang)
    monkeypatch.setenv("GIA_CHE_DO", "cot_thua")
    _mot_ket_noi("cot-thua", bien=["GIA_DANG", "GIA_CHE_DO"])

    with pytest.raises(ValueError, match="dạng chưa hỗ trợ") as exc_info:
        db_mcp.doc("cot-thua")
    assert SDT not in str(exc_info.value)


@pytest.mark.parametrize("che_do", [
    "cot_thieu",
    "30000_cot",
    "qua_5mb",
    "ten_qua_dai",
    "ten_xuong_dong",
    "co_xau",
    "loi_cong_cu",
    "loi_kn",
])
def test_tu_choi_qua_co_gia_tri_xau_va_loi_cong_cu_khong_lo(monkeypatch, che_do):
    monkeypatch.setenv("GIA_CHE_DO", che_do)
    _mot_ket_noi("kiem-loi", bien=["GIA_CHE_DO"])

    with pytest.raises(ValueError) as exc_info:
        db_mcp.doc("kiem-loi")
    assert SDT not in str(exc_info.value)


def test_khong_ro_ri_stdout_stderr_hay_log_khi_may_chu_in_rac(monkeypatch, capfd, caplog):
    monkeypatch.setenv("GIA_CHE_DO", "rac_stdout_stderr")
    _mot_ket_noi("rac-io", bien=["GIA_CHE_DO"])

    with pytest.raises(RuntimeError) as exc_info:
        db_mcp.doc("rac-io")
    da_in = capfd.readouterr()
    assert SDT not in str(exc_info.value)
    assert SDT not in da_in.out and SDT not in da_in.err
    assert SDT not in caplog.text


def test_dong_rac_tren_fd1_khong_lot_vao_log_hay_man_hinh(monkeypatch, capfd, caplog):
    """Máy chủ in thẳng dòng rác có số điện thoại ra fd 1 rồi mới trả lời. Bỏ biện pháp tắt log client thì
    `mcp.client.stdio` ghi ngoại lệ kèm nguyên dòng đó vào log."""
    caplog.set_level(logging.DEBUG)
    monkeypatch.setenv("GIA_CHE_DO", "rac_fd1")
    _mot_ket_noi("rac-fd1", bien=["GIA_CHE_DO"])

    ct = db_mcp.doc("rac-fd1")  # client bỏ qua dòng rác rồi đọc tiếp bình thường
    assert [b.ten for b in ct.bang] == ["hoa_don", "khach_hang"]
    da_in = capfd.readouterr()
    assert SDT not in da_in.out and SDT not in da_in.err
    assert SDT not in caplog.text
    for ban_ghi in caplog.records:
        assert SDT not in str(ban_ghi.exc_info) and SDT not in ban_ghi.getMessage()


def test_khoi_chay_qua_trinh_boc_chi_ten_bien_tren_argv(monkeypatch):
    monkeypatch.setenv("DB_URL", "postgres://bi-mat@noi-bo/kho")
    _mot_ket_noi("kiem-argv", bien=["DB_URL"])
    kn = db_mcp.ket_noi()[0]["kiem-argv"]
    ts = db_mcp._tham_so_stdio(kn)
    assert ts.command == sys.executable
    assert ts.args[:3] == ["-I", "-c", db_mcp.WRAPPER]
    assert json.loads(ts.args[3]) == [*db_mcp.DANH_SACH_TRANG, "DB_URL"]
    assert ts.args[4:] == [sys.executable, MAY_CHU_GIA]
    assert "bi-mat" not in " ".join(ts.args)
    assert ts.cwd == tempfile.gettempdir()


def test_goi_doc_ben_trong_event_loop_dang_chay(monkeypatch):
    import asyncio

    monkeypatch.setenv("GIA_DANG", "json")
    _mot_ket_noi("trong-loop", bien=["GIA_DANG"])

    async def chay_async():
        return db_mcp.doc("trong-loop")

    ct = asyncio.run(chay_async())
    assert [b.ten for b in ct.bang] == ["hoa_don", "khach_hang"]


# ---------- (c) GIA_LOG chỉ ghi đúng hai câu SQL cố định ----------

@pytest.mark.parametrize("loai", ["sqlserver", "postgres", "mysql", "sqlite"])
def test_chi_gui_dung_hai_cau_sql_cua_loai(tmp_path, monkeypatch, loai):
    tep_log = tmp_path / f"sql_{loai}.jsonl"
    monkeypatch.setenv("GIA_LOG", str(tep_log))
    _mot_ket_noi(f"kn-{loai}", loai=loai, bien=["GIA_LOG"])

    ct = db_mcp.doc(f"kn-{loai}")
    assert len(ct.bang) == 2
    da_gui = [json.loads(d) for d in tep_log.read_text(encoding="utf-8").splitlines()]
    assert da_gui == list(db_mcp.SQL[loai])


# ---------- (d) Môi trường danh sách trắng của tiến trình con ----------

def test_moi_truong_tien_trinh_con_chi_danh_sach_trang(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-bi-mat")
    monkeypatch.setenv("DEEPSEEK_API_KEY", "sk-deepseek-bi-mat")
    monkeypatch.setenv("BI_MAT_KHAC", SDT)
    monkeypatch.setenv("LOGNAME", "ro-ri-logname")
    monkeypatch.setenv("SHELL", "/bin/ro-ri-shell")
    monkeypatch.setenv("TERM", "ro-ri-term")
    monkeypatch.setenv("DB_URL", "sqlserver://chi-doc@noi-bo/kho")

    _mot_ket_noi("kiem-env", loai="sqlserver", bien=["DB_URL"])
    kn_hop_le, loi = db_mcp.ket_noi()
    assert not loi
    tham_so = db_mcp._tham_so_stdio(kn_hop_le["kiem-env"])

    async def goi_in_moi_truong() -> dict[str, str]:
        async with stdio_client(tham_so) as (doc_luong, ghi_luong):
            async with ClientSession(doc_luong, ghi_luong) as phien:
                await phien.initialize()
                kq = await phien.call_tool("in_moi_truong", {})
                assert not kq.is_error
                return kq.structured_content or json.loads(kq.content[0].text)

    env_con = anyio.run(goi_in_moi_truong)
    assert env_con.get("DB_URL") == "sqlserver://chi-doc@noi-bo/kho"
    for cam in ("ANTHROPIC_API_KEY", "DEEPSEEK_API_KEY", "BI_MAT_KHAC", "ONTO_DATA", "ONTO_DB_SOURCES",
                "LOGNAME", "SHELL", "TERM"):
        assert cam not in env_con, f"Rò rỉ biến {cam} sang tiến trình MCP con"
    moi_gia_tri = "\n".join(env_con.values())
    assert "sk-bi-mat" not in moi_gia_tri and SDT not in moi_gia_tri

    # Chỉ cho phép danh sách trắng + bien_moi_truong (+ biến hệ thống macOS/libc tự gắn khi khởi tạo Python)
    cho_phep = {"PATH", "HOME", "USER", "LANG", "TMPDIR", "NODE_EXTRA_CA_CERTS", "DB_URL",
                "__CF_USER_TEXT_ENCODING", "LC_CTYPE"}
    assert set(env_con.keys()) <= cho_phep


# ---------- (e) Tên kết nối xấu hoặc không khai báo ----------

@pytest.mark.parametrize("ten_xau", ["khong-co", "../nguon-du-lieu", "kho;id", "KHO-HOA", "", "a/b"])
def test_ten_ket_noi_xau_hoac_khong_co_khong_tao_tien_trinh(tmp_path, monkeypatch, ten_xau):
    tep_log = tmp_path / "khong_duoc_tao.jsonl"
    monkeypatch.setenv("GIA_LOG", str(tep_log))
    _mot_ket_noi("kho-ban-le", bien=["GIA_LOG"])

    da_goi_stdio = False

    def cam_stdio(*_a, **_kw):
        nonlocal da_goi_stdio
        da_goi_stdio = True
        raise AssertionError("Không được khởi chạy tiến trình con cho tên kết nối xấu/không có")

    monkeypatch.setattr(db_mcp, "stdio_client", cam_stdio)
    with pytest.raises(ValueError) as exc_info:
        db_mcp.doc(ten_xau)
    if ten_xau == "khong-co":
        assert str(exc_info.value) == "Không có kết nối khong-co."
    assert not da_goi_stdio
    assert not tep_log.exists()


# ---------- (f) Quá giờ dừng tiến trình con và báo RuntimeError ----------

def test_qua_gio_dung_tien_trinh_va_bao_runtime_error(tmp_path, monkeypatch):
    tep_pid = tmp_path / "may_chu.pid"
    monkeypatch.setenv("GIA_CHE_DO", "ngu")
    monkeypatch.setenv("GIA_PID", str(tep_pid))
    _mot_ket_noi("cham", bien=["GIA_CHE_DO", "GIA_PID"])

    bat_dau = time.monotonic()
    with pytest.raises(RuntimeError):
        db_mcp.doc("cham", het_gio=1)
    assert time.monotonic() - bat_dau < 4.5

    assert tep_pid.exists(), "Máy chủ giả phải đã chạy tới bước ghi PID trước khi bị ngắt"
    pid = int(tep_pid.read_text(encoding="utf-8").strip())
    # Tiến trình con phải đã dừng sau khi hết giờ.
    con_song = True
    for _ in range(20):
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            con_song = False
            break
        time.sleep(0.05)
    assert not con_song, f"Tiến trình MCP con (PID {pid}) vẫn còn sống sau khi hết giờ"
