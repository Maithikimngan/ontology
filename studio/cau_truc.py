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
DUOI = ".cau-truc"
LOI_JSON_LON = "Chỉ cần một bản ghi mẫu, không tải cả bản dữ liệu."


@dataclass
class Cot:
    ten: str
    kieu: str
    cho_rong: bool
    khoa_chinh: bool
    chu_thich: str = ""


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
            if _chu_thich(c.chu_thich):
                d += f" — {_chu_thich(c.chu_thich)}"
            dong.append(d)
    for k in ct.khoa_ngoai:
        dong.append(f"KHOÁ NGOẠI {_ten(k.bang)}.{_ten(k.cot)} -> {_ten(k.toi_bang)}.{_ten(k.toi_cot)}")
    return "\n".join(dong)


# ---------- chống dòng dữ liệu đội lốt tên ----------

_GIONG_SO = re.compile(r"^[\d\s+\-./,:()]+$")


def _giong_du_lieu(ten: str) -> bool:
    """Tên trông như một giá trị (số, số điện thoại, ngày, email) thì nhiều khả năng là dòng dữ liệu, không phải tiêu đề."""
    return bool(_GIONG_SO.match(ten) and any(ch.isdigit() for ch in ten)) or "@" in ten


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

def doc_csv(ten_file: str, luong: BinaryIO) -> CauTruc:
    """Chỉ đọc dòng tiêu đề: đúng một lần `luong.readline(65536)`, phần còn lại của luồng không bao giờ được đọc."""
    dau = luong.readline(DONG_CSV)
    dong = _giai_ma(dau, ("utf-8-sig", "cp1258", "latin-1")).rstrip("\r\n")
    if not dong.strip():
        raise ValueError("Tệp CSV không có dòng tiêu đề.")
    try:
        phan_cach = csv.Sniffer().sniff(dong, delimiters=",;\t|").delimiter
    except csv.Error:
        phan_cach = ","
    o = next(csv.reader([dong], delimiter=phan_cach), [])
    ten_cot = [_ten(x) for x in o]
    if any(_giong_du_lieu(t) for t in ten_cot if t):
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


def _cot_json(obj: dict, tien_to: str, tang: int, ra: list[Cot]) -> None:
    for k, v in obj.items():
        k = _ten(k)
        if not k:
            continue
        if _giong_du_lieu(k):
            raise ValueError("Bản ghi mẫu có khoá trông như dữ liệu (số, email), không phải tên trường.")
        ten = f"{tien_to}{k}"
        if isinstance(v, dict) and v and tang < 3:
            _cot_json(v, f"{ten}.", tang + 1, ra)
        else:
            ra.append(Cot(ten, _kieu_json(v), True, False))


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
    cot: list[Cot] = []
    _cot_json(mau, "", 1, cot)
    del mau
    if not cot:
        raise ValueError("Bản ghi mẫu không có trường nào.")
    return CauTruc([Bang(_ten_bang_tu_file(ten_file), cot)], [], "json")


# ---------- SQL ----------
# Bộ tách theo từ khoá, không chạy SQL. Mỗi token là (loại, giá trị):
# "w" từ trần, "q" tên trong ngoặc ([x], `x`, "x"), "s" chuỗi '...', "n" số, "p" dấu.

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
            j, buf = i + 1, []
            while j < n:
                c = text[j]
                if thoat and c == "\\" and j + 1 < n:
                    buf.append(text[j + 1])
                    j += 2
                    continue
                if c == "'":
                    if text.startswith("'", j + 1):
                        buf.append("'")
                        j += 2
                        continue
                    break
                buf.append(c)
                j += 1
            cau.append(("s", "".join(buf)))
            i = j + 1
            continue
        if ch in "[`\"":
            dong_ngoac = {"[": "]", "`": "`", '"': '"'}[ch]
            j = i + 1
            buf = []
            while j < n:
                if text[j] == dong_ngoac:
                    if text.startswith(dong_ngoac, j + 1):
                        buf.append(dong_ngoac)
                        j += 2
                        continue
                    break
                buf.append(text[j])
                j += 1
            cau.append(("q", "".join(buf)))
            i = j + 1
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
    m = re.compile(r"^\\\.[ \t]*\r?$", re.M).search(text, i)
    return len(text) if not m else m.end()


def _la(t, *tu: str) -> bool:
    return t is not None and t[0] == "w" and t[1].upper() in tu


def _ten_token(t) -> bool:
    return t is not None and t[0] in ("w", "q")


def _doc_ten(tk: list, i: int) -> tuple[str, int]:
    """Tên có thể kèm schema (`dbo.x`, `[dbo].[x]`, `public.x`): lấy phần cuối."""
    ten = ""
    while i < len(tk) and _ten_token(tk[i]):
        ten = tk[i][1]
        if i + 2 < len(tk) and tk[i + 1] == ("p", ".") and _ten_token(tk[i + 2]):
            i += 2
            continue
        i += 1
        break
    return _ten(ten), i


def _ngoac(tk: list, i: int) -> tuple[list, int]:
    """tk[i] là '(': trả các token bên trong (cân ngoặc) và vị trí sau ')'."""
    sau, j = 0, i
    while j < len(tk):
        if tk[j] == ("p", "("):
            sau += 1
        elif tk[j] == ("p", ")"):
            sau -= 1
            if sau == 0:
                return tk[i + 1:j], j + 1
        j += 1
    return tk[i + 1:], len(tk)


def _tach_phay(tk: list) -> list[list]:
    phan, cur, sau = [], [], 0
    for t in tk:
        if t == ("p", "("):
            sau += 1
        elif t == ("p", ")"):
            sau -= 1
        if t == ("p", ",") and sau == 0:
            phan.append(cur)
            cur = []
        else:
            cur.append(t)
    if cur:
        phan.append(cur)
    return phan


def _danh_sach_cot(tk: list, i: int) -> tuple[list[str], int]:
    """`(a [ASC], b)` -> ["a", "b"]."""
    if i >= len(tk) or tk[i] != ("p", "("):
        return [], i
    trong, j = _ngoac(tk, i)
    return [_ten(p[0][1]) for p in _tach_phay(trong) if p and _ten_token(p[0])], j


def _khoa_ngoai(tk: list, i: int, bang: str) -> tuple[list[KhoaNgoai], int]:
    """tk[i] là FOREIGN: `FOREIGN KEY (a) REFERENCES t (b)`."""
    if not _la(tk[i + 1] if i + 1 < len(tk) else None, "KEY"):
        return [], i + 1
    cot, j = _danh_sach_cot(tk, i + 2)
    if not _la(tk[j] if j < len(tk) else None, "REFERENCES"):
        return [], j
    return _tham_chieu(tk, j, bang, cot)


def _tham_chieu(tk: list, j: int, bang: str, cot: list[str]) -> tuple[list[KhoaNgoai], int]:
    """tk[j] là REFERENCES: `REFERENCES t (b)`."""
    toi_bang, j = _doc_ten(tk, j + 1)
    toi_cot, j = _danh_sach_cot(tk, j)
    if not toi_bang or not cot or len(cot) != len(toi_cot):
        return [], j
    return [KhoaNgoai(bang, a, toi_bang, b) for a, b in zip(cot, toi_cot)], j


_DUNG_KIEU = {
    "NOT", "NULL", "PRIMARY", "DEFAULT", "CONSTRAINT", "REFERENCES", "IDENTITY", "UNIQUE", "CHECK", "COLLATE",
    "AUTO_INCREMENT", "AUTOINCREMENT", "COMMENT", "GENERATED", "AS", "ON", "CHARACTER", "CHARSET", "ROWGUIDCOL",
    "SPARSE", "FILESTREAM", "MASKED", "KEY", "ENCRYPTED", "STORAGE", "COLUMN_FORMAT",
}
_DUNG_DAU = {"NOT", "NULL", "PRIMARY", "DEFAULT", "CONSTRAINT", "REFERENCES", "UNIQUE", "CHECK", "AS", "GENERATED",
             "COLLATE", "COMMENT", "IDENTITY", "AUTO_INCREMENT", "AUTOINCREMENT"}
_RANG_BUOC_BANG = {"CONSTRAINT", "PRIMARY", "FOREIGN", "UNIQUE", "CHECK", "KEY", "INDEX", "FULLTEXT", "SPATIAL",
                   "EXCLUDE", "PERIOD"}


def _doc_cot(tk: list, bang: str, khoa_ngoai: list) -> Cot | None:
    ten = _ten(tk[0][1])
    i, kieu = 1, ""
    while i < len(tk):
        t = tk[i]
        if t == ("p", "("):
            trong, i = _ngoac(tk, i)
            # Chỉ giữ số và từ (varchar(50), decimal(18, 2), nvarchar(max)); enum('a','b') bỏ phần trong ngoặc.
            if trong and all(x[0] in ("n", "w") or x == ("p", ",") for x in trong):
                kieu += "(" + ",".join(x[1] for x in trong if x[0] != "p") + ")"
            continue
        dung = _DUNG_DAU if not kieu else _DUNG_KIEU  # từ đầu tiên luôn là kiểu, trừ khi cột không khai kiểu
        if t[0] == "q" or (t[0] == "w" and t[1].upper() not in dung):
            kieu = f"{kieu} {t[1]}" if kieu else t[1]
            i += 1
            continue
        break
    cho_rong, khoa_chinh, chu_thich = True, False, ""
    while i < len(tk):
        t = tk[i]
        if _la(t, "NOT") and i + 1 < len(tk) and _la(tk[i + 1], "NULL"):
            cho_rong = False
            i += 2
        elif _la(t, "PRIMARY") and i + 1 < len(tk) and _la(tk[i + 1], "KEY"):
            khoa_chinh, cho_rong = True, False
            i += 2
        elif _la(t, "REFERENCES"):
            kn, i = _tham_chieu(tk, i, bang, [ten])
            khoa_ngoai.extend(kn)
        elif _la(t, "COMMENT") and i + 1 < len(tk) and tk[i + 1][0] == "s":
            chu_thich = _chu_thich(tk[i + 1][1])
            i += 2
        elif t == ("p", "("):
            _, i = _ngoac(tk, i)
        else:
            i += 1
    if not ten:
        return None
    return Cot(ten, _ten(kieu) or "chưa rõ", cho_rong, khoa_chinh, chu_thich)


def _create_table(tk: list, i: int, kq: dict) -> bool:
    """tk[i] là TABLE. Ghi bảng (và khoá ngoại khai trong bảng) vào kq. Trả False nếu không hiểu."""
    i += 1
    if _la(tk[i] if i < len(tk) else None, "IF"):
        i += 3  # IF NOT EXISTS
    ten, i = _doc_ten(tk, i)
    if not ten or i >= len(tk) or tk[i] != ("p", "("):
        return False
    trong, j = _ngoac(tk, i)
    cot: list[Cot] = []
    khoa_ngoai: list[KhoaNgoai] = []
    khoa: list[str] = []
    for phan in _tach_phay(trong):
        if not phan:
            continue
        dau = phan[0]
        if dau[0] == "w" and dau[1].upper() in _RANG_BUOC_BANG:
            k = 0
            if _la(phan[0], "CONSTRAINT"):
                k = 2
            while k < len(phan):
                if _la(phan[k], "PRIMARY") and k + 1 < len(phan) and _la(phan[k + 1], "KEY"):
                    m = k + 2
                    while m < len(phan) and phan[m][0] == "w":
                        m += 1  # CLUSTERED, NONCLUSTERED
                    ds, k = _danh_sach_cot(phan, m)
                    khoa.extend(ds)
                elif _la(phan[k], "FOREIGN"):
                    ds, m = _danh_sach_cot(phan, k + 2) if k + 1 < len(phan) and _la(phan[k + 1], "KEY") else ([], k + 1)
                    if ds and m < len(phan) and _la(phan[m], "REFERENCES"):
                        kn, k = _tham_chieu(phan, m, ten, ds)
                        khoa_ngoai.extend(kn)
                    else:
                        k = m
                else:
                    k += 1
            continue
        if _ten_token(dau):
            c = _doc_cot(phan, ten, khoa_ngoai)
            if c and all(c.ten != x.ten for x in cot):
                cot.append(c)
    for c in cot:
        if c.ten in khoa:
            c.khoa_chinh, c.cho_rong = True, False
    chu_thich = ""
    sau = tk[j:]
    for m, t in enumerate(sau):
        if _la(t, "COMMENT"):
            k = m + 1 + (1 if m + 1 < len(sau) and sau[m + 1] == ("p", "=") else 0)
            if k < len(sau) and sau[k][0] == "s":
                chu_thich = _chu_thich(sau[k][1])
    if not cot:
        return False
    kq["bang"][ten.lower()] = Bang(ten, cot, chu_thich)
    kq["khoa_ngoai"].extend(khoa_ngoai)
    return True


def _alter_table(tk: list, i: int, kq: dict) -> bool:
    """tk[i] là TABLE. Hiểu `ADD [CONSTRAINT x] FOREIGN KEY ...` và `ADD [CONSTRAINT x] PRIMARY KEY (...)`."""
    i += 1
    while _la(tk[i] if i < len(tk) else None, "ONLY", "IF", "EXISTS"):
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
        elif _la(tk[i], "PRIMARY") and i + 1 < len(tk) and _la(tk[i + 1], "KEY"):
            m = i + 2
            while m < len(tk) and tk[m][0] == "w":
                m += 1
            ds, i = _danh_sach_cot(tk, m)
            if ds:
                kq["khoa_chinh"].append((ten, ds))
                hieu = True
        else:
            i += 1
    return hieu


def _comment_on(tk: list, kq: dict) -> bool:
    """`COMMENT ON TABLE t IS '...'` hoặc `COMMENT ON COLUMN [s.]t.c IS '...'`."""
    if len(tk) < 5 or not _la(tk[2], "TABLE", "COLUMN"):
        return False
    phan, i = [], 3
    while i < len(tk) and _ten_token(tk[i]):
        phan.append(_ten(tk[i][1]))
        if i + 1 < len(tk) and tk[i + 1] == ("p", "."):
            i += 2
            continue
        i += 1
        break
    if not (i + 1 < len(tk) and _la(tk[i], "IS") and tk[i + 1][0] == "s" and phan):
        return False
    if _la(tk[2], "TABLE"):
        kq["chu_thich"].append((phan[-1], None, tk[i + 1][1]))
    elif len(phan) >= 2:
        kq["chu_thich"].append((phan[-2], phan[-1], tk[i + 1][1]))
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
        if t[0] == "w" and t[1].startswith("@") and i + 2 < len(tk) and tk[i + 1] == ("p", "=") and tk[i + 2][0] == "s":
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
    kq["chu_thich"].append((bang, cot, ts.get("@value", "")))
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
    gach_cheo = "`" in text or bool(re.search(r"\bENGINE\s*=", text, re.I))
    kq: dict = {"bang": {}, "khoa_ngoai": [], "khoa_chinh": [], "chu_thich": []}
    bo_qua: dict[str, int] = {}
    for tk in _tach_token(text, gach_cheo):
        hieu = False
        if _la(tk[0], "CREATE"):
            i = _tim_table(tk)
            hieu = i is not None and _create_table(tk, i, kq)
        elif _la(tk[0], "ALTER") and len(tk) > 1 and _la(tk[1], "TABLE"):
            hieu = _alter_table(tk, 1, kq)
        elif _la(tk[0], "COMMENT") and len(tk) > 1 and _la(tk[1], "ON"):
            hieu = _comment_on(tk, kq)
        elif _la(tk[0], "EXEC", "EXECUTE"):
            hieu = _mo_ta_sql_server(tk, kq)
        if not hieu:
            loai = _loai_cau(tk)
            bo_qua[loai] = bo_qua.get(loai, 0) + 1
    bang: dict[str, Bang] = kq["bang"]
    if not bang:
        raise ValueError("Không thấy câu CREATE TABLE nào trong tệp SQL.")

    def _cot(b: Bang, ten: str) -> Cot | None:
        return next((c for c in b.cot if c.ten.lower() == ten.lower()), None)

    for ten_bang, ds in kq["khoa_chinh"]:
        b = bang.get(ten_bang.lower())
        for ten in ds:
            c = b and _cot(b, ten)
            if c:
                c.khoa_chinh, c.cho_rong = True, False
    for ten_bang, ten_cot, noi_dung in kq["chu_thich"]:
        b = bang.get(ten_bang.lower())
        if b and ten_cot is None:
            b.chu_thich = _chu_thich(noi_dung)
        elif b and (c := _cot(b, ten_cot)):
            c.chu_thich = _chu_thich(noi_dung)
    # Chỉ giữ khoá ngoại giữa bảng, cột có thật trong tệp (không bịa phần tử cấu trúc).
    khoa_ngoai, da_co = [], set()
    for k in kq["khoa_ngoai"]:
        b, d = bang.get(k.bang.lower()), bang.get(k.toi_bang.lower())
        c1, c2 = b and _cot(b, k.cot), d and _cot(d, k.toi_cot)
        if c1 and c2:
            kn = KhoaNgoai(b.ten, c1.ten, d.ten, c2.ten)
            if (kn.bang, kn.cot, kn.toi_bang, kn.toi_cot) not in da_co:
                da_co.add((kn.bang, kn.cot, kn.toi_bang, kn.toi_cot))
                khoa_ngoai.append(kn)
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
