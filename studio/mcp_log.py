"""Sổ ghi câu hỏi MCP và tổng hợp các câu agent hỏi mà chưa có."""
from __future__ import annotations

import json
from collections.abc import Callable
from datetime import datetime, timedelta, timezone

from studio import config


def _utc(dt: datetime | None) -> datetime:
    if dt is None:
        return datetime.now(timezone.utc)
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def ghi(
    bo: str,
    cong_cu: str,
    tham_so: dict,
    phien_ban: int,
    so_ket_qua: int,
    *,
    luc: datetime | None = None,
) -> None:
    """Ghi một dòng JSON vào `domain_dir(bo)/mcp_log.jsonl`."""
    path = config.domain_dir(bo) / "mcp_log.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)

    params = dict(tham_so)
    if isinstance(params.get("tu_khoa"), str):
        params["tu_khoa"] = params["tu_khoa"][:100]

    entry = {
        "luc": _utc(luc).isoformat(timespec="seconds"),
        "cong_cu": cong_cu,
        "tham_so": params,
        "phien_ban": phien_ban,
        "so_ket_qua": so_ket_qua,
    }
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")


def cau_truot(
    bo: str,
    con_truot: Callable[[str], bool],
    *,
    ngay: int = 30,
    toi_da: int = 20,
    luc: datetime | None = None,
) -> list[dict]:
    """Lấy danh sách từ khoá agent tìm trượt trong `ngay` ngày gần nhất."""
    path = config.domain_dir(bo) / "mcp_log.jsonl"
    if not path.exists():
        return []

    now = _utc(luc)
    cutoff = now - timedelta(days=ngay)
    groups: dict[str, dict] = {}

    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            try:
                row = json.loads(line)
                ts = datetime.fromisoformat(row["luc"])
                if ts.tzinfo is None:
                    continue
                ts = ts.astimezone(timezone.utc)
                if row["cong_cu"] != "tim" or row["so_ket_qua"] != 0:
                    continue
                if ts < cutoff:
                    continue
                tu_khoa = row["tham_so"]["tu_khoa"]
                if not isinstance(tu_khoa, str):
                    continue
            except (json.JSONDecodeError, KeyError, ValueError, TypeError):
                continue

            key = " ".join(tu_khoa.lower().split())
            if not key:
                continue

            lan_cuoi = ts.isoformat(timespec="seconds")
            existing = groups.get(key)
            if existing is None:
                groups[key] = {
                    "tu_khoa": tu_khoa,
                    "so_lan": 1,
                    "lan_cuoi": lan_cuoi,
                    "_ts": ts,
                }
            else:
                existing["so_lan"] += 1
                if ts >= existing["_ts"]:
                    existing["tu_khoa"] = tu_khoa
                    existing["lan_cuoi"] = lan_cuoi
                    existing["_ts"] = ts

    ordered = sorted(groups.values(), key=lambda g: g["_ts"], reverse=True)
    result: list[dict] = []
    for g in ordered:
        if con_truot(g["tu_khoa"]):
            result.append(
                {
                    "tu_khoa": g["tu_khoa"],
                    "so_lan": g["so_lan"],
                    "lan_cuoi": g["lan_cuoi"],
                }
            )
            if len(result) >= toi_da:
                break
    return result
