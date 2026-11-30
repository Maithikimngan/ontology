"""Máy chủ MCP chỉ đọc cho agent tra ontology đã chốt. Chạy kiểu stdio bằng lệnh `onto-mcp`; không mở cổng mạng.

Lớp mỏng nối `studio.query` (đọc bản chốt) với `studio.mcp_log` (sổ ghi câu hỏi). Máy chủ không ghi vào ontology; thứ
duy nhất nó ghi là sổ `workspaces/<bo>/mcp_log.jsonl`.

Gói `mcp` bản 2 đổi tên `FastMCP` thành `MCPServer` (cùng kiểu khai công cụ bằng decorator).
"""
from __future__ import annotations

from typing import Any

from mcp.server.mcpserver import MCPServer

from . import mcp_log, query
from .query import KhongTraLoi

mcp = MCPServer("ontology-studio")


def _khong_tra_loi(bo: str, e: KhongTraLoi) -> dict[str, Any]:
    # Không có bản nào để trả lời: không phải lỗ hổng của ontology, nên không ghi sổ.
    return {"bo": bo, "thong_bao": str(e)}


@mcp.tool(description="Liệt kê các bộ ontology đã chốt ít nhất một bản: mã bộ, tên, bản mới nhất, số mục.")
def danh_sach_bo() -> dict[str, Any]:
    return query.danh_sach_bo()


@mcp.tool(description=(
    "Tìm mục trong bản chốt của một bộ theo tên, mã hoặc định nghĩa; không phân biệt hoa thường và dấu; "
    "tối đa 10 kết quả. Bỏ trống phien_ban thì dùng bản mới nhất. "
    "Chỉ tra khái niệm nghiệp vụ (ví dụ: đại lý thuế, hồ sơ). Không tra tên, số điện thoại hay dữ liệu của khách."
))
def tim(bo: str, tu_khoa: str, phien_ban: int | None = None) -> dict[str, Any]:
    try:
        r = query.tim(bo, tu_khoa, phien_ban)
    except KhongTraLoi as e:
        return _khong_tra_loi(bo, e)
    mcp_log.ghi(bo, "tim", {"tu_khoa": tu_khoa, "phien_ban": phien_ban}, r["phien_ban"], len(r["ket_qua"]))
    return r


@mcp.tool(description=(
    "Xem đủ trường của một mục theo mã: loại, tên, định nghĩa, độ chắc chắn, ghi chú của máy (note), "
    "ghi chú duyệt (review_note), nguồn; mục quan hệ có thêm hai đầu. Bỏ trống phien_ban thì dùng bản mới nhất."
))
def xem_muc(bo: str, ma: str, phien_ban: int | None = None) -> dict[str, Any]:
    try:
        r = query.xem_muc(bo, ma, phien_ban)
    except KhongTraLoi as e:
        return _khong_tra_loi(bo, e)
    # `ket_qua` là object khi thấy, danh sách rỗng khi không thấy: không dùng len.
    mcp_log.ghi(bo, "xem_muc", {"ma": ma, "phien_ban": phien_ban}, r["phien_ban"], 1 if r["ket_qua"] else 0)
    return r


@mcp.tool(description=(
    "Các quan hệ có mục `ma` ở một đầu, mỗi quan hệ kèm tên hai đầu và nguồn. "
    "Bỏ trống phien_ban thì dùng bản mới nhất."
))
def lien_quan(bo: str, ma: str, phien_ban: int | None = None) -> dict[str, Any]:
    try:
        r = query.lien_quan(bo, ma, phien_ban)
    except KhongTraLoi as e:
        return _khong_tra_loi(bo, e)
    mcp_log.ghi(bo, "lien_quan", {"ma": ma, "phien_ban": phien_ban}, r["phien_ban"], len(r["ket_qua"]))
    return r


def main() -> None:
    mcp.run()  # mặc định stdio


if __name__ == "__main__":
    main()
