"""Cấu trúc dữ liệu của khách (bảng, cột, khoá ngoại) dưới một dạng chung, viết ra văn bản cấu trúc và lưu như tài liệu.

Nguyên tắc số một: không giá trị dữ liệu nào của khách đi qua đây. Chỉ giữ tên bảng, tên cột, kiểu, cờ khoá và chú
thích (metadata). Bộ đọc CSV chỉ đọc dòng tiêu đề; bộ đọc JSON chỉ giữ tên khoá và kiểu; bộ đọc SQL không chạy SQL,
câu không hiểu (INSERT, ...) chỉ được đếm theo loại, nội dung không bao giờ được giữ lại.
"""
from __future__ import annotations

import csv
import json
import re
import unicodedata
from dataclasses import dataclass, field, replace
from datetime import datetime
from pathlib import Path
from typing import BinaryIO

from . import sources
from .config import atomic_write, domain_dir

DONG_CSV = 65536
MAX_JSON = 256 * 1024
MAX_SQL = 5 * 1024 * 1024
MAX_TEN = 128
MAX_CHU_THICH = 150
MAX_GIA_TRI = 20
DUOI = ".cau-truc"
LOI_JSON_LON = "Chỉ cần một bản ghi mẫu, không tải cả bản dữ liệu."


@dataclass
class Cot:
    ten: str
    kieu: str
    cho_rong: bool
    khoa_chinh: bool
    chu_thich: str = ""
    # Giá trị cho phép, từ `CHECK (cot IN ('a','b'))` hoặc `ENUM('a','b')`. Rỗng khi không có hay không đọc được.
    gia_tri: list[str] = field(default_factory=list)


@dataclass
class Bang:
    ten: str
    cot: list[Cot]
    chu_thich: str = ""


@dataclass
class KhoaNgoai:
    bang: str
    cot: str
    toi_bang: str
    toi_cot: str


@dataclass
class CauTruc:
    bang: list[Bang]
    khoa_ngoai: list[KhoaNgoai]
    loai_nguon: str
    cau_bo_qua: dict[str, int] = field(default_factory=dict)


# ---------- văn bản cấu trúc ----------

def _mot_dong(s: str) -> str:
    """Bỏ xuống dòng và ký tự điều khiển, gộp khoảng trắng."""
    s = "".join(" " if unicodedata.category(ch)[0] == "C" else ch for ch in str(s or ""))
    return " ".join(s.split())


def _ten(s: str) -> str:
    return _mot_dong(s)[:MAX_TEN]


def _chu_thich(s: str) -> str:
    return _mot_dong(s)[:MAX_CHU_THICH]


def van_ban(ct: CauTruc) -> str:
    """Mỗi phần tử một dòng: các bảng (mỗi bảng rồi các cột của nó), cuối cùng các khoá ngoại."""
    dong = []
    for b in ct.bang:
        d = f"BẢNG {_ten(b.ten)} (bảng, {len(b.cot)} cột)"
        if _chu_thich(b.chu_thich):
            d += f" — {_chu_thich(b.chu_thich)}"
        dong.append(d)
        for c in b.cot:
            d = f"CỘT {_ten(b.ten)}.{_ten(c.ten)}: {_ten(c.kieu) or 'chưa rõ'}"
            if c.khoa_chinh:
                d += ", khoá chính"
            elif not c.cho_rong:
                d += ", không rỗng"
            if c.gia_tri:
                # Chỉ cột có giá trị cho phép mới thêm phần này, để văn bản của schema không có CHECK IN giữ nguyên
                # từng byte (đổi văn bản là đổi mã băm, làm mọi mục trích nó thành "tài liệu đổi").
                gt = [_ten(x) for x in c.gia_tri[:MAX_GIA_TRI]]
                d += ", giá trị: " + " | ".join(gt)
                if len(c.gia_tri) > MAX_GIA_TRI:
                    d += f" | …(+{len(c.gia_tri) - MAX_GIA_TRI})"
            if _chu_thich(c.chu_thich):
                d += f" — {_chu_thich(c.chu_thich)}"
            dong.append(d)
    for k in ct.khoa_ngoai:
        dong.append(f"KHOÁ NGOẠI {_ten(k.bang)}.{_ten(k.cot)} -> {_ten(k.toi_bang)}.{_ten(k.toi_cot)}")
    return "\n".join(dong)


# ---------- chống dòng dữ liệu đội lốt tên ----------

_GIONG_SO = re.compile(r"^[\d\s+\-./,:()]+$")
_DAY_SO_DAI = re.compile(r"\d{8,}")


def _giong_gia_tri(ten: str) -> bool:
    """Ô trông như một giá trị số (năm, ngày, mã số)."""
    return bool(_GIONG_SO.match(ten) and any(ch.isdigit() for ch in ten))


def _tieu_de_giong_du_lieu(cac_ten: list[str]) -> bool:
    """Dòng tiêu đề (hay các khoá gốc của bản ghi JSON) trông như một dòng dữ liệu.

    Có ô chứa `@` (email), có ô là dãy từ 8 chữ số trở lên (điện thoại, CMND, mã khách, bỏ qua dấu cách/chấm/gạch),
    hoặc từ một nửa số ô trở lên trông như giá trị số. Vài cột kiểu `2024`, `01/2026` vẫn được nhận."""
    cac_ten = [t for t in cac_ten if t]
    if not cac_ten:
        return False
    if any("@" in t or _DAY_SO_DAI.search(re.sub(r"[\s.\-+()/]", "", t)) for t in cac_ten):
        return True
    return 2 * sum(_giong_gia_tri(t) for t in cac_ten) >= len(cac_ten)


def _ten_bang_tu_file(ten_file: str) -> str:
    return _ten(Path(ten_file or "").stem) or "bang"


def _giai_ma(du_lieu: bytes, cac_ma: tuple[str, ...]) -> str:
    for ma in cac_ma:
        try:
            return du_lieu.decode(ma)
        except UnicodeDecodeError:
            continue
    return du_lieu.decode("latin-1")


# ---------- CSV ----------

def _dong_dau(luong: BinaryIO) -> bytes:
    """Đọc từng byte tới `\\r` hoặc `\\n` đầu tiên nằm ngoài ngoặc kép (không đọc quá nó), tối đa 65536 byte.

    Không dùng `readline`: tệp chỉ dùng `\\r` (Excel/Mac cũ) sẽ khiến readline đọc cả các dòng dữ liệu."""
    buf = bytearray()
    trong_ngoac = False
    while len(buf) < DONG_CSV:
        b = luong.read(1)
        if not b:
            break
        if b == b'"':
            trong_ngoac = not trong_ngoac
        elif b in (b"\r", b"\n") and not trong_ngoac:
            return bytes(buf)
        buf += b
    else:
        raise ValueError("Dòng tiêu đề của tệp CSV dài quá 64 KB hoặc lệch ngoặc kép.")
    if trong_ngoac:
        raise ValueError("Dòng tiêu đề của tệp CSV lệch ngoặc kép.")
    return bytes(buf)


def doc_csv(ten_file: str, luong: BinaryIO) -> CauTruc:
    """Chỉ đọc dòng tiêu đề (tối đa 65536 byte, dừng ngay ở dấu xuống dòng); phần còn lại không bao giờ được đọc."""
    dong = _giai_ma(_dong_dau(luong), ("utf-8-sig", "cp1258", "latin-1"))
    if not dong.strip():
        raise ValueError("Tệp CSV không có dòng tiêu đề.")
    try:
        phan_cach = csv.Sniffer().sniff(dong, delimiters=",;\t|").delimiter
    except csv.Error:
        phan_cach = ","
    try:
        o = next(csv.reader([dong], delimiter=phan_cach, strict=True), [])
    except csv.Error:
        raise ValueError("Dòng tiêu đề của tệp CSV không đọc được (ngoặc kép lạ).") from None
    ten_cot = [_ten(x) for x in o]
    if _tieu_de_giong_du_lieu(ten_cot):
        raise ValueError("Dòng đầu của tệp CSV trông như dữ liệu, không phải tiêu đề cột. Cần tệp có dòng tiêu đề.")
    cot, da_co = [], set()
    for t in ten_cot:
        if t and t not in da_co:
            da_co.add(t)
            cot.append(Cot(t, "chưa rõ", True, False))
    if not cot:
        raise ValueError("Tệp CSV không có tên cột nào.")
    return CauTruc([Bang(_ten_bang_tu_file(ten_file), cot)], [], "csv")


# ---------- JSON ----------

def _kieu_json(v) -> str:
    if v is None:
        return "chưa rõ"
    if isinstance(v, bool):
        return "đúng/sai"
    if isinstance(v, (int, float)):
        return "số"
    if isinstance(v, str):
        return "chuỗi"
    if isinstance(v, dict):
        return "đối tượng"
    return "danh sách"


def _cot_json(obj: dict, tien_to: str, tang: int, ra: dict[str, Cot]) -> None:
    for k, v in obj.items():
        k = _ten(k)
        if not k:
            continue
        ten = f"{tien_to}{k}"
        if isinstance(v, dict) and v and tang < 3:
            _cot_json(v, f"{ten}.", tang + 1, ra)
        elif ten not in ra:
            ra[ten] = Cot(ten, _kieu_json(v), True, False)


def doc_json(ten_file: str, du_lieu: bytes) -> CauTruc:
    """Chỉ giữ tên khoá và kiểu của bản ghi đầu, lồng tối đa 3 tầng; mọi giá trị bị bỏ."""
    if len(du_lieu) > MAX_JSON:
        raise ValueError(LOI_JSON_LON)
    try:
        goc = json.loads(_giai_ma(du_lieu, ("utf-8-sig",)))
    except (ValueError, RecursionError):
        raise ValueError("Tệp JSON không đọc được.") from None
    mau = goc[0] if isinstance(goc, list) and goc else goc
    del goc
    if not isinstance(mau, dict):
        raise ValueError("Tệp JSON cần là một bản ghi (object) hoặc danh sách bản ghi.")
    # Chỉ kiểm khoá gốc: khoá lồng kiểu {"doanh_thu": {"2024": ...}} là bình thường (giá trị vẫn bị bỏ).
    if _tieu_de_giong_du_lieu([_ten(k) for k in mau]):
        raise ValueError("Bản ghi mẫu có khoá trông như dữ liệu (số, email), không phải tên trường.")
    cot: dict[str, Cot] = {}
    _cot_json(mau, "", 1, cot)
    del mau
    if not cot:
        raise ValueError("Bản ghi mẫu không có trường nào.")
    return CauTruc([Bang(_ten_bang_tu_file(ten_file), list(cot.values()))], [], "json")


# ---------- SQL ----------
# Bộ tách theo từ khoá, không chạy SQL. Mỗi token là (loại, giá trị):
# "w" từ trần, "q" tên trong ngoặc `x` hoặc "x", "b" tên trong ngoặc vuông [x] (cũng là mảng Postgres `text[]`),
# "s" chuỗi '...', "n" số, "p" dấu.

# Ký tự có thể đứng ngay sau dấu nháy đóng chuỗi.
_SAU_DONG_CHUOI = set(" \t\r\n,);(.=+|]*/-<>!")


def _la_thoat(text: str, j: int, nhay: str, gach_cheo: bool) -> bool:
    """text[j] là `\\`. Có phải ký tự thoát không?

    Kiểu MySQL (`gach_cheo`): luôn là thoát. Kiểu khác (SQL Server, Postgres): chỉ `\\'` (hay `\\"`) mà sau dấu nháy
    không phải chỗ kết thúc chuỗi mới là thoát, nên `'O\\'Brien'` vẫn đúng, còn `'C:\\'` vẫn kết thúc chuỗi."""
    if j + 1 >= len(text):
        return False
    if gach_cheo:
        return True
    if text[j + 1] != nhay:
        return False
    sau = text[j + 2:j + 3]
    return sau != "" and sau not in _SAU_DONG_CHUOI


def _doc_chuoi(text: str, i: int, nhay: str, gach_cheo: bool, dong: str | None = None) -> tuple[str, int]:
    """text[i] là dấu mở. Trả nội dung và vị trí sau dấu đóng. Dấu đóng lặp đôi là một ký tự."""
    dong = dong or nhay
    n, j, buf = len(text), i + 1, []
    while j < n:
        c = text[j]
        if c == "\\" and dong != "]" and _la_thoat(text, j, dong, gach_cheo):
            buf.append(text[j + 1])
            j += 2
            continue
        if c == dong:
            if text.startswith(dong, j + 1):
                buf.append(dong)
                j += 2
                continue
            break
        buf.append(c)
        j += 1
    return "".join(buf), j + 1


def _tach_token(text: str, gach_cheo: bool):
    """Sinh ra từng câu lệnh (danh sách token). Tách ở `;` và dòng `GO`; bỏ chú thích; bỏ dữ liệu COPY ... FROM stdin."""
    i, n = 0, len(text)
    cau: list[tuple[str, str]] = []
    dau_dong = True  # chỉ có khoảng trắng từ đầu dòng tới đây
    while i < n:
        ch = text[i]
        if ch == "\n":
            dau_dong = True
            i += 1
            continue
        if ch.isspace():
            i += 1
            continue
        if text.startswith("--", i):
            j = text.find("\n", i)
            i = n if j < 0 else j
            continue
        if text.startswith("/*", i):
            j = text.find("*/", i + 2)
            i = n if j < 0 else j + 2
            continue
        bat_dau_dong, dau_dong = dau_dong, False
        if ch == ";":
            if cau:
                yield cau
                i = _bo_copy_stdin(text, i + 1, cau)
            else:
                i += 1
            cau = []
            continue
        if ch == "'" or (ch in "NnEe" and text.startswith("'", i + 1)
                         and not (i and (text[i - 1].isalnum() or text[i - 1] == "_"))):
            thoat = gach_cheo or ch in "Ee"
            if ch != "'":
                i += 1
            gia_tri, i = _doc_chuoi(text, i, "'", thoat)
            cau.append(("s", gia_tri))
            continue
        if ch in "[`\"":
            gia_tri, i = _doc_chuoi(text, i, ch, gach_cheo, "]" if ch == "[" else ch)
            cau.append(("b" if ch == "[" else "q", gia_tri))
            continue
        if ch == "$":
            m = re.match(r"\$([A-Za-z_]\w*)?\$", text[i:i + 70])
            if m:
                j = text.find(m.group(0), i + len(m.group(0)))
                cau.append(("s", ""))  # thân hàm, không giữ
                i = n if j < 0 else j + len(m.group(0))
                continue
        if ch.isalpha() or ch in "_@#":
            j = i + 1
            while j < n and (text[j].isalnum() or text[j] in "_@#$"):
                j += 1
            tu = text[i:j]
            if bat_dau_dong and tu.upper() == "GO" and re.match(r"[ \t]*(\d+[ \t]*)?(\r?\n|$)", text[j:j + 20]):
                if cau:
                    yield cau
                cau = []
                j = text.find("\n", j)
                i = n if j < 0 else j
                continue
            cau.append(("w", tu))
            i = j
            continue
        if ch.isdigit():
            j = i + 1
            while j < n and (text[j].isalnum() or text[j] == "."):
                j += 1
            cau.append(("n", text[i:j]))
            i = j
            continue
        cau.append(("p", ch))
        i += 1
    if cau:
        yield cau


def _bo_copy_stdin(text: str, i: int, cau: list) -> int:
    """Sau `COPY ... FROM stdin;` của pg_dump là các dòng dữ liệu tới dòng `\\.`: nhảy qua, không tách token."""
    tu = [v.upper() for k, v in cau if k == "w"]
    if not (tu and tu[0] == "COPY" and "STDIN" in tu):
        return i
    m = re.compile(r"^\\\.[ \t]*\r?$", re.MULTILINE).search(text, i)
    return len(text) if not m else m.end()


MO = ("p", "(")
DONG = ("p", ")")


def _la(t, *tu: str) -> bool:
    return t is not None and t[0] == "w" and t[1].upper() in tu


def _ten_token(t) -> bool:
    return t is not None and t[0] in ("w", "q", "b")


def _o(tk: list, i: int):
    return tk[i] if 0 <= i < len(tk) else None


def _doc_ten(tk: list, i: int) -> tuple[list[str], int]:
    """Tên có thể kèm schema (`dbo.x`, `[dbo].[x]`, `public.x`): trả các phần, phần cuối là tên."""
    phan: list[str] = []
    while i < len(tk) and _ten_token(tk[i]):
        phan.append(_ten(tk[i][1]))
        if _o(tk, i + 1) == ("p", ".") and _ten_token(_o(tk, i + 2)):
            i += 2
            continue
        i += 1
        break
    return [p for p in phan if p], i


def _ngoac(tk: list, i: int) -> tuple[list, int]:
    """tk[i] là '(': trả các token bên trong (cân ngoặc) và vị trí sau ')'."""
    sau, j = 0, i
    while j < len(tk):
        if tk[j] == MO:
            sau += 1
        elif tk[j] == DONG:
            sau -= 1
            if sau == 0:
                return tk[i + 1:j], j + 1
        j += 1
    return tk[i + 1:], len(tk)


def _tach_phay(tk: list) -> list[list]:
    phan, cur, sau = [], [], 0
    for t in tk:
        if t == MO:
            sau += 1
        elif t == DONG:
            sau -= 1
        if t == ("p", ",") and sau == 0:
            phan.append(cur)
            cur = []
        else:
            cur.append(t)
    if cur:
        phan.append(cur)
    return phan


def _toi_ngoac(tk: list, m: int) -> int:
    """Bỏ qua tối đa 3 tên/từ (tên ràng buộc, CLUSTERED, ...) nếu ngay sau đó là '('; không thì giữ nguyên m."""
    k = m
    while k < len(tk) and k - m < 3 and _ten_token(tk[k]):
        k += 1
    return k if _o(tk, k) == MO else m


def _danh_sach_cot(tk: list, i: int) -> tuple[list[str], int]:
    """`(a [ASC], b)` -> ["a", "b"]."""
    if _o(tk, i) != MO:
        return [], i
    trong, j = _ngoac(tk, i)
    return [_ten(p[0][1]) for p in _tach_phay(trong) if p and _ten_token(p[0])], j


# Khoá ngoại chờ giải: (phần tên bảng nguồn, các cột, phần tên bảng đích, các cột đích hoặc None = khoá chính đích).
KhoaNgoaiCho = tuple[list[str], list[str], list[str], list[str] | None]


def _tham_chieu(tk: list, j: int, nguon: list[str], cot: list[str]) -> tuple[list[KhoaNgoaiCho], int]:
    """tk[j] là REFERENCES: `REFERENCES t [(b)]`. Không ghi cột thì trỏ khoá chính của t (giải sau)."""
    dich, j = _doc_ten(tk, j + 1)
    toi_cot, j = _danh_sach_cot(tk, j)
    if not dich or not cot or (toi_cot and len(toi_cot) != len(cot)):
        return [], j
    return [(nguon, cot, dich, toi_cot or None)], j


def _khoa_ngoai(tk: list, i: int, nguon: list[str]) -> tuple[list[KhoaNgoaiCho], int]:
    """tk[i] là FOREIGN: `FOREIGN KEY [tên_chỉ_mục] (a) REFERENCES t [(b)]`."""
    if not _la(_o(tk, i + 1), "KEY"):
        return [], i + 1
    cot, j = _danh_sach_cot(tk, _toi_ngoac(tk, i + 2))
    if not cot or not _la(_o(tk, j), "REFERENCES"):
        return [], max(j, i + 2)
    return _tham_chieu(tk, j, nguon, cot)


def _khoa_chinh(tk: list, i: int) -> tuple[list[str], int]:
    """tk[i] là PRIMARY (tk[i+1] là KEY): `PRIMARY KEY [CLUSTERED|tên] (a, b)`."""
    ds, j = _danh_sach_cot(tk, _toi_ngoac(tk, i + 2))
    return ds, (j if ds else i + 2)


_DUNG_KIEU = {
    "NOT", "NULL", "PRIMARY", "DEFAULT", "CONSTRAINT", "REFERENCES", "IDENTITY", "UNIQUE", "CHECK", "COLLATE",
    "AUTO_INCREMENT", "AUTOINCREMENT", "COMMENT", "GENERATED", "AS", "ON", "CHARACTER", "CHARSET", "ROWGUIDCOL",
    "SPARSE", "FILESTREAM", "MASKED", "KEY", "ENCRYPTED", "STORAGE", "COLUMN_FORMAT",
}
_DUNG_DAU = {"NOT", "NULL", "PRIMARY", "DEFAULT", "CONSTRAINT", "REFERENCES", "UNIQUE", "CHECK", "AS", "GENERATED",
             "COLLATE", "COMMENT", "IDENTITY", "AUTO_INCREMENT", "AUTOINCREMENT"}
# Kiểu hay gặp: `key varchar(10)` là cột, không phải chỉ mục MySQL `KEY tên (cột)`.
_KIEU_PHO_BIEN = {
    "CHAR", "VARCHAR", "NCHAR", "NVARCHAR", "VARCHAR2", "NVARCHAR2", "BINARY", "VARBINARY", "DECIMAL", "NUMERIC",
    "NUMBER", "FLOAT", "DOUBLE", "REAL", "INT", "INTEGER", "BIGINT", "SMALLINT", "TINYINT", "MEDIUMINT", "BIT", "TIME",
    "TIMESTAMP", "DATETIME", "DATETIME2", "DATETIMEOFFSET", "CHARACTER", "ENUM", "SET", "TEXT", "BLOB", "RAW", "MONEY",
    "DATE", "BOOLEAN", "BOOL", "SERIAL", "UUID", "JSON", "XML", "INTERVAL", "YEAR",
}


def _la_rang_buoc(phan: list) -> bool:
    """Một mục trong CREATE TABLE là ràng buộc bảng (không phải cột) khi khớp ngữ pháp ràng buộc.

    Cột tên trần trùng từ khoá (`period int`, `key varchar(10)`, `check bit`, `index int`) vẫn là cột."""
    if not phan or phan[0][0] != "w":
        return False
    d, t1, t2 = phan[0][1].upper(), _o(phan, 1), _o(phan, 2)
    if d == "CONSTRAINT":
        return _ten_token(t1) and _la(t2, "PRIMARY", "FOREIGN", "UNIQUE", "CHECK", "EXCLUDE", "DEFAULT")
    if d in ("PRIMARY", "FOREIGN"):
        return _la(t1, "KEY")
    if d == "UNIQUE":
        return t1 == MO or _la(t1, "KEY", "INDEX", "CLUSTERED", "NONCLUSTERED", "NULLS")
    if d == "CHECK":
        return t1 == MO
    if d in ("FULLTEXT", "SPATIAL"):
        return t1 == MO or _la(t1, "KEY", "INDEX") or (_ten_token(t1) and t2 == MO)
    if d in ("KEY", "INDEX"):
        return t1 == MO or (_ten_token(t1) and t2 == MO and not (t1[0] == "w" and t1[1].upper() in _KIEU_PHO_BIEN))
    if d == "EXCLUDE":
        return t1 == MO or _la(t1, "USING")
    if d == "PERIOD":
        return _la(t1, "FOR")
    return False


def _gia_tri_check(trong: list) -> tuple[str, list[str]] | None:
    """Bên trong `CHECK ( ... )`: chỉ nhận đúng dạng `cot IN ('a', 'b', ...)` (có thể bọc thêm ngoặc). Dạng khác
    (`> 0`, `OR ... IS NULL`, biểu thức Postgres `= ANY (ARRAY[...])`) trả None: không đoán."""
    while len(trong) >= 2 and trong[0] == MO and _ngoac(trong, 0)[1] == len(trong):
        trong = trong[1:-1]
    if len(trong) < 4 or not _ten_token(trong[0]) or not _la(trong[1], "IN") or trong[2] != MO:
        return None
    ds, j = _ngoac(trong, 2)
    if j != len(trong) or not ds:
        return None
    gt = [t[1] for t in ds[0::2]]
    if any(t[0] != "s" for t in ds[0::2]) or any(t != ("p", ",") for t in ds[1::2]):
        return None
    return _ten(trong[0][1]), gt


def _doc_cot(tk: list, nguon: list[str], khoa_ngoai: list) -> Cot | None:
    ten = _ten(tk[0][1])
    i, kieu = 1, ""
    gia_tri: list[str] = []
    while i < len(tk):
        t = tk[i]
        if t == MO:
            trong, i = _ngoac(tk, i)
            if kieu.upper() == "ENUM" and trong and all(x[0] == "s" for x in trong[0::2]) \
                    and all(x == ("p", ",") for x in trong[1::2]):
                gia_tri = [x[1] for x in trong[0::2]]
            # Chỉ giữ số và từ (varchar(50), decimal(18, 2), nvarchar(max)); enum('a','b') bỏ phần trong ngoặc.
            if trong and all(x[0] in ("n", "w") or x == ("p", ",") for x in trong):
                kieu += "(" + ",".join(x[1] for x in trong if x[0] != "p") + ")"
            continue
        if kieu and t == ("p", ".") and _ten_token(_o(tk, i + 1)):
            kieu += "." + tk[i + 1][1]  # kiểu có schema: public.trang_thai, [dbo].[TienTe]
            i += 2
            continue
        if kieu and t[0] == "b" and (t[1] == "" or t[1].isdigit()):
            kieu += f"[{t[1]}]"  # mảng Postgres: text[], int[3]
            i += 1
            continue
        dung = _DUNG_DAU if not kieu else _DUNG_KIEU  # từ đầu tiên luôn là kiểu, trừ khi cột không khai kiểu
        if t[0] in ("q", "b") or (t[0] == "w" and t[1].upper() not in dung):
            kieu = f"{kieu} {t[1]}" if kieu else t[1]
            i += 1
            continue
        break
    cho_rong, khoa_chinh, chu_thich = True, False, ""
    while i < len(tk):
        t = tk[i]
        if _la(t, "NOT") and _la(_o(tk, i + 1), "NULL"):
            cho_rong = False
            i += 2
        elif _la(t, "PRIMARY") and _la(_o(tk, i + 1), "KEY"):
            khoa_chinh, cho_rong = True, False
            i += 2
        elif _la(t, "REFERENCES"):
            kn, i = _tham_chieu(tk, i, nguon, [ten])
            khoa_ngoai.extend(kn)
        elif _la(t, "COMMENT") and _o(tk, i + 1) is not None and tk[i + 1][0] == "s":
            chu_thich = _chu_thich(tk[i + 1][1])
            i += 2
        elif _la(t, "CHECK") and _o(tk, i + 1) == MO:
            trong, i = _ngoac(tk, i + 1)
            g = _gia_tri_check(trong)
            if g and g[0].lower() == ten.lower():
                gia_tri = g[1]
        elif t == MO:
            _, i = _ngoac(tk, i)
        else:
            i += 1
    if not ten:
        return None
    return Cot(ten, _ten(kieu) or "chưa rõ", cho_rong, khoa_chinh, chu_thich, gia_tri)


def _khoa_bang(phan: list[str]) -> tuple[str, str]:
    return ((phan[-2] if len(phan) >= 2 else "").lower(), phan[-1].lower())


def _create_table(tk: list, i: int, kq: dict) -> bool:
    """tk[i] là TABLE. Ghi bảng (và khoá ngoại khai trong bảng) vào kq. Trả False nếu không hiểu."""
    i += 1
    if _la(_o(tk, i), "IF"):
        i += 3  # IF NOT EXISTS
    ten, i = _doc_ten(tk, i)
    if not ten or _o(tk, i) != MO:
        return False
    trong, j = _ngoac(tk, i)
    cot: list[Cot] = []
    khoa_ngoai: list[KhoaNgoaiCho] = []
    khoa: set[str] = set()
    check: dict[str, list[str]] = {}
    for phan in _tach_phay(trong):
        if not phan:
            continue
        if _la_rang_buoc(phan):
            k = 2 if _la(phan[0], "CONSTRAINT") else 0
            while k < len(phan):
                if _la(phan[k], "PRIMARY") and _la(_o(phan, k + 1), "KEY"):
                    ds, k = _khoa_chinh(phan, k)
                    khoa.update(x.lower() for x in ds)
                elif _la(phan[k], "FOREIGN"):
                    kn, k = _khoa_ngoai(phan, k, ten)
                    khoa_ngoai.extend(kn)
                elif _la(phan[k], "CHECK") and _o(phan, k + 1) == MO:
                    trong_ck, k = _ngoac(phan, k + 1)
                    g = _gia_tri_check(trong_ck)
                    if g:
                        check[g[0].lower()] = g[1]
                else:
                    k += 1
            continue
        if _ten_token(phan[0]):
            c = _doc_cot(phan, ten, khoa_ngoai)
            if c and all(c.ten.lower() != x.ten.lower() for x in cot):
                cot.append(c)
    for c in cot:
        if c.ten.lower() in khoa:
            c.khoa_chinh, c.cho_rong = True, False
        if c.ten.lower() in check:
            c.gia_tri = check[c.ten.lower()]
    chu_thich = ""
    sau = tk[j:]
    for m, t in enumerate(sau):
        if _la(t, "COMMENT"):
            k = m + 1 + (1 if _o(sau, m + 1) == ("p", "=") else 0)
            if k < len(sau) and sau[k][0] == "s":
                chu_thich = _chu_thich(sau[k][1])
    if not cot:
        return False
    khoa_bang = _khoa_bang(ten)
    kq["bang"].pop(khoa_bang, None)  # tạo lại cùng tên: bản sau thay bản trước
    kq["bang"][khoa_bang] = Bang(ten[-1], cot, chu_thich)
    kq["schema"][khoa_bang] = ten[-2] if len(ten) >= 2 else ""
    kq["khoa_ngoai"].extend(khoa_ngoai)
    return True


def _alter_table(tk: list, i: int, kq: dict) -> bool:
    """tk[i] là TABLE. Hiểu `ADD [CONSTRAINT x] FOREIGN KEY ...` và `ADD [CONSTRAINT x] PRIMARY KEY (...)`."""
    i += 1
    while _la(_o(tk, i), "ONLY", "IF", "EXISTS"):
        i += 1
    ten, i = _doc_ten(tk, i)
    if not ten:
        return False
    hieu = False
    while i < len(tk):
        if _la(tk[i], "FOREIGN"):
            kn, i = _khoa_ngoai(tk, i, ten)
            if kn:
                kq["khoa_ngoai"].extend(kn)
                hieu = True
        elif _la(tk[i], "PRIMARY") and _la(_o(tk, i + 1), "KEY"):
            ds, i = _khoa_chinh(tk, i)
            if ds:
                kq["khoa_chinh"].append((ten, ds))
                hieu = True
        else:
            i += 1
    return hieu


def _comment_on(tk: list, kq: dict) -> bool:
    """`COMMENT ON TABLE [s.]t IS '...'` hoặc `COMMENT ON COLUMN [s.]t.c IS '...'`."""
    if len(tk) < 5 or not _la(tk[2], "TABLE", "COLUMN"):
        return False
    phan, i = _doc_ten(tk, 3)
    if not (phan and _la(_o(tk, i), "IS") and _o(tk, i + 1) is not None and tk[i + 1][0] == "s"):
        return False
    if _la(tk[2], "TABLE"):
        kq["chu_thich"].append((phan, None, tk[i + 1][1]))
    elif len(phan) >= 2:
        kq["chu_thich"].append((phan[:-1], phan[-1], tk[i + 1][1]))
    else:
        return False
    return True


_THAM_SO_MO_TA = ("@name", "@value", "@level0type", "@level0name", "@level1type", "@level1name", "@level2type",
                  "@level2name")


def _mo_ta_sql_server(tk: list, kq: dict) -> bool:
    """`EXEC sys.sp_addextendedproperty @name=N'MS_Description', @value=N'...', ... TABLE ..., COLUMN ...`."""
    tu = [v.lower() for k, v in tk if k == "w"]
    if "sp_addextendedproperty" not in tu:
        return False
    ts: dict[str, str] = {}
    vi_tri = 0
    i = 0
    while i < len(tk):
        t = tk[i]
        if t[0] == "w" and t[1].startswith("@") and _o(tk, i + 1) == ("p", "=") and _o(tk, i + 2) is not None \
                and tk[i + 2][0] == "s":
            ts[t[1].lower()] = tk[i + 2][1]
            i += 3
            continue
        if t[0] == "s" and vi_tri < len(_THAM_SO_MO_TA):
            ts.setdefault(_THAM_SO_MO_TA[vi_tri], t[1])
            vi_tri += 1
        i += 1
    if ts.get("@name", "").lower() != "ms_description" or ts.get("@level1type", "").upper() != "TABLE":
        return False
    bang = _ten(ts.get("@level1name", ""))
    cot = _ten(ts["@level2name"]) if ts.get("@level2type", "").upper() == "COLUMN" and ts.get("@level2name") else None
    if not bang:
        return False
    schema = _ten(ts.get("@level0name", "")) if ts.get("@level0type", "").upper() == "SCHEMA" else ""
    kq["chu_thich"].append(([schema, bang] if schema else [bang], cot, ts.get("@value", "")))
    return True


# Từ đầu câu được phép làm khoá trong cau_bo_qua. Từ khác (có thể là dữ liệu) thành "KHÁC".
_TU_DAU = {
    "SELECT", "INSERT", "UPDATE", "DELETE", "MERGE", "UPSERT", "REPLACE", "SET", "USE", "PRINT", "EXEC", "EXECUTE",
    "DECLARE", "BEGIN", "END", "COMMIT", "ROLLBACK", "SAVEPOINT", "GRANT", "REVOKE", "DENY", "IF", "WHILE", "RETURN",
    "TRUNCATE", "CREATE", "ALTER", "DROP", "COMMENT", "WITH", "PRAGMA", "LOCK", "UNLOCK", "START", "COPY", "VACUUM",
    "ANALYZE", "DBCC", "BULK", "OPEN", "CLOSE", "FETCH", "DEALLOCATE", "RAISERROR", "THROW", "CALL", "DO", "SHOW",
    "EXPLAIN", "RENAME", "REINDEX", "CLUSTER", "REFRESH", "SECURITY", "LOAD", "OPTIMIZE", "FLUSH", "RESET",
}
_DOI_TUONG = {
    "TABLE", "INDEX", "VIEW", "PROCEDURE", "PROC", "FUNCTION", "TRIGGER", "SCHEMA", "DATABASE", "SEQUENCE", "TYPE",
    "USER", "ROLE", "LOGIN", "SYNONYM", "EXTENSION", "DOMAIN", "MATERIALIZED", "EVENT", "STATISTICS", "AGGREGATE",
    "POLICY", "PUBLICATION", "SUBSCRIPTION", "SERVER", "COLLATION", "OPERATOR", "RULE", "TABLESPACE", "DEFAULT",
}
_BO_NGHIA = {"UNIQUE", "CLUSTERED", "NONCLUSTERED", "OR", "REPLACE", "ALTER", "TEMPORARY", "TEMP", "GLOBAL", "LOCAL",
             "UNLOGGED", "COLUMNSTORE", "FULLTEXT", "SPATIAL", "XML", "DEFINER", "ALGORITHM", "SQL", "SECURITY",
             "CONCURRENTLY", "ONLINE", "OFFLINE", "IGNORE", "VIRTUAL", "RECURSIVE", "PRIMARY", "BITMAP"}


def _loai_cau(tk: list) -> str:
    """Khoá đếm cho câu không hiểu: chỉ từ khoá SQL có trong danh sách, không bao giờ là chữ của câu."""
    if not tk or tk[0][0] != "w" or tk[0][1].upper() not in _TU_DAU:
        return "KHÁC"
    dau = tk[0][1].upper()
    if dau == "EXECUTE":
        dau = "EXEC"
    if dau not in ("CREATE", "ALTER", "DROP"):
        return dau
    for t in tk[1:6]:
        if t[0] != "w":
            break
        tu = t[1].upper()
        if tu in _DOI_TUONG:
            return f"{dau} {tu}"
        if tu not in _BO_NGHIA:
            break
    return dau


def _tim_table(tk: list) -> int | None:
    """`CREATE [modifiers] TABLE`: vị trí của TABLE, hoặc None."""
    for i, t in enumerate(tk[1:5], 1):
        if _la(t, "TABLE"):
            return i
        if not (t[0] == "w" and t[1].upper() in ("TEMPORARY", "TEMP", "GLOBAL", "LOCAL", "UNLOGGED", "OR",
                                                     "REPLACE", "VIRTUAL")):
            return None
    return None


def _giai_ma_sql(du_lieu: bytes) -> str:
    if du_lieu.startswith((b"\xff\xfe", b"\xfe\xff")):
        return du_lieu.decode("utf-16", errors="replace")
    return _giai_ma(du_lieu, ("utf-8-sig", "cp1258", "latin-1"))


def doc_sql(ten_file: str, du_lieu: bytes) -> CauTruc:
    """Đọc `CREATE TABLE`, khoá ngoại, khoá chính trong `ALTER TABLE`, `COMMENT ON`, `MS_Description`.

    Không chạy SQL. Câu khác chỉ được đếm theo loại; nội dung (có thể là dữ liệu khách) không được giữ."""
    if len(du_lieu) > MAX_SQL:
        raise ValueError("Tệp SQL lớn hơn 5 MB. Chỉ cần phần cấu trúc (CREATE TABLE), không cần dữ liệu.")
    text = _giai_ma_sql(du_lieu)
    # Kiểu thoát bằng gạch chéo (MySQL): có backtick, ENGINE=, hoặc có `\'`/`\"` dính liền chữ/số (O\'Brien) mà
    # kiểu SQL Server/Postgres không bao giờ viết. Không thì chỉ thoát `\'` khi sau nó không phải chỗ kết thúc chuỗi.
    gach_cheo = ("`" in text or bool(re.search(r"\bENGINE\s*=", text, re.IGNORECASE))
                 or bool(re.search(r"\\['\"][^\W_]", text)))
    kq: dict = {"bang": {}, "schema": {}, "khoa_ngoai": [], "khoa_chinh": [], "chu_thich": []}
    bo_qua: dict[str, int] = {}
    for tk in _tach_token(text, gach_cheo):
        hieu = False
        if _la(tk[0], "CREATE"):
            i = _tim_table(tk)
            hieu = i is not None and _create_table(tk, i, kq)
        elif _la(tk[0], "ALTER") and _la(_o(tk, 1), "TABLE"):
            hieu = _alter_table(tk, 1, kq)
        elif _la(tk[0], "COMMENT") and _la(_o(tk, 1), "ON"):
            hieu = _comment_on(tk, kq)
        elif _la(tk[0], "EXEC", "EXECUTE"):
            hieu = _mo_ta_sql_server(tk, kq)
        if not hieu:
            loai = _loai_cau(tk)
            bo_qua[loai] = bo_qua.get(loai, 0) + 1
    bang: dict[tuple[str, str], Bang] = kq["bang"]
    if not bang:
        raise ValueError("Không thấy câu CREATE TABLE nào trong tệp SQL.")

    def _tim(phan: list[str], schema_nguon: str | None = None) -> tuple[str, str] | None:
        """Tìm bảng theo tên (có thể kèm schema). Tên trần trùng ở nhiều schema: ưu tiên schema của bảng nguồn."""
        if not phan:
            return None
        khoa = _khoa_bang(phan)
        if khoa in bang:
            return khoa
        ung = [k for k in bang if k[1] == khoa[1]]
        if len(ung) == 1:
            return ung[0]
        if len(phan) == 1 and schema_nguon is not None and (schema_nguon, khoa[1]) in bang:
            return (schema_nguon, khoa[1])
        return None

    def _cot(b: Bang, ten: str) -> Cot | None:
        return next((c for c in b.cot if c.ten.lower() == ten.lower()), None)

    for phan, ds in kq["khoa_chinh"]:
        if (k := _tim(phan)) is not None:
            for ten in ds:
                if c := _cot(bang[k], ten):
                    c.khoa_chinh, c.cho_rong = True, False
    for phan, ten_cot, noi_dung in kq["chu_thich"]:
        if (k := _tim(phan)) is None:
            continue
        if ten_cot is None:
            bang[k].chu_thich = _chu_thich(noi_dung)
        elif c := _cot(bang[k], ten_cot):
            c.chu_thich = _chu_thich(noi_dung)
    # Hai bảng cùng tên ở hai schema: giữ tên kèm schema để không đè nhau.
    dem: dict[str, int] = {}
    for k in bang:
        dem[k[1]] = dem.get(k[1], 0) + 1
    for k, b in bang.items():
        if dem[k[1]] > 1 and kq["schema"][k]:
            b.ten = _ten(f"{kq['schema'][k]}.{b.ten}")
    # Chỉ giữ khoá ngoại giữa bảng, cột có thật trong tệp (không bịa phần tử cấu trúc).
    khoa_ngoai, da_co = [], set()
    for nguon, cot, dich, toi_cot in kq["khoa_ngoai"]:
        kn, kd = _tim(nguon), None
        if kn is not None:
            kd = _tim(dich, kn[0])
        if kn is None or kd is None:
            continue
        b, d = bang[kn], bang[kd]
        if toi_cot is None:
            toi_cot = [c.ten for c in d.cot if c.khoa_chinh]  # REFERENCES t: trỏ khoá chính của t
            if len(toi_cot) != len(cot):
                continue
        for a, z in zip(cot, toi_cot):
            c1, c2 = _cot(b, a), _cot(d, z)
            if c1 and c2 and (b.ten, c1.ten, d.ten, c2.ten) not in da_co:
                da_co.add((b.ten, c1.ten, d.ten, c2.ten))
                khoa_ngoai.append(KhoaNgoai(b.ten, c1.ten, d.ten, c2.ten))
    return CauTruc(list(bang.values()), khoa_ngoai, "sql", bo_qua)


# ---------- lưu như tài liệu ----------

def luu(domain: str, ten: str, ct: CauTruc, chon: list[str] | None = None) -> dict:
    """Lưu `sources/<ten>.cau-truc` + `.txt` (cùng là văn bản cấu trúc) và `.cau-truc.meta.json`. Trùng tên thì ghi đè."""
    if chon is not None:
        giu = set(chon)
        ct = replace(ct, bang=[b for b in ct.bang if b.ten in giu],
                     khoa_ngoai=[k for k in ct.khoa_ngoai if k.bang in giu and k.toi_bang in giu])
    if not ct.bang:
        raise ValueError("Chưa chọn bảng nào để lưu.")
    goc = sources.safe_name(ten)
    if goc.endswith(DUOI):
        goc = goc[: -len(DUOI)] or "cau-truc"
    name = f"{goc}{DUOI}"
    text = van_ban(ct)
    meta = {
        "loai_nguon": _ten(ct.loai_nguon),
        "so_bang": len(ct.bang),
        "so_cot": sum(len(b.cot) for b in ct.bang),
        "doc_luc": datetime.now().isoformat(timespec="seconds"),
        "cau_bo_qua": {_ten(k): int(v) for k, v in ct.cau_bo_qua.items()},
    }
    d = domain_dir(domain) / "sources"
    atomic_write(d / f"{name}.meta.json", json.dumps(meta, ensure_ascii=False, indent=2))
    atomic_write(d / name, text)
    atomic_write(d / f"{name}.txt", text)
    return sources.muc(domain, name)
