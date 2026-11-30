"""Tài khoản người dùng cho chế độ server: file `<ONTO_DATA>/nguoi-dung.json`, mật khẩu băm argon2id, CLI `onto-user`.

CLI và server là hai tiến trình cùng ghi file này, nên mọi đọc-sửa-ghi giữ `fcntl.flock` trên
`<ONTO_DATA>/.nguoi-dung.lock`, và ghi qua file tạm tên riêng (fsync) rồi `os.replace`. Không bao giờ in, ghi log hay trả
về mật khẩu; băm chỉ nằm trong file.
"""
from __future__ import annotations

import argparse
import fcntl
import getpass
import json
import os
import re
import secrets
import sys
import uuid
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

from .config import data_dir

VAI_TRO = ("xem", "duyet", "quan_tri")
CAP = {"xem": 1, "duyet": 2, "quan_tri": 3}

_TEN = re.compile(r"^[a-z0-9][a-z0-9._-]{1,40}$")
MAT_KHAU_TOI_THIEU = 12
_MAT_KHAU_TOI_DA = 1024  # chặn chuỗi khổng lồ làm chậm việc băm
_TEN_HIEN_THI_TOI_DA = 100
_FILE = "nguoi-dung.json"
_KHOA_FILE = ".nguoi-dung.lock"

_ph = PasswordHasher()  # mặc định của argon2-cffi là argon2id


@dataclass
class TaiKhoan:
    ten: str
    ten_hien_thi: str
    vai_tro: str
    mat_khau_bam: str
    phien_so: int
    khoa: bool
    tao_luc: str
    doi_mat_khau_luc: str = ""

    def __repr__(self) -> str:  # không để băm lọt vào log qua repr
        return f"TaiKhoan(ten={self.ten!r}, vai_tro={self.vai_tro!r}, khoa={self.khoa!r}, phien_so={self.phien_so!r})"


def _bay_gio() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _duong_dan() -> Path:
    return data_dir() / _FILE


# --- kiểm đầu vào ---

def _kiem_ten(ten) -> str:
    if not isinstance(ten, str) or not _TEN.fullmatch(ten):
        raise ValueError("Tên đăng nhập không hợp lệ: chỉ dùng chữ thường không dấu, số, dấu chấm, gạch ngang, gạch "
                         "dưới; bắt đầu bằng chữ hoặc số; dài 2 đến 41 ký tự.")
    return ten


def _kiem_mat_khau(mat_khau) -> str:
    if not isinstance(mat_khau, str) or len(mat_khau) < MAT_KHAU_TOI_THIEU:
        raise ValueError(f"Mật khẩu phải có ít nhất {MAT_KHAU_TOI_THIEU} ký tự.")
    if len(mat_khau) > _MAT_KHAU_TOI_DA:
        raise ValueError(f"Mật khẩu dài quá {_MAT_KHAU_TOI_DA} ký tự.")
    if "\r" in mat_khau or "\n" in mat_khau:
        raise ValueError("Mật khẩu không được chứa ký tự xuống dòng.")
    return mat_khau


def _kiem_vai_tro(vai_tro) -> str:
    if not isinstance(vai_tro, str) or vai_tro not in VAI_TRO:
        raise ValueError(f"Vai trò không hợp lệ. Chọn một trong: {', '.join(VAI_TRO)}.")
    return vai_tro


def _kiem_ten_hien_thi(ten_hien_thi) -> str:
    if ten_hien_thi is None:
        ten_hien_thi = ""
    # isprintable() loại cả ký tự điều khiển C0/C1 và ký tự định dạng (ví dụ đảo chiều chữ U+202E).
    if not isinstance(ten_hien_thi, str) or not ten_hien_thi.isprintable():
        raise ValueError("Tên hiển thị không được chứa ký tự điều khiển.")
    s = ten_hien_thi.strip()
    if len(s) > _TEN_HIEN_THI_TOI_DA:
        raise ValueError(f"Tên hiển thị dài quá {_TEN_HIEN_THI_TOI_DA} ký tự.")
    return s


# --- đọc, ghi file ---

def _hong(p: Path) -> ValueError:
    return ValueError(f"File tài khoản {p} bị hỏng hoặc không đúng định dạng. Hãy khôi phục từ bản sao lưu; "
                      "Studio không ghi đè file này.")


def _ban_ghi_hop_le(ten, r) -> bool:
    if not isinstance(ten, str) or not _TEN.fullmatch(ten) or not isinstance(r, dict) or r.get("ten") != ten:
        return False
    chuoi = ("ten_hien_thi", "mat_khau_bam", "tao_luc", "doi_mat_khau_luc")
    return (all(isinstance(r.get(k), str) for k in chuoi)
            and r.get("vai_tro") in VAI_TRO
            and type(r.get("phien_so")) is int and r["phien_so"] >= 0
            and type(r.get("khoa")) is bool)


def _doc_tho(p: Path) -> dict:
    """Đọc và kiểm từng bản ghi. File hỏng thì báo lỗi tiếng Việt, không bao giờ coi là trống (sẽ ghi đè mất)."""
    try:
        tho = p.read_bytes()
    except FileNotFoundError:
        return {}
    except OSError as e:
        raise ValueError(f"Không đọc được file tài khoản {p} ({e.strerror}).") from None
    try:
        du_lieu = json.loads(tho.decode("utf-8"))
    except (UnicodeDecodeError, ValueError, RecursionError):
        raise _hong(p) from None
    ds = du_lieu.get("tai_khoan") if isinstance(du_lieu, dict) else None
    if not isinstance(ds, dict) or not all(_ban_ghi_hop_le(k, v) for k, v in ds.items()):
        raise _hong(p)
    return ds


def _tu_ban_ghi(r: dict) -> TaiKhoan:
    return TaiKhoan(ten=r["ten"], ten_hien_thi=r["ten_hien_thi"], vai_tro=r["vai_tro"], mat_khau_bam=r["mat_khau_bam"],
                    phien_so=r["phien_so"], khoa=r["khoa"], tao_luc=r["tao_luc"],
                    doi_mat_khau_luc=r["doi_mat_khau_luc"])


def _ghi(p: Path, ds: dict) -> None:
    """Ghi file tạm tên riêng (chỉ chủ đọc được), fsync, rồi thay nguyên tử."""
    tmp = p.with_name(f".{p.name}.{os.getpid()}.{uuid.uuid4().hex}.tmp")
    noi_dung = json.dumps({"tai_khoan": ds}, ensure_ascii=False, indent=2).encode("utf-8")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(noi_dung)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, p)
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise
    try:  # để việc đổi tên cũng bền khi mất điện
        dfd = os.open(p.parent, os.O_RDONLY)
        try:
            os.fsync(dfd)
        finally:
            os.close(dfd)
    except OSError:
        pass


class _PhienSua:
    """Bản ghi thô đang sửa trong khoá; chỉ ghi file khi `doi` được bật."""

    def __init__(self, ds: dict):
        self.ds = ds
        self.doi = False


@contextmanager
def _sua():
    """Giữ khoá liên tiến trình suốt đọc-sửa-ghi. Thoát không lỗi và có `doi` thì mới ghi."""
    thu_muc = data_dir()
    thu_muc.mkdir(parents=True, exist_ok=True)
    p = thu_muc / _FILE
    fd = os.open(thu_muc / _KHOA_FILE, os.O_RDWR | os.O_CREAT, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        phien = _PhienSua(_doc_tho(p))
        yield phien
        if phien.doi:
            _ghi(p, phien.ds)
    finally:
        os.close(fd)  # đóng fd là nhả flock


def doc() -> dict[str, TaiKhoan]:
    # Ghi luôn qua os.replace nên đọc không cần khoá: luôn thấy trọn bản cũ hoặc trọn bản mới.
    return {ten: _tu_ban_ghi(r) for ten, r in _doc_tho(_duong_dan()).items()}


def lay(ten: str) -> TaiKhoan | None:
    return doc().get(ten) if isinstance(ten, str) else None


# --- sửa tài khoản ---

def _ban_ghi(ds: dict, ten: str) -> dict:
    r = ds.get(ten) if isinstance(ten, str) else None
    if r is None:
        raise ValueError(f"Không có tài khoản {ten!r}.")
    return r


def _la_quan_tri_cuoi_cung(ds: dict, ten: str) -> bool:
    r = ds[ten]
    if r["vai_tro"] != "quan_tri" or r["khoa"]:
        return False
    return not any(k != ten and v["vai_tro"] == "quan_tri" and not v["khoa"] for k, v in ds.items())


def _bam(mat_khau: str) -> str:
    return _ph.hash(_kiem_mat_khau(mat_khau))


def _ban_ghi_moi(ten: str, ten_hien_thi: str, vai_tro: str, bam: str) -> dict:
    bay_gio = _bay_gio()
    return {"ten": ten, "ten_hien_thi": ten_hien_thi, "vai_tro": vai_tro, "mat_khau_bam": bam, "phien_so": 0,
            "khoa": False, "tao_luc": bay_gio, "doi_mat_khau_luc": bay_gio}


def them(ten: str, mat_khau: str, vai_tro: str, ten_hien_thi: str = "") -> TaiKhoan:
    _kiem_ten(ten)
    _kiem_vai_tro(vai_tro)
    ten_hien_thi = _kiem_ten_hien_thi(ten_hien_thi)
    bam = _bam(mat_khau)  # băm ngoài khoá: argon2 chậm có chủ đích
    with _sua() as s:
        if ten in s.ds:
            raise ValueError(f"Tài khoản {ten!r} đã có.")
        s.ds[ten] = _ban_ghi_moi(ten, ten_hien_thi, vai_tro, bam)
        s.doi = True
        return _tu_ban_ghi(s.ds[ten])


def doi_mat_khau(ten: str, mat_khau: str) -> None:
    bam = _bam(mat_khau)
    with _sua() as s:
        r = _ban_ghi(s.ds, ten)
        r["mat_khau_bam"] = bam
        r["doi_mat_khau_luc"] = _bay_gio()
        r["phien_so"] += 1
        s.doi = True


def doi_vai_tro(ten: str, vai_tro: str) -> None:
    _kiem_vai_tro(vai_tro)
    with _sua() as s:
        r = _ban_ghi(s.ds, ten)
        if r["vai_tro"] == vai_tro:
            return
        if vai_tro != "quan_tri" and _la_quan_tri_cuoi_cung(s.ds, ten):
            raise ValueError("Không hạ vai trò được: đây là tài khoản quản trị đang hoạt động cuối cùng.")
        r["vai_tro"] = vai_tro
        r["phien_so"] += 1
        s.doi = True


def khoa(ten: str, co: bool) -> None:
    co = bool(co)
    with _sua() as s:
        r = _ban_ghi(s.ds, ten)
        if r["khoa"] == co:
            return
        if co and _la_quan_tri_cuoi_cung(s.ds, ten):
            raise ValueError("Không khoá được: đây là tài khoản quản trị đang hoạt động cuối cùng.")
        r["khoa"] = co
        r["phien_so"] += 1
        s.doi = True


# --- đăng nhập ---

# Băm giả tính sẵn lúc import, để lần đăng nhập tên không có đầu tiên không chậm hơn các lần sau.
_BAM_GIA = _ph.hash(secrets.token_urlsafe(32))


def kiem_mat_khau(ten: str, mat_khau: str) -> TaiKhoan | None:
    """Trả tài khoản nếu đúng mật khẩu và chưa bị khoá. Tên không có hay mật khẩu quá dài vẫn chạy verify đúng một lần
    (trên chuỗi rỗng nếu quá dài, để không băm chuỗi khổng lồ) cho thời gian trả lời như nhau."""
    t = lay(ten) if isinstance(ten, str) and _TEN.fullmatch(ten) else None
    bam = t.mat_khau_bam if t else _BAM_GIA
    hop_le = isinstance(mat_khau, str) and len(mat_khau) <= _MAT_KHAU_TOI_DA
    try:
        dung = _ph.verify(bam, mat_khau if hop_le else "")
    except (VerificationError, InvalidHashError):
        dung = False
    if not dung or not hop_le or t is None or t.khoa:
        return None
    return t


# --- quản trị đầu tiên ---

def tao_quan_tri_dau_tien() -> bool:
    """Tạo quản trị từ ONTO_INIT_ADMIN_USER + ONTO_INIT_ADMIN_PASSWORD_FILE, chỉ khi chưa có tài khoản nào."""
    ten = os.environ.get("ONTO_INIT_ADMIN_USER", "").strip()
    file_mk = os.environ.get("ONTO_INIT_ADMIN_PASSWORD_FILE", "").strip()
    if not ten and not file_mk:
        return False
    if doc():
        return False
    if not ten or not file_mk:
        co, thieu = (("ONTO_INIT_ADMIN_USER", "ONTO_INIT_ADMIN_PASSWORD_FILE") if ten
                     else ("ONTO_INIT_ADMIN_PASSWORD_FILE", "ONTO_INIT_ADMIN_USER"))
        raise ValueError(f"Đã đặt {co} nhưng thiếu {thieu}: cần đặt cả hai để tạo quản trị đầu tiên.")
    _kiem_ten(ten)
    # Lỗi giải mã mang theo byte của file (tức mật khẩu): đổi thành lỗi sạch, cắt hẳn ngữ cảnh.
    try:
        mat_khau = Path(file_mk).read_bytes().decode("utf-8")
    except UnicodeDecodeError:
        raise ValueError("File mật khẩu quản trị (ONTO_INIT_ADMIN_PASSWORD_FILE) không phải văn bản UTF-8.") from None
    except OSError:
        raise ValueError("Không đọc được file mật khẩu quản trị (ONTO_INIT_ADMIN_PASSWORD_FILE).") from None
    if mat_khau.endswith("\r\n"):
        mat_khau = mat_khau[:-2]
    elif mat_khau.endswith("\n"):
        mat_khau = mat_khau[:-1]
    bam = _bam(mat_khau)
    del mat_khau
    with _sua() as s:
        if s.ds:  # tiến trình khác vừa tạo tài khoản
            return False
        s.ds[ten] = _ban_ghi_moi(ten, "", "quan_tri", bam)
        s.doi = True
    return True


# --- CLI onto-user ---

def _nhap_mat_khau() -> str:
    mk = getpass.getpass("Mật khẩu (ít nhất 12 ký tự): ")
    if getpass.getpass("Nhập lại mật khẩu: ") != mk:
        raise ValueError("Hai lần nhập mật khẩu không khớp.")
    return _kiem_mat_khau(mk)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="onto-user", description="Quản lý tài khoản Ontology Studio (chế độ server).")
    sub = ap.add_subparsers(dest="lenh", required=True)
    p = sub.add_parser("add", help="thêm tài khoản")
    p.add_argument("ten")
    p.add_argument("--vai-tro", required=True, choices=VAI_TRO)
    p.add_argument("--ten-hien-thi", default="")
    sub.add_parser("passwd", help="đổi mật khẩu").add_argument("ten")
    p = sub.add_parser("role", help="đổi vai trò")
    p.add_argument("ten")
    p.add_argument("vai_tro", choices=VAI_TRO)
    sub.add_parser("lock", help="khoá tài khoản").add_argument("ten")
    sub.add_parser("unlock", help="mở khoá tài khoản").add_argument("ten")
    sub.add_parser("list", help="liệt kê tài khoản")
    a = ap.parse_args(argv)

    try:
        if a.lenh == "add":
            _kiem_ten(a.ten)
            _kiem_ten_hien_thi(a.ten_hien_thi)
            if lay(a.ten):
                raise ValueError(f"Tài khoản {a.ten!r} đã có.")
            them(a.ten, _nhap_mat_khau(), a.vai_tro, a.ten_hien_thi)
            print(f"Đã thêm tài khoản {a.ten} ({a.vai_tro}).")
        elif a.lenh == "passwd":
            if not lay(a.ten):
                raise ValueError(f"Không có tài khoản {a.ten!r}.")
            doi_mat_khau(a.ten, _nhap_mat_khau())
            print(f"Đã đổi mật khẩu của {a.ten}. Các phiên đang mở của tài khoản này phải đăng nhập lại.")
        elif a.lenh == "role":
            doi_vai_tro(a.ten, a.vai_tro)
            print(f"Vai trò của {a.ten} giờ là {a.vai_tro}.")
        elif a.lenh in ("lock", "unlock"):
            khoa(a.ten, a.lenh == "lock")
            print(f"Đã {'khoá' if a.lenh == 'lock' else 'mở khoá'} tài khoản {a.ten}.")
        else:
            ds = doc()
            if not ds:
                print("Chưa có tài khoản nào.")
            for t in sorted(ds.values(), key=lambda t: t.ten):
                print(f"{t.ten}\t{t.vai_tro}\t{'khoá' if t.khoa else 'hoạt động'}\t{t.ten_hien_thi}\t{t.tao_luc}")
    except ValueError as e:
        print(f"Lỗi: {e}", file=sys.stderr)
        return 1
    except (KeyboardInterrupt, EOFError):
        print("\nĐã huỷ.", file=sys.stderr)
        return 130
    return 0


if __name__ == "__main__":
    sys.exit(main())
