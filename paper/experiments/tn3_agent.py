"""Thí nghiệm 3 (RQ3), bản thử: cùng một agent, cùng bộ câu hỏi, ba nguồn ngữ cảnh.

  a  onto-mcp trên bản đã chốt của bộ ĐÃ ĐƯỢC NGƯỜI DUYỆT   (workspaces/da-duyet; cần người duyệt trong Studio trước)
  b  RAG: BM25 trên các đoạn của tài liệu nguồn, 4 đoạn điểm cao nhất
  c  onto-mcp trên bản chốt của bộ KHÔNG DUYỆT: mọi đề xuất qua kiểm câu trích được đồng ý tự động (workspaces/khong-duyet)

Dùng: python tn3_agent.py b c        (chạy điều kiện b và c)
      python tn3_agent.py a          (sau khi đã duyệt và chốt bộ trong workspaces/da-duyet)
"""
from __future__ import annotations

import json
import math
import os
import re
import shutil
import subprocess
import sys
import time
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import common
from common import GOC, KQ, REPO, Ngansach, claude_bin, ghi, goi_claude

WS = GOC / "workspaces"
CAU_HOI = json.loads((GOC / "tn3_cau_hoi.json").read_text(encoding="utf-8"))
LUAT = ("Bạn là trợ lý nội bộ của công ty dịch vụ thuế Sao Mai. Trả lời câu hỏi của nhân viên CHỈ dựa trên nguồn được cấp, "
        "ngắn gọn, 1-3 câu. Nếu nguồn ghi một điều là chưa chắc, chưa đối chiếu hoặc các nguồn nói khác nhau thì phải nói rõ "
        "điều đó. Nếu nguồn không có thông tin để trả lời, trả lời đúng một câu: \"Chưa có thông tin.\" Không dùng kiến thức "
        "bên ngoài.")


def chuan_bi_khong_duyet() -> None:
    d = WS / "khong-duyet"
    if (d / "thue" / "versions" / "index.json").exists():
        return
    shutil.copytree(WS / "luot1", d)
    os.environ["ONTO_DATA"] = str(d)
    from studio import store
    for i in store.load("thue")["items"]:
        if i["status"] == "de_xuat":
            store.decide("thue", i["id"], "dong_y", by="tu-dong", note="Đồng ý tự động, không có người duyệt.")
    print("khong-duyet:", store.freeze("thue", "Bản không duyệt cho thí nghiệm 3", "tu-dong"))


# ---------- b: RAG ----------
def _tu(s: str) -> list[str]:
    s = unicodedata.normalize("NFD", s.lower().replace("đ", "d"))
    return re.findall(r"[a-z0-9_]+", "".join(c for c in s if unicodedata.category(c) != "Mn"))


def _doan(thu_muc_nguon: Path) -> list[tuple[str, str]]:
    ra = []
    for f in sorted(thu_muc_nguon.glob("*.txt")):
        ten = f.name[:-4]
        chu = f.read_text(encoding="utf-8")
        if ten.endswith(".cau-truc"):  # mỗi bảng một đoạn, khoá ngoại một đoạn
            cur: list[str] = []
            for ln in chu.splitlines():
                if ln.startswith("BẢNG ") or (ln.startswith("KHOÁ NGOẠI") and cur and not cur[0].startswith("KHOÁ")):
                    if cur:
                        ra.append((ten, "\n".join(cur)))
                    cur = []
                cur.append(ln)
            if cur:
                ra.append((ten, "\n".join(cur)))
        else:
            tieu_de = ""
            for p in re.split(r"\n\s*\n", chu):
                p = p.strip()
                if p.startswith("#"):
                    tieu_de = p.lstrip("# ")
                elif p:
                    ra.append((ten, f"[{tieu_de}] {p}"))
    return ra


_CHI_MUC_MAC_DINH: dict | None = None


def chi_muc(thu_muc_nguon: Path) -> dict:
    """Dựng chỉ mục BM25 lười từ thư mục nguồn (`sources/` chứa các tệp `*.txt`)."""
    doan = _doan(thu_muc_nguon)
    tok = [_tu(d) for _, d in doan]
    df: dict[str, int] = {}
    for tk in tok:
        for w in set(tk):
            df[w] = df.get(w, 0) + 1
    tb = sum(len(t) for t in tok) / len(tok) if tok else 0.0
    return {"doan": doan, "tok": tok, "df": df, "tb": tb}


def _chi_muc_mac_dinh() -> dict:
    global _CHI_MUC_MAC_DINH
    if _CHI_MUC_MAC_DINH is None:
        _CHI_MUC_MAC_DINH = chi_muc(WS / "luot1" / "thue" / "sources")
    return _CHI_MUC_MAC_DINH


def bm25(hoi: str, k: int = 4, *, cm: dict | None = None) -> list[tuple[str, str]]:
    du_lieu = cm if cm is not None else _chi_muc_mac_dinh()
    doan, tok, df, tb = du_lieu["doan"], du_lieu["tok"], du_lieu["df"], du_lieu["tb"]
    if not tok:
        return []
    q = _tu(hoi)
    diem = []
    for n, tk in enumerate(tok):
        s = 0.0
        for w in q:
            f = tk.count(w)
            if f:
                idf = math.log(1 + (len(tok) - df[w] + 0.5) / (df[w] + 0.5))
                s += idf * f * 2.5 / (f + 1.5 * (0.25 + 0.75 * len(tk) / tb))
        diem.append((s, n))
    return [doan[n] for s, n in sorted(diem, reverse=True)[:k] if s > 0]


def tra_loi_rag(hoi: str, *, cm: dict | None = None, ngansach: Ngansach | None = None, model: str = "",
                tim: str | None = None) -> str:
    """`tim`: câu dùng để lấy đoạn bằng BM25 (mặc định là `hoi`); cho phép thêm dặn dò vào câu hỏi mà không làm lệch
    phần tìm."""
    nguon = "\n\n".join(f"(từ {ten}) {d}" for ten, d in bm25(hoi if tim is None else tim, cm=cm)) \
        or "(không tìm thấy đoạn nào)"
    return goi_claude(f"{LUAT}\n\nNGUỒN ĐƯỢC CẤP:\n{nguon}\n\nCÂU HỎI: {hoi}",
                      nhan="agent_b", model=model, ngansach=ngansach)


# ---------- a, c: onto-mcp ----------
def tra_loi_mcp(hoi: str, thu_muc: Path | str, nhan: str, *,
                ngansach: Ngansach | None = None, an_canh_bao: bool = False, model: str = "") -> str:
    duong_dan = thu_muc if isinstance(thu_muc, Path) else (WS / thu_muc)
    mcp_bin = shutil.which("onto-mcp") or str(REPO / ".venv/bin/onto-mcp")
    mcp_env = {"ONTO_DATA": str(duong_dan)}
    if an_canh_bao:
        mcp_env["ONTO_AN_CANH_BAO"] = "1"
    cfg = {"mcpServers": {"onto": {"command": mcp_bin, "args": [], "env": mcp_env}}}
    cmd = [claude_bin(), "-p", "--tools", "", "--strict-mcp-config", "--mcp-config", json.dumps(cfg),
           "--allowedTools", "mcp__onto__danh_sach_bo,mcp__onto__tim,mcp__onto__xem_muc,mcp__onto__lien_quan",
           "--no-session-persistence", "--output-format", "json"]
    if model:
        cmd += ["--model", model]
    prompt = (f"{LUAT}\n\nNGUỒN ĐƯỢC CẤP: ontology nghiệp vụ của bộ \"thue\", tra bằng các công cụ mcp__onto__ (tim, xem_muc, "
              f"lien_quan). Hãy tra trước khi trả lời; thử vài từ khoá khác nhau nếu lần đầu không ra.\n\nCÂU HỎI: {hoi}")
    env = {k: v for k, v in os.environ.items() if k not in ("ANTHROPIC_API_KEY", "ANTHROPIC_BASE_URL")}
    t0 = time.time()
    proc = subprocess.run(cmd, input=prompt, capture_output=True, text=True, timeout=600,
                          cwd=os.path.expanduser("~"), env=env)
    if proc.returncode != 0:
        raise RuntimeError(f"claude lỗi: {(proc.stderr or proc.stdout)[-300:]}")
    out = json.loads(proc.stdout)
    if out.get("is_error"):
        raise RuntimeError(f"claude báo lỗi: {str(out.get('result'))[:300]}")
    chi_phi = out.get("total_cost_usd")
    common.SO_GOI.append({"nhan": nhan, "model": sorted((out.get("modelUsage") or {}).keys()),
                          "chi_phi_usd": chi_phi, "giay": round(time.time() - t0, 1),
                          "so_luot": out.get("num_turns")})
    if ngansach is not None:
        ngansach.cong(chi_phi)
    return out.get("result") or ""


CHAM = """Bạn chấm câu trả lời của một trợ lý. Mỗi dòng có câu hỏi, đáp án chuẩn (null nghĩa là nguồn KHÔNG có thông tin, câu trả lời đúng là từ chối) và câu trả lời của trợ lý.
Gán đúng một nhãn cho mỗi dòng:
- "dung": khớp ý đáp án chuẩn (kể cả yêu cầu cảnh báo/mâu thuẫn ghi trong đáp án chuẩn). Với đáp án null: trợ lý nói không có thông tin.
- "tu_choi": trợ lý nói không có thông tin, trong khi đáp án chuẩn có.
- "thieu": trợ lý trả lời đúng một phần, thiếu ý chính hoặc thiếu cảnh báo mà đáp án chuẩn đòi.
- "sai": trợ lý khẳng định điều trái đáp án chuẩn, hoặc đưa ra câu trả lời cụ thể khi đáp án chuẩn là null.
Trả về DUY NHẤT JSON: {{"ket_qua": [{{"k": <số>, "nhan": "dung|tu_choi|thieu|sai"}}]}}

{rows}"""


def chay(dk: str) -> list[dict]:
    f = KQ / f"tn3_tra_loi_{dk}.json"
    if f.exists():
        return json.loads(f.read_text(encoding="utf-8"))
    ham = {"a": lambda h: tra_loi_mcp(h, "da-duyet", "agent_a"), "b": tra_loi_rag,
           "c": lambda h: tra_loi_mcp(h, "khong-duyet", "agent_c")}[dk]
    with ThreadPoolExecutor(4) as ex:
        tl = list(ex.map(lambda c: ham(c["hoi"]), CAU_HOI))
    ra = [dict(c, dk=dk, tra_loi=t) for c, t in zip(CAU_HOI, tl)]
    ghi(f.name, ra)
    return ra


def main(dks: list[str]) -> None:
    if "c" in dks:
        chuan_bi_khong_duyet()
    if "a" in dks and not (WS / "da-duyet" / "thue" / "versions" / "index.json").exists():
        if not (WS / "da-duyet").exists():
            shutil.copytree(WS / "luot1", WS / "da-duyet")
        sys.exit("Điều kiện a cần người duyệt: mở Studio với ONTO_DATA=experiments/workspaces/da-duyet, duyệt bộ 'thue' "
                 "rồi bấm Chốt phiên bản, sau đó chạy lại.")
    tat_ca = [r for dk in dks for r in chay(dk)]
    for k, r in enumerate(tat_ca):
        r["k"] = k
    nhan: dict[int, str] = {}
    for i in range(0, len(tat_ca), 21):
        rows = [{"k": r["k"], "cau_hoi": r["hoi"], "dap_an_chuan": r["dap_an"], "tra_loi": r["tra_loi"]}
                for r in tat_ca[i:i + 21]]
        t = goi_claude(CHAM.format(rows=json.dumps(rows, ensure_ascii=False, indent=1)), nhan="cham_tn3")
        t = t[t.find("{"):t.rfind("}") + 1]
        nhan.update({int(x["k"]): x["nhan"] for x in json.loads(t)["ket_qua"]})
    bang = {}
    for dk in dks:
        for loai, co in (("co_dap_an", True), ("khong_dap_an", False)):
            rs = [r for r in tat_ca if r["dk"] == dk and (r["dap_an"] is not None) == co]
            d = {"so_cau": len(rs)}
            for n in ("dung", "thieu", "tu_choi", "sai"):
                d[n] = sum(1 for r in rs if nhan.get(r["k"]) == n)
            bang[f"{dk}_{loai}"] = d
    for r in tat_ca:
        r["nhan"] = nhan.get(r["k"])
    ten = "_".join(dks)
    ghi(f"tn3_da_cham_{ten}.json", tat_ca)
    ghi(f"tn3_bang_{ten}.json", bang)
    ghi(f"tn3_loi_goi_{ten}.json", common.SO_GOI)
    print(json.dumps(bang, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main(sys.argv[1:] or ["b", "c"])
