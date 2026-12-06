"""Chế độ server: đăng nhập, phiên cookie, CSRF, bảng quyền, chặn đăng nhập sai, kiểm khởi động, ghi tên người."""
import json
import re
import time

import pytest
from fastapi.testclient import TestClient
from starlette.routing import Route

from studio import auth, extract, jobs, store, tai_khoan
from studio.app import app

URL = "https://studio.example.com"
MK = "mat-khau-du-dai-12"
KHOA_BI_MAT = "k" * 40
NGOAI = {"origin": URL}
TAI_LIEU_API = {"/openapi.json", "/docs", "/docs/oauth2-redirect", "/redoc"}
# Route trong bảng quyền nhưng chưa có trong app (plan cấu trúc dữ liệu chưa gộp).
CHUA_GOP = {("GET", "/api/cau-truc/ket-noi"), ("POST", "/api/{domain}/cau-truc/file"),
            ("POST", "/api/{domain}/cau-truc/ket-noi/{ten}"), ("POST", "/api/{domain}/cau-truc/luu")}


@pytest.fixture(autouse=True)
def _bang_sai_sach():
    auth.CHAN.xoa_het()
    yield
    auth.CHAN.xoa_het()


def _dat_server(monkeypatch):
    monkeypatch.setenv("ONTO_MODE", "server")
    monkeypatch.setenv("ONTO_SECRET_KEY", KHOA_BI_MAT)
    monkeypatch.setenv("ONTO_PUBLIC_URL", URL + "/")
    monkeypatch.setenv("ONTO_MODEL_PROVIDER", "anthropic")


@pytest.fixture
def server(monkeypatch):
    _dat_server(monkeypatch)
    tai_khoan.them("quan-tri", MK, "quan_tri")
    tai_khoan.them("duyet1", MK, "duyet", "Người Duyệt")
    tai_khoan.them("xem1", MK, "xem")
    store.create("thue", "Thuế hộ")
    with TestClient(app, base_url=URL) as c:
        yield c


def _dang_nhap(c, ten, mk=MK, **headers):
    return c.post("/api/dang-nhap", json={"ten": ten, "mat_khau": mk}, headers={**NGOAI, **headers})


def _vao(c, ten) -> dict:
    """Đăng nhập, trả header ghi (Origin + CSRF)."""
    r = _dang_nhap(c, ten)
    assert r.status_code == 200, r.text
    return {**NGOAI, "x-onto-csrf": r.json()["csrf"]}


def _phien(ten) -> tuple[str, dict]:
    """Cookie và header ghi cho một tài khoản, không qua bảng cookie của client."""
    v = auth.tao_cookie(tai_khoan.lay(ten))
    return v, {**NGOAI, "x-onto-csrf": auth.csrf_cua(v), "cookie": f"{auth.COOKIE}={v}"}


# --- chế độ local ---

@pytest.fixture
def local():
    with TestClient(app, base_url="http://127.0.0.1:8030") as c:  # chạy cả lifespan
        yield c


def test_local_phien(local):
    assert local.get("/api/phien").json() == {"che_do": "local", "ten": "nguoi-duyet", "ten_hien_thi": "",
                                              "vai_tro": "quan_tri", "csrf": ""}
    with TestClient(app, base_url="http://evil.example.com") as evil:
        assert evil.get("/api/phien").status_code == 403


def test_local_route_chi_cho_server_tu_choi(local):
    same = {"sec-fetch-site": "same-origin"}
    assert local.get("/api/tai-khoan").status_code == 400
    assert local.post("/api/dang-nhap", json={"ten": "a", "mat_khau": "b"}, headers=same).status_code == 400
    assert local.post("/api/dang-xuat", headers=same).status_code == 400


def test_local_head(local):
    store.create("thue", "Thuế hộ")
    for p in ("/", "/vendor/fonts.css", "/api/domains", "/api/thue", "/api/thue/export.yaml"):
        r = local.head(p)
        assert r.status_code == 200 and r.content == b"", (p, r.status_code)
    assert local.head("/vendor/khong-co.js").status_code == 404
    with TestClient(app, base_url="http://evil.example.com") as evil:
        assert evil.head("/api/domains").status_code == 403


def test_local_ghi_ten_nguoi_duyet(local, monkeypatch):
    c = local
    same = {"sec-fetch-site": "same-origin"}
    store.create("thue", "Thuế hộ")
    c.post("/api/thue/sources", files=[("files", ("a.md", "Bot không tự nộp.\n".encode()))], headers=same)
    monkeypatch.setattr(extract, "run_claude", lambda p: json.dumps({"items": []}))
    assert c.post("/api/thue/propose", json={}, headers=same).status_code == 200
    _cho_xong("thue")
    assert jobs.status("thue")["by"] == "nguoi-duyet"


def _cho_xong(domain):
    for _ in range(200):
        if jobs.status(domain)["state"] != "dang_chay":
            return
        time.sleep(0.02)
    raise AssertionError("việc đề xuất không xong")


# --- bảng quyền phủ mọi route ---

def test_moi_route_co_trong_bang_quyen():
    co = set()
    for r in app.routes:
        assert isinstance(r, Route), f"route lạ: {r!r}"
        if r.path in TAI_LIEU_API:
            continue
        for m in r.methods:
            m = "GET" if m == "HEAD" else m  # HEAD xét như GET
            co.add((m, r.path))
            assert (m, r.path) in auth.QUYEN, f"{m} {r.path} chưa có trong QUYEN"
    assert set(auth.QUYEN) - co <= CHUA_GOP  # bảng không giữ route đã bỏ
    assert set(auth.QUYEN.values()) <= {None, "xem", "duyet", "quan_tri"}


def test_bang_quyen_dung_spec():
    q = auth.QUYEN
    for k in [("GET", "/"), ("GET", "/vendor/{path:path}"), ("GET", "/dang-nhap"), ("POST", "/api/dang-nhap"),
              ("POST", "/api/dang-xuat")]:
        assert q[k] is None, k
    for k in [("GET", "/api/phien"), ("GET", "/api/domains"), ("GET", "/api/{domain}"),
              ("GET", "/api/{domain}/thong-ke-duyet"), ("GET", "/api/{domain}/graph"),
              ("GET", "/api/{domain}/diff"), ("GET", "/api/{domain}/export.yaml"),
              ("GET", "/api/cau-truc/ket-noi")]:
        assert q[k] == "xem", k
    for k in [("POST", "/api/{domain}/sources"), ("DELETE", "/api/{domain}/sources/{name}"),
              ("POST", "/api/{domain}/propose"), ("POST", "/api/{domain}/ra-soat"),
              ("POST", "/api/{domain}/decide"), ("POST", "/api/{domain}/versions"),
              ("POST", "/api/{domain}/cau-truc/file"), ("POST", "/api/{domain}/cau-truc/luu"),
              ("POST", "/api/{domain}/duyet-tat-ca"), ("POST", "/api/{domain}/nli")]:
        assert q[k] == "duyet", k
    for k in [("POST", "/api/domains"), ("POST", "/api/{domain}/cau-truc/ket-noi/{ten}")]:
        assert q[k] == "quan_tri", k
    tk = [k for k in q if k[1].startswith("/api/tai-khoan")]
    assert len(tk) == 5 and all(q[k] == "quan_tri" for k in tk)


def _route_hien_co():
    for r in app.routes:
        if r.path in TAI_LIEU_API:
            continue
        for m in sorted(r.methods):
            yield m, r.path
            if m == "GET":
                yield "HEAD", r.path  # HEAD xét quyền như GET


def _dien(path: str) -> str:
    gia_tri = {"domain": "thue", "name": "khong-co.md", "ten": "muc-tieu", "path": "fonts.css", "n": "1"}
    return re.sub(r"\{(\w+)(?::\w+)?\}", lambda m: gia_tri.get(m.group(1), "x"), path)


@pytest.mark.parametrize("method,path", list(_route_hien_co()))
def test_quyen_tung_route_tung_vai_tro(server, method, path):
    """Sinh từ QUYEN: chưa đăng nhập → 401; vai trò thấp hơn mức → 403; đủ mức → không 401/403."""
    can = auth.QUYEN[("GET" if method == "HEAD" else method, path)]
    url = _dien(path)
    tai_khoan.them("muc-tieu", MK, "xem")
    r = server.request(method, url, headers=NGOAI, json={})
    if can is None:
        assert r.status_code not in (401, 403), (url, r.status_code)
        return
    assert r.status_code == 401, (method, url, r.status_code)
    for ten, vai_tro in (("xem1", "xem"), ("duyet1", "duyet"), ("quan-tri", "quan_tri")):
        _, h = _phien(ten)
        r = server.request(method, url, headers=h, json={})
        if method == "HEAD":
            assert r.content == b""
        if tai_khoan.CAP[vai_tro] < tai_khoan.CAP[can]:
            assert r.status_code == 403, (ten, method, url, r.status_code)
        else:
            assert r.status_code not in (401, 403), (ten, method, url, r.status_code, r.text)


def test_tai_lieu_api_tat_o_server(server):
    for p in TAI_LIEU_API - {"/docs/oauth2-redirect"}:
        assert server.get(p).status_code == 404, p


# --- Review Focus 1: phiên ---

def test_chua_dang_nhap(server):
    assert server.get("/api/domains").status_code == 401
    assert server.get("/api/phien").status_code == 401
    r = server.get("/", follow_redirects=False)
    assert r.status_code in (302, 303, 307) and r.headers["location"] == "/dang-nhap"
    assert server.get("/dang-nhap").status_code == 200


def test_dang_nhap_va_phien(server):
    r = _dang_nhap(server, "duyet1")
    assert r.status_code == 200
    body = r.json()
    assert body["ten"] == "duyet1" and body["vai_tro"] == "duyet" and body["csrf"]
    sc = r.headers["set-cookie"].lower()
    assert "httponly" in sc and "secure" in sc and "samesite=strict" in sc and "max-age=43200" in sc
    assert MK not in r.text and "argon2" not in r.text
    p = server.get("/api/phien").json()
    assert p == {"che_do": "server", "ten": "duyet1", "ten_hien_thi": "Người Duyệt", "vai_tro": "duyet",
                 "csrf": body["csrf"]}
    assert server.get("/", follow_redirects=False).status_code == 200


def test_cookie_insecure(server, monkeypatch):
    monkeypatch.setenv("ONTO_COOKIE_INSECURE", "1")
    assert "secure" not in _dang_nhap(server, "xem1").headers["set-cookie"].lower()


def test_cookie_sua_mot_ky_tu(server):
    v, h = _phien("xem1")
    assert server.get("/api/domains", headers=h).status_code == 200
    b64 = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_"
    for i in (0, len(v) // 2, len(v) - 1):
        # Lật bit cao nhất của ký tự base64: ký tự cuối của chuỗi không đệm có vài bit thấp chỉ để đệm, đổi "B" thành
        # "A" ở đó không đổi byte nào sau khi giải mã (test cũ hỏng ngẫu nhiên khoảng 1/3 lần vì vậy).
        doi = v[:i] + (b64[b64.index(v[i]) ^ 32] if v[i] in b64 else "A") + v[i + 1:]
        assert server.get("/api/domains", headers={"cookie": f"{auth.COOKIE}={doi}"}).status_code == 401, i


def test_cookie_khoa_ky_khac(server, monkeypatch):
    v, h = _phien("xem1")
    monkeypatch.setenv("ONTO_SECRET_KEY", "z" * 40)
    assert server.get("/api/domains", headers=h).status_code == 401


@pytest.mark.parametrize("doi", ["khoa", "vai_tro", "mat_khau"])
def test_phien_cu_401_ngay_cung_giay(server, doi):
    _, h = _phien("duyet1")
    assert server.get("/api/domains", headers=h).status_code == 200
    if doi == "khoa":
        tai_khoan.khoa("duyet1", True)
    elif doi == "vai_tro":
        tai_khoan.doi_vai_tro("duyet1", "quan_tri")  # cả nâng vai trò cũng làm phiên cũ hết hiệu lực
    else:
        tai_khoan.doi_mat_khau("duyet1", "mat-khau-moi-dai-12")
    assert server.get("/api/domains", headers=h).status_code == 401


def test_tai_khoan_bi_xoa_khoi_file(server, data):
    _, h = _phien("xem1")
    f = data / "nguoi-dung.json"
    d = json.loads(f.read_text())
    del d["tai_khoan"]["xem1"]
    f.write_text(json.dumps(d))
    assert server.get("/api/domains", headers=h).status_code == 401


def test_phien_qua_12_gio(server, monkeypatch):
    _, h = _phien("xem1")
    that = time.time()
    monkeypatch.setattr(auth, "_gio", lambda: that + 12 * 3600 + 5)
    assert server.get("/api/domains", headers=h).status_code == 401


def test_vai_tro_lay_tu_file(server):
    _, h = _phien("xem1")
    assert server.post("/api/thue/versions", json={}, headers=h).status_code == 403
    tai_khoan.doi_vai_tro("xem1", "duyet")
    _, h = _phien("xem1")
    assert server.post("/api/thue/versions", json={}, headers=h).status_code != 403


def test_dang_xuat(server):
    h = _vao(server, "xem1")
    assert server.post("/api/dang-xuat", headers=h).status_code == 200
    assert server.get("/api/domains").status_code == 401


# --- Review Focus 2: vai trò ---

def test_xem_khong_ghi_duoc(server):
    _, h = _phien("xem1")
    bo = {"sec-fetch-site": "same-origin", **h}
    assert server.post("/api/thue/decide", json={"item_id": "a", "action": "dong_y"}, headers=bo).status_code == 403
    assert server.post("/api/thue/propose", json={}, headers=bo).status_code == 403
    assert server.post("/api/thue/versions", json={}, headers=bo).status_code == 403
    assert server.post("/api/thue/sources", files=[("files", ("a.md", b"x"))], headers=bo).status_code == 403
    assert server.delete("/api/thue/sources/a.md", headers=bo).status_code == 403
    assert server.post("/api/domains", json={"domain": "moi"}, headers=bo).status_code == 403
    assert server.get("/api/thue", headers=h).status_code == 200


def test_duyet_khong_vao_route_quan_tri(server):
    _, h = _phien("duyet1")
    assert server.post("/api/domains", json={"domain": "moi"}, headers=h).status_code == 403
    assert server.get("/api/tai-khoan", headers=h).status_code == 403
    assert server.post("/api/tai-khoan", json={"ten": "ke-gian", "mat_khau": MK, "vai_tro": "quan_tri"},
                       headers=h).status_code == 403
    assert server.post("/api/tai-khoan/duyet1/vai-tro", json={"vai_tro": "quan_tri"}, headers=h).status_code == 403
    assert tai_khoan.lay("duyet1").vai_tro == "duyet" and tai_khoan.lay("ke-gian") is None


# --- Review Focus 3: CSRF ---

def test_csrf(server):
    h = _vao(server, "quan-tri")
    body = {"domain": "moi"}
    assert server.post("/api/domains", json=body, headers=NGOAI).status_code == 403  # thiếu header
    assert server.post("/api/domains", json=body, headers={**h, "x-onto-csrf": "sai"}).status_code == 403
    _, khac = _phien("quan-tri")  # CSRF của phiên khác (cùng tài khoản)
    assert server.post("/api/domains", json=body, headers={**NGOAI, "x-onto-csrf": khac["x-onto-csrf"]}).status_code == 403
    assert server.post("/api/domains", json=body, headers={**h, "origin": "https://evil.example.com"}).status_code == 403
    assert server.post("/api/domains", json=body, headers={**h, "origin": "null"}).status_code == 403
    assert server.post("/api/domains", json=body, headers={**h, "sec-fetch-site": "cross-site"}).status_code == 403
    assert server.delete("/api/thue/sources/a.md", headers={**h, "origin": "http://studio.example.com"}).status_code == 403
    assert "moi" not in [d["domain"] for d in store.domains()]
    # Origin chuẩn hoá: cổng mặc định, chữ hoa → vẫn khớp; không có Origin (curl) mà đúng CSRF → được.
    assert server.post("/api/domains", json=body, headers={**h, "origin": "https://STUDIO.example.com:443"}).status_code == 200
    assert server.post("/api/domains", json={"domain": "moi2"}, headers={"x-onto-csrf": h["x-onto-csrf"]}).status_code == 200


def test_dang_nhap_tu_trang_khac(server):
    assert _dang_nhap(server, "xem1", origin="https://evil.example.com").status_code == 403
    assert _dang_nhap(server, "xem1", **{"sec-fetch-site": "cross-site"}).status_code == 403


def test_doc_api_tu_trang_khac(server):
    _, h = _phien("xem1")
    assert server.get("/api/domains", headers={**h, "sec-fetch-site": "cross-site"}).status_code == 403


@pytest.mark.parametrize("sfs", ["same-site", "none", "cross-site"])
def test_sec_fetch_site_chi_same_origin(server, sfs):
    """Trang ở tên miền con cùng site cũng gửi kèm cookie: API và việc ghi chỉ nhận same-origin hoặc không có."""
    _, h = _phien("quan-tri")
    assert server.get("/api/domains", headers={**h, "sec-fetch-site": sfs}).status_code == 403
    assert server.post("/api/domains", json={"domain": "moi"}, headers={**h, "sec-fetch-site": sfs}).status_code == 403
    assert _dang_nhap(server, "xem1", **{"sec-fetch-site": sfs}).status_code == 403
    assert server.get("/api/domains", headers={**h, "sec-fetch-site": "same-origin"}).status_code == 200
    assert server.get("/dang-nhap", headers={"sec-fetch-site": sfs}).status_code == 200  # trang mở từ liên kết được


def test_server_head(server):
    for p in ("/api/domains", "/api/thue", "/api/phien"):
        assert server.head(p).status_code == 401, p
    _, h = _phien("xem1")
    r = server.head("/api/thue", headers=h)
    assert r.status_code == 200 and r.content == b""
    assert server.head("/", follow_redirects=False).status_code == 303
    assert server.head("/vendor/fonts.css").status_code == 200


# --- đăng nhập sai ---

def test_thong_bao_giong_nhau(server):
    a = _dang_nhap(server, "khong-co-ai")
    b = _dang_nhap(server, "xem1", "sai-mat-khau-12345")
    assert a.status_code == b.status_code == 401
    assert a.json() == b.json() == {"detail": "Tên hoặc mật khẩu không đúng."}
    tai_khoan.khoa("xem1", True)
    c = _dang_nhap(server, "xem1")
    assert c.status_code == 401 and c.json() == a.json()


def test_chan_sau_5_lan_sai(server, monkeypatch):
    bay_gio = [time.time()]
    monkeypatch.setattr(auth, "_gio", lambda: bay_gio[0])
    for _ in range(5):
        assert _dang_nhap(server, "xem1", "sai-mat-khau-12345").status_code == 401
    assert _dang_nhap(server, "xem1").status_code == 429  # đúng mật khẩu vẫn bị chặn
    assert _dang_nhap(server, "duyet1").status_code == 200  # tên khác cùng IP không bị
    bay_gio[0] += 15 * 60 + 1
    assert _dang_nhap(server, "xem1").status_code == 200


def test_sai_ngoai_cua_so_khong_cong_don(server, monkeypatch):
    bay_gio = [time.time()]
    monkeypatch.setattr(auth, "_gio", lambda: bay_gio[0])
    for _ in range(4):
        _dang_nhap(server, "xem1", "sai-mat-khau-12345")
    bay_gio[0] += 15 * 60 + 1
    for _ in range(4):
        _dang_nhap(server, "xem1", "sai-mat-khau-12345")
    assert _dang_nhap(server, "xem1").status_code == 200


def test_chan_theo_ip_qua_proxy_tin_cay(server, monkeypatch):
    sai = "sai-mat-khau-12345"
    # Không tin proxy: X-Forwarded-For bị bỏ qua, mọi lần sai tính cho cùng địa chỉ kết nối.
    for i in range(5):
        _dang_nhap(server, "xem1", sai, **{"x-forwarded-for": f"10.0.0.{i}"})
    assert _dang_nhap(server, "xem1", **{"x-forwarded-for": "10.0.0.99"}).status_code == 429
    auth.CHAN.xoa_het()
    monkeypatch.setenv("ONTO_TRUSTED_PROXY", "testclient")  # địa chỉ kết nối của TestClient
    for _ in range(5):
        _dang_nhap(server, "xem1", sai, **{"x-forwarded-for": "1.2.3.4, 10.0.0.1"})
    assert _dang_nhap(server, "xem1", **{"x-forwarded-for": "10.0.0.1"}).status_code == 429
    assert _dang_nhap(server, "xem1", **{"x-forwarded-for": "10.0.0.2"}).status_code == 200


def test_bang_chan_toi_da_10000():
    for i in range(auth.BANG_TOI_DA + 50):
        auth.CHAN.thu((f"u{i}", f"ip{i}"))
    assert len(auth.CHAN) == auth.BANG_TOI_DA
    assert auth.CHAN.thu((f"u{auth.BANG_TOI_DA + 49}", f"ip{auth.BANG_TOI_DA + 49}"))  # mục mới nhất còn giữ


def _chan(khoa):
    for _ in range(auth.SAI_TOI_DA):
        assert auth.CHAN.thu(khoa)
    assert not auth.CHAN.thu(khoa)


def test_tran_bang_tu_mot_ip_khong_go_duoc_chan():
    _chan(("qt", "9.9.9.9"))
    for i in range(auth.BANG_TOI_DA + 100):
        auth.CHAN.thu((f"gia{i}", "9.9.9.9"))
    assert not auth.CHAN.thu(("qt", "9.9.9.9"))


def test_tran_bang_tu_nhieu_ip_khong_go_duoc_chan():
    _chan(("qt", "9.9.9.9"))
    for i in range(auth.BANG_TOI_DA + 100):
        auth.CHAN.thu((f"gia{i}", f"10.{i // 65536}.{i // 256 % 256}.{i % 256}"))
    assert not auth.CHAN.thu(("qt", "9.9.9.9"))


def test_bang_day_toan_muc_bi_chan_thi_tu_choi(monkeypatch):
    monkeypatch.setattr(auth, "BANG_TOI_DA", 20)
    for i in range(20):
        _chan((f"u{i}", f"ip{i}"))
    assert not auth.CHAN.thu(("moi", "ip-moi"))  # không bỏ mục đang chặn để nhận mục mới
    assert not auth.CHAN.thu(("u0", "ip0"))


def test_gioi_han_lan_sai_theo_ip(monkeypatch):
    bay_gio = [time.time()]
    monkeypatch.setattr(auth, "_gio", lambda: bay_gio[0])
    for i in range(auth.SAI_TOI_DA_MOI_IP):
        assert auth.CHAN.thu((f"ten{i}", "8.8.8.8"))
    assert not auth.CHAN.thu(("ten-khac", "8.8.8.8"))
    assert auth.CHAN.thu(("ten-khac", "8.8.4.4"))
    bay_gio[0] += 15 * 60 + 1
    assert auth.CHAN.thu(("ten-khac", "8.8.8.8"))


def test_ten_co_khoang_trang_cung_mot_muc(server):
    for ten in ("xem1", " xem1", "xem1 ", "\txem1", " xem1\n"):
        assert _dang_nhap(server, ten, "sai-mat-khau-12345").status_code == 401
    assert _dang_nhap(server, "xem1").status_code == 429


# --- khởi động ---

@pytest.mark.parametrize("bo,loi", [
    ("ONTO_SECRET_KEY", "ONTO_SECRET_KEY"),
    ("ONTO_PUBLIC_URL", "ONTO_PUBLIC_URL"),
    ("ONTO_MODEL_PROVIDER", "claude_cli"),
])
def test_khoi_dong_thieu_cau_hinh(monkeypatch, bo, loi):
    _dat_server(monkeypatch)
    monkeypatch.delenv(bo)
    with pytest.raises(RuntimeError, match=loi):
        with TestClient(app, base_url=URL):
            pass


@pytest.mark.parametrize("bien,gia_tri", [("ONTO_SECRET_KEY", "ngan-qua"), ("ONTO_PUBLIC_URL", "studio.example.com"),
                                          ("ONTO_MODEL_PROVIDER", "claude_cli"), ("ONTO_MODE", "sever")])
def test_khoi_dong_cau_hinh_sai(monkeypatch, bien, gia_tri):
    _dat_server(monkeypatch)
    monkeypatch.setenv(bien, gia_tri)
    with pytest.raises(RuntimeError, match=bien if bien != "ONTO_MODEL_PROVIDER" else "claude_cli"):
        with TestClient(app, base_url=URL):
            pass


def test_chua_co_quan_tri(monkeypatch):
    _dat_server(monkeypatch)
    tai_khoan.them("xem1", MK, "xem")
    with TestClient(app, base_url=URL) as c:
        r = c.get("/api/phien")
        assert r.status_code == 200
        j = r.json()
        assert j["che_do"] == "server" and j["can_tao_quan_tri"] is True
        assert "onto-user add" in j["huong_dan"] and "--vai-tro quan_tri" in j["huong_dan"]
        assert c.get("/api/domains").status_code == 401


def test_tao_quan_tri_dau_tien_luc_khoi_dong(monkeypatch, tmp_path):
    _dat_server(monkeypatch)
    f = tmp_path / "mk"
    f.write_text(MK + "\n")
    monkeypatch.setenv("ONTO_INIT_ADMIN_USER", "admin")
    monkeypatch.setenv("ONTO_INIT_ADMIN_PASSWORD_FILE", str(f))
    with TestClient(app, base_url=URL) as c:
        assert _dang_nhap(c, "admin").json()["vai_tro"] == "quan_tri"


# --- Review Focus 5 và route tài khoản ---

def test_quan_tri_quan_ly_tai_khoan(server):
    h = _vao(server, "quan-tri")
    r = server.post("/api/tai-khoan", json={"ten": "moi1", "mat_khau": MK, "vai_tro": "xem", "ten_hien_thi": "Mới"},
                    headers=h)
    assert r.status_code == 200
    ds = server.get("/api/tai-khoan").json()
    assert {t["ten"] for t in ds} == {"quan-tri", "duyet1", "xem1", "moi1"}
    assert "mat_khau_bam" not in json.dumps(ds) and "argon2" not in json.dumps(ds)
    _, h_moi = _phien("moi1")
    assert server.post("/api/tai-khoan/moi1/vai-tro", json={"vai_tro": "duyet"}, headers=h).status_code == 200
    assert tai_khoan.lay("moi1").vai_tro == "duyet"
    assert server.get("/api/domains", headers={"cookie": h_moi["cookie"]}).status_code == 401
    assert server.post("/api/tai-khoan/moi1/khoa", json={"khoa": True}, headers=h).status_code == 200
    assert tai_khoan.lay("moi1").khoa is True
    assert server.post("/api/tai-khoan/moi1/khoa", json={"khoa": False}, headers=h).status_code == 200
    assert server.post("/api/tai-khoan/moi1/mat-khau", json={"mat_khau": "mat-khau-moi-dai-12"},
                       headers=h).status_code == 200
    assert server.post("/api/tai-khoan", json={"ten": "x", "mat_khau": MK, "vai_tro": "xem"},
                       headers=h).status_code == 400  # tên không hợp lệ
    assert _dang_nhap(server, "moi1", "mat-khau-moi-dai-12").status_code == 200


def test_quan_tri_tu_doi_mat_khau_van_giu_phien(server):
    h = _vao(server, "quan-tri")
    assert server.post("/api/tai-khoan/quan-tri/mat-khau", json={"mat_khau": "mat-khau-moi-dai-12"},
                       headers=h).status_code == 200
    p = server.get("/api/phien")
    assert p.status_code == 200
    h = {**NGOAI, "x-onto-csrf": p.json()["csrf"]}
    assert server.post("/api/domains", json={"domain": "moi"}, headers=h).status_code == 200


def test_khong_tu_khoa_khong_tu_doi_vai_tro(server):
    h = _vao(server, "quan-tri")
    assert server.post("/api/tai-khoan/quan-tri/khoa", json={"khoa": True}, headers=h).status_code == 400
    assert server.post("/api/tai-khoan/quan-tri/vai-tro", json={"vai_tro": "xem"}, headers=h).status_code == 400
    assert tai_khoan.lay("quan-tri").vai_tro == "quan_tri" and not tai_khoan.lay("quan-tri").khoa


def test_quan_tri_cuoi_cung_qua_http(server, monkeypatch):
    """A khoá được B khi còn hai quản trị. Nếu A bị khoá (tiến trình khác, giữa lúc kiểm quyền và lúc làm) thì B là
    quản trị cuối cùng: luật của tai_khoan từ chối, qua _guard ra 400."""
    from studio import app as app_mod
    tai_khoan.them("qt-b", MK, "quan_tri")
    tai_khoan.them("qt-c", MK, "quan_tri")
    _, a = _phien("quan-tri")
    assert server.post("/api/tai-khoan/qt-c/khoa", json={"khoa": True}, headers=a).status_code == 200
    goc = app_mod._khong_phai_minh

    def kem_khoa_a(request, ten):
        goc(request, ten)
        tai_khoan.khoa("quan-tri", True)

    monkeypatch.setattr(app_mod, "_khong_phai_minh", kem_khoa_a)
    for url, body in (("/api/tai-khoan/qt-b/khoa", {"khoa": True}), ("/api/tai-khoan/qt-b/vai-tro", {"vai_tro": "xem"})):
        tai_khoan.khoa("quan-tri", False)
        _, a = _phien("quan-tri")
        r = server.post(url, json=body, headers=a)
        assert r.status_code == 400 and "cuối cùng" in r.json()["detail"], r.text
    b = tai_khoan.lay("qt-b")
    assert b.vai_tro == "quan_tri" and not b.khoa


def test_quan_tri_cuoi_cung(server):
    tai_khoan.them("qt2", MK, "quan_tri")
    h = _vao(server, "qt2")
    # Còn hai quản trị: hạ một người được; người còn lại là quản trị cuối cùng.
    assert server.post("/api/tai-khoan/quan-tri/vai-tro", json={"vai_tro": "duyet"}, headers=h).status_code == 200
    with pytest.raises(ValueError):
        tai_khoan.khoa("qt2", True)
    with pytest.raises(ValueError):
        tai_khoan.doi_vai_tro("qt2", "xem")
    # Qua API, quản trị cuối cùng cũng không bị khoá hay hạ (chặn tự khoá; luật quản trị cuối cùng ở tai_khoan).
    assert server.post("/api/tai-khoan/qt2/khoa", json={"khoa": True}, headers=h).status_code == 400
    assert server.post("/api/tai-khoan/qt2/vai-tro", json={"vai_tro": "xem"}, headers=h).status_code == 400
    assert tai_khoan.lay("qt2").vai_tro == "quan_tri"


# --- ghi tên người ---

def test_ghi_ten_nguoi_dang_nhap(server, monkeypatch):
    h = _vao(server, "duyet1")
    up = server.post("/api/thue/sources", files=[("files", ("a.md", "Bot không bao giờ tự nộp tờ khai.\n".encode()))],
                     headers=h)
    assert up.status_code == 200
    item = {"id": "khong_nop", "kind": "luat", "name": "Không tự nộp", "quote": "Bot không bao giờ tự nộp tờ khai."}
    monkeypatch.setattr(extract, "run_claude", lambda p: json.dumps({"items": [item]}))
    assert server.post("/api/thue/propose", json={}, headers=h).status_code == 200
    assert jobs.status("thue")["by"] == "duyet1" or jobs.status("thue")["state"] != "dang_chay"
    _cho_xong("thue")
    assert jobs.status("thue")["by"] == "duyet1"
    r = server.post("/api/thue/decide", json={"item_id": "khong_nop", "action": "dong_y"}, headers=h)
    assert r.json()["item"]["history"][-1]["by"] == "duyet1"
    v = server.post("/api/thue/versions", json={"note": "đợt 1"}, headers=h).json()
    assert v["by"] == "duyet1"


def test_jobs_start_by(data):
    store.create("a", "A")
    jobs.start("a", runner=lambda p: json.dumps({"items": []}), by="lan")
    _cho_xong("a")
    assert jobs.status("a")["by"] == "lan"
    assert json.loads((data / "a" / "last_job.json").read_text())["by"] == "lan"
