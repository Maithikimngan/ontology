"""T6: miền nghiệp vụ, owner và hàng chờ theo owner; chặn duyệt sai miền."""
import json

import pytest
from fastapi.testclient import TestClient

from studio import auth, cau_truc, extract, mien, sources, store, tai_khoan
from studio.app import app

URL = "https://studio.example.com"
MK = "mat-khau-du-dai-12"
NGOAI = {"origin": URL}
OWNERS = {
    "tai_chinh": {"ten": "Tài chính", "nguoi": ["owner_tc"], "nguon": ["chinh-sach-tai-chinh.md", "tbl_HD*"]},
    "nhan_su": {"ten": "Nhân sự", "nguoi": ["owner_ns"], "nguon": ["quy-che-nhan-su.md", "tbl_NV*"]},
}
SQL = "CREATE TABLE tbl_HD (MaHD INT PRIMARY KEY, TongTien INT);\nCREATE TABLE tbl_NV (MaNV INT PRIMARY KEY);"


def _runner(obj):
    ghi = []

    def chay(prompt):
        ghi.append(prompt)
        return json.dumps(obj, ensure_ascii=False)
    chay.ghi = ghi
    return chay


def _muc(ma, file, quote):
    return {"id": ma, "kind": "luat", "name": ma, "definition": ma, "file": file, "quote": quote, "certainty": "chac"}


@pytest.fixture
def bo():
    store.create("d2", "D2")
    sources.add("d2", "chinh-sach-tai-chinh.md", b"Hoa don phai duoc lap trong ngay ban hang.\n")
    sources.add("d2", "quy-che-nhan-su.md", b"Nhan vien nghi phep phai bao truoc ba ngay.\n")
    sources.add("d2", "so-tay-chung.md", b"Cong ty lam viec tu thu hai den thu sau.\nMoi khoan chi deu can duyet.\n")
    cau_truc.luu("d2", "he-thong", cau_truc.doc_sql("he-thong.sql", SQL.encode()))
    run = _runner({"items": [
        _muc("lap_hoa_don", "chinh-sach-tai-chinh.md", "Hoa don phai duoc lap trong ngay ban hang."),
        _muc("nghi_phep", "quy-che-nhan-su.md", "Nhan vien nghi phep phai bao truoc ba ngay."),
        _muc("gio_lam", "so-tay-chung.md", "Cong ty lam viec tu thu hai den thu sau."),
        _muc("duyet_chi", "so-tay-chung.md", "Moi khoan chi deu can duyet."),
    ]})
    extract.propose("d2", ["chinh-sach-tai-chinh.md", "quy-che-nhan-su.md", "so-tay-chung.md"], runner=run)
    extract.propose("d2", ["he-thong.cau-truc"], runner=_runner({"items": [
        _muc("tong_tien", "he-thong.cau-truc", "CỘT tbl_HD.TongTien: INT")]}))
    mien.dat_owners("d2", OWNERS)
    return "d2"


def _i(bo, ma):
    return next(i for i in store.load(bo)["items"] if i["id"] == ma)


def test_gan_mien_theo_luat_roi_llm(bo):
    run = _runner({"mien": [{"id": "duyet_chi", "mien": "tai_chinh", "tin_cay": 0.9},
                            {"id": "gio_lam", "mien": "nhan_su", "tin_cay": 0.6}]})
    kq = mien.gan_mien(bo, runner=run)
    assert (_i(bo, "lap_hoa_don")["mien"], _i(bo, "lap_hoa_don")["mien_boi"]) == ("tai_chinh", "luat")
    assert _i(bo, "nghi_phep")["mien"] == "nhan_su"
    assert _i(bo, "tong_tien")["mien"] == "tai_chinh"  # theo tên bảng trong dòng cấu trúc
    assert (_i(bo, "duyet_chi")["mien"], _i(bo, "duyet_chi")["mien_boi"]) == ("tai_chinh", "llm:0.9")
    assert _i(bo, "gio_lam")["mien"] is None and _i(bo, "gio_lam")["mien_boi"] == "llm:0.6"  # không đủ chắc
    assert kq == {"luat": 3, "llm": 2, "khong_ro": 1}
    assert len(run.ghi) == 1 and "lap_hoa_don" not in run.ghi[0]  # luật quyết được thì không hỏi model
    # chạy lại: không gán lại mục đã gán (cả mục model không chắc)
    run2 = _runner({"mien": []})
    assert mien.gan_mien(bo, runner=run2) == {"luat": 0, "llm": 0, "khong_ro": 0} and not run2.ghi


def test_gan_mien_llm_khong_ghi_de_luat_va_mien_la(bo):
    run = _runner({"mien": [{"id": "lap_hoa_don", "mien": "nhan_su", "tin_cay": 1},
                            {"id": "gio_lam", "mien": "khong_co", "tin_cay": 1}]})
    mien.gan_mien(bo, runner=run)
    assert _i(bo, "lap_hoa_don")["mien"] == "tai_chinh"
    assert _i(bo, "gio_lam")["mien"] is None


def test_gan_mien_chia_lo(bo):
    store.create("lon", "Lớn")
    sources.add("lon", "a.md", "\n".join(f"Dong so {k} cua tai lieu mau." for k in range(85)).encode())
    extract.propose("lon", ["a.md"], runner=_runner({"items": [
        _muc(f"m{k}", "a.md", f"Dong so {k} cua tai lieu mau.") for k in range(85)]}), max_items=100)
    mien.dat_owners("lon", OWNERS)
    run = _runner({"mien": []})
    mien.gan_mien("lon", runner=run)
    assert len(run.ghi) == 3


def test_khong_owners_thi_nhu_cu(bo):
    mien.dat_owners(bo, {})
    store.decide(bo, "lap_hoa_don", "dong_y", by="ai_do")
    assert _i(bo, "lap_hoa_don")["status"] == "da_duyet"


def test_store_chan_sai_mien(bo):
    mien.gan_mien(bo, runner=_runner({"mien": []}))
    with pytest.raises(PermissionError):
        store.decide(bo, "nghi_phep", "dong_y", by="owner_tc")
    with pytest.raises(PermissionError):
        store.decide(bo, "nghi_phep", "sua", by="owner_tc", changes={"name": "x"})
    with pytest.raises(PermissionError):
        store.duyet_tat_ca(bo, ["lap_hoa_don", "nghi_phep"], by="owner_tc")
    assert _i(bo, "lap_hoa_don")["status"] == "de_xuat"  # một mục sai miền: cả lô không đổi
    store.decide(bo, "lap_hoa_don", "dong_y", by="owner_tc")
    store.decide(bo, "nghi_phep", "dong_y", by="ai_do", quan_tri=True)
    store.decide(bo, "gio_lam", "dong_y", by="owner_tc")  # hàng chung (chưa gán miền)
    with pytest.raises(PermissionError):
        store.decide(bo, "nghi_phep", "mo_lai", by="owner_tc")


def test_hang_cho(bo):
    mien.gan_mien(bo, runner=_runner({"mien": []}))
    hc = mien.hang_cho(store.load(bo), "owner_tc", quan_tri=False)
    assert set(hc["ids"]) == {"lap_hoa_don", "tong_tien", "gio_lam", "duyet_chi"}
    assert hc["chung"] == 2
    assert len(mien.hang_cho(store.load(bo), "x", quan_tri=True)["ids"]) == 5


def test_xoa_owner_mien_con_muc_vao_hang_chung(bo):
    mien.gan_mien(bo, runner=_runner({"mien": []}))
    kq = mien.dat_owners(bo, {"tai_chinh": OWNERS["tai_chinh"]})
    assert kq["chuyen_hang_chung"] == 1  # nghi_phep
    store.decide(bo, "nghi_phep", "dong_y", by="owner_tc")


def test_dat_owners_kiem_dau_vao(bo):
    with pytest.raises(ValueError):
        mien.dat_owners(bo, {"Tài chính!": OWNERS["tai_chinh"]})
    with pytest.raises(ValueError):
        mien.dat_owners(bo, {"tai_chinh": {"ten": "x", "nguoi": "owner_tc", "nguon": []}})
    with pytest.raises(ValueError):
        mien.dat_owners(bo, OWNERS, tai_khoan_co={"owner_tc": "duyet"})  # owner_ns không có
    with pytest.raises(ValueError):
        mien.dat_owners(bo, OWNERS, tai_khoan_co={"owner_tc": "duyet", "owner_ns": "xem"})


# --- qua API, chế độ server ---

@pytest.fixture
def server(monkeypatch, bo):
    monkeypatch.setenv("ONTO_MODE", "server")
    monkeypatch.setenv("ONTO_SECRET_KEY", "k" * 40)
    monkeypatch.setenv("ONTO_PUBLIC_URL", URL + "/")
    monkeypatch.setenv("ONTO_MODEL_PROVIDER", "anthropic")
    auth.CHAN.xoa_het()
    tai_khoan.them("quan-tri", MK, "quan_tri")
    tai_khoan.them("owner_tc", MK, "duyet")
    tai_khoan.them("owner_ns", MK, "duyet")
    tai_khoan.them("xem1", MK, "xem")
    mien.gan_mien(bo, runner=_runner({"mien": []}))
    with TestClient(app, base_url=URL) as c:
        yield c
    auth.CHAN.xoa_het()


def _h(ten):
    v = auth.tao_cookie(tai_khoan.lay(ten))
    return {**NGOAI, "x-onto-csrf": auth.csrf_cua(v), "cookie": f"{auth.COOKIE}={v}"}


def test_api_decide_403_sai_mien(server):
    h = _h("owner_tc")
    r = server.post("/api/d2/decide", headers=h, json={"item_id": "nghi_phep", "action": "dong_y"})
    assert r.status_code == 403
    r = server.post("/api/d2/duyet-tat-ca", headers=h, json={"ids": ["lap_hoa_don", "nghi_phep"]})
    assert r.status_code == 403
    assert _i("d2", "lap_hoa_don")["status"] == "de_xuat"
    r = server.post("/api/d2/decide", headers=h, json={"item_id": "lap_hoa_don", "action": "dong_y"})
    assert r.status_code == 200
    r = server.post("/api/d2/decide", headers=_h("quan-tri"), json={"item_id": "nghi_phep", "action": "dong_y"})
    assert r.status_code == 200


def test_api_hang_cho_va_owners(server):
    r_board = server.get("/api/d2", headers=_h("quan-tri"))
    assert r_board.status_code == 200 and set(r_board.json()["owners"]) == {"tai_chinh", "nhan_su"}
    r = server.get("/api/d2/hang-cho", headers=_h("owner_ns"))
    assert r.status_code == 200 and set(r.json()["ids"]) == {"nghi_phep", "gio_lam", "duyet_chi"}
    assert server.get("/api/d2/hang-cho", headers=_h("xem1")).status_code == 403
    moi = {"tai_chinh": OWNERS["tai_chinh"]}
    assert server.put("/api/d2/owners", headers=_h("owner_tc"), json={"owners": moi}).status_code == 403
    r = server.put("/api/d2/owners", headers=_h("quan-tri"), json={"owners": moi})
    assert r.status_code == 200 and r.json()["chuyen_hang_chung"] == 1
    bad = {"x": {"ten": "x", "nguoi": ["khong_co_ai"], "nguon": []}}
    assert server.put("/api/d2/owners", headers=_h("quan-tri"), json={"owners": bad}).status_code == 400
    bad = {"x": {"ten": "x", "nguoi": ["xem1"], "nguon": []}}
    assert server.put("/api/d2/owners", headers=_h("quan-tri"), json={"owners": bad}).status_code == 400
    assert server.get("/api/khong-co/hang-cho", headers=_h("owner_ns")).status_code == 400


def test_route_gan_mien_chay_job(bo, monkeypatch):
    import time
    from studio import jobs
    monkeypatch.setattr(extract, "run_claude", _runner({"mien": [{"id": "duyet_chi", "mien": "tai_chinh",
                                                                    "tin_cay": 0.95}]}))
    c = TestClient(app, base_url="http://127.0.0.1:8030")
    r = c.post("/api/d2/gan-mien", headers={"sec-fetch-site": "same-origin"})
    assert r.status_code == 200, r.text
    for _ in range(100):
        if jobs.status("d2")["state"] != "dang_chay":
            break
        time.sleep(0.02)
    assert jobs.status("d2")["state"] == "xong", jobs.status("d2")
    assert _i("d2", "duyet_chi")["mien"] == "tai_chinh"
    mien.dat_owners("d2", {})
    assert c.post("/api/d2/gan-mien", headers={"sec-fetch-site": "same-origin"}).status_code == 400
