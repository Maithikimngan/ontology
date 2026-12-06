"""Máy chủ VerbaOnto.

Chế độ local (mặc định, http://127.0.0.1:8030): chỉ nhận yêu cầu từ chính máy này; thao tác ghi chỉ từ chính trang.
Chế độ server (`ONTO_MODE=server`): đăng nhập, vai trò, CSRF (xem `studio/auth.py`). Mọi route được kiểm bởi
`_KiemQuyen` theo bảng `auth.QUYEN` trước khi đọc thân yêu cầu, nên người chưa đăng nhập không tải được tệp lên.
"""
from __future__ import annotations

from collections import OrderedDict
from contextlib import asynccontextmanager
import os
from pathlib import Path
import re
import secrets
import threading
import time
from typing import Any

from fastapi import FastAPI, File, HTTPException, Request, Response, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, PlainTextResponse, RedirectResponse
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool
from starlette.routing import Match

from . import (auth, cau_truc, config, db_mcp, extract, graph, jobs, mcp_log, mien, models, nli, query, rdf, sources,
               store, tai_khoan)
from .cau_truc import CauTruc
from .tai_khoan import TaiKhoan

UI = Path(__file__).parent / "ui" / "index.html"
UI_DANG_NHAP = Path(__file__).parent / "ui" / "dang-nhap.html"
VENDOR = Path(__file__).parent / "ui" / "vendor"


@asynccontextmanager
async def _lifespan(_app: FastAPI):
    auth.kiem_tra_khoi_dong()
    if auth.che_do() == "server":
        tai_khoan.tao_quan_tri_dau_tien()
    yield


app = FastAPI(title="VerbaOnto", lifespan=_lifespan)


def _kiem_quyen(request: Request) -> None:
    """Tìm route như Starlette (khớp đủ đầu tiên), tra QUYEN, gọi `auth.nguoi_dung`, cất tài khoản vào request.state.

    Không khớp route nào (404) hay chỉ khớp đường dẫn mà sai phương thức (405): để router trả lỗi, không chạy handler.
    Route khớp mà không có trong QUYEN: từ chối (route mới phải được xếp mức)."""
    scope = request.scope
    route = next((r for r in app.router.routes if r.matches(scope)[0] == Match.FULL), None)
    if route is None:
        return
    path = getattr(route, "path", "")
    server = auth.che_do() == "server"
    if path in auth.TAI_LIEU_API:  # /docs, /openapi.json: tắt ở chế độ server
        if server:
            raise HTTPException(404)
        auth.kiem_local(request, False)
        return
    khoa = (request.method, path)
    if khoa not in auth.QUYEN:
        raise HTTPException(403, "Route chưa có trong bảng quyền.")
    can = auth.QUYEN[khoa]
    if server and khoa == ("GET", "/api/phien") and not auth.co_quan_tri():
        can = None  # chưa có quản trị: ai cũng đọc được hướng dẫn tạo quản trị
    request.state.tai_khoan = auth.nguoi_dung(request, can)


class _KiemQuyen:
    """Middleware ASGI: kiểm quyền trước khi FastAPI đọc thân yêu cầu (JSON, multipart)."""

    def __init__(self, inner) -> None:
        self.inner = inner

    async def __call__(self, scope, receive, send) -> None:
        if scope["type"] == "http":
            if scope["method"] == "HEAD":  # route chỉ khai GET: tìm route, xét quyền, chạy như GET, bỏ thân
                scope = dict(scope, method="GET")
                send = _bo_than(send)
            try:
                await run_in_threadpool(_kiem_quyen, Request(scope))
            except HTTPException as exc:
                await JSONResponse({"detail": exc.detail}, exc.status_code, headers=exc.headers)(scope, receive, send)
                return
        await self.inner(scope, receive, send)


def _bo_than(send):
    async def gui(message) -> None:
        if message["type"] == "http.response.body":
            message = dict(message, body=b"")
        await send(message)
    return gui


app.add_middleware(_KiemQuyen)


def _nguoi(request: Request) -> TaiKhoan:
    """Tài khoản đang dùng (đã kiểm ở `_KiemQuyen`); local là `nguoi-duyet`."""
    tk = getattr(request.state, "tai_khoan", None)
    if tk is None:
        raise HTTPException(401, "Chưa đăng nhập.")
    return tk


def _chi_server() -> None:
    if auth.che_do() != "server":
        raise HTTPException(400, "Chế độ một người trên máy không có tài khoản; bật ONTO_MODE=server để dùng.")


def _guard(fn, *a, **kw):
    try:
        return fn(*a, **kw)
    except (jobs.DangChay, store.DaDoi) as exc:
        raise HTTPException(409, str(exc)) from exc
    except PermissionError as exc:  # duyệt mục của miền khác (studio.mien)
        raise HTTPException(403, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc


@app.get("/", response_class=HTMLResponse, include_in_schema=False)
def page(request: Request) -> Response:
    if auth.che_do() == "server" and auth.phien_hop_le(request) is None:
        return RedirectResponse("/dang-nhap", status_code=303, headers={"cache-control": "no-store"})
    return HTMLResponse(UI.read_text(encoding="utf-8"), headers={"cache-control": "no-store"})


@app.get("/vendor/{path:path}", include_in_schema=False)
def vendor_file(request: Request, path: str) -> FileResponse:
    target = (VENDOR / path).resolve()
    if not target.is_relative_to(VENDOR.resolve()) or not target.is_file():
        raise HTTPException(404)
    return FileResponse(target, headers={"cache-control": "public, max-age=31536000"})


@app.get("/dang-nhap", response_class=HTMLResponse, include_in_schema=False)
def trang_dang_nhap(request: Request) -> Response:
    if auth.che_do() == "local":
        return RedirectResponse("/", status_code=303)
    return HTMLResponse(UI_DANG_NHAP.read_text(encoding="utf-8"), headers={"cache-control": "no-store"})


# --- đăng nhập, phiên, tài khoản: khai báo trước /api/{domain} để không bị coi là tên bộ ---

class DangNhap(BaseModel):
    ten: str = Field(max_length=200)
    mat_khau: str = Field(max_length=4096)


@app.post("/api/dang-nhap")
def dang_nhap(request: Request, body: DangNhap, response: Response) -> dict:
    _chi_server()
    ten = body.ten.strip()  # " qt" và "qt" là một tài khoản, cũng là một mục đếm lần sai
    cap = (ten[:64], auth.ip_cua(request))
    if not auth.CHAN.thu(cap):
        raise HTTPException(429, "Đăng nhập sai quá nhiều lần. Thử lại sau 15 phút.")
    try:
        tk = tai_khoan.kiem_mat_khau(ten, body.mat_khau)
    except ValueError:
        raise HTTPException(503, "Không đọc được dữ liệu tài khoản. Báo quản trị kiểm tra server.") from None
    if tk is None:
        raise HTTPException(401, auth.THONG_BAO_SAI)
    auth.CHAN.xoa(cap)
    csrf = auth.dat_cookie(response, tk)
    return {"che_do": "server", "ten": tk.ten, "ten_hien_thi": tk.ten_hien_thi, "vai_tro": tk.vai_tro, "csrf": csrf}


@app.post("/api/dang-xuat")
def dang_xuat(response: Response) -> dict:
    _chi_server()
    auth.xoa_cookie(response)
    return {"ok": True}


@app.get("/api/phien")
def phien(request: Request) -> dict:
    tk = getattr(request.state, "tai_khoan", None)
    if auth.che_do() == "server" and tk is None:  # chỉ xảy ra khi chưa có quản trị (xem _kiem_quyen)
        return {"che_do": "server", "can_tao_quan_tri": True, "huong_dan": auth.HUONG_DAN}
    return auth.thong_tin_phien(request, _nguoi(request))


def _tai_khoan_ra(t: TaiKhoan) -> dict:
    return {"ten": t.ten, "ten_hien_thi": t.ten_hien_thi, "vai_tro": t.vai_tro, "khoa": t.khoa,
            "tao_luc": t.tao_luc, "doi_mat_khau_luc": t.doi_mat_khau_luc}


@app.get("/api/tai-khoan")
def ds_tai_khoan(request: Request) -> list[dict]:
    _chi_server()
    return [_tai_khoan_ra(t) for t in sorted(_guard(tai_khoan.doc).values(), key=lambda t: t.ten)]


class TaiKhoanMoi(BaseModel):
    ten: str = Field(max_length=200)
    mat_khau: str = Field(max_length=4096)
    vai_tro: str
    ten_hien_thi: str = ""


@app.post("/api/tai-khoan")
def them_tai_khoan(request: Request, body: TaiKhoanMoi) -> dict:
    _chi_server()
    return _tai_khoan_ra(_guard(tai_khoan.them, body.ten, body.mat_khau, body.vai_tro, body.ten_hien_thi))


def _khong_phai_minh(request: Request, ten: str) -> None:
    if ten == _nguoi(request).ten:
        raise HTTPException(400, "Không tự khoá hay tự đổi vai trò của chính mình; nhờ một quản trị khác.")


class DoiVaiTro(BaseModel):
    vai_tro: str


@app.post("/api/tai-khoan/{ten}/vai-tro")
def doi_vai_tro(request: Request, ten: str, body: DoiVaiTro) -> dict:
    _chi_server()
    _khong_phai_minh(request, ten)
    _guard(tai_khoan.doi_vai_tro, ten, body.vai_tro)
    return {"ok": True}


class DoiKhoa(BaseModel):
    khoa: bool


@app.post("/api/tai-khoan/{ten}/khoa")
def khoa_tai_khoan(request: Request, ten: str, body: DoiKhoa) -> dict:
    _chi_server()
    _khong_phai_minh(request, ten)
    _guard(tai_khoan.khoa, ten, body.khoa)
    return {"ok": True}


class DoiMatKhau(BaseModel):
    mat_khau: str = Field(max_length=4096)


@app.post("/api/tai-khoan/{ten}/mat-khau")
def doi_mat_khau(request: Request, ten: str, body: DoiMatKhau, response: Response) -> dict:
    _chi_server()
    _guard(tai_khoan.doi_mat_khau, ten, body.mat_khau)
    if ten == _nguoi(request).ten:  # tự đổi: phiên cũ hết hiệu lực, cấp phiên mới để không bị đăng xuất
        tk = tai_khoan.lay(ten)
        if tk is not None:
            return {"ok": True, "csrf": auth.dat_cookie(response, tk)}
    return {"ok": True}


# --- cấu trúc dữ liệu: đọc từ file hay database (qua máy chủ MCP), giữ tạm trong bộ nhớ, FDE chọn bảng rồi mới lưu ---
# Không route nào nhận lệnh, đường dẫn chương trình hay câu SQL: kết nối chỉ khai trong file ONTO_DB_SOURCES.

PHIEN_CT_HAN = 10 * 60  # giây
PHIEN_CT_TOI_DA = 50
BANG_CHON_SAN = 50  # từ chừng này bảng trở xuống: lưu hết nếu không chọn
DUOI_CAU_TRUC = (".csv", ".json", ".sql")
_PHIEN_CT: OrderedDict[str, tuple[str, str, CauTruc, float]] = OrderedDict()  # ma -> (domain, tên, cấu trúc, lúc tạo)
_KHOA_CT = threading.Lock()
_gio = time.monotonic  # test thay để giả thời gian


def _giu_cau_truc(domain: str, ten: str, ct: CauTruc) -> dict:
    """Cất cấu trúc vừa đọc vào phiên tạm, trả `{"ma", "ten", "bang", "cau_bo_qua"}` (chỉ metadata)."""
    bay_gio = _gio()
    ma = secrets.token_urlsafe(24)
    with _KHOA_CT:
        for k in [k for k, v in _PHIEN_CT.items() if bay_gio - v[3] > PHIEN_CT_HAN]:
            del _PHIEN_CT[k]
        while len(_PHIEN_CT) >= PHIEN_CT_TOI_DA:
            _PHIEN_CT.popitem(last=False)
        _PHIEN_CT[ma] = (domain, ten, ct, bay_gio)
    return {"ma": ma, "ten": ten, "bang": [{"ten": b.ten, "so_cot": len(b.cot)} for b in ct.bang],
            "cau_bo_qua": dict(ct.cau_bo_qua)}


@app.get("/api/cau-truc/ket-noi")
def ds_ket_noi(request: Request) -> dict:
    return db_mcp.danh_sach()


@app.post("/api/{domain}/cau-truc/file")
def cau_truc_file(request: Request, domain: str, file: UploadFile = File(...)) -> dict:
    """Một tệp `.csv` (chỉ dòng tiêu đề), `.json` (một bản ghi mẫu) hay `.sql` (CREATE TABLE). Chưa lưu gì.

    `def` thường: đọc luồng tệp có giới hạn, không bao giờ đọc cả tệp vào bộ nhớ."""
    _guard(store.load, domain)
    goc = Path(file.filename or "").name  # tên bảng lấy từ tên tệp gốc; tên tài liệu là bản an toàn
    duoi = Path(goc).suffix.lower()
    if duoi not in DUOI_CAU_TRUC:
        raise HTTPException(400, "Chỉ nhận tệp .sql, .csv hoặc .json.")
    if duoi == ".csv":
        ct = _guard(cau_truc.doc_csv, goc, file.file)
    elif duoi == ".json":
        ct = _guard(cau_truc.doc_json, goc, file.file.read(cau_truc.MAX_JSON + 1))
    else:
        ct = _guard(cau_truc.doc_sql, goc, file.file.read(cau_truc.MAX_SQL + 1))
    return _giu_cau_truc(domain, sources.safe_name(goc), ct)


@app.post("/api/{domain}/cau-truc/ket-noi/{ten}")
def cau_truc_ket_noi(request: Request, domain: str, ten: str) -> dict:
    """Đọc cấu trúc qua máy chủ MCP đã khai. `def` thường: `db_mcp.doc` chặn luồng tới khi xong hoặc hết giờ."""
    _guard(store.load, domain)
    try:
        ct = _guard(db_mcp.doc, ten)
    except RuntimeError as exc:  # câu lỗi của db_mcp không chứa dữ liệu khách
        raise HTTPException(502, str(exc)) from None
    return _giu_cau_truc(domain, ten, ct)


class LuuCauTruc(BaseModel):
    ma: str = Field(max_length=200)
    chon: list[str] = Field(default_factory=list, max_length=20_000)


@app.post("/api/{domain}/cau-truc/luu")
def luu_cau_truc(request: Request, domain: str, body: LuuCauTruc) -> dict:
    _guard(store.load, domain)
    _khong_dang_de_xuat(domain)
    # Lấy phiên ra ngay trong khoá: hai request cùng `ma` thì chỉ một request được lưu.
    with _KHOA_CT:
        phien = _PHIEN_CT.get(body.ma)
        if phien is None or phien[0] != domain or _gio() - phien[3] > PHIEN_CT_HAN:
            raise HTTPException(400, "Kết quả đọc cấu trúc đã hết hạn hoặc không thuộc bộ này. Đọc lại rồi lưu.")
        del _PHIEN_CT[body.ma]
    _, ten, ct, _ = phien
    try:
        if not body.chon and len(ct.bang) > BANG_CHON_SAN:
            raise HTTPException(400, "Chọn bảng trước khi lưu.")
        ra = _guard(cau_truc.luu, domain, ten, ct, body.chon or None)
    except HTTPException:
        with _KHOA_CT:  # lưu không được: trả phiên lại để người dùng chọn lại bảng
            _PHIEN_CT[body.ma] = phien
        raise
    # Lưu đè bản cũ mà có mục hay ánh xạ đang trích nó: báo để giao diện mời "Cập nhật theo bản mới" (không tự chạy).
    sha = sources.ma_bam_hien_tai(domain, ra["name"])
    ra["can_cap_nhat"] = any(i[t].get("file") == ra["name"] and i[t].get("sha256") != sha
                             for i, t in extract.cac_can_cu(store.load(domain)["items"]))
    return ra


# --- ontology ---

@app.get("/api/domains")
def list_domains(request: Request) -> list[dict]:
    return store.domains()


class NewDomain(BaseModel):
    domain: str
    title: str = ""


@app.post("/api/domains")
def new_domain(request: Request, body: NewDomain) -> dict:
    return _guard(store.create, body.domain, body.title)


@app.get("/api/{domain}")
def board(request: Request, domain: str) -> dict[str, Any]:
    doc = _guard(store.load, domain)
    versions = store.versions(domain)
    mcp_misses = mcp_log.cau_truot(domain, lambda k: query.con_truot(domain, k)) if versions else []
    # Số thay đổi đã duyệt mà agent chưa thấy: so như nút "Xem khác nhau" (bản mới nhất với hiện tại), nên quan hệ treo
    # và mục chờ duyệt không bị tính.
    chua_chot = 0
    if versions:
        d = store.diff(domain, versions[-1]["version"])
        chua_chot = len(d["added"]) + len(d["removed"]) + len(d["changed"])
    items = doc["items"]
    if tai_khoan.CAP[_nguoi(request).vai_tro] >= tai_khoan.CAP["duyet"]:
        cache: dict[str, tuple[str, list[str]] | None] = {}
        items = []
        for it in doc["items"]:
            bc = store.bang_chung_muc(domain, it, _cache=cache)
            items.append({**it, "bang_chung": bc} if bc is not None else it)
    return {"domain": domain, "title": doc.get("title", domain), "items": items,
            "summary": store.summary(domain, doc), "sources": sources.listing(domain),
            "versions": versions, "job": jobs.status(domain), "model": models.thong_tin(),
            "approved_yaml": store.export_yaml(domain, doc), "mcp_misses": mcp_misses, "chua_chot": chua_chot,
            "flags": doc.get("flags", []), "cham": doc.get("cham", {}), "lech": extract.kiem_lai(domain),
            "mau_thuan_mo": sum(1 for i in doc["items"] if i.get("status") == "da_duyet" and store.co_mo(doc, i["id"])),
            "cham_mac_dinh": _cham_mac_dinh(), "nli_san_sang": nli.san_sang(),
            "owners": doc.get("owners", {}),
            "mcp_cmd": f"claude mcp add ontology-studio -- uv --directory {config.ROOT} run onto-mcp"}


@app.post("/api/{domain}/sources")
async def upload(request: Request, domain: str, files: list[UploadFile] = File(...)) -> dict:
    _guard(store.load, domain)
    _khong_dang_de_xuat(domain)
    out = []
    for f in files:
        out.append(_guard(sources.add, domain, f.filename or "", await f.read()))
    return {"added": out}


@app.delete("/api/{domain}/sources/{name}")
def delete_source(request: Request, domain: str, name: str) -> dict:
    _khong_dang_de_xuat(domain)
    _guard(sources.remove, domain, name)
    return {"ok": True}


def _khong_dang_de_xuat(domain: str) -> None:
    """Không đổi tài liệu trong lúc máy đang đọc: câu trích phải được kiểm trên đúng bản model đã đọc."""
    if jobs.status(domain).get("state") == "dang_chay":
        raise HTTPException(409, "Đang đề xuất cho bộ này, chờ xong rồi mới đổi tài liệu.")


@app.get("/api/{domain}/ghim/{sha}", response_class=PlainTextResponse)
def ban_ghim(request: Request, domain: str, sha: str) -> PlainTextResponse:
    """Bản chữ của tài liệu tại lượt đề xuất, theo mã băm ghi trong nguồn của mục."""
    _guard(store.load, domain)
    text = sources.ban_ghim(domain, sha)
    if text is None:
        raise HTTPException(404, "Không có bản tài liệu này.")
    return PlainTextResponse(text)


class Propose(BaseModel):
    names: list[str] | None = None
    cham: bool | None = None  # bỏ trống: theo ONTO_CHAM
    ra_soat: bool = False


def _cham_mac_dinh() -> bool:
    return os.environ.get("ONTO_CHAM", "").strip().lower() in ("1", "true", "yes")


@app.post("/api/{domain}/propose")
def propose(request: Request, domain: str, body: Propose) -> dict:
    _guard(store.load, domain)
    if not sources.listing(domain):
        raise HTTPException(400, "Chưa có tài liệu nào.")
    cham = _cham_mac_dinh() if body.cham is None else body.cham
    return _guard(jobs.start, domain, body.names, by=_nguoi(request).ten, cham=cham, ra_soat=body.ra_soat)


@app.post("/api/{domain}/sources/{name}/cap-nhat")
def cap_nhat(request: Request, domain: str, name: str) -> dict:
    """Tài liệu đã tải lại: mục mất câu trích về hàng duyệt, đề xuất trên vùng đổi (chạy nền)."""
    doc = _guard(store.load, domain)
    ten = {name, sources.safe_name(name)}
    if not any(i[t].get("file") in ten for i, t in extract.cac_can_cu(doc["items"])):
        raise HTTPException(400, f"Chưa có mục nào lấy từ tài liệu {name}.")
    return _guard(jobs.start_cap_nhat, domain, name, by=_nguoi(request).ten)


@app.post("/api/{domain}/ra-soat")
def ra_soat(request: Request, domain: str) -> dict:
    doc = _guard(store.load, domain)
    _khong_dang_de_xuat(domain)
    if not any(i.get("status") != "da_bo" for i in doc["items"]):
        raise HTTPException(400, "Chưa có mục nào để rà mâu thuẫn.")
    return _guard(jobs.start_ra_soat, domain, by=_nguoi(request).ten)


class DeXuatAnhXa(BaseModel):
    dung_llm: bool = True
    ids: list[str] | None = Field(default=None, max_length=20_000)


@app.post("/api/{domain}/anh-xa/de-xuat")
def de_xuat_anh_xa(request: Request, domain: str, body: DeXuatAnhXa | None = None) -> dict:
    _guard(store.load, domain)
    _khong_dang_de_xuat(domain)
    if not extract.van_ban_cau_truc(domain):
        raise HTTPException(400, "Chưa có cấu trúc dữ liệu nào.")
    b = body or DeXuatAnhXa()
    return _guard(jobs.start_de_xuat_anh_xa, domain, dung_llm=b.dung_llm, ids=b.ids, by=_nguoi(request).ten)


class RaSoatLech(BaseModel):
    dung_llm: bool = True


@app.post("/api/{domain}/anh-xa/ra-soat-lech")
def ra_soat_lech(request: Request, domain: str, body: RaSoatLech | None = None) -> dict:
    doc = _guard(store.load, domain)
    _khong_dang_de_xuat(domain)
    if not any(i.get("kind") == "anh_xa" and i.get("status") != "da_bo" for i in doc["items"]):
        raise HTTPException(400, "Chưa có ánh xạ nào để rà lệch cấu trúc.")
    b = body or RaSoatLech()
    return _guard(jobs.start_ra_soat_lech, domain, dung_llm=b.dung_llm, by=_nguoi(request).ten)


@app.post("/api/{domain}/nli")
def gan_nli(request: Request, domain: str) -> dict:
    """Gắn nhãn NLI (câu trích có kéo theo định nghĩa không) cho mục chưa có nhãn, chạy nền."""
    if not _guard(store.load, domain)["items"]:
        raise HTTPException(400, "Chưa có mục nào.")
    if not nli.san_sang():
        raise HTTPException(400, "Chưa cài gói nli (uv sync --extra nli).")
    return _guard(jobs.start_nli, domain, by=_nguoi(request).ten)


class Decision(BaseModel):
    item_id: str
    action: str
    changes: dict[str, str] | None = None
    note: str = ""
    giay: float | None = None
    phien: int | None = None  # số dòng lịch sử của mục lúc người duyệt mở; khác lúc ghi thì 409


@app.post("/api/{domain}/decide")
def decide(request: Request, domain: str, body: Decision) -> dict:
    nguoi = _nguoi(request)
    item = _guard(store.decide, domain, body.item_id, body.action, by=nguoi.ten, changes=body.changes,
                  note=body.note, giay=body.giay, phien=body.phien, quan_tri=nguoi.vai_tro == "quan_tri")
    return {"item": item, "summary": store.summary(domain)}


@app.get("/api/{domain}/thong-ke-duyet")
def thong_ke_duyet(request: Request, domain: str) -> dict:
    return _guard(store.thong_ke_duyet, domain)


class DuyetTatCa(BaseModel):
    ids: list[str] = Field(max_length=20_000)  # đúng các mục đang hiện trên màn hình người duyệt


@app.post("/api/{domain}/duyet-tat-ca")
def duyet_tat_ca(request: Request, domain: str, body: DuyetTatCa) -> dict:
    nguoi = _nguoi(request)
    kq = _guard(store.duyet_tat_ca, domain, body.ids, by=nguoi.ten, quan_tri=nguoi.vai_tro == "quan_tri")
    return {**kq, "summary": store.summary(domain)}


# --- miền và owner ---

@app.get("/api/{domain}/hang-cho")
def hang_cho(request: Request, domain: str) -> dict:
    """Mục chờ duyệt mà người đang dùng quyết định được: miền mình và hàng chung."""
    doc = _guard(store.load, domain)
    nguoi = _nguoi(request)
    return mien.hang_cho(doc, nguoi.ten, quan_tri=nguoi.vai_tro == "quan_tri")


class Owners(BaseModel):
    owners: dict[str, dict] = Field(max_length=200)


@app.put("/api/{domain}/owners")
def dat_owners(request: Request, domain: str, body: Owners) -> dict:
    _guard(store.load, domain)
    # Chế độ server: owner phải là tài khoản có thật và duyệt được. Chế độ local chỉ có một người (quản trị).
    co = {k: v.vai_tro for k, v in tai_khoan.doc().items()} if auth.che_do() == "server" else None
    return _guard(mien.dat_owners, domain, body.owners, tai_khoan_co=co)


@app.post("/api/{domain}/gan-mien")
def gan_mien(request: Request, domain: str) -> dict:
    """Gán miền cho mục chưa gán: luật trước, model sau (chạy nền)."""
    doc = _guard(store.load, domain)
    if not doc.get("owners"):
        raise HTTPException(400, "Bộ này chưa khai miền và owner.")
    return _guard(jobs.start_gan_mien, domain, by=_nguoi(request).ten)


class Freeze(BaseModel):
    note: str = ""


@app.post("/api/{domain}/versions")
def freeze(request: Request, domain: str, body: Freeze) -> dict:
    return _guard(store.freeze, domain, body.note, _nguoi(request).ten)


@app.get("/api/{domain}/diff")
def diff(request: Request, domain: str, a: int, b: int | None = None) -> dict:
    return _guard(store.diff, domain, a, b)


@app.get("/api/{domain}/graph")
def get_graph(request: Request, domain: str, version: str | None = None, chua_duyet: bool = False) -> dict:
    phien_ban: int | None = None
    if version is not None:
        if not re.fullmatch(r"[1-9]\d*", version):
            raise HTTPException(400, "Phiên bản phải là số nguyên dương.")
        phien_ban = int(version)
    return _guard(graph.du_lieu, domain, phien_ban, chua_duyet)


@app.get("/api/{domain}/versions/{n}.owl.ttl", response_class=PlainTextResponse)
def export_owl(request: Request, domain: str, n: int) -> PlainTextResponse:
    """Bản chốt dạng Turtle (OWL 2 tối thiểu: lớp, thuộc tính, domain/range)."""
    text = _guard(rdf.version_owl, domain, n)
    return PlainTextResponse(text, media_type="text/turtle",
                             headers={"content-disposition": f'attachment; filename="{domain}-v{n}.owl.ttl"'})


@app.get("/api/{domain}/versions/{n}.ttl", response_class=PlainTextResponse)
def export_ttl(request: Request, domain: str, n: int) -> PlainTextResponse:
    """Bản chốt dạng Turtle (SKOS + PROV-O), mỗi mục kèm câu trích nguồn."""
    text = _guard(rdf.version_ttl, domain, n)
    return PlainTextResponse(text, media_type="text/turtle",
                             headers={"content-disposition": f'attachment; filename="{domain}-v{n}.ttl"'})


@app.get("/api/{domain}/export.yaml", response_class=PlainTextResponse)
def export(request: Request, domain: str, version: int | None = None) -> PlainTextResponse:
    text = _guard(store.version_yaml, domain, version) if version else _guard(store.export_yaml, domain)
    name = f"{domain}-v{version}.yaml" if version else f"{domain}.yaml"
    return PlainTextResponse(text, media_type="application/x-yaml",
                             headers={"content-disposition": f'attachment; filename="{name}"'})
