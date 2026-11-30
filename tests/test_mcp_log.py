from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

from studio import config, mcp_log


def test_ghi_mot_dong_moi_loi_goi():
    t1 = datetime(2026, 11, 30, 8, 0, 0, tzinfo=timezone.utc)
    t2 = datetime(2026, 11, 30, 8, 1, 0, tzinfo=timezone.utc)
    mcp_log.ghi("thu", "tim", {"tu_khoa": "đại lý"}, 1, 2, luc=t1)
    mcp_log.ghi("thu", "xem_muc", {"ma": "dai_ly_thue"}, 1, 1, luc=t2)

    log_path = config.domain_dir("thu") / "mcp_log.jsonl"
    lines = log_path.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 2

    r1 = json.loads(lines[0])
    assert r1 == {
        "luc": "2026-11-30T08:00:00+00:00",
        "cong_cu": "tim",
        "tham_so": {"tu_khoa": "đại lý"},
        "phien_ban": 1,
        "so_ket_qua": 2,
    }
    r2 = json.loads(lines[1])
    assert r2 == {
        "luc": "2026-11-30T08:01:00+00:00",
        "cong_cu": "xem_muc",
        "tham_so": {"ma": "dai_ly_thue"},
        "phien_ban": 1,
        "so_ket_qua": 1,
    }


def test_cat_tu_khoa_100():
    long_kw = "a" * 150
    params = {"tu_khoa": long_kw}
    mcp_log.ghi("thu", "tim", params, 1, 0)

    assert len(params["tu_khoa"]) == 150  # không sửa dict gốc

    log_path = config.domain_dir("thu") / "mcp_log.jsonl"
    row = json.loads(log_path.read_text(encoding="utf-8").splitlines()[0])
    assert row["tham_so"]["tu_khoa"] == "a" * 100
    assert len(row["tham_so"]["tu_khoa"]) == 100


def test_gop_va_dem():
    now = datetime(2026, 11, 30, 10, 0, 0, tzinfo=timezone.utc)
    mcp_log.ghi("thu", "tim", {"tu_khoa": "Đại lý"}, 1, 0, luc=now - timedelta(hours=3))
    mcp_log.ghi("thu", "tim", {"tu_khoa": "đại  lý"}, 1, 0, luc=now - timedelta(hours=2))
    mcp_log.ghi("thu", "tim", {"tu_khoa": "ĐẠI LÝ"}, 1, 0, luc=now - timedelta(hours=1))

    res = mcp_log.cau_truot("thu", lambda _: True, luc=now)
    assert len(res) == 1
    assert res[0]["tu_khoa"] == "ĐẠI LÝ"
    assert res[0]["so_lan"] == 3
    assert res[0]["lan_cuoi"] == (now - timedelta(hours=1)).isoformat(timespec="seconds")


def test_loc_30_ngay():
    now = datetime(2026, 11, 30, 10, 0, 0, tzinfo=timezone.utc)
    mcp_log.ghi("thu", "tim", {"tu_khoa": "cũ"}, 1, 0, luc=now - timedelta(days=31))
    mcp_log.ghi("thu", "tim", {"tu_khoa": "mới"}, 1, 0, luc=now - timedelta(days=5))

    res = mcp_log.cau_truot("thu", lambda _: True, luc=now)
    assert [r["tu_khoa"] for r in res] == ["mới"]


def test_bo_tu_khoa_nay_da_co():
    now = datetime(2026, 11, 30, 10, 0, 0, tzinfo=timezone.utc)
    mcp_log.ghi("thu", "tim", {"tu_khoa": "đã có"}, 1, 0, luc=now - timedelta(minutes=2))
    mcp_log.ghi("thu", "tim", {"tu_khoa": "chưa có"}, 1, 0, luc=now - timedelta(minutes=1))

    res = mcp_log.cau_truot("thu", lambda k: k != "đã có", luc=now)
    assert [r["tu_khoa"] for r in res] == ["chưa có"]


def test_toi_da_20_va_dung_som():
    now = datetime(2026, 11, 30, 10, 0, 0, tzinfo=timezone.utc)
    for i in range(25):
        mcp_log.ghi(
            "thu",
            "tim",
            {"tu_khoa": f"khoá {i}"},
            1,
            0,
            luc=now - timedelta(minutes=25 - i),
        )

    calls: list[str] = []

    def tracker(k: str) -> bool:
        calls.append(k)
        return True

    res = mcp_log.cau_truot("thu", tracker, luc=now)
    assert len(res) == 20
    assert len(calls) == 20
    assert res[0]["tu_khoa"] == "khoá 24"
    assert res[-1]["tu_khoa"] == "khoá 5"


def test_dong_hong_bi_bo_qua():
    now = datetime(2026, 11, 30, 10, 0, 0, tzinfo=timezone.utc)
    mcp_log.ghi("thu", "tim", {"tu_khoa": "tốt 1"}, 1, 0, luc=now - timedelta(minutes=3))
    log_path = config.domain_dir("thu") / "mcp_log.jsonl"
    with log_path.open("a", encoding="utf-8") as f:
        f.write('{"luc": "2026-\n')
        f.write('{"luc": "2026-11-30T09:58:00", "cong_cu": "tim", "tham_so": {"tu_khoa": "thiếu tz"}, "phien_ban": 1, "so_ket_qua": 0}\n')
    mcp_log.ghi("thu", "tim", {"tu_khoa": "tốt 2"}, 1, 0, luc=now - timedelta(minutes=1))

    res = mcp_log.cau_truot("thu", lambda _: True, luc=now)
    assert [r["tu_khoa"] for r in res] == ["tốt 2", "tốt 1"]
