import json
import time

import pytest
from fastapi.testclient import TestClient

from studio import extract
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
