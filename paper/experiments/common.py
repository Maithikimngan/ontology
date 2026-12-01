"""Phần dùng chung cho các thí nghiệm: nạp bộ tài liệu mẫu vào một ONTO_DATA riêng, gọi claude CLI có ghi chi phí."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

GOC = Path(__file__).resolve().parent
MAU = GOC.parent / "tai-lieu-mau"
# Thư mục mã của Studio: cạnh thư mục bài (lúc làm việc) hoặc là gốc repo (khi bộ này nằm trong repo, ở paper/).
REPO = GOC.parent / "ontology" if (GOC.parent / "ontology").exists() else GOC.parents[1]
KQ = GOC / "ket-qua"
sys.path.insert(0, str(REPO))

SO_GOI: list[dict] = []  # mỗi lời gọi model: nhãn, model, chi phí, thời gian


def goi_claude(prompt: str, *, nhan: str, model: str = "") -> str:
    """Cùng cờ với `studio.models.chay_claude_cli`, thêm ghi chi phí và thời gian."""
    cmd = ["/opt/homebrew/bin/claude", "-p", "--tools", "", "--strict-mcp-config", "--no-session-persistence",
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
    SO_GOI.append({"nhan": nhan, "model": sorted((out.get("modelUsage") or {}).keys()),
                   "chi_phi_usd": out.get("total_cost_usd"), "giay": round(time.time() - t0, 1),
                   "ky_tu_prompt": len(prompt)})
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
