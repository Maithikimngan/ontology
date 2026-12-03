"""Đọc cấu trúc database qua máy chủ MCP chạy stdio bằng các câu SQL cố định chỉ đọc bảng hệ thống.

Nguyên tắc an toàn:
- Kết nối chỉ đọc từ file trên server (`ONTO_DB_SOURCES`, mặc định `<ONTO_DATA>/nguon-du-lieu.json`).
- Tiến trình MCP con chỉ nhận biến môi trường trong danh sách trắng cộng các tên biến trong `bien_moi_truong` của kết
  nối đó; stderr của tiến trình con bị chuyển vào `os.devnull`; không nội dung trả về hay lỗi thô nào của máy chủ MCP
  được đưa vào log hay thông báo lỗi.
- Câu SQL gửi đi chỉ là hằng trong `SQL`, bắt đầu bằng `SELECT`, chỉ đọc metadata hệ thống.
"""
from __future__ import annotations

import asyncio
from concurrent.futures import ThreadPoolExecutor
import csv
import io
import json
import logging
import os
from pathlib import Path
import re
import sys
import tempfile
from typing import Any
import unicodedata

import anyio
from mcp.client.session import ClientSession
from mcp.client.stdio import StdioServerParameters, stdio_client

from . import cau_truc, config
from .cau_truc import Bang, CauTruc, Cot, KhoaNgoai

LOAI = ("sqlserver", "postgres", "mysql", "sqlite")
DANH_SACH_TRANG = ("PATH", "HOME", "USER", "LANG", "TMPDIR", "NODE_EXTRA_CA_CERTS")
BI_DANH_COT = ("bang", "cot", "kieu", "cho_rong", "khoa_chinh", "chu_thich_bang", "chu_thich_cot")
BI_DANH_KN = ("bang", "cot", "toi_bang", "toi_cot")

MAX_COT = 20_000
MAX_BYTES = 5 * 1024 * 1024
MAX_TEN = 128

LOI_NGUON = "nguon-du-lieu.json không đọc được."
LOI_DANG = "Máy chủ MCP trả kết quả dạng chưa hỗ trợ."
LOI_MAY_CHU = "Máy chủ MCP báo lỗi khi đọc cấu trúc; kiểm tra quyền của tài khoản database."

_RE_TEN_KET_NOI = re.compile(r"^[a-z0-9][a-z0-9-]{0,40}\Z")
_RE_TEN_AN_TOAN = re.compile(r"^[A-Za-z0-9_-]{1,40}\Z")
_RE_BIEN_MT = re.compile(r"^[A-Z_][A-Z0-9_]*\Z")
_RE_NGAN_MD = re.compile(r"^:?-{1,}:?\Z")


_RE_BIEN_CAM = re.compile(r"^(ANTHROPIC_|DEEPSEEK_|OPENAI_|ONTO_|LD_|DYLD_)")
BIEN_CAM = frozenset({"NODE_OPTIONS", "PYTHONPATH", "PYTHONSTARTUP", "PYTHONHOME"})

# Logger phía client của gói mcp. Các logger này ghi ngoại lệ kèm dòng stdout thô hoặc nội dung thông báo của máy
# chủ MCP (có thể chứa dữ liệu khách), nên bị tắt hẳn lúc `doc()` chạy. Không đụng `mcp.server` (máy chủ MCP của app).
LOGGER_IM_LANG = ("mcp.client", "client", "mcp.shared")


def _tat_log_client() -> None:
    for ten in LOGGER_IM_LANG:
        logging.getLogger(ten).setLevel(logging.CRITICAL + 1)


def _bien_bi_cam(ten: str) -> bool:
    return ten in BIEN_CAM or bool(_RE_BIEN_CAM.match(ten))

SQL: dict[str, tuple[str, str]] = {
    "sqlserver": (
        """SELECT
    CASE WHEN c.TABLE_SCHEMA = 'dbo' THEN c.TABLE_NAME
         ELSE c.TABLE_SCHEMA + '.' + c.TABLE_NAME END AS bang,
    c.COLUMN_NAME AS cot,
    c.DATA_TYPE AS kieu,
    CASE WHEN c.IS_NULLABLE = 'YES' THEN 1 ELSE 0 END AS cho_rong,
    CASE WHEN EXISTS (
        SELECT 1
        FROM INFORMATION_SCHEMA.TABLE_CONSTRAINTS tc
        JOIN INFORMATION_SCHEMA.KEY_COLUMN_USAGE kcu
            ON tc.CONSTRAINT_SCHEMA = kcu.CONSTRAINT_SCHEMA
            AND tc.CONSTRAINT_NAME = kcu.CONSTRAINT_NAME
            AND tc.TABLE_SCHEMA = kcu.TABLE_SCHEMA
            AND tc.TABLE_NAME = kcu.TABLE_NAME
        WHERE tc.CONSTRAINT_TYPE = 'PRIMARY KEY'
            AND kcu.TABLE_SCHEMA = c.TABLE_SCHEMA
            AND kcu.TABLE_NAME = c.TABLE_NAME
            AND kcu.COLUMN_NAME = c.COLUMN_NAME
    ) THEN 1 ELSE 0 END AS khoa_chinh,
    COALESCE(CAST(ep_t.value AS NVARCHAR(500)), N'') AS chu_thich_bang,
    COALESCE(CAST(ep_c.value AS NVARCHAR(500)), N'') AS chu_thich_cot
FROM INFORMATION_SCHEMA.COLUMNS c
JOIN INFORMATION_SCHEMA.TABLES t
    ON t.TABLE_SCHEMA = c.TABLE_SCHEMA AND t.TABLE_NAME = c.TABLE_NAME
LEFT JOIN sys.extended_properties ep_t
    ON ep_t.class = 1
    AND ep_t.major_id = OBJECT_ID(QUOTENAME(c.TABLE_SCHEMA) + '.' + QUOTENAME(c.TABLE_NAME))
    AND ep_t.minor_id = 0
    AND ep_t.name = 'MS_Description'
LEFT JOIN sys.extended_properties ep_c
    ON ep_c.class = 1
    AND ep_c.major_id = OBJECT_ID(QUOTENAME(c.TABLE_SCHEMA) + '.' + QUOTENAME(c.TABLE_NAME))
    AND ep_c.minor_id = COLUMNPROPERTY(
        OBJECT_ID(QUOTENAME(c.TABLE_SCHEMA) + '.' + QUOTENAME(c.TABLE_NAME)),
        c.COLUMN_NAME,
        'ColumnId'
    )
    AND ep_c.name = 'MS_Description'
WHERE t.TABLE_TYPE = 'BASE TABLE'
    AND c.TABLE_SCHEMA NOT IN ('INFORMATION_SCHEMA', 'sys')
ORDER BY c.TABLE_SCHEMA, c.TABLE_NAME, c.ORDINAL_POSITION""",
        """SELECT
    CASE WHEN kcu1.TABLE_SCHEMA = 'dbo' THEN kcu1.TABLE_NAME
         ELSE kcu1.TABLE_SCHEMA + '.' + kcu1.TABLE_NAME END AS bang,
    kcu1.COLUMN_NAME AS cot,
    CASE WHEN kcu2.TABLE_SCHEMA = 'dbo' THEN kcu2.TABLE_NAME
         ELSE kcu2.TABLE_SCHEMA + '.' + kcu2.TABLE_NAME END AS toi_bang,
    kcu2.COLUMN_NAME AS toi_cot
FROM INFORMATION_SCHEMA.REFERENTIAL_CONSTRAINTS rc
JOIN INFORMATION_SCHEMA.KEY_COLUMN_USAGE kcu1
    ON kcu1.CONSTRAINT_SCHEMA = rc.CONSTRAINT_SCHEMA
    AND kcu1.CONSTRAINT_NAME = rc.CONSTRAINT_NAME
JOIN INFORMATION_SCHEMA.KEY_COLUMN_USAGE kcu2
    ON kcu2.CONSTRAINT_SCHEMA = rc.UNIQUE_CONSTRAINT_SCHEMA
    AND kcu2.CONSTRAINT_NAME = rc.UNIQUE_CONSTRAINT_NAME
    AND kcu2.ORDINAL_POSITION = kcu1.ORDINAL_POSITION
ORDER BY kcu1.TABLE_SCHEMA, kcu1.TABLE_NAME, kcu1.ORDINAL_POSITION""",
    ),
    "postgres": (
        """SELECT
    CASE WHEN n.nspname = 'public' THEN cls.relname
         ELSE n.nspname || '.' || cls.relname END AS bang,
    att.attname AS cot,
    pg_catalog.format_type(att.atttypid, NULL) AS kieu,
    CASE WHEN att.attnotnull THEN 0 ELSE 1 END AS cho_rong,
    CASE WHEN EXISTS (
        SELECT 1
        FROM pg_catalog.pg_constraint pk
        WHERE pk.conrelid = cls.oid
            AND pk.contype = 'p'
            AND att.attnum = ANY (pk.conkey)
    ) THEN 1 ELSE 0 END AS khoa_chinh,
    COALESCE(dt.description, '') AS chu_thich_bang,
    COALESCE(dc.description, '') AS chu_thich_cot
FROM pg_catalog.pg_class cls
JOIN pg_catalog.pg_namespace n
    ON n.oid = cls.relnamespace
JOIN pg_catalog.pg_attribute att
    ON att.attrelid = cls.oid AND att.attnum > 0 AND att.atttypid <> 0  -- cột đã xoá có atttypid = 0
LEFT JOIN pg_catalog.pg_description dt
    ON dt.objoid = cls.oid AND dt.classoid = 'pg_class'::regclass AND dt.objsubid = 0
LEFT JOIN pg_catalog.pg_description dc
    ON dc.objoid = cls.oid AND dc.classoid = 'pg_class'::regclass AND dc.objsubid = att.attnum
WHERE cls.relkind IN ('r', 'p')
    AND NOT cls.relispartition
    AND n.nspname NOT IN ('pg_catalog', 'information_schema')
    AND n.nspname NOT LIKE 'pg_toast%'
    AND n.nspname NOT LIKE 'pg_temp%'
ORDER BY n.nspname, cls.relname, att.attnum""",

        """SELECT
    CASE WHEN ns1.nspname = 'public' THEN c1.relname
         ELSE ns1.nspname || '.' || c1.relname END AS bang,
    a1.attname AS cot,
    CASE WHEN ns2.nspname = 'public' THEN c2.relname
         ELSE ns2.nspname || '.' || c2.relname END AS toi_bang,
    a2.attname AS toi_cot
FROM pg_catalog.pg_constraint con
JOIN pg_catalog.pg_class c1 ON c1.oid = con.conrelid
JOIN pg_catalog.pg_namespace ns1 ON ns1.oid = c1.relnamespace
JOIN pg_catalog.pg_class c2 ON c2.oid = con.confrelid
JOIN pg_catalog.pg_namespace ns2 ON ns2.oid = c2.relnamespace
CROSS JOIN LATERAL pg_catalog.generate_subscripts(con.conkey, 1) AS k(i)
JOIN pg_catalog.pg_attribute a1 ON a1.attrelid = con.conrelid AND a1.attnum = con.conkey[k.i]
JOIN pg_catalog.pg_attribute a2 ON a2.attrelid = con.confrelid AND a2.attnum = con.confkey[k.i]
WHERE con.contype = 'f'
    AND NOT c1.relispartition
    AND NOT c2.relispartition
    AND ns1.nspname NOT IN ('pg_catalog', 'information_schema')
    AND ns1.nspname NOT LIKE 'pg_toast%'
ORDER BY ns1.nspname, c1.relname, con.conname, k.i""",
    ),
    "mysql": (
        """SELECT
    c.TABLE_NAME AS bang,
    c.COLUMN_NAME AS cot,
    c.DATA_TYPE AS kieu,
    CASE WHEN c.IS_NULLABLE = 'YES' THEN 1 ELSE 0 END AS cho_rong,
    CASE WHEN EXISTS (
        SELECT 1
        FROM INFORMATION_SCHEMA.TABLE_CONSTRAINTS tc
        JOIN INFORMATION_SCHEMA.KEY_COLUMN_USAGE kcu
            ON tc.CONSTRAINT_SCHEMA = kcu.CONSTRAINT_SCHEMA
            AND tc.CONSTRAINT_NAME = kcu.CONSTRAINT_NAME
            AND tc.TABLE_NAME = kcu.TABLE_NAME
        WHERE tc.CONSTRAINT_TYPE = 'PRIMARY KEY'
            AND kcu.TABLE_SCHEMA = c.TABLE_SCHEMA
            AND kcu.TABLE_NAME = c.TABLE_NAME
            AND kcu.COLUMN_NAME = c.COLUMN_NAME
    ) THEN 1 ELSE 0 END AS khoa_chinh,
    COALESCE(t.TABLE_COMMENT, '') AS chu_thich_bang,
    COALESCE(c.COLUMN_COMMENT, '') AS chu_thich_cot
FROM INFORMATION_SCHEMA.COLUMNS c
JOIN INFORMATION_SCHEMA.TABLES t
    ON t.TABLE_SCHEMA = c.TABLE_SCHEMA AND t.TABLE_NAME = c.TABLE_NAME
WHERE c.TABLE_SCHEMA = DATABASE()
    AND t.TABLE_TYPE = 'BASE TABLE'
ORDER BY c.TABLE_NAME, c.ORDINAL_POSITION""",
        """SELECT
    kcu.TABLE_NAME AS bang,
    kcu.COLUMN_NAME AS cot,
    kcu.REFERENCED_TABLE_NAME AS toi_bang,
    kcu.REFERENCED_COLUMN_NAME AS toi_cot
FROM INFORMATION_SCHEMA.KEY_COLUMN_USAGE kcu
JOIN INFORMATION_SCHEMA.REFERENTIAL_CONSTRAINTS rc
    ON rc.CONSTRAINT_SCHEMA = kcu.CONSTRAINT_SCHEMA
    AND rc.CONSTRAINT_NAME = kcu.CONSTRAINT_NAME
    AND rc.TABLE_NAME = kcu.TABLE_NAME
WHERE kcu.TABLE_SCHEMA = DATABASE()
    AND kcu.REFERENCED_TABLE_NAME IS NOT NULL
ORDER BY kcu.TABLE_NAME, kcu.ORDINAL_POSITION""",
    ),
    "sqlite": (
        """SELECT
    m.name AS bang,
    p.name AS cot,
    p.type AS kieu,
    CASE WHEN p."notnull" = 0 AND p.pk = 0 THEN 1 ELSE 0 END AS cho_rong,
    CASE WHEN p.pk > 0 THEN 1 ELSE 0 END AS khoa_chinh,
    '' AS chu_thich_bang,
    '' AS chu_thich_cot
FROM sqlite_master m
JOIN pragma_table_info(m.name) p
WHERE m.type = 'table' AND m.name NOT LIKE 'sqlite_%'
ORDER BY m.name, p.cid""",
        """SELECT
    m.name AS bang,
    p."from" AS cot,
    p."table" AS toi_bang,
    COALESCE(p."to", pk.name) AS toi_cot
FROM sqlite_master m
JOIN pragma_foreign_key_list(m.name) p
LEFT JOIN pragma_table_info(p."table") pk ON p."to" IS NULL AND pk.pk = p.seq + 1
WHERE m.type = 'table' AND m.name NOT LIKE 'sqlite_%'
    AND COALESCE(p."to", pk.name) IS NOT NULL
ORDER BY m.name, p.id, p.seq""",
    ),
}


# ---------- khai báo kết nối ----------

def _tep_nguon() -> Path:
    duong_dan = os.environ.get("ONTO_DB_SOURCES")
    return Path(duong_dan) if duong_dan else config.data_dir() / "nguon-du-lieu.json"


def _chuoi_khong_rong(v: Any) -> bool:
    return isinstance(v, str) and bool(v.strip()) and "\x00" not in v


def _nhan_ten_loi(ten: Any) -> str:
    if isinstance(ten, str) and _RE_TEN_AN_TOAN.fullmatch(ten) and not re.search(r"\d{8,}", ten):
        return f"'{ten}'"
    return "(tên không hợp lệ)"


def ket_noi() -> tuple[dict[str, dict], list[str]]:
    """Đọc và kiểm tra file khai báo kết nối database. Không bao giờ đưa giá trị trường sai vào câu lỗi."""
    tep = _tep_nguon()
    if not tep.exists():
        return {}, []
    try:
        goc = json.loads(tep.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, ValueError):
        return {}, [LOI_NGUON]
    if not isinstance(goc, dict):
        return {}, [LOI_NGUON]

    hop_le: dict[str, dict] = {}
    loi: list[str] = []
    for ten, cfg in goc.items():
        if not isinstance(ten, str) or not _RE_TEN_KET_NOI.fullmatch(ten):
            loi.append(f"Kết nối {_nhan_ten_loi(ten)}: trường 'ten' không hợp lệ.")
            continue
        if not isinstance(cfg, dict):
            loi.append(f"Kết nối '{ten}': cấu hình phải là đối tượng.")
            continue
        loai = cfg.get("loai")
        if not isinstance(loai, str) or loai not in LOAI:
            loi.append(f"Kết nối '{ten}': trường 'loai' không hợp lệ.")
            continue
        lenh = cfg.get("lenh")
        if not isinstance(lenh, list) or not lenh or not all(_chuoi_khong_rong(x) for x in lenh):
            loi.append(f"Kết nối '{ten}': trường 'lenh' không hợp lệ.")
            continue
        cong_cu = cfg.get("cong_cu")
        if not _chuoi_khong_rong(cong_cu):
            loi.append(f"Kết nối '{ten}': trường 'cong_cu' không hợp lệ.")
            continue
        tham_so_sql = cfg.get("tham_so_sql")
        if not _chuoi_khong_rong(tham_so_sql):
            loi.append(f"Kết nối '{ten}': trường 'tham_so_sql' không hợp lệ.")
            continue
        if "bien_moi_truong" in cfg:
            bmt = cfg["bien_moi_truong"]
            if not isinstance(bmt, list) or not all(isinstance(x, str) and _RE_BIEN_MT.fullmatch(x) and not _bien_bi_cam(x) for x in bmt):
                loi.append(f"Kết nối '{ten}': trường 'bien_moi_truong' không hợp lệ.")
                continue
        else:
            bmt = []
        hop_le[ten] = {
            "loai": loai,
            "lenh": list(lenh),
            "cong_cu": cong_cu,
            "tham_so_sql": tham_so_sql,
            "bien_moi_truong": list(bmt),
        }
    return hop_le, loi


def danh_sach() -> dict[str, Any]:
    """Danh sách kết nối cho giao diện: chỉ trả `ten` và `loai`, không lộ `lenh` hay biến môi trường."""
    ds, loi = ket_noi()
    return {"ket_noi": [{"ten": ten, "loai": kn["loai"]} for ten, kn in ds.items()], "loi": loi}


# ---------- môi trường tiến trình con ----------

# `stdio_client` luôn trộn `get_default_environment()` (`LOGNAME`, `SHELL`, `TERM`, ...) của tiến trình cha vào
# env. Vì vậy máy chủ MCP được khởi chạy qua một trình bọc Python (`-I`: bỏ qua mọi biến PYTHON* và site của người
# dùng): trình bọc nhận DANH SÁCH TÊN biến được phép trên argv (không bao giờ giá trị), lọc lại môi trường của nó rồi
# `execvpe` sang lệnh thật.
WRAPPER = (
    "import json, os, sys\n"
    "ten = json.loads(sys.argv[1])\n"
    "lenh = sys.argv[2:]\n"
    "env = {k: os.environ[k] for k in ten if k in os.environ and not os.environ[k].startswith('()')}\n"
    "os.execvpe(lenh[0], lenh, env)\n"
)


def _ten_bien_cho_phep(kn: dict) -> list[str]:
    ten = list(DANH_SACH_TRANG)
    for k in kn.get("bien_moi_truong") or ():
        if k not in ten and not _bien_bi_cam(k):
            ten.append(k)
    return ten


def _moi_truong_con(kn: dict) -> dict[str, str]:
    env: dict[str, str] = {}
    for k in _ten_bien_cho_phep(kn):
        v = os.environ.get(k)
        if v is not None and not v.startswith("()") and "\x00" not in v:
            env[k] = v
    return env


def _tham_so_stdio(kn: dict) -> StdioServerParameters:
    return StdioServerParameters(
        command=sys.executable,
        args=["-I", "-c", WRAPPER, json.dumps(_ten_bien_cho_phep(kn)), *kn["lenh"]],
        env=_moi_truong_con(kn),
        cwd=tempfile.gettempdir(),
    )


# ---------- đọc và kiểm kết quả ----------

class _KhongKhopDang(Exception):
    """Nội bộ: kết quả không khớp định dạng đang thử hoặc sai bộ bí danh cột."""


def _kiem_bi_danh(cot: list[Any], bi_danh: tuple[str, ...]) -> list[str]:
    if not all(isinstance(c, str) for c in cot):
        raise _KhongKhopDang
    sach = [c.strip() for c in cot]
    if len(sach) != len(bi_danh) or len(set(sach)) != len(bi_danh) or set(sach) != set(bi_danh):
        raise _KhongKhopDang
    return sach


def _kiem_so_dong(so_dong: int) -> None:
    if so_dong > MAX_COT:
        raise ValueError("Cấu trúc vượt quá giới hạn 20.000 cột.")


def _tu_mang_doi_tuong(mang: list[Any], bi_danh: tuple[str, ...]) -> list[dict[str, Any]]:
    _kiem_so_dong(len(mang))
    tap_bi_danh = set(bi_danh)
    ra: list[dict[str, Any]] = []
    for phan_tu in mang:
        if not isinstance(phan_tu, dict) or set(phan_tu.keys()) != tap_bi_danh:
            raise _KhongKhopDang
        ra.append(phan_tu)
    return ra


def _tu_doi_tuong_rows(obj: dict[str, Any], bi_danh: tuple[str, ...]) -> list[dict[str, Any]]:
    khoa = set(obj.keys())
    if not (khoa == {"rows"} or khoa == {"columns", "rows"}):
        raise _KhongKhopDang
    rows = obj["rows"]
    if not isinstance(rows, list):
        raise _KhongKhopDang
    _kiem_so_dong(len(rows))
    if "columns" in obj:
        cols_raw = obj["columns"]
        if not isinstance(cols_raw, list):
            raise _KhongKhopDang
        cols = _kiem_bi_danh(cols_raw, bi_danh)
        if not rows:
            return []
        if all(isinstance(r, dict) for r in rows):
            return _tu_mang_doi_tuong(rows, bi_danh)
        ra: list[dict[str, Any]] = []
        for r in rows:
            if not isinstance(r, list) or len(r) != len(cols):
                raise _KhongKhopDang
            ra.append(dict(zip(cols, r)))
        return ra
    return _tu_mang_doi_tuong(rows, bi_danh)


class _MayChuBaoLoi(Exception):
    """Nội bộ: máy chủ MCP trả lời đúng dạng nhưng báo câu SQL lỗi (ví dụ thiếu quyền)."""


def _tu_phong_bi_dbhub(obj: dict[str, Any]) -> list[Any]:
    """Dạng của @bytebase/dbhub: `{"success": true, "data": {"statements": [{"sql", "rows", "count"}], "source_id"}}`
    (bản 2.x) hoặc `{"success": true, "data": {"rows", "count"}}`. Chỉ nhận đúng một câu lệnh, đúng bộ khoá đã biết,
    `count` (nếu có) bằng số dòng; không dùng gì ngoài `rows`. `success` là `false` thì là lỗi của máy chủ (dù gói có
    thêm trường gì); không chép câu lỗi của nó (có thể chứa dữ liệu). Mọi dạng khác: không khớp, từ chối cả."""
    if obj.get("success") is False:
        raise _MayChuBaoLoi
    if obj.get("success") is not True or set(obj.keys()) != {"success", "data"} or not isinstance(obj["data"], dict):
        raise _KhongKhopDang
    data = obj["data"]
    if "statements" in data:
        if set(data.keys()) - {"statements", "source_id"}:
            raise _KhongKhopDang
        cac_cau = data["statements"]
        if not isinstance(cac_cau, list) or len(cac_cau) != 1 or not isinstance(cac_cau[0], dict):
            raise _KhongKhopDang
        data = cac_cau[0]
        khoa_cho_phep = {"sql", "rows", "count"}
    else:
        khoa_cho_phep = {"rows", "count", "source_id"}
    if "rows" not in data or set(data.keys()) - khoa_cho_phep:
        raise _KhongKhopDang
    rows = data["rows"]
    if not isinstance(rows, list):
        raise _KhongKhopDang
    if "count" in data and (type(data["count"]) is not int or data["count"] != len(rows)):
        raise _KhongKhopDang
    return rows


def _tu_cau_truc_json(goc: Any, bi_danh: tuple[str, ...]) -> list[dict[str, Any]]:
    if isinstance(goc, list):
        return _tu_mang_doi_tuong(goc, bi_danh)
    if isinstance(goc, dict) and "success" in goc:
        return _tu_mang_doi_tuong(_tu_phong_bi_dbhub(goc), bi_danh)
    if isinstance(goc, dict):
        return _tu_doi_tuong_rows(goc, bi_danh)
    raise _KhongKhopDang


def _la_ngan_markdown(dong: str) -> bool:
    s = dong.strip()
    if not (s.startswith("|") and s.endswith("|") and len(s) >= 3):
        return False
    o = [x.strip() for x in re.split(r"(?<!\\)\|", s[1:-1])]
    return bool(o) and all(_RE_NGAN_MD.match(x) for x in o)


def _tu_csv(text: str, bi_danh: tuple[str, ...]) -> list[dict[str, Any]]:
    if not text.strip():
        raise _KhongKhopDang
    cac_dong_dau = text.lstrip().splitlines()[:2]
    if len(cac_dong_dau) >= 2 and _la_ngan_markdown(cac_dong_dau[1]):
        raise _KhongKhopDang
    try:
        bo_doc = csv.reader(io.StringIO(text.strip("\r\n")), strict=True)
        tieu_de_raw = next(bo_doc, None)
        if tieu_de_raw is None:
            raise _KhongKhopDang
        tieu_de = _kiem_bi_danh(tieu_de_raw, bi_danh)
        ra: list[dict[str, Any]] = []
        for dong in bo_doc:
            if len(dong) != len(tieu_de):
                raise _KhongKhopDang
            ra.append(dict(zip(tieu_de, dong)))
            _kiem_so_dong(len(ra))
        return ra
    except csv.Error:
        raise _KhongKhopDang from None


def _tach_dong_md(dong: str) -> list[str]:
    s = dong.strip()
    if not (s.startswith("|") and s.endswith("|") and len(s) >= 2):
        raise _KhongKhopDang
    return [x.replace(r"\|", "|").strip() for x in re.split(r"(?<!\\)\|", s[1:-1])]


def _tu_markdown(text: str, bi_danh: tuple[str, ...]) -> list[dict[str, Any]]:
    cac_dong = text.strip().splitlines()
    if len(cac_dong) < 2:
        raise _KhongKhopDang
    tieu_de = _kiem_bi_danh(_tach_dong_md(cac_dong[0]), bi_danh)
    ngan = _tach_dong_md(cac_dong[1])
    if len(ngan) != len(tieu_de) or not all(_RE_NGAN_MD.match(x) for x in ngan):
        raise _KhongKhopDang
    ra: list[dict[str, Any]] = []
    for dong in cac_dong[2:]:
        o = _tach_dong_md(dong)
        if len(o) != len(tieu_de):
            raise _KhongKhopDang
        ra.append(dict(zip(tieu_de, o)))
        _kiem_so_dong(len(ra))
    return ra


def _tu_van_ban(text: str, bi_danh: tuple[str, ...]) -> list[dict[str, Any]]:
    if not text or not text.strip():
        raise _KhongKhopDang
    try:
        goc = json.loads(text)
    except (ValueError, RecursionError):
        pass
    else:
        return _tu_cau_truc_json(goc, bi_danh)

    try:
        return _tu_csv(text, bi_danh)
    except _KhongKhopDang:
        return _tu_markdown(text, bi_danh)


def _doc_ket_qua(kq: Any, bi_danh: tuple[str, ...]) -> list[dict[str, Any]]:
    if getattr(kq, "is_error", False) or getattr(kq, "isError", False):
        raise ValueError("Máy chủ MCP báo lỗi khi đọc cấu trúc.")

    noi_dung_chu = [
        getattr(phan, "text")
        for phan in (getattr(kq, "content", None) or ())
        if isinstance(getattr(phan, "text", None), str)
    ]
    co_chu = sum(len(x.encode("utf-8")) for x in noi_dung_chu)
    sc = getattr(kq, "structured_content", None)
    if sc is None:
        sc = getattr(kq, "structuredContent", None)
    co_sc = len(json.dumps(sc, ensure_ascii=False).encode("utf-8")) if sc is not None else 0
    if max(co_chu, co_sc) > MAX_BYTES:
        raise ValueError("Kết quả từ máy chủ MCP vượt quá 5 MB.")

    if sc is not None:
        try:
            if isinstance(sc, dict) and set(sc.keys()) == {"result"}:
                inner = sc["result"]
                if isinstance(inner, str):
                    return _tu_van_ban(inner, bi_danh)
                return _tu_cau_truc_json(inner, bi_danh)
            return _tu_cau_truc_json(sc, bi_danh)
        except _KhongKhopDang:
            pass  # thử tiếp phần chữ
        except _MayChuBaoLoi:
            raise ValueError(LOI_MAY_CHU) from None
    try:
        if not noi_dung_chu:
            raise _KhongKhopDang
        van_ban = noi_dung_chu[0] if len(noi_dung_chu) == 1 else "\n".join(noi_dung_chu)
        return _tu_van_ban(van_ban, bi_danh)
    except _KhongKhopDang:
        raise ValueError(LOI_DANG) from None
    except _MayChuBaoLoi:
        raise ValueError(LOI_MAY_CHU) from None


# ---------- kiểm giá trị từng trường & dựng CauTruc ----------

def _ky_tu_cam(ch: str) -> bool:
    """Ký tự điều khiển/định dạng/riêng (Unicode loại C) và mọi ký tự xuống dòng theo `str.splitlines()`."""
    return unicodedata.category(ch) in ("Zl", "Zp") or unicodedata.category(ch).startswith("C")


def _kiem_ten_dinh_danh(v: Any, cho_phep_rong: bool = False) -> str:
    if not isinstance(v, str) or len(v) > MAX_TEN or any(_ky_tu_cam(ch) for ch in v):
        raise ValueError("Giá trị tên hoặc kiểu từ máy chủ MCP không hợp lệ.")
    s = v.strip()
    if not s and not cho_phep_rong:
        raise ValueError("Tên bảng hoặc cột từ máy chủ MCP bị rỗng.")
    return s


def _kiem_co(v: Any) -> bool:
    if isinstance(v, bool):
        return v
    if isinstance(v, int):
        if v in (0, 1):
            return bool(v)
        raise ValueError("Cờ khoá/rỗng từ máy chủ MCP không hợp lệ.")
    if isinstance(v, str):
        s = v.strip().upper()
        if s in ("1", "YES", "TRUE"):
            return True
        if s in ("0", "NO", "FALSE"):
            return False
    raise ValueError("Cờ khoá/rỗng từ máy chủ MCP không hợp lệ.")


def _kiem_chu_thich(v: Any) -> str:
    if v is None:
        return ""
    if not isinstance(v, str):
        raise ValueError("Chú thích từ máy chủ MCP không phải chuỗi.")
    return cau_truc._chu_thich(v)


def _dung_cau_truc(loai: str, dong_cot: list[dict[str, Any]], dong_kn: list[dict[str, Any]]) -> CauTruc:
    """Dựng cấu trúc từ dòng cột và dòng khoá ngoại đọc qua MCP. Không đọc ràng buộc CHECK, nên `Cot.gia_tri` luôn
    rỗng ở đường này (giá trị cho phép chỉ có khi tải tệp .sql); luật lệch giá trị cho phép không chạy được trên nó."""
    _kiem_so_dong(len(dong_cot))
    cac_bang: dict[str, Bang] = {}
    da_co_cot: dict[str, set[str]] = {}
    tong_cot = 0

    for d in dong_cot:
        ten_bang = _kiem_ten_dinh_danh(d["bang"])
        ten_cot = _kiem_ten_dinh_danh(d["cot"])
        kieu = _kiem_ten_dinh_danh(d["kieu"], cho_phep_rong=True) or "chưa rõ"
        cho_rong = _kiem_co(d["cho_rong"])
        khoa_chinh = _kiem_co(d["khoa_chinh"])
        ct_bang = _kiem_chu_thich(d["chu_thich_bang"])
        ct_cot = _kiem_chu_thich(d["chu_thich_cot"])

        if ten_bang not in cac_bang:
            cac_bang[ten_bang] = Bang(ten=ten_bang, cot=[], chu_thich=ct_bang)
            da_co_cot[ten_bang] = set()
        elif ct_bang and not cac_bang[ten_bang].chu_thich:
            cac_bang[ten_bang].chu_thich = ct_bang

        if ten_cot not in da_co_cot[ten_bang]:
            da_co_cot[ten_bang].add(ten_cot)
            cac_bang[ten_bang].cot.append(
                Cot(ten=ten_cot, kieu=kieu, cho_rong=cho_rong, khoa_chinh=khoa_chinh, chu_thich=ct_cot)
            )
            tong_cot += 1
            _kiem_so_dong(tong_cot)

    khoa_ngoai: list[KhoaNgoai] = []
    da_co_kn: set[tuple[str, str, str, str]] = set()
    for d in dong_kn:
        tu_bang = _kiem_ten_dinh_danh(d["bang"])
        tu_cot = _kiem_ten_dinh_danh(d["cot"])
        toi_bang = _kiem_ten_dinh_danh(d["toi_bang"])
        toi_cot = _kiem_ten_dinh_danh(d["toi_cot"])
        if tu_cot in da_co_cot.get(tu_bang, ()) and toi_cot in da_co_cot.get(toi_bang, ()):
            cap = (tu_bang, tu_cot, toi_bang, toi_cot)
            if cap not in da_co_kn:
                da_co_kn.add(cap)
                khoa_ngoai.append(KhoaNgoai(tu_bang, tu_cot, toi_bang, toi_cot))

    return CauTruc(bang=list(cac_bang.values()), khoa_ngoai=khoa_ngoai, loai_nguon=loai)


# ---------- giao tiếp MCP ----------

def doc(ten: str, *, het_gio: float = 60) -> CauTruc:
    """Đọc cấu trúc của kết nối `ten` qua máy chủ MCP stdio với hai câu SQL cố định.

    Hàm CHẶN luồng gọi tới khi xong hoặc hết `het_gio` giây. Route FastAPI gọi hàm này phải là `def` thường (chạy
    trong threadpool), không được là `async def`, nếu không sẽ treo event loop của cả app."""
    if not isinstance(ten, str) or not _RE_TEN_KET_NOI.fullmatch(ten):
        raise ValueError("Tên kết nối không hợp lệ.")
    if het_gio <= 0:
        raise ValueError("Thời gian chờ phải lớn hơn 0.")
    ds, _ = ket_noi()
    if ten not in ds:
        raise ValueError(f"Không có kết nối {ten}.")

    kn = ds[ten]
    _tat_log_client()
    sql_cot, sql_kn = SQL[kn["loai"]]
    tham_so = _tham_so_stdio(kn)
    cong_cu = kn["cong_cu"]
    khoa_sql = kn["tham_so_sql"]

    async def _chay() -> tuple[Any, Any]:
        with open(os.devnull, "w", encoding="utf-8") as im_lang:
            with anyio.fail_after(het_gio):
                async with stdio_client(tham_so, errlog=im_lang) as (luong_doc, luong_ghi):
                    async with ClientSession(luong_doc, luong_ghi) as phien:
                        await phien.initialize()
                        kq_cot = await phien.call_tool(cong_cu, {khoa_sql: sql_cot})
                        kq_kn = await phien.call_tool(cong_cu, {khoa_sql: sql_kn})
                        return kq_cot, kq_kn

    def _chay_dong_bo() -> tuple[Any, Any]:
        return anyio.run(_chay)

    try:
        try:
            asyncio.get_running_loop()
            co_loop = True
        except RuntimeError:
            co_loop = False
        if co_loop:
            with ThreadPoolExecutor(max_workers=1) as ho:
                kq_cot, kq_kn = ho.submit(_chay_dong_bo).result()
        else:
            kq_cot, kq_kn = _chay_dong_bo()
    except TimeoutError:
        raise RuntimeError(f"Quá thời gian ({het_gio} giây) khi đọc cấu trúc từ kết nối {ten}.") from None
    except Exception:
        raise RuntimeError(f"Không đọc được cấu trúc từ máy chủ MCP của kết nối {ten}.") from None

    dong_cot = _doc_ket_qua(kq_cot, BI_DANH_COT)
    if not dong_cot:
        raise ValueError("Không thấy bảng nào; kiểm tra quyền của tài khoản database.")
    dong_kn = _doc_ket_qua(kq_kn, BI_DANH_KN)
    return _dung_cau_truc(kn["loai"], dong_cot, dong_kn)
