import json
import time

import pytest
from fastapi.testclient import TestClient

from studio import config, extract, mcp_log, store
from studio.app import app

SAME = {"sec-fetch-site": "same-origin"}


@pytest.fixture
def c():
    return TestClient(app, base_url="http://127.0.0.1:8030")


def test_local_only():
    evil = TestClient(app, base_url="http://evil.example.com")
    assert evil.get("/").status_code == 403
    assert evil.post("/api/domains", json={"domain": "x"}, headers=SAME).status_code == 403


def test_cross_site_write_blocked(c):
    assert c.post("/api/domains", json={"domain": "x"}, headers={"sec-fetch-site": "cross-site"}).status_code == 403


def test_full_flow(c, monkeypatch):
    assert "Ontology Studio" in c.get("/").text
    assert c.post("/api/domains", json={"domain": "thue", "title": "Thuế hộ"}, headers=SAME).status_code == 200
    up = c.post("/api/thue/sources", files=[("files", ("quy dinh.md", "Bot không bao giờ tự nộp tờ khai.\n".encode()))],
                headers=SAME)
    assert up.status_code == 200 and up.json()["added"][0]["name"] == "quy-dinh.md"
    item = {"id": "khong_nop", "kind": "luat", "name": "Không tự nộp", "quote": "Bot không bao giờ tự nộp tờ khai."}
    monkeypatch.setattr(extract, "run_claude", lambda p: json.dumps({"items": [item]}))
    assert c.post("/api/thue/propose", json={}, headers=SAME).status_code == 200
    for _ in range(50):
        board = c.get("/api/thue").json()
        if board["job"]["state"] != "dang_chay":
            break
        time.sleep(0.05)
    assert board["job"]["state"] == "xong" and board["summary"]["de_xuat"] == 1
    r = c.post("/api/thue/decide", json={"item_id": "khong_nop", "action": "dong_y"}, headers=SAME)
    assert r.json()["item"]["status"] == "da_duyet"
    assert c.post("/api/thue/versions", json={"note": "đợt 1"}, headers=SAME).json()["version"] == 1
    y = c.get("/api/thue/export.yaml?version=1")
    assert y.status_code == 200 and "Không tự nộp" in y.text
    assert c.get("/api/thue/diff?a=1").json() == {"added": [], "removed": [], "changed": []}
    assert c.delete("/api/thue/sources/quy-dinh.md", headers=SAME).json() == {"ok": True}


def test_errors_are_400(c):
    assert c.get("/api/khong-co").status_code == 400
    c.post("/api/domains", json={"domain": "a"}, headers=SAME)
    assert c.post("/api/a/propose", json={}, headers=SAME).status_code == 400  # chưa có tài liệu
    assert c.post("/api/a/sources", files=[("files", ("x.exe", b"1"))], headers=SAME).status_code == 400


def test_mcp_misses(c):
    store.create("thue", "Thuế hộ")
    store.add_items("thue", [{"id": "ho_so", "kind": "thuc_the", "name": "Hồ sơ", "definition": "Tập tài liệu."}])
    store.decide("thue", "ho_so", "dong_y", by="tester")
    store.freeze("thue", "v1", "tester")

    mcp_log.ghi("thue", "tim", {"tu_khoa": "đại lý"}, 1, 0)
    misses = c.get("/api/thue").json()["mcp_misses"]
    assert len(misses) == 1
    assert misses[0]["tu_khoa"] == "đại lý"
    assert misses[0]["so_lan"] == 1
    assert "lan_cuoi" in misses[0]

    store.add_items("thue", [{"id": "dai_ly_thue", "kind": "thuc_the", "name": "Đại lý thuế",
                              "definition": "Đơn vị làm thủ tục thuế."}])
    store.decide("thue", "dai_ly_thue", "dong_y", by="tester")
    store.freeze("thue", "v2", "tester")
    assert c.get("/api/thue").json()["mcp_misses"] == []


def test_mcp_misses_chua_chot(c):
    store.create("moi", "Bộ mới")
    assert c.get("/api/moi").json()["mcp_misses"] == []


def test_mcp_cmd(c):
    store.create("thue", "Thuế hộ")
    cmd = c.get("/api/thue").json()["mcp_cmd"]
    assert cmd.startswith("claude mcp add ontology-studio -- uv --directory ")
    assert str(config.ROOT) in cmd
    assert cmd.endswith(" run onto-mcp")


def test_chua_chot_dem_thay_doi_agent_chua_thay(c):
    store.create("dem", "Đếm")
    item = lambda i, k="thuc_the", **kw: dict({"id": i, "kind": k, "name": i, "definition": "", "certainty": "chac",  # noqa: E731
                                               "note": "", "source": {"file": "a.md", "line": 1, "quote": "q"}}, **kw)
    store.add_items("dem", [item("a"), item("b"), item("c"), item("r", "quan_he", **{"from": "a", "to": "c"})])
    assert c.get("/api/dem").json()["chua_chot"] == 0          # chưa có bản nào
    store.decide("dem", "a", "dong_y", by="t")
    store.freeze("dem", "", by="t")
    assert c.get("/api/dem").json()["chua_chot"] == 0          # vừa chốt
    store.decide("dem", "r", "dong_y", by="t")                  # quan hệ treo (c chưa duyệt): agent không bao giờ thấy
    assert c.get("/api/dem").json()["chua_chot"] == 0
    store.decide("dem", "b", "dong_y", by="t")                  # một mục duyệt sau bản 1
    assert c.get("/api/dem").json()["chua_chot"] == 1
    store.freeze("dem", "", by="t")
    assert c.get("/api/dem").json()["chua_chot"] == 0


def test_board_co_model(c, monkeypatch):
    store.create("m", "Model")
    monkeypatch.setenv("ONTO_MODEL_PROVIDER", "deepseek")
    monkeypatch.setenv("DEEPSEEK_API_KEY", "sk-bi-mat")
    r = c.get("/api/m")
    assert r.status_code == 200
    assert "sk-bi-mat" not in r.text
    m = r.json()["model"]
    assert set(m) >= {"nha_cung_cap", "model", "gui_toi", "loi"}
    assert m["nha_cung_cap"] == "deepseek"
    assert m["gui_toi"] == "api.deepseek.com"
    assert m["loi"] == ""


def test_board_khi_provider_sai(c, monkeypatch):
    store.create("ms", "Model sai")
    monkeypatch.setenv("ONTO_MODEL_PROVIDER", "openai")
    r = c.get("/api/ms")
    assert r.status_code == 200
    assert r.json()["model"]["loi"] != ""


# ---------- cấu trúc dữ liệu (file, database qua MCP) ----------

import os  # noqa: E402
import sqlite3  # noqa: E402
import sys  # noqa: E402
from pathlib import Path  # noqa: E402

from studio import app as app_mod, cau_truc, db_mcp, sources  # noqa: E402

SDT = "0912345678"
MAY_CHU_GIA = str(Path(__file__).with_name("may_chu_db_gia.py").resolve())


def _nguon(tmp_path, ten="kho-mau", **kw) -> Path:
    """Khai một kết nối tới máy chủ MCP giả đọc một database SQLite mẫu (3 bảng, có khoá ngoại)."""
    db = tmp_path / "mau.sqlite"
    if not db.exists():
        con = sqlite3.connect(db)
        con.executescript(
            "CREATE TABLE khach_hang (ma_kh INTEGER PRIMARY KEY, ten TEXT NOT NULL, sdt TEXT);"
            "CREATE TABLE hoa_don (ma_hd INTEGER PRIMARY KEY, ma_kh INTEGER NOT NULL REFERENCES khach_hang(ma_kh));"
            "CREATE TABLE dong_hd (ma_hd INTEGER REFERENCES hoa_don(ma_hd), so_luong INTEGER);"
            f"INSERT INTO khach_hang VALUES (1, 'An', '{SDT}');")
        con.commit()
        con.close()
    cfg = {"loai": "sqlite", "lenh": [sys.executable, MAY_CHU_GIA], "cong_cu": "execute_sql", "tham_so_sql": "sql",
           "bien_moi_truong": ["GIA_SQLITE", "GIA_LOG"]}
    cfg.update(kw)
    p = Path(os.environ["ONTO_DB_SOURCES"])
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({ten: cfg}), encoding="utf-8")
    return db


@pytest.fixture
def dem_doc(monkeypatch):
    """Thay db_mcp.doc bằng bộ đếm: không tiến trình con nào được tạo nếu số lần gọi là 0."""
    goi = []

    def gia(ten, **kw):
        goi.append(ten)
        return cau_truc.CauTruc([cau_truc.Bang("b", [cau_truc.Cot("c", "int", False, True)])], [], "sqlite")
    monkeypatch.setattr(db_mcp, "doc", gia)
    return goi


class _Dem:
    """Bọc luồng tệp, đếm số byte đã đọc."""

    def __init__(self, f):
        self.f, self.da_doc = f, 0

    def read(self, n=-1):
        b = self.f.read(n)
        self.da_doc += len(b)
        return b

    def readline(self, n=-1):
        b = self.f.readline(n)
        self.da_doc += len(b)
        return b


def test_cau_truc_file_csv_roi_luu(c, data):
    store.create("kho", "Kho")
    csv_ = f"ma_kh,ten,sdt\n1,An,{SDT}\n".encode()
    r = c.post("/api/kho/cau-truc/file", files={"file": ("khach hang.csv", csv_)}, headers=SAME)
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["bang"] == [{"ten": "khach hang", "so_cot": 3}] and j["ma"] and j["cau_bo_qua"] == {}
    assert SDT not in r.text
    assert not any(sources.listing("kho"))  # chưa lưu
    r = c.post("/api/kho/cau-truc/luu", json={"ma": j["ma"], "chon": []}, headers=SAME)
    assert r.status_code == 200, r.text
    ds = sources.listing("kho")
    assert len(ds) == 1 and ds[0]["cau_truc"] and ds[0]["so_bang"] == 1 and ds[0]["so_cot"] == 3
    for f in data.rglob("*"):
        if f.is_file():
            assert SDT.encode() not in f.read_bytes()
    # mã đã dùng không dùng lại được
    assert c.post("/api/kho/cau-truc/luu", json={"ma": j["ma"]}, headers=SAME).status_code == 400


def test_cau_truc_file_sql_va_json(c):
    store.create("kho", "Kho")
    sql = (b"CREATE TABLE kh (ma INT PRIMARY KEY, ten NVARCHAR(50));\n"
           b"CREATE TABLE hd (ma INT PRIMARY KEY, ma_kh INT REFERENCES kh(ma));\n"
           b"INSERT INTO kh VALUES (1, '0912345678');\n")
    r = c.post("/api/kho/cau-truc/file", files={"file": ("ban.sql", sql)}, headers=SAME)
    assert r.status_code == 200, r.text
    assert r.json()["cau_bo_qua"] == {"INSERT": 1} and SDT not in r.text
    assert [b["ten"] for b in r.json()["bang"]] == ["kh", "hd"]
    js = json.dumps([{"ma": 1, "sdt": SDT, "dia_chi": {"tinh": "HN"}}]).encode()
    r = c.post("/api/kho/cau-truc/file", files={"file": ("kh.json", js)}, headers=SAME)
    assert r.status_code == 200 and r.json()["bang"] == [{"ten": "kh", "so_cot": 3}] and SDT not in r.text
    assert c.post("/api/kho/cau-truc/file", files={"file": ("a.exe", b"x")}, headers=SAME).status_code == 400
    assert c.post("/api/kho/cau-truc/file", files={"file": ("a.json", b"x" * (300 * 1024))},
                  headers=SAME).status_code == 400


def test_cau_truc_sql_lon_khong_doc_qua_gioi_han(c, monkeypatch):
    store.create("kho", "Kho")
    nhan = []
    goc = cau_truc.doc_sql
    monkeypatch.setattr(cau_truc, "doc_sql", lambda ten, b: (nhan.append(len(b)), goc(ten, b))[1])
    lon = b"-- " + b"x" * (50 * 1024 * 1024)
    r = c.post("/api/kho/cau-truc/file", files={"file": ("lon.sql", lon)}, headers=SAME)
    assert r.status_code == 400
    assert nhan == [5 * 1024 * 1024 + 1]


def test_cau_truc_json_lon_khong_doc_qua_gioi_han(c, monkeypatch):
    store.create("kho", "Kho")
    nhan = []
    goc = cau_truc.doc_json
    monkeypatch.setattr(cau_truc, "doc_json", lambda ten, b: (nhan.append(len(b)), goc(ten, b))[1])
    lon = b"[" + b" " * (20 * 1024 * 1024) + b"]"
    r = c.post("/api/kho/cau-truc/file", files={"file": ("lon.json", lon)}, headers=SAME)
    assert r.status_code == 400
    assert nhan == [256 * 1024 + 1]


def test_cau_truc_luu_cung_ma_dong_thoi_chi_mot_lan(c, monkeypatch):
    import threading
    store.create("kho", "Kho")
    r = c.post("/api/kho/cau-truc/file", files={"file": ("kh.csv", b"ma,ten\n1,a\n")}, headers=SAME)
    ma = r.json()["ma"]
    cho = threading.Event()
    goi = []
    goc = cau_truc.luu

    def luu_cham(*a, **kw):
        goi.append(1)
        cho.wait(2)
        return goc(*a, **kw)

    monkeypatch.setattr(cau_truc, "luu", luu_cham)
    kq = []
    t = threading.Thread(target=lambda: kq.append(c.post("/api/kho/cau-truc/luu", json={"ma": ma, "chon": []},
                                                         headers=SAME).status_code))
    t.start()
    while not goi:
        pass
    r2 = c.post("/api/kho/cau-truc/luu", json={"ma": ma, "chon": []}, headers=SAME)
    cho.set()
    t.join()
    assert sorted([r2.status_code, *kq]) == [200, 400] and len(goi) == 1


def test_cau_truc_luu_loi_giu_phien_de_chon_lai(c):
    store.create("kho", "Kho")
    r = c.post("/api/kho/cau-truc/file", files={"file": ("kh.csv", b"ma,ten\n1,a\n")}, headers=SAME)
    ma = r.json()["ma"]
    assert c.post("/api/kho/cau-truc/luu", json={"ma": ma, "chon": ["khong-co"]}, headers=SAME).status_code == 400
    assert c.post("/api/kho/cau-truc/luu", json={"ma": ma, "chon": []}, headers=SAME).status_code == 200


def test_cau_truc_csv_lon_khong_doc_het(c, monkeypatch):
    store.create("kho", "Kho")
    dem = []
    goc = cau_truc.doc_csv

    def boc(ten, luong):
        d = _Dem(luong)
        dem.append(d)
        return goc(ten, d)
    monkeypatch.setattr(cau_truc, "doc_csv", boc)
    lon = b"ma,ten\n" + (b"1," + SDT.encode() + b"\n") * (50 * 1024 * 1024 // 13)
    r = c.post("/api/kho/cau-truc/file", files={"file": ("lon.csv", lon)}, headers=SAME)
    assert r.status_code == 200, r.text
    assert len(dem) == 1 and dem[0].da_doc <= 65536


def test_cau_truc_bo_khong_co_hoac_ten_xau(c, dem_doc, tmp_path):
    _nguon(tmp_path)
    for bo in ("khong-co", "Xau;x", "a%2F..%2Fb"):
        assert c.post(f"/api/{bo}/cau-truc/ket-noi/kho-mau", headers=SAME).status_code in (400, 404)
        assert c.post(f"/api/{bo}/cau-truc/file", files={"file": ("a.csv", b"a,b\n")}, headers=SAME).status_code in (400, 404)
        assert c.post(f"/api/{bo}/cau-truc/luu", json={"ma": "x"}, headers=SAME).status_code in (400, 404)
    assert dem_doc == []
    assert c.post("/api/khong-co/cau-truc/ket-noi/kho-mau", headers=SAME).status_code == 400


def test_cau_truc_ten_ket_noi_xau_khong_khoi_chay(c, monkeypatch, tmp_path):
    store.create("kho", "Kho")
    _nguon(tmp_path)
    chay = []
    monkeypatch.setattr(db_mcp, "stdio_client", lambda *a, **k: chay.append(1))
    for ten in ("khong-co", "a;b", "..%2Fx", "KHO"):
        r = c.post(f"/api/kho/cau-truc/ket-noi/{ten}", headers=SAME)
        assert r.status_code in (400, 404), (ten, r.status_code)
    assert c.post("/api/kho/cau-truc/ket-noi/khong-co", headers=SAME).status_code == 400
    assert chay == []


def test_cau_truc_ma_cua_bo_khac(c, dem_doc):
    store.create("bo-a", "A")
    store.create("bo-b", "B")
    ma = c.post("/api/bo-a/cau-truc/ket-noi/kho", headers=SAME).json()["ma"]
    assert c.post("/api/bo-b/cau-truc/luu", json={"ma": ma}, headers=SAME).status_code == 400
    assert c.post("/api/bo-a/cau-truc/luu", json={"ma": "khong-co"}, headers=SAME).status_code == 400
    assert c.post("/api/bo-a/cau-truc/luu", json={"ma": ma}, headers=SAME).status_code == 200
    assert sources.listing("bo-b") == []


def test_cau_truc_ma_het_han(c, dem_doc, monkeypatch):
    store.create("kho", "Kho")
    gio = [1000.0]
    monkeypatch.setattr(app_mod, "_gio", lambda: gio[0])
    ma = c.post("/api/kho/cau-truc/ket-noi/kho", headers=SAME).json()["ma"]
    gio[0] += 601
    assert c.post("/api/kho/cau-truc/luu", json={"ma": ma}, headers=SAME).status_code == 400


def test_cau_truc_phien_toi_da(c, dem_doc):
    store.create("kho", "Kho")
    ma = [c.post("/api/kho/cau-truc/ket-noi/kho", headers=SAME).json()["ma"] for _ in range(51)]
    assert len(app_mod._PHIEN_CT) <= 50
    assert c.post("/api/kho/cau-truc/luu", json={"ma": ma[0]}, headers=SAME).status_code == 400
    assert c.post("/api/kho/cau-truc/luu", json={"ma": ma[-1]}, headers=SAME).status_code == 200


def test_cau_truc_tren_50_bang_phai_chon(c, monkeypatch):
    store.create("kho", "Kho")
    nhieu = cau_truc.CauTruc([cau_truc.Bang(f"b{i}", [cau_truc.Cot("id", "int", False, True)]) for i in range(60)],
                             [], "sqlite")
    monkeypatch.setattr(db_mcp, "doc", lambda ten, **kw: nhieu)
    ma = c.post("/api/kho/cau-truc/ket-noi/kho", headers=SAME).json()["ma"]
    r = c.post("/api/kho/cau-truc/luu", json={"ma": ma, "chon": []}, headers=SAME)
    assert r.status_code == 400 and r.json()["detail"] == "Chọn bảng trước khi lưu."
    r = c.post("/api/kho/cau-truc/luu", json={"ma": ma, "chon": ["b1", "b2"]}, headers=SAME)
    assert r.status_code == 200 and r.json()["so_bang"] == 2


def test_cau_truc_ket_noi_that_qua_may_chu_gia(c, tmp_path, monkeypatch, data):
    store.create("kho", "Kho")
    db = _nguon(tmp_path)
    log = tmp_path / "sql.log"
    monkeypatch.setenv("GIA_SQLITE", str(db))
    monkeypatch.setenv("GIA_LOG", str(log))
    ds = c.get("/api/cau-truc/ket-noi").json()
    assert ds == {"ket_noi": [{"ten": "kho-mau", "loai": "sqlite"}], "loi": []}
    assert "lenh" not in json.dumps(ds) and MAY_CHU_GIA not in json.dumps(ds)
    # trường lạ (lệnh, SQL) bị bỏ qua, không có tác dụng
    r = c.post("/api/kho/cau-truc/ket-noi/kho-mau?sql=DROP%20TABLE%20x&command=rm",
               json={"lenh": ["rm", "-rf", "/"], "sql": "DROP TABLE khach_hang", "command": "x"}, headers=SAME)
    assert r.status_code == 200, r.text
    j = r.json()
    assert {b["ten"] for b in j["bang"]} == {"khach_hang", "hoa_don", "dong_hd"} and SDT not in r.text
    gui = [json.loads(x) for x in log.read_text(encoding="utf-8").splitlines()]
    assert gui == list(db_mcp.SQL["sqlite"])
    r = c.post("/api/kho/cau-truc/luu", json={"ma": j["ma"], "chon": ["khach_hang", "hoa_don"],
                                              "lenh": ["x"], "sql": "DROP"}, headers=SAME)
    assert r.status_code == 200, r.text
    ten = r.json()["name"]
    van = sources.text_of("kho", ten)
    assert "KHOÁ NGOẠI hoa_don.ma_kh -> khach_hang.ma_kh" in van and "dong_hd" not in van
    assert c.get("/api/kho").json()["sources"][0]["cau_truc"] is True
    for f in data.rglob("*"):
        if f.is_file():
            assert SDT.encode() not in f.read_bytes()


def test_cau_truc_loi_may_chu_la_502(c, monkeypatch):
    store.create("kho", "Kho")

    def loi(ten, **kw):
        raise RuntimeError("Quá thời gian (60 giây) khi đọc cấu trúc từ kết nối kho.")
    monkeypatch.setattr(db_mcp, "doc", loi)
    r = c.post("/api/kho/cau-truc/ket-noi/kho", headers=SAME)
    assert r.status_code == 502 and r.json()["detail"].startswith("Quá thời gian")


def test_khong_route_nao_nhan_lenh_hay_sql():
    from fastapi.routing import APIRoute
    cam = {"lenh", "sql", "command", "cmd"}
    for r in app.routes:
        if not isinstance(r, APIRoute):
            continue
        ten = {p.name for p in r.dependant.query_params + r.dependant.path_params + r.dependant.body_params}
        for p in r.dependant.body_params:
            ann = getattr(p.field_info, "annotation", None) or getattr(p, "type_", None)
            ten |= set(getattr(ann, "model_fields", {}) or {})
        assert not ten & cam, (r.path, ten & cam)


def test_duyet_tat_ca_api(c):
    store.create("dtc", "Duyệt tất cả")
    store.add_items("dtc", [
        {"id": "a", "kind": "thuc_the", "name": "A", "quote": "a", "certainty": "chac"},
        {"id": "c", "kind": "luat", "name": "C", "quote": "c", "certainty": "mau_thuan"},
        {"id": "moi", "kind": "luat", "name": "M", "quote": "m", "certainty": "chac"},
    ])
    r = c.post("/api/dtc/duyet-tat-ca", json={"ids": ["a", "c"]}, headers=SAME)
    assert r.status_code == 200
    assert r.json()["da_duyet"] == 1 and r.json()["bo_qua_mau_thuan"] == 1
    assert r.json()["summary"] == {"de_xuat": 2, "da_duyet": 1, "da_bo": 0}
    a = next(i for i in c.get("/api/dtc").json()["items"] if i["id"] == "a")
    assert a["history"][-1]["by"] == "nguoi-duyet" and a["history"][-1]["note"] == "Duyệt tất cả"
    assert c.post("/api/dtc/duyet-tat-ca", json={}, headers=SAME).status_code == 422  # phải gửi danh sách mục
    assert c.post("/api/khong-co/duyet-tat-ca", json={"ids": []}, headers=SAME).status_code == 400
    assert c.post("/api/dtc/duyet-tat-ca", json={"ids": ["moi"]}, headers={"sec-fetch-site": "cross-site"}).status_code == 403


def test_de_xuat_co_may_cham_va_co_mau_thuan(c, monkeypatch):
    """Lượt 1 đề xuất một mục và nhờ máy chấm; lượt 2 đọc tài liệu nói khác: bảng trả cờ, nhận xét, và đòi căn cứ."""
    c.post("/api/domains", json={"domain": "han"}, headers=SAME)
    c.post("/api/han/sources", files=[("files", ("a.md", "Chủ hộ gửi hoá đơn chậm nhất vào ngày 5.\n".encode()))], headers=SAME)

    def cho():
        for _ in range(100):
            b = c.get("/api/han").json()
            if b["job"]["state"] != "dang_chay":
                return b
            time.sleep(0.05)
        raise AssertionError("việc nền không xong")

    def luot1(prompt):
        if "CÁC MỤC CẦN KIỂM" in prompt:
            return json.dumps({"verdicts": [{"id": "han_gui", "ok": False, "reason": "Tài liệu ghi ngày 5."}]})
        return json.dumps({"items": [{"id": "han_gui", "kind": "luat", "name": "Hạn gửi", "definition": "Ngày 15.",
                                      "quote": "Chủ hộ gửi hoá đơn chậm nhất vào ngày 5."}]})

    monkeypatch.setattr(extract, "run_claude", luot1)
    assert c.post("/api/han/propose", json={"cham": True}, headers=SAME).status_code == 200
    b = cho()
    assert b["job"]["message"] == "Thêm 1 mục, loại 0, máy chấm nghi ngờ 1 mục"
    assert b["cham"]["han_gui"]["nghi_ngo"] is True and b["flags"] == [] and b["lech"] == []

    c.post("/api/han/sources", files=[("files", ("b.md", "Chủ hộ gửi hoá đơn chậm nhất vào ngày 10.\n".encode()))], headers=SAME)
    monkeypatch.setattr(extract, "run_claude", lambda p: json.dumps({"items": [], "conflicts": [
        {"id": "han_gui", "file": "b.md", "quote": "Chủ hộ gửi hoá đơn chậm nhất vào ngày 10.", "note": "ngày 10"}]}))
    assert c.post("/api/han/propose", json={"names": ["b.md"]}, headers=SAME).status_code == 200
    b = cho()
    assert b["job"]["message"] == "Thêm 0 mục, loại 0, 1 chỗ nói khác mục đã có"
    assert [(f["item"], f["status"]) for f in b["flags"]] == [("han_gui", "mo")]
    r = c.post("/api/han/decide", json={"item_id": "han_gui", "action": "dong_y"}, headers=SAME)
    assert r.status_code == 400 and "căn cứ" in r.json()["detail"]
    assert c.post("/api/han/decide", json={"item_id": "han_gui", "action": "dong_y", "note": "Chính sách 2026"},
                  headers=SAME).status_code == 200
    assert c.get("/api/han").json()["flags"][0]["status"] == "da_xu_ly"

    c.post("/api/han/sources", files=[("files", ("a.md", "Hạn gửi hoá đơn đã bỏ.\n".encode()))], headers=SAME)
    assert [(x["id"], x["tinh_trang"]) for x in c.get("/api/han").json()["lech"]] == [("han_gui", "mat_cau_trich")]
    sha = c.get("/api/han").json()["items"][0]["source"]["sha256"]
    assert c.get(f"/api/han/ghim/{sha}").text == "Chủ hộ gửi hoá đơn chậm nhất vào ngày 5.\n"  # bản lúc đề xuất
    assert c.get("/api/han/ghim/" + "0" * 64).status_code == 404


def test_khong_doi_tai_lieu_khi_dang_de_xuat(c, monkeypatch):
    from studio import jobs
    c.post("/api/domains", json={"domain": "ban"}, headers=SAME)
    monkeypatch.setitem(jobs._STATE, "ban", {"state": "dang_chay", "started_at": "x", "message": "", "by": "po"})
    f = [("files", ("a.md", "Một câu đủ dài để đọc.\n".encode()))]
    assert c.post("/api/ban/sources", files=f, headers=SAME).status_code == 409
    assert c.delete("/api/ban/sources/a.md", headers=SAME).status_code == 409
    assert c.post("/api/ban/cau-truc/luu", json={"ma": "x", "chon": []}, headers=SAME).status_code == 409


def test_api_ra_soat_409(c, monkeypatch):
    from studio import jobs
    c.post("/api/domains", json={"domain": "ban"}, headers=SAME)
    monkeypatch.setitem(jobs._STATE, "ban", {"state": "dang_chay", "started_at": "x", "message": "", "by": "po"})
    assert c.post("/api/ban/ra-soat", json={}, headers=SAME).status_code == 409
    assert c.post("/api/ban/propose", json={}, headers=SAME).status_code == 400  # chưa có tài liệu
    sources.add("ban", "a.md", "Một câu đủ dài để đọc.\n".encode())
    assert c.post("/api/ban/propose", json={}, headers=SAME).status_code == 409


def test_api_ra_soat_va_jobs_start_kem_ra_soat(c, monkeypatch, data):
    from studio import jobs
    c.post("/api/domains", json={"domain": "ra-soat"}, headers=SAME)
    assert c.post("/api/ra-soat/ra-soat", json={}, headers=SAME).status_code == 400  # chưa có mục nào
    c.post("/api/ra-soat/sources", files=[
        ("files", ("a.md", "Chủ hộ gửi hoá đơn chậm nhất vào ngày 5.\n".encode())),
        ("files", ("b.md", "Chủ hộ gửi hoá đơn chậm nhất vào ngày 10.\n".encode())),
    ], headers=SAME)

    def cho():
        for _ in range(100):
            b = c.get("/api/ra-soat").json()
            if b["job"]["state"] != "dang_chay":
                return b
            time.sleep(0.05)
        raise AssertionError("việc nền không xong")

    thu_tu: list[str] = []

    def runner_gop(prompt: str) -> str:
        if "CÁC MỤC TRONG LÔ" in prompt:
            thu_tu.append("ra_soat")
            return json.dumps({"conflicts": []})
        if "CÁC MỤC CẦN KIỂM" in prompt:
            thu_tu.append("cham")
            return json.dumps({"verdicts": [{"id": "han_5", "ok": True}, {"id": "han_10", "ok": True}]})
        thu_tu.append("propose")
        return json.dumps({"items": [
            {"id": "han_5", "kind": "luat", "name": "Hạn ngày 5", "definition": "Chậm nhất ngày 5.",
             "file": "a.md", "quote": "Chủ hộ gửi hoá đơn chậm nhất vào ngày 5."},
            {"id": "han_10", "kind": "luat", "name": "Hạn ngày 10", "definition": "Chậm nhất ngày 10.",
             "file": "b.md", "quote": "Chủ hộ gửi hoá đơn chậm nhất vào ngày 10."},
        ]})

    jobs.start("ra-soat", runner=runner_gop, by="po", ra_soat=True, cham=True, cham_runner=runner_gop)
    cho()
    assert thu_tu == ["propose", "ra_soat", "cham"]
    last_job = json.loads((data / "ra-soat" / "last_job.json").read_text(encoding="utf-8"))
    assert last_job["ra_soat"] == {"lo": 1, "co_moi": 0, "co_ke_thua": 0, "bi_loai": 0}

    # Chạy riêng POST /api/{domain}/ra-soat phát hiện cặp mâu thuẫn.
    monkeypatch.setattr(extract, "run_claude", lambda p: json.dumps({"conflicts": [
        {"id": "han_5", "file": "b.md", "quote": "Chủ hộ gửi hoá đơn chậm nhất vào ngày 10.", "note": "ngày 10"}
    ]}))
    r = c.post("/api/ra-soat/ra-soat", json={}, headers=SAME)
    assert r.status_code == 200
    b = cho()
    assert "1 cờ mới" in b["job"]["message"]
    assert {f["item"] for f in b["flags"]} == {"han_5", "han_10"}
    assert all(f["by"] == "ra-soat" for f in b["flags"])
    last_job = json.loads((data / "ra-soat" / "last_job.json").read_text(encoding="utf-8"))
    assert last_job["ra_soat"]["co_moi"] == 1

