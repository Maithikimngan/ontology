"""Phần dùng chung cho các thí nghiệm: nạp bộ tài liệu mẫu vào một ONTO_DATA riêng, gọi claude CLI có ghi chi phí."""
from __future__ import annotations

import json
import os
import shutil
import statistics
import subprocess
import sys
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

GOC = Path(__file__).resolve().parent
MAU = GOC.parent / "tai-lieu-mau"
# Thư mục mã của Studio: cạnh thư mục bài (lúc làm việc) hoặc là gốc repo (khi bộ này nằm trong repo, ở paper/).
REPO = GOC.parent / "ontology" if (GOC.parent / "ontology").exists() else GOC.parents[1]
KQ = GOC / "ket-qua"
sys.path.insert(0, str(REPO))

SO_GOI: list[dict] = []  # mỗi lời gọi model: nhãn, model, chi phí, thời gian


def claude_bin() -> str:
    """Đường dẫn lệnh `claude`: ưu tiên `CLAUDE_BIN`, không thì tìm trên PATH. Chỉ gọi lúc dùng, không lúc import."""
    tu_bien = os.environ.get("CLAUDE_BIN", "").strip()
    if tu_bien:
        return tu_bien
    tim_thay = shutil.which("claude")
    if tim_thay:
        return tim_thay
    raise RuntimeError("Không thấy claude; đặt CLAUDE_BIN.")


def _commit_hien_tai() -> str | None:
    try:
        r = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True, timeout=10, cwd=REPO)
        if r.returncode != 0:
            return None
        sha = r.stdout.strip()
        st = subprocess.run(["git", "status", "--porcelain"], capture_output=True, text=True, timeout=10, cwd=REPO)
        if st.returncode == 0 and st.stdout.strip():
            sha += "-dirty"
        return sha
    except (OSError, subprocess.SubprocessError):
        return None


def _phien_ban_claude() -> str | None:
    try:
        r = subprocess.run([claude_bin(), "--version"], capture_output=True, text=True, timeout=10)
        if r.returncode != 0:
            return None
        return r.stdout.strip() or None
    except (RuntimeError, OSError, subprocess.SubprocessError):
        return None


def meta(model: str, so_luot: int) -> dict:
    """Thông tin truy nguồn ghi kèm mỗi tệp kết quả JSON của thí nghiệm."""
    return {
        "commit": _commit_hien_tai(),
        "model": model,
        "claude_version": _phien_ban_claude(),
        "chay_luc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "so_luot": so_luot,
    }


def tom_tat(gia_tri: list[float]) -> dict:
    """Trung bình và độ lệch chuẩn mẫu qua nhiều lượt; n = 1 thì độ lệch bằng 0.0."""
    n = len(gia_tri)
    if n == 0:
        return {"tb": 0.0, "do_lech": 0.0, "n": 0, "cac_luot": []}
    return {
        "tb": float(statistics.mean(gia_tri)),
        "do_lech": float(statistics.stdev(gia_tri)) if n > 1 else 0.0,
        "n": n,
        "cac_luot": list(gia_tri),
    }


def _duong_dan_kq(ten: str) -> Path:
    ten_sach = ten[:-5] if ten.endswith(".json") else ten
    return KQ / f"{ten_sach}.json"


def da_co(ten: str) -> bool:
    """Kiểm tra `ket-qua/<ten>.json` đã tồn tại chưa (gọi trước khi gọi model để tránh chạy lại tốn hạn mức)."""
    return _duong_dan_kq(ten).exists()


def ghi_ket_qua(ten: str, du_lieu: dict, *, chay_lai: bool = False) -> bool:
    """Ghi `ket-qua/<ten>.json`; nếu đã có và không `chay_lai` thì bỏ qua, trả `False`."""
    p = _duong_dan_kq(ten)
    if p.exists() and not chay_lai:
        return False
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(du_lieu, ensure_ascii=False, indent=2), encoding="utf-8")
    return True


class Ngansach:
    """Theo dõi chi phí quy đổi cộng dồn từ CLI và dừng khi vượt trần USD."""

    def __init__(self, tran_usd: float, tran_loi_goi: int = 0) -> None:
        self.tran_usd = float(tran_usd)
        self.da_dung = 0.0
        self.tran_loi_goi = int(tran_loi_goi)  # cho agy (Gemini): không có USD, đếm lời gọi; 0 là không giới hạn
        self.so_loi_goi = 0
        self._khoa = threading.Lock()

    def dem_loi_goi(self) -> int:
        with self._khoa:
            self.so_loi_goi += 1
            if self.tran_loi_goi and self.so_loi_goi > self.tran_loi_goi:
                raise RuntimeError(f"Vượt trần lời gọi agy: {self.so_loi_goi} > {self.tran_loi_goi}.")
            return self.so_loi_goi

    def cong(self, usd: float | None) -> float:
        with self._khoa:
            if usd:
                self.da_dung += float(usd)
            tong = self.da_dung
            print(f"[ngansach] cộng dồn: {tong:.4f} / {self.tran_usd:.2f} USD", file=sys.stderr, flush=True)
            if tong > self.tran_usd:
                raise RuntimeError(f"Vượt trần ngân sách: {tong:.4f} USD > {self.tran_usd:.2f} USD.")
            return tong

    def runner(self, model: str | None = None, *, nhan: str = "runner") -> Callable[[str], str]:
        """Trả hàm `Callable[[str], str]` dùng làm `runner=` cho `extract.propose`/`cham`/`ra_soat_mau_thuan`."""
        def chay(prompt: str) -> str:
            if self.da_dung > self.tran_usd:
                raise RuntimeError(f"Vượt trần ngân sách: {self.da_dung:.4f} USD > {self.tran_usd:.2f} USD.")
            return goi_claude(prompt, nhan=nhan, model=model or "", ngansach=self)

        return chay


def goi_claude(prompt: str, *, nhan: str, model: str = "", ngansach: Ngansach | None = None) -> str:
    """Cùng cờ với `studio.models.chay_claude_cli`, thêm ghi chi phí và thời gian."""
    cmd = [claude_bin(), "-p", "--tools", "", "--strict-mcp-config", "--no-session-persistence",
           "--output-format", "json"]
    if model:
        cmd += ["--model", model]
    env = {k: v for k, v in os.environ.items() if k not in ("ANTHROPIC_API_KEY", "ANTHROPIC_BASE_URL")}
    t0 = time.time()
    proc = subprocess.run(cmd, input=prompt, capture_output=True, text=True, timeout=900,
                          cwd=os.path.expanduser("~"), env=env)
    if proc.returncode != 0:
        raise RuntimeError(f"claude lỗi (mã {proc.returncode}): {(proc.stderr or proc.stdout)[-400:]}")
    out = json.loads(proc.stdout)
    if out.get("is_error"):
        raise RuntimeError(f"claude báo lỗi: {str(out.get('result'))[:400]}")
    chi_phi = out.get("total_cost_usd")
    SO_GOI.append({"nhan": nhan, "model": sorted((out.get("modelUsage") or {}).keys()),
                   "chi_phi_usd": chi_phi, "giay": round(time.time() - t0, 1),
                   "ky_tu_prompt": len(prompt)})
    if ngansach is not None:
        ngansach.cong(chi_phi)
    return out.get("result") or ""


def nap_bo(thu_muc_du_lieu: Path, bo: str = "thue") -> list[str]:
    """Tạo bộ trong `thu_muc_du_lieu`, nạp ba tài liệu và tệp .sql qua đúng hàm của Studio. Trả tên các tài liệu."""
    os.environ["ONTO_DATA"] = str(thu_muc_du_lieu)
    from studio import cau_truc, sources, store
    thu_muc_du_lieu.mkdir(parents=True, exist_ok=True)
    if not (thu_muc_du_lieu / bo / "ontology.json").exists():
        store.create(bo, "Dịch vụ thuế hộ kinh doanh (mẫu)")
    for f in sorted(MAU.glob("*.md")):
        if f.name != "README.md":
            sources.add(bo, f.name, f.read_bytes())
    sql = MAU / "he-thong-cu.sql"
    cau_truc.luu(bo, "he-thong-cu", cau_truc.doc_sql(sql.name, sql.read_bytes()))
    return [s["name"] for s in sources.listing(bo)]


def ghi(ten: str, du_lieu) -> Path:
    KQ.mkdir(exist_ok=True)
    p = KQ / ten
    p.write_text(json.dumps(du_lieu, ensure_ascii=False, indent=2), encoding="utf-8")
    return p


# ---------- Bộ D2 (Odoo) và agent đóng vai ----------
D2 = GOC.parent / "du-lieu" / "d2"
SAO_MAI_DAP_AN = GOC.parent / "du-lieu" / "sao-mai"


def nap_d2(thu_muc_du_lieu: Path, bo: str = "d2") -> list[str]:
    """Tạo bộ D2 trong `thu_muc_du_lieu`: tài liệu Odoo (paper/du-lieu/d2/tai-lieu/*.md) và schema odoo-schema.sql, qua
    đúng hàm của Studio. Trả tên các tài liệu thường (không gồm tệp cấu trúc)."""
    os.environ["ONTO_DATA"] = str(thu_muc_du_lieu)
    from studio import cau_truc, sources, store
    thu_muc_du_lieu.mkdir(parents=True, exist_ok=True)
    if not (thu_muc_du_lieu / bo / "ontology.json").exists():
        store.create(bo, "Odoo Community 17 (D2)")
    ten = []
    for f in sorted((D2 / "tai-lieu").glob("*.md")):
        sources.add(bo, f.name, f.read_bytes())
        ten.append(f.name)
    sql = D2 / "odoo-schema.sql"
    cau_truc.luu(bo, "odoo-schema", cau_truc.doc_sql(sql.name, sql.read_bytes()))
    return ten


def goi_agy(prompt: str, *, nhan: str, model: str = "gemini-4-neon-medium", ngansach: "Ngansach | None" = None) -> str:
    """Một lời gọi Antigravity (Gemini) không tương tác. Chạy trong thư mục tạm rỗng để agent không đụng được repo.
    agy không trả chi phí: ghi số lời gọi; `ngansach` (nếu có) đếm lời gọi theo trần `tran_loi_goi`."""
    import tempfile
    agy = shutil.which("agy") or os.environ.get("AGY_BIN", "")
    if not agy:
        raise RuntimeError("Không thấy agy.")
    if ngansach is not None:
        ngansach.dem_loi_goi()
    t0 = time.time()
    with tempfile.TemporaryDirectory() as tmp:
        proc = subprocess.run([agy, "-p", prompt, "--model", model, "--output-format", "json", "--print-timeout", "900s"],
                              capture_output=True, text=True, timeout=1000, cwd=tmp)
    out = None
    for dong in reversed(proc.stdout.strip().splitlines()):
        try:
            out = json.loads(dong)
            break
        except ValueError:
            continue
    if out is None:
        raise RuntimeError(f"agy lỗi (mã {proc.returncode}): {(proc.stderr or proc.stdout)[-400:]}")
    if out.get("status") == "ERROR" or out.get("error"):
        raise RuntimeError(f"agy báo lỗi: {str(out.get('error'))[:400]}")
    SO_GOI.append({"nhan": nhan, "model": [model], "chi_phi_usd": None, "giay": round(time.time() - t0, 1),
                   "ky_tu_prompt": len(prompt)})
    return out.get("response") or ""


def runner_vai(ho: str, ngansach: "Ngansach", *, nhan: str, model: str = "") -> Callable[[str], str]:
    """Runner cho agent đóng vai: họ "claude" (claude -p, đo USD) hoặc "gemini" (agy -p, đếm lời gọi)."""
    if ho == "claude":
        return ngansach.runner(model or None, nhan=nhan)
    if ho == "gemini":
        return lambda p: goi_agy(p, nhan=nhan, model=model or "gemini-4-neon-medium", ngansach=ngansach)
    raise ValueError(f"Họ model không hợp lệ: {ho}")
