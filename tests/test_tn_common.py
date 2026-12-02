"""Test hạ tầng dùng chung cho thí nghiệm (`paper/experiments/common.py`, `tn3_agent.py`) và ẩn cảnh báo ở `query.xem_muc`."""
from __future__ import annotations

import importlib
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from studio import query, store

THU_MUC_TN = Path(__file__).resolve().parents[1] / "paper" / "experiments"
if str(THU_MUC_TN) not in sys.path:
    sys.path.insert(0, str(THU_MUC_TN))

import common  # noqa: E402


def test_tom_tat():
    assert common.tom_tat([1, 2, 3]) == {"tb": 2.0, "do_lech": 1.0, "n": 3, "cac_luot": [1, 2, 3]}
    mot = common.tom_tat([5])
    assert mot == {"tb": 5.0, "do_lech": 0.0, "n": 1, "cac_luot": [5]}


def test_claude_bin_theo_bien_moi_truong(monkeypatch):
    monkeypatch.setenv("CLAUDE_BIN", "/gia/claude-rieng")
    assert common.claude_bin() == "/gia/claude-rieng"


def test_claude_bin_khong_thay_bao_loi(monkeypatch):
    monkeypatch.delenv("CLAUDE_BIN", raising=False)
    monkeypatch.setattr(common.shutil, "which", lambda _ten: None)
    with pytest.raises(RuntimeError, match="CLAUDE_BIN"):
        common.claude_bin()


def test_meta_du_5_khoa(monkeypatch):
    monkeypatch.setenv("CLAUDE_BIN", "/gia/claude")

    def chay_gia(cmd, **_kw):
        if cmd[0] == "/gia/claude":
            return SimpleNamespace(returncode=0, stdout="1.2.3 (Claude Code)\n", stderr="")
        if "rev-parse" in cmd:
            return SimpleNamespace(returncode=0, stdout="abc1234\n", stderr="")
        if "status" in cmd:
            return SimpleNamespace(returncode=0, stdout=" M foo.py\n", stderr="")
        raise AssertionError(cmd)

    monkeypatch.setattr(common.subprocess, "run", chay_gia)
    m = common.meta("claude-sonnet", 3)
    assert set(m.keys()) == {"commit", "model", "claude_version", "chay_luc", "so_luot"}
    assert m["commit"] == "abc1234-dirty"
    assert m["model"] == "claude-sonnet"
    assert m["claude_version"] == "1.2.3 (Claude Code)"
    assert m["so_luot"] == 3
    assert "T" in m["chay_luc"]


def test_da_co_va_ghi_ket_qua(tmp_path, monkeypatch):
    monkeypatch.setattr(common, "KQ", tmp_path)
    assert not common.da_co("thu_nghiem")
    assert common.ghi_ket_qua("thu_nghiem", {"lan": 1}, chay_lai=False) is True
    assert common.da_co("thu_nghiem")
    assert json.loads((tmp_path / "thu_nghiem.json").read_text(encoding="utf-8")) == {"lan": 1}

    # Lần hai với chay_lai=False không ghi đè.
    assert common.ghi_ket_qua("thu_nghiem", {"lan": 2}, chay_lai=False) is False
    assert json.loads((tmp_path / "thu_nghiem.json").read_text(encoding="utf-8")) == {"lan": 1}

    # chay_lai=True thì ghi đè.
    assert common.ghi_ket_qua("thu_nghiem", {"lan": 3}, chay_lai=True) is True
    assert json.loads((tmp_path / "thu_nghiem.json").read_text(encoding="utf-8")) == {"lan": 3}


def test_ngansach_cong_vuot_tran():
    ns = common.Ngansach(1.0)
    ns.cong(0.6)
    with pytest.raises(RuntimeError):
        ns.cong(0.6)


def test_ngansach_runner(monkeypatch):
    monkeypatch.setenv("CLAUDE_BIN", "/gia/claude")
    da_goi: list[list[str]] = []

    def chay_gia(cmd, **_kw):
        da_goi.append(cmd)
        return SimpleNamespace(
            returncode=0,
            stdout=json.dumps({"result": "tra loi gia", "total_cost_usd": 0.4, "modelUsage": {"sonnet": {}}}),
            stderr="",
        )

    monkeypatch.setattr(common.subprocess, "run", chay_gia)
    ns = common.Ngansach(1.0)
    r = ns.runner("haiku")
    assert r("xin chao") == "tra loi gia"
    assert da_goi[0][0] == "/gia/claude"
    assert "--output-format" in da_goi[0] and "json" in da_goi[0]
    assert "--model" in da_goi[0] and "haiku" in da_goi[0]
    assert ns.da_dung == pytest.approx(0.4)


def test_import_tn3_agent_khong_can_luot1(tmp_path, monkeypatch):
    # Xoá khỏi sys.modules nếu đã nạp để chắc chắn import không đụng workspaces/luot1.
    sys.modules.pop("tn3_agent", None)
    tn3 = importlib.import_module("tn3_agent")
    # Kiểm tra chi_muc lười trên một thư mục nguồn tạm.
    src = tmp_path / "sources"
    src.mkdir()
    (src / "quy_dinh.md.txt").write_text("# Hạn nộp\n\nHạn gửi hoá đơn là ngày 10 hàng tháng.\n", encoding="utf-8")
    cm = tn3.chi_muc(src)
    ket_qua = tn3.bm25("hạn gửi hoá đơn", cm=cm)
    assert len(ket_qua) == 1
    assert "ngày 10" in ket_qua[0][1]


def test_tra_loi_mcp_an_canh_bao_va_ngansach(tmp_path, monkeypatch):
    import tn3_agent

    monkeypatch.setenv("CLAUDE_BIN", "/gia/claude")
    lenh_chay: list[list[str]] = []

    def chay_gia(cmd, **_kw):
        lenh_chay.append(cmd)
        return SimpleNamespace(
            returncode=0,
            stdout=json.dumps({"result": "ok", "total_cost_usd": 0.25, "num_turns": 2, "modelUsage": {}}),
            stderr="",
        )

    monkeypatch.setattr(tn3_agent.subprocess, "run", chay_gia)
    ns = common.Ngansach(1.0)
    kq = tn3_agent.tra_loi_mcp("Hỏi?", tmp_path, "test", ngansach=ns, an_canh_bao=True)
    assert kq == "ok"
    assert ns.da_dung == pytest.approx(0.25)
    cmd = lenh_chay[0]
    assert cmd[0] == "/gia/claude"
    cfg = json.loads(cmd[cmd.index("--mcp-config") + 1])
    mcp_env = cfg["mcpServers"]["onto"]["env"]
    assert mcp_env["ONTO_DATA"] == str(tmp_path)
    assert mcp_env["ONTO_AN_CANH_BAO"] == "1"


def test_xem_muc_an_canh_bao_khi_dat_bien_moi_truong(monkeypatch):
    store.create("thu", "Thử")
    store.add_items("thu", [{
        "id": "han_nop", "kind": "thuc_the", "name": "Hạn nộp", "definition": "Ngày 10.",
        "certainty": "chac", "note": "", "source": {"file": "a.md", "line": 1, "quote": "Ngày 10."},
    }])
    store.decide("thu", "han_nop", "dong_y", by="po")
    store.add_flags("thu", [{
        "item": "han_nop", "note": "Tài liệu khác nói ngày 5",
        "source": {"file": "b.md", "line": 2, "quote": "Ngày 5."},
    }])
    store.freeze("thu", "v1", by="po")

    monkeypatch.delenv("ONTO_AN_CANH_BAO", raising=False)
    co = query.xem_muc("thu", "han_nop")["ket_qua"]
    assert "canh_bao" in co and "noi_khac" in co

    monkeypatch.setenv("ONTO_AN_CANH_BAO", "1")
    an = query.xem_muc("thu", "han_nop")["ket_qua"]
    assert "canh_bao" not in an and "noi_khac" not in an
