import json
import os
import shutil

import anyio
from mcp.client.session import ClientSession
from mcp.client.stdio import StdioServerParameters, stdio_client

from studio import mcp_server, store
from studio.config import domain_dir


def _muc(ma, ten, dinh_nghia=""):
    return {"id": ma, "kind": "thuc_the", "name": ten, "definition": dinh_nghia, "certainty": "chac", "note": "",
            "source": {"file": "a.md", "line": 1, "quote": "q"}}


def _bo_da_chot(bo="thu"):
    store.create(bo, "Thử")
    store.add_items(bo, [_muc("dai_ly_thue", "Đại lý thuế", "Làm thủ tục thuế thay cho hộ kinh doanh.")])
    store.decide(bo, "dai_ly_thue", "dong_y", by="po")
    store.freeze(bo, "bản đầu", by="po")
    return bo


def _so_dong(bo):
    f = domain_dir(bo) / "mcp_log.jsonl"
    return len(f.read_text(encoding="utf-8").splitlines()) if f.exists() else 0


def test_ghi_so_dung_luc():
    bo = _bo_da_chot()
    store.create("chua", "Chưa chốt")

    r = mcp_server.tim(bo, "đại lý")
    assert r["phien_ban"] == 1 and [m["ma"] for m in r["ket_qua"]] == ["dai_ly_thue"]
    assert _so_dong(bo) == 1
    dong = json.loads((domain_dir(bo) / "mcp_log.jsonl").read_text(encoding="utf-8"))
    assert dong["cong_cu"] == "tim" and dong["tham_so"]["tu_khoa"] == "đại lý" and dong["so_ket_qua"] == 1

    # Các lời gọi không trả lời được: trả {"bo", "thong_bao"} và không ghi sổ.
    for bo_goi, goi in [
        ("chua", lambda: mcp_server.tim("chua", "đại lý")),
        ("khong-co", lambda: mcp_server.tim("khong-co", "đại lý")),
        (bo, lambda: mcp_server.tim(bo, "  ,. ")),
        (bo, lambda: mcp_server.tim(bo, "đại lý", phien_ban=99)),
        (bo, lambda: mcp_server.xem_muc(bo, "dai_ly_thue", phien_ban=0)),
        (bo, lambda: mcp_server.lien_quan(bo, "dai_ly_thue", phien_ban=-1)),
    ]:
        kq = goi()
        assert set(kq) == {"bo", "thong_bao"} and kq["bo"] == bo_goi, kq
    assert _so_dong(bo) == 1
    assert _so_dong("chua") == 0
    assert not (domain_dir("khong-co") / "mcp_log.jsonl").exists()

    # danh_sach_bo không ghi sổ; xem_muc và lien_quan ghi một dòng mỗi lời gọi.
    assert [b["bo"] for b in mcp_server.danh_sach_bo()["ket_qua"]] == [bo]
    assert _so_dong(bo) == 1
    mcp_server.xem_muc(bo, "dai_ly_thue")
    mcp_server.lien_quan(bo, "dai_ly_thue")
    dong = [json.loads(x) for x in (domain_dir(bo) / "mcp_log.jsonl").read_text(encoding="utf-8").splitlines()]
    assert [(d["cong_cu"], d["so_ket_qua"]) for d in dong] == [("tim", 1), ("xem_muc", 1), ("lien_quan", 0)]


def test_khoi_stdio(data):
    _bo_da_chot()
    exe = shutil.which("onto-mcp")
    assert exe is not None, "chưa có lệnh onto-mcp trên PATH (chạy bằng `uv run pytest`)"
    tham_so = StdioServerParameters(command=exe, args=[], env={**os.environ, "ONTO_DATA": str(data)})

    async def chay():
        async with stdio_client(tham_so) as (doc, ghi):
            async with ClientSession(doc, ghi) as phien:
                await phien.initialize()
                ten = sorted(t.name for t in (await phien.list_tools()).tools)
                kq = await phien.call_tool("tim", {"bo": "thu", "tu_khoa": "đại lý"})
                return ten, kq

    ten, kq = anyio.run(chay)
    assert ten == ["danh_sach_bo", "lien_quan", "tim", "xem_muc"]
    assert not kq.is_error
    noi_dung = kq.structured_content or json.loads(kq.content[0].text)
    assert noi_dung["phien_ban"] == 1
    assert noi_dung["ket_qua"][0]["ma"] == "dai_ly_thue"
