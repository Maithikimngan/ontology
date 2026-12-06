"""Test khô cho `paper/experiments/tn10_cai_loi.py`: runner giả, mô hình NLI giả, không gọi model thật."""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import pytest

THU_MUC_TN = Path(__file__).resolve().parents[1] / "paper" / "experiments"
if str(THU_MUC_TN) not in sys.path:
    sys.path.insert(0, str(THU_MUC_TN))

import common  # noqa: E402
import tn10_cai_loi as tn10  # noqa: E402


def _cam(_prompt):
    raise AssertionError("không được gọi model")


@pytest.fixture
def moi_truong(tmp_path, monkeypatch):
    monkeypatch.setenv("CLAUDE_BIN", "/usr/bin/false")
    monkeypatch.setattr(common, "KQ", tmp_path / "ket-qua")
    monkeypatch.setattr(common, "SO_GOI", [])
    nguon = tn10.dung_nguon_gia(tmp_path / "nguon")
    return tmp_path, nguon


def _bam(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def test_chon_muc_chi_lay_dong_y_khong_sua(moi_truong):
    _, nguon = moi_truong
    bo = tn10.dung_bo_thu(nguon, "thue", tn10.runner_dung_gia, so_muc=4)
    assert sorted(bo["goc"]) == ["hoa_don", "ke_toan_kiem_hoa_don", "ke_toan_vien", "phi_dich_vu"]
    assert bo["so_muc_theo_lop"] == {"D": 4, "S": 4, "B": 4, "L": 4}
    assert {m["id"].rsplit("__", 1)[1] for m in bo["muc"]} == set("DSBL")
    s = next(m for m in bo["muc"] if m["id"] == "hoa_don__S")
    d = next(m for m in bo["muc"] if m["id"] == "hoa_don__D")
    assert s["quote"] == d["quote"] and s["definition"] != d["definition"]


def test_thieu_muc_du_dieu_kien_thi_dung(moi_truong):
    _, nguon = moi_truong
    with pytest.raises(SystemExit, match="cần 60"):
        tn10.dung_bo_thu(nguon, "thue", lambda lop: _cam)


def test_chay_du_va_khong_goi_lai(moi_truong):
    tmp, nguon = moi_truong
    bam_truoc = _bam(nguon / "thue" / "ontology.json")
    bo = tn10.dung_bo_thu(nguon, "thue", tn10.runner_dung_gia, so_muc=4)
    common.ghi_ket_qua("tn10_bo_thu", bo)
    goi = []

    def runner(p):
        goi.append(len(tn10._danh_sach_trong_prompt(p, "CÁC MỤC CẦN KIỂM:")))
        return tn10.runner_cham_gia(len(goi))(p)

    kq = tn10.kiem(nguon, tmp / "lam", runner, mo_hinh=tn10.mo_hinh_nli_gia)
    assert goi == [16, 16, 16]  # mỗi lượt chấm đủ 16 mục trên bản chép mới, không dùng lại doc["cham"]
    assert _bam(nguon / "thue" / "ontology.json") == bam_truoc  # nguồn không bị sửa
    b = kq["bang"]
    assert b["B"]["verify"]["loai"] == 4 and b["S"]["verify"]["loai"] == 0 and b["D"]["verify"]["loai"] == 0
    assert b["S"]["cham"]["ti_le"]["n"] == 3
    assert set(kq["chi_so"]["ti_le_bat"]) == {"S", "B"} and set(kq["chi_so"]["ti_le_bao_nham"]) == {"D", "L"}
    assert "B" in kq["theo_thiet_ke"] and "S" in kq["theo_thiet_ke"]
    assert set(kq["meta"]) == {"commit", "model", "claude_version", "chay_luc", "so_luot"}
    common.ghi_ket_qua("tn10_ket_qua", kq)
    # Kết quả đã có: kiểm trước khi gọi model, không gọi lại.
    assert tn10.main(["--dung-bo-thu", "--kiem", "--nguon", str(nguon)], _runner=_cam) == 0
    # Lượt máy chấm đã lưu cũng không gọi lại.
    (common.KQ / "tn10_ket_qua.json").unlink()
    kq2 = tn10.kiem(nguon, tmp / "lam", _cam, mo_hinh=tn10.mo_hinh_nli_gia)
    assert kq2["bang"] == kq["bang"]


def test_nli_chua_cai(moi_truong, monkeypatch):
    tmp, nguon = moi_truong
    monkeypatch.setattr(tn10.nli, "san_sang", lambda: False)
    common.ghi_ket_qua("tn10_bo_thu", tn10.dung_bo_thu(nguon, "thue", tn10.runner_dung_gia, so_muc=4))
    kq = tn10.kiem(nguon, tmp / "lam", tn10.runner_cham_gia(1))
    assert all(d["nli"] == "chua_cai" for d in kq["bang"].values())
    assert all(c["nli"] == {"nhan": "chua_cai"} for c in kq["chi_tiet"])
    assert kq["chi_so"]["ti_le_bat"]["S"]["nli_mau_thuan"] == "chua_cai"


def test_kiem_chua_co_bo_thu(moi_truong):
    tmp, nguon = moi_truong
    with pytest.raises(SystemExit, match="dung-bo-thu"):
        tn10.kiem(nguon, tmp / "lam", _cam)


def test_chay_kho_khong_dung_ket_qua_that(monkeypatch):
    monkeypatch.setenv("CLAUDE_BIN", "/usr/bin/false")
    truoc = sorted(p.name for p in common.KQ.glob("tn10_*"))
    kq = tn10.chay_kho()
    assert kq["bang"]["D"]["so_muc"] == 4
    assert sorted(p.name for p in common.KQ.glob("tn10_*")) == truoc
    json.dumps(kq, ensure_ascii=False)
