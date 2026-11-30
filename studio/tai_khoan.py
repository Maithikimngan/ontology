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
_bam_hang: str | None = None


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
    return mat_khau


def _kiem_vai_tro(vai_tro) -> str:
    if vai_tro not in VAI_TRO:
        raise ValueError(f"Vai trò không hợp lệ: {vai_tro!r}. Chọn một trong: {', '.join(VAI_TRO)}.")
    return vai_tro


def _kiem_ten_hien_thi(ten_hien_thi) -> str:
    s = (ten_hien_thi or "").strip()
    if len(s) > _TEN_HIEN_THI_TOI_DA or any(ord(c) < 32 or ord(c) == 127 for c in s):
        raise ValueError(f"Tên hiển thị không hợp lệ (tối đa {_TEN_HIEN_THI_TOI_DA} ký tự, không ký tự điều khiển).")
    return s


# --- đọc, ghi file ---

def _doc_tho(p: Path) -> dict:
    try:
        tho = p.read_text(encoding="utf-8")
    except FileNotFoundError:
        return {}
    # File hỏng thì báo lỗi, không ghi đè lên (mất hết tài khoản).
    du_lieu = json.loads(tho)
    ds = du_lieu.get("tai_khoan") if isinstance(du_lieu, dict) else None
    if not isinstance(ds, dict):
        raise ValueError(f"File tài khoản {p} không đúng định dạng.")
    return ds


def _tu_ban_ghi(r: dict) -> TaiKhoan:
    return TaiKhoan(ten=r["ten"], ten_hien_thi=r.get("ten_hien_thi", ""), vai_tro=r["vai_tro"],
                    mat_khau_bam=r["mat_khau_bam"], phien_so=int(r.get("phien_so", 0)), khoa=bool(r.get("khoa", False)),
                    tao_luc=r.get("tao_luc", ""), doi_mat_khau_luc=r.get("doi_mat_khau_luc", ""))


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


@contextmanager
def _sua():
    """Giữ khoá liên tiến trình suốt đọc-sửa-ghi. Trả dict bản ghi thô để sửa tại chỗ; thoát không lỗi thì ghi."""
    thu_muc = data_dir()
    thu_muc.mkdir(parents=True, exist_ok=True)
    fd = os.open(thu_muc / _KHOA_FILE, os.O_RDWR | os.O_CREAT, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        p = _duong_dan()
        ds = _doc_tho(p)
        yield ds
        _ghi(p, ds)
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
    if r["vai_tro"] != "quan_tri" or r.get("khoa"):
        return False
    return not any(k != ten and v["vai_tro"] == "quan_tri" and not v.get("khoa") for k, v in ds.items())


def _bam(mat_khau: str) -> str:
    return _ph.hash(_kiem_mat_khau(mat_khau))


def them(ten: str, mat_khau: str, vai_tro: str, ten_hien_thi: str = "") -> TaiKhoan:
    _kiem_ten(ten)
    _kiem_vai_tro(vai_tro)
    ten_hien_thi = _kiem_ten_hien_thi(ten_hien_thi)
    bam = _bam(mat_khau)  # băm ngoài khoá: argon2 chậm có chủ đích
    with _sua() as ds:
        if ten in ds:
            raise ValueError(f"Tài khoản {ten!r} đã có.")
        bay_gio = _bay_gio()
        ds[ten] = {"ten": ten, "ten_hien_thi": ten_hien_thi, "vai_tro": vai_tro, "mat_khau_bam": bam,
                   "phien_so": 0, "khoa": False, "tao_luc": bay_gio, "doi_mat_khau_luc": bay_gio}
        return _tu_ban_ghi(ds[ten])


def doi_mat_khau(ten: str, mat_khau: str) -> None:
    bam = _bam(mat_khau)
    with _sua() as ds:
        r = _ban_ghi(ds, ten)
        r["mat_khau_bam"] = bam
        r["doi_mat_khau_luc"] = _bay_gio()
        r["phien_so"] = int(r.get("phien_so", 0)) + 1


def doi_vai_tro(ten: str, vai_tro: str) -> None:
    _kiem_vai_tro(vai_tro)
    with _sua() as ds:
        r = _ban_ghi(ds, ten)
        if r["vai_tro"] == vai_tro:
            return
        if vai_tro != "quan_tri" and _la_quan_tri_cuoi_cung(ds, ten):
            raise ValueError("Không hạ vai trò được: đây là tài khoản quản trị đang hoạt động cuối cùng.")
        r["vai_tro"] = vai_tro
        r["phien_so"] = int(r.get("phien_so", 0)) + 1


def khoa(ten: str, co: bool) -> None:
    co = bool(co)
    with _sua() as ds:
        r = _ban_ghi(ds, ten)
        if bool(r.get("khoa")) == co:
            return
        if co and _la_quan_tri_cuoi_cung(ds, ten):
            raise ValueError("Không khoá được: đây là tài khoản quản trị đang hoạt động cuối cùng.")
        r["khoa"] = co
        r["phien_so"] = int(r.get("phien_so", 0)) + 1


# --- đăng nhập ---

def _bam_gia() -> str:
    global _bam_hang
    if _bam_hang is None:
        _bam_hang = _ph.hash(secrets.token_urlsafe(32))
    return _bam_hang


def kiem_mat_khau(ten: str, mat_khau: str) -> TaiKhoan | None:
    """Trả tài khoản nếu đúng mật khẩu và chưa bị khoá. Tên không có vẫn chạy verify để thời gian trả lời như nhau."""
    t = lay(ten) if isinstance(ten, str) and _TEN.fullmatch(ten) else None
    bam = t.mat_khau_bam if t else _bam_gia()
    try:
        dung = _ph.verify(bam, mat_khau if isinstance(mat_khau, str) else "")
    except (VerificationError, InvalidHashError):
        dung = False
    if not dung or t is None or t.khoa:
        return None
    return t


# --- quản trị đầu tiên ---

def tao_quan_tri_dau_tien() -> bool:
    """Tạo quản trị từ ONTO_INIT_ADMIN_USER + ONTO_INIT_ADMIN_PASSWORD_FILE, chỉ khi chưa có tài khoản nào."""
    ten = os.environ.get("ONTO_INIT_ADMIN_USER", "").strip()
    file_mk = os.environ.get("ONTO_INIT_ADMIN_PASSWORD_FILE", "").strip()
    if not ten or not file_mk:
        return False
    if doc():
        return False
    _kiem_ten(ten)
    try:
        mat_khau = Path(file_mk).read_text(encoding="utf-8")
    except OSError as e:
        raise ValueError(f"Không đọc được file mật khẩu quản trị ONTO_INIT_ADMIN_PASSWORD_FILE ({e.strerror}).") from None
    if mat_khau.endswith("\r\n"):
        mat_khau = mat_khau[:-2]
    elif mat_khau.endswith("\n"):
        mat_khau = mat_khau[:-1]
    bam = _bam(mat_khau)
    with _sua() as ds:
        if ds:  # tiến trình khác vừa tạo tài khoản
            return False
        bay_gio = _bay_gio()
        ds[ten] = {"ten": ten, "ten_hien_thi": "", "vai_tro": "quan_tri", "mat_khau_bam": bam, "phien_so": 0,
                   "khoa": False, "tao_luc": bay_gio, "doi_mat_khau_luc": bay_gio}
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
    except (ValueError, json.JSONDecodeError) as e:
        print(f"Lỗi: {e}", file=sys.stderr)
        return 1
    except (KeyboardInterrupt, EOFError):
        print("\nĐã huỷ.", file=sys.stderr)
        return 130
    return 0


if __name__ == "__main__":
    sys.exit(main())
