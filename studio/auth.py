"""Xác thực và phân quyền.

`ONTO_MODE` không đặt hoặc `local`: giữ hành vi một người trên máy (chỉ nhận yêu cầu tới localhost, chỉ chính trang được
ghi), mọi việc ghi tên `nguoi-duyet`. `ONTO_MODE=server`: phải đăng nhập; phiên là cookie `onto_phien` ký bằng
`ONTO_SECRET_KEY` (`itsdangerous`), chứa tên, `phien_so`, lúc đăng nhập; mỗi yêu cầu đọc lại tài khoản từ file và xét quyền
theo vai trò trong file. Mọi yêu cầu ghi phải có `X-Onto-CSRF` lấy từ `GET /api/phien`, `Origin` (nếu có) khớp
`ONTO_PUBLIC_URL`, và không phải `Sec-Fetch-Site: cross-site`.

`QUYEN` là bảng quyền duy nhất: (phương thức, `route.path`) → vai trò tối thiểu (`None`: không cần đăng nhập). Route
không có trong bảng bị từ chối. Không bao giờ ghi cookie, khoá hay mật khẩu vào log hay câu trả lời.
"""
from __future__ import annotations

import hashlib
import hmac
import os
import secrets
import threading
import time
from collections import OrderedDict
from urllib.parse import urlsplit

from fastapi import HTTPException, Request
from itsdangerous import BadSignature, URLSafeTimedSerializer

from . import models, tai_khoan
from .tai_khoan import CAP, TaiKhoan

COOKIE = "onto_phien"
HEADER_CSRF = "x-onto-csrf"
THOI_HAN = 12 * 3600  # giây
SAI_TOI_DA = 5
CUA_SO = 15 * 60  # giây: đếm lần sai trong cửa sổ này, và chặn trong chừng ấy
BANG_TOI_DA = 10_000
THONG_BAO_SAI = "Tên hoặc mật khẩu không đúng."
HUONG_DAN = ("Chưa có tài khoản quản trị. Trên server, chạy: uv run onto-user add <tên> --vai-tro quan_tri "
             "(chạy bằng Docker: docker compose run --rm studio uv run onto-user add <tên> --vai-tro quan_tri), "
             "rồi tải lại trang.")
TAI_LIEU_API = frozenset({"/openapi.json", "/docs", "/docs/oauth2-redirect", "/redoc"})

QUYEN: dict[tuple[str, str], str | None] = {
    # không cần đăng nhập
    ("GET", "/"): None,
    ("GET", "/vendor/{path:path}"): None,
    ("GET", "/dang-nhap"): None,
    ("POST", "/api/dang-nhap"): None,
    ("POST", "/api/dang-xuat"): None,
    # xem
    ("GET", "/api/phien"): "xem",
    ("GET", "/api/domains"): "xem",
    ("GET", "/api/{domain}"): "xem",
    ("GET", "/api/{domain}/graph"): "xem",
    ("GET", "/api/{domain}/diff"): "xem",
    ("GET", "/api/{domain}/export.yaml"): "xem",
    ("GET", "/api/cau-truc/ket-noi"): "xem",
    # duyệt
    ("POST", "/api/{domain}/sources"): "duyet",
    ("DELETE", "/api/{domain}/sources/{name}"): "duyet",
    ("POST", "/api/{domain}/propose"): "duyet",
    ("POST", "/api/{domain}/decide"): "duyet",
    ("POST", "/api/{domain}/versions"): "duyet",
    ("POST", "/api/{domain}/cau-truc/file"): "duyet",
    ("POST", "/api/{domain}/cau-truc/luu"): "duyet",
    # quản trị
    ("POST", "/api/domains"): "quan_tri",
    ("POST", "/api/{domain}/cau-truc/ket-noi/{ten}"): "quan_tri",
    ("GET", "/api/tai-khoan"): "quan_tri",
    ("POST", "/api/tai-khoan"): "quan_tri",
    ("POST", "/api/tai-khoan/{ten}/vai-tro"): "quan_tri",
    ("POST", "/api/tai-khoan/{ten}/khoa"): "quan_tri",
    ("POST", "/api/tai-khoan/{ten}/mat-khau"): "quan_tri",
}

# Tài khoản ảo của chế độ local: một người trên máy làm được mọi việc, ghi tên như trước đây.
NGUOI_LOCAL = TaiKhoan(ten="nguoi-duyet", ten_hien_thi="", vai_tro="quan_tri", mat_khau_bam="", phien_so=0,
                       khoa=False, tao_luc="")

_LOCAL = ("127.0.0.1", "localhost", "[::1]")
_DOC = ("GET", "HEAD", "OPTIONS")

_gio = time.time  # test thay để giả thời gian


def che_do() -> str:
    """"local" khi ONTO_MODE trống hoặc local; mọi giá trị khác coi là "server" (sai chính tả thì kiểm khởi động báo)."""
    return "local" if os.environ.get("ONTO_MODE", "").strip().lower() in ("", "local") else "server"


# --- cấu hình ---

def _khoa_bi_mat() -> bytes:
    k = os.environ.get("ONTO_SECRET_KEY", "").strip().encode("utf-8")
    if len(k) < 32:
        raise RuntimeError("Chế độ server cần ONTO_SECRET_KEY dài ít nhất 32 byte (ví dụ: openssl rand -hex 32).")
    return k


def chuan_hoa_origin(url: str) -> str | None:
    """`scheme://host[:port]` chữ thường, bỏ cổng mặc định và phần sau; None nếu không phải URL http(s) hợp lệ."""
    try:
        p = urlsplit(url.strip())
        port = p.port
    except (ValueError, AttributeError):
        return None
    scheme = p.scheme.lower()
    if scheme not in ("http", "https") or not p.hostname:
        return None
    host = p.hostname.lower()
    if ":" in host:
        host = f"[{host}]"
    if port is None or port == {"http": 80, "https": 443}[scheme]:
        return f"{scheme}://{host}"
    return f"{scheme}://{host}:{port}"


def _origin_cong_khai() -> str:
    o = chuan_hoa_origin(os.environ.get("ONTO_PUBLIC_URL", ""))
    if o is None:
        raise RuntimeError("Chế độ server cần ONTO_PUBLIC_URL là địa chỉ người dùng mở trang, "
                           "ví dụ https://studio.cong-ty.vn.")
    return o


def kiem_tra_khoi_dong() -> None:
    """Gọi trong lifespan. Chế độ server thiếu cấu hình an toàn thì không khởi động."""
    v = os.environ.get("ONTO_MODE", "").strip().lower()
    if v not in ("", "local", "server"):
        raise RuntimeError(f"ONTO_MODE={v!r} không hợp lệ; dùng local hoặc server.")
    if che_do() == "local":
        return
    _khoa_bi_mat()
    _origin_cong_khai()
    if models._ten_nha_cung_cap() == "claude_cli":
        raise RuntimeError("Chế độ server không dùng được claude_cli (gói Claude của một người trên một máy). "
                           "Đặt ONTO_MODEL_PROVIDER=anthropic hoặc deepseek kèm khoá API.")


# --- phiên ---

def _ky() -> URLSafeTimedSerializer:
    return URLSafeTimedSerializer(_khoa_bi_mat(), salt="onto-phien")


def tao_cookie(tk: TaiKhoan) -> str:
    # `n` ngẫu nhiên: hai lần đăng nhập trong cùng giây vẫn ra hai phiên (và hai mã CSRF) khác nhau.
    return _ky().dumps({"t": tk.ten, "p": tk.phien_so, "i": int(_gio()), "n": secrets.token_urlsafe(12)})


def csrf_cua(cookie: str) -> str:
    """Mã CSRF gắn với đúng một phiên: HMAC của giá trị cookie."""
    return hmac.new(_khoa_bi_mat(), b"onto-csrf|" + cookie.encode("utf-8"), hashlib.sha256).hexdigest()


def _doc_cookie(v: str) -> dict | None:
    if not v or len(v) > 4096:
        return None
    try:
        d = _ky().loads(v, max_age=THOI_HAN)
    except BadSignature:  # gồm cả SignatureExpired
        return None
    if (not isinstance(d, dict) or not isinstance(d.get("t"), str) or type(d.get("p")) is not int
            or type(d.get("i")) is not int):
        return None
    tuoi = _gio() - d["i"]
    if tuoi > THOI_HAN or tuoi < -300:
        return None
    return d


def _lay_tai_khoan(ten: str) -> TaiKhoan | None:
    try:
        return tai_khoan.lay(ten)
    except ValueError:  # file hỏng: không để lộ đường dẫn cho người chưa đăng nhập
        raise HTTPException(503, "Không đọc được dữ liệu tài khoản. Báo quản trị kiểm tra server.") from None


def phien_hop_le(request: Request) -> TaiKhoan | None:
    """Tài khoản của phiên nếu cookie đúng chữ ký, chưa quá 12 giờ, tài khoản còn, không khoá, `phien_so` khớp."""
    d = _doc_cookie(request.cookies.get(COOKIE, ""))
    if d is None:
        return None
    tk = _lay_tai_khoan(d["t"])
    if tk is None or tk.khoa or tk.phien_so != d["p"]:
        return None
    return tk


def co_quan_tri() -> bool:
    try:
        ds = tai_khoan.doc()
    except ValueError:
        raise HTTPException(503, "Không đọc được dữ liệu tài khoản. Báo quản trị kiểm tra server.") from None
    return any(t.vai_tro == "quan_tri" and not t.khoa for t in ds.values())


def _bao_mat_cookie() -> dict:
    return {"httponly": True, "secure": os.environ.get("ONTO_COOKIE_INSECURE", "").strip() != "1",
            "samesite": "strict", "path": "/"}


def dat_cookie(response, tk: TaiKhoan) -> str:
    """Đặt cookie phiên mới; trả mã CSRF của phiên đó."""
    v = tao_cookie(tk)
    response.set_cookie(COOKIE, v, max_age=THOI_HAN, **_bao_mat_cookie())
    return csrf_cua(v)


def xoa_cookie(response) -> None:
    response.delete_cookie(COOKIE, **_bao_mat_cookie())


def thong_tin_phien(request: Request, tk: TaiKhoan) -> dict:
    if che_do() == "local":
        return {"che_do": "local", "ten": NGUOI_LOCAL.ten, "ten_hien_thi": "", "vai_tro": "quan_tri", "csrf": ""}
    return {"che_do": "server", "ten": tk.ten, "ten_hien_thi": tk.ten_hien_thi, "vai_tro": tk.vai_tro,
            "csrf": csrf_cua(request.cookies.get(COOKIE, ""))}


# --- kiểm nguồn yêu cầu ---

def kiem_local(request: Request, ghi: bool) -> None:
    """Chế độ local (như trước): chỉ Host localhost; Origin lạ, cross-site bị chặn; ghi chỉ từ chính trang."""
    host = (request.headers.get("host") or "").rsplit(":", 1)[0]
    if host not in _LOCAL:
        raise HTTPException(403, "Chỉ mở trên máy này.")
    origin = request.headers.get("origin")
    if origin and origin.split("://", 1)[-1].rsplit(":", 1)[0] not in _LOCAL:
        raise HTTPException(403, "Trang khác không được gọi vào.")
    if request.headers.get("sec-fetch-site") == "cross-site":
        raise HTTPException(403, "Trang khác không được gọi vào.")
    if ghi and request.headers.get("sec-fetch-site") not in (None, "same-origin"):
        raise HTTPException(403, "Chỉ chính trang này được ghi.")


def _kiem_nguon_server(request: Request, ghi: bool) -> None:
    # Trang (/, /dang-nhap, /vendor) mở được từ liên kết ở nơi khác; API và mọi việc ghi thì không.
    if (ghi or request.url.path.startswith("/api/")) and request.headers.get("sec-fetch-site") == "cross-site":
        raise HTTPException(403, "Trang khác không được gọi vào.")
    if ghi:
        origin = request.headers.get("origin")
        if origin is not None and chuan_hoa_origin(origin) != _origin_cong_khai():
            raise HTTPException(403, "Trang khác không được gọi vào.")


def _dung_csrf(request: Request) -> bool:
    gui = request.headers.get(HEADER_CSRF, "")
    dung = csrf_cua(request.cookies.get(COOKIE, ""))
    return bool(gui) and hmac.compare_digest(gui.encode("utf-8"), dung.encode("utf-8"))


def nguoi_dung(request: Request, can: str | None) -> TaiKhoan | None:
    """Kiểm duy nhất cho mọi route: `can` là vai trò tối thiểu trong QUYEN (None: không cần đăng nhập).

    Trả tài khoản đang dùng (chế độ local: NGUOI_LOCAL), None nếu route không cần đăng nhập ở chế độ server.
    Chưa đăng nhập hay phiên hết hiệu lực → 401; nguồn lạ, thiếu/sai CSRF, thiếu vai trò → 403.
    """
    ghi = request.method not in _DOC
    if che_do() == "local":
        kiem_local(request, ghi)
        return NGUOI_LOCAL
    _kiem_nguon_server(request, ghi)
    if can is None:
        return None
    tk = phien_hop_le(request)
    if tk is None:
        raise HTTPException(401, "Chưa đăng nhập hoặc phiên đã hết hiệu lực. Hãy đăng nhập lại.")
    if ghi and not _dung_csrf(request):
        raise HTTPException(403, "Thiếu hoặc sai mã chống giả mạo (X-Onto-CSRF). Hãy tải lại trang.")
    if CAP[tk.vai_tro] < CAP[can]:
        raise HTTPException(403, "Vai trò của bạn không được làm việc này.")
    return tk


# --- đăng nhập sai ---

def ip_cua(request: Request) -> str:
    """Địa chỉ kết nối; chỉ khi kết nối đến từ ONTO_TRUSTED_PROXY thì lấy mục cuối của X-Forwarded-For (mục proxy
    thêm vào, người dùng không giả được)."""
    peer = request.client.host if request.client else ""
    tin = {x.strip() for x in os.environ.get("ONTO_TRUSTED_PROXY", "").split(",") if x.strip()}
    if peer and peer in tin:
        cuoi = request.headers.get("x-forwarded-for", "").split(",")[-1].strip()
        if cuoi:
            return cuoi[:64]
    return peer


class _ChanDangNhap:
    """Đếm lần đăng nhập theo cặp (tên, IP) trong bộ nhớ. `thu` ghi trước một lần sai rồi mới cho kiểm mật khẩu, để
    các yêu cầu song song cũng không vượt quá SAI_TOI_DA; đúng mật khẩu thì `xoa` cả mục."""

    def __init__(self) -> None:
        self._bang: OrderedDict[tuple[str, str], dict] = OrderedDict()
        self._khoa = threading.Lock()

    def __len__(self) -> int:
        return len(self._bang)

    def _don(self, bay_gio: float) -> None:
        for k in [k for k, e in self._bang.items()
                  if e["chan_den"] <= bay_gio and all(bay_gio - t >= CUA_SO for t in e["lan"])]:
            del self._bang[k]

    def thu(self, khoa: tuple[str, str]) -> bool:
        """False nếu cặp đang bị chặn; True thì đã tính trước một lần sai."""
        with self._khoa:
            bay_gio = _gio()
            e = self._bang.get(khoa)
            if e is not None and e["chan_den"] > bay_gio:
                return False
            if e is None:
                if len(self._bang) >= BANG_TOI_DA:
                    self._don(bay_gio)
                    while len(self._bang) >= BANG_TOI_DA:
                        self._bang.popitem(last=False)  # bỏ mục cũ nhất
                e = self._bang[khoa] = {"lan": [], "chan_den": 0.0}
            else:
                self._bang.move_to_end(khoa)
            e["lan"] = [t for t in e["lan"] if bay_gio - t < CUA_SO] + [bay_gio]
            if len(e["lan"]) >= SAI_TOI_DA:
                e["chan_den"] = bay_gio + CUA_SO
                e["lan"] = []
            return True

    def xoa(self, khoa: tuple[str, str]) -> None:
        with self._khoa:
            self._bang.pop(khoa, None)

    def xoa_het(self) -> None:
        with self._khoa:
            self._bang.clear()


CHAN = _ChanDangNhap()
