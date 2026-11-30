"""Máy chủ MCP database giả chạy qua stdio (gói `mcp`) dùng cho kiểm thử và chạy mẫu SQLite.

Biến môi trường điều khiển:
- `GIA_DANG`: `json` (mặc định) | `rows` | `rows_dict` | `dbhub` | `structured` | `structured_la_kem_csv` | `csv` |
  `markdown` | `la`
- `GIA_LOG`: đường dẫn file ghi lại mỗi câu SQL nhận được (mỗi dòng một chuỗi JSON).
- `GIA_SQLITE` (hoặc đối số dòng lệnh đầu tiên): đường dẫn file SQLite thật (mở chỉ đọc) để chạy câu SQL nhận được.
- `GIA_CHE_DO`: chế độ lỗi/biên cho kiểm thử (`cot_thua`, `cot_thieu`, `30000_cot`, `qua_5mb`, `ten_qua_dai`,
  `ten_xuong_dong`, `co_xau`, `loi_cong_cu`, `ngu`, `khong_khoa_ngoai`, `rac_fd1`: in thẳng một dòng rác
  ra fd 1 trước khi máy chủ MCP chạy).
- `GIA_PID`: đường dẫn file ghi PID của tiến trình máy chủ (để kiểm thử dừng tiến trình khi quá giờ).
"""
from __future__ import annotations

import csv
import io
import json
import os
from pathlib import Path
import sqlite3
import sys
import time
from typing import Any

import mcp_types as types
from mcp.server.mcpserver import MCPServer

mcp = MCPServer("may-chu-db-gia")

SDT_GIA = "0912345678"

COT_MAU: list[dict[str, Any]] = [
    {
        "bang": "hoa_don",
        "cot": "ma_hd",
        "kieu": "int",
        "cho_rong": 0,
        "khoa_chinh": 1,
        "chu_thich_bang": "Hoá đơn bán lẻ",
        "chu_thich_cot": "Mã hoá đơn",
    },
    {
        "bang": "hoa_don",
        "cot": "ma_kh",
        "kieu": "int",
        "cho_rong": "NO",
        "khoa_chinh": "NO",
        "chu_thich_bang": "Hoá đơn bán lẻ",
        "chu_thich_cot": "",
    },
    {
        "bang": "khach_hang",
        "cot": "ma_kh",
        "kieu": "int",
        "cho_rong": False,
        "khoa_chinh": True,
        "chu_thich_bang": "",
        "chu_thich_cot": "",
    },
    {
        "bang": "khach_hang",
        "cot": "ten",
        "kieu": "nvarchar(100)",
        "cho_rong": "YES",
        "khoa_chinh": 0,
        "chu_thich_bang": "",
        "chu_thich_cot": "Tên\nkhách " + "x" * 200,
    },
]

KN_MAU: list[dict[str, Any]] = [
    {
        "bang": "hoa_don",
        "cot": "ma_kh",
        "toi_bang": "khach_hang",
        "toi_cot": "ma_kh",
    }
]

BI_DANH_COT = ["bang", "cot", "kieu", "cho_rong", "khoa_chinh", "chu_thich_bang", "chu_thich_cot"]
BI_DANH_KN = ["bang", "cot", "toi_bang", "toi_cot"]


def _ghi_log(sql: str) -> None:
    duong_dan = os.environ.get("GIA_LOG")
    if not duong_dan:
        return
    p = Path(duong_dan)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("a", encoding="utf-8") as f:
        f.write(json.dumps(sql, ensure_ascii=False) + "\n")


def _ghi_pid() -> None:
    duong_dan = os.environ.get("GIA_PID")
    if not duong_dan:
        return
    Path(duong_dan).write_text(str(os.getpid()), encoding="utf-8")


def _duong_dan_sqlite() -> str | None:
    if len(sys.argv) > 1 and sys.argv[1].strip():
        return sys.argv[1].strip()
    return os.environ.get("GIA_SQLITE") or None


def _chay_sqlite(duong_dan: str, sql: str) -> tuple[list[str], list[dict[str, Any]]]:
    uri = f"file:{Path(duong_dan).resolve()}?mode=ro"
    with sqlite3.connect(uri, uri=True) as con:
        cur = con.execute(sql)
        ten_cot = [d[0] for d in (cur.description or ())]
        hang = [dict(zip(ten_cot, r)) for r in cur.fetchall()]
    return ten_cot, hang


def _du_lieu_mau(sql: str, che_do: str) -> tuple[list[str], list[dict[str, Any]]]:
    la_kn = "toi_bang" in sql and "chu_thich_cot" not in sql
    if la_kn:
        if che_do == "khong_khoa_ngoai":
            return list(BI_DANH_KN), []
        hang = [dict(r) for r in KN_MAU]
        ten_cot = list(BI_DANH_KN)
    else:
        if che_do == "30000_cot":
            hang = [
                {
                    "bang": "bang_lon",
                    "cot": f"cot_{i}",
                    "kieu": "int",
                    "cho_rong": 1,
                    "khoa_chinh": 1 if i == 0 else 0,
                    "chu_thich_bang": "",
                    "chu_thich_cot": "",
                }
                for i in range(30_000)
            ]
        else:
            hang = [dict(r) for r in COT_MAU]
        ten_cot = list(BI_DANH_COT)
        if che_do == "ten_qua_dai":
            hang[0]["cot"] = "c" * 129
        elif che_do == "ten_xuong_dong":
            hang[0]["cot"] = f"ten\n{SDT_GIA}"
        elif che_do == "co_xau":
            hang[0]["cho_rong"] = SDT_GIA

    if che_do == "cot_thua":
        ten_cot = [*ten_cot, "du_lieu_mau"]
        for r in hang:
            r["du_lieu_mau"] = SDT_GIA
    elif che_do == "cot_thieu":
        bo = ten_cot[-1]
        ten_cot = ten_cot[:-1]
        for r in hang:
            r.pop(bo, None)
    return ten_cot, hang


def _dinh_dang(ten_cot: list[str], hang: list[dict[str, Any]], dang: str):
    if dang == "la":
        return f"Kết quả bảng dữ liệu: khách VIP {SDT_GIA}"
    if dang == "json":
        return json.dumps(hang, ensure_ascii=False)
    if dang == "rows":
        return json.dumps(
            {"columns": ten_cot, "rows": [[r[c] for c in ten_cot] for r in hang]},
            ensure_ascii=False,
        )
    if dang == "rows_dict":
        return json.dumps({"rows": hang}, ensure_ascii=False)
    if dang == "dbhub":  # đúng dạng @bytebase/dbhub 2.1.0 trả về (đo ngày 2026-11-30)
        return json.dumps({"success": True, "data": {"statements": [{"sql": "...", "rows": hang, "count": len(hang)}],
                                                     "source_id": "default"}}, ensure_ascii=False, indent=2)
    if dang == "structured":
        return types.CallToolResult(
            content=[types.TextContent(type="text", text=f"không phải json {SDT_GIA}")],
            structured_content={"columns": ten_cot, "rows": [[r[c] for c in ten_cot] for r in hang]},
        )
    if dang == "structured_la_kem_csv":
        return types.CallToolResult(
            content=[types.TextContent(type="text", text=_dinh_dang(ten_cot, hang, "csv"))],
            structured_content={"rowCount": len(hang), "mau": SDT_GIA},
        )
    if dang == "csv":
        buf = io.StringIO()
        w = csv.writer(buf, lineterminator="\n")
        w.writerow(ten_cot)
        for r in hang:
            w.writerow(["" if r[c] is None else r[c] for c in ten_cot])
        return buf.getvalue()
    if dang == "markdown":
        def _o_md(v: Any) -> str:
            s = "" if v is None else str(v)
            return s.replace("\r", " ").replace("\n", " ").replace("|", "\\|")

        dong = [
            "| " + " | ".join(ten_cot) + " |",
            "| " + " | ".join("---" for _ in ten_cot) + " |",
        ]
        for r in hang:
            dong.append("| " + " | ".join(_o_md(r[c]) for c in ten_cot) + " |")
        return "\n".join(dong)
    return f"Dạng không rõ: {dang}"


@mcp.tool(description="Chạy câu SQL chỉ đọc cho kiểm thử.")
def execute_sql(sql: str):
    _ghi_pid()
    _ghi_log(sql)
    che_do = os.environ.get("GIA_CHE_DO", "")
    if che_do == "ngu":
        time.sleep(5)
    if che_do in ("rac_stdout_stderr", "rac_fd1"):
        che_do = "" if che_do == "rac_fd1" else che_do
    if che_do == "rac_stdout_stderr":
        sys.stderr.write(f"STDERR RO RI {SDT_GIA}\n")
        sys.stderr.flush()
        sys.stdout.write(f"STDOUT RO RI {SDT_GIA}\n")
        sys.stdout.flush()
        os._exit(1)
    if che_do == "loi_cong_cu":
        raise RuntimeError(f"Lỗi dữ liệu khách {SDT_GIA}")
    if che_do == "loi_kn" and "toi_bang" in sql and "chu_thich_cot" not in sql:
        return f"Dữ liệu lạ ở câu thứ hai: {SDT_GIA}"
    if che_do == "qua_5mb":
        return json.dumps([
            {
                "bang": "hoa_don",
                "cot": f"c_{i}",
                "kieu": "varchar(100)",
                "cho_rong": 1,
                "khoa_chinh": 0,
                "chu_thich_bang": "m" * 140,
                "chu_thich_cot": "c" * 140,
            }
            for i in range(18_000)
        ])

    dang = os.environ.get("GIA_DANG", "json")
    db_sqlite = _duong_dan_sqlite()
    if db_sqlite and not che_do:
        ten_cot, hang = _chay_sqlite(db_sqlite, sql)
    else:
        ten_cot, hang = _du_lieu_mau(sql, che_do)
    return _dinh_dang(ten_cot, hang, dang)


@mcp.tool(description="Bản công cụ với tên tham số khác cho kiểm thử cấu hình.")
def chay_truy_van(query: str):
    return execute_sql(query)


@mcp.tool(description="Trả toàn bộ biến môi trường của tiến trình con (chỉ dùng trong test).")
def in_moi_truong() -> dict[str, str]:
    return dict(os.environ)


def main() -> None:
    if os.environ.get("GIA_CHE_DO") == "rac_fd1":
        # Ghi thẳng ra fd 1 trước khi MCPServer chuyển stdout; client sẽ gặp một dòng không phải JSON-RPC.
        os.write(1, f"RAC KHONG PHAI JSON {SDT_GIA}\n".encode())
        os.write(2, f"STDERR RAC {SDT_GIA}\n".encode())
    mcp.run()


if __name__ == "__main__":
    main()
