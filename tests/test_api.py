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
