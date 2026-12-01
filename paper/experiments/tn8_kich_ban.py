"""Đi hết chín bước của kịch bản trình diễn qua ứng dụng đang chạy, bằng model thật. Thay cho tn6 (tn6 nạp tài liệu bằng
cách gọi thẳng hàm và không có bước chốt v2, agent, lỗ hổng).

Mọi thao tác trên bộ đi qua API của Studio, là đường các nút trên giao diện gọi. Bước 8 chạy một agent thật (claude CLI)
nối với `onto-mcp` trên cùng workspace. Studio phải đang chạy trên một workspace TRỐNG:

    rm -rf workspaces/demo workspaces/demo-sau-buoc-2
    (cd ../ontology && ONTO_DATA=$PWD/../experiments/workspaces/demo ONTO_CHAM_MODEL=haiku ONTO_PORT=8031 scripts/run.sh) &
    ../ontology/.venv/bin/python tn8_kich_ban.py

Sau bước 2, workspace được chép sang `workspaces/demo-sau-buoc-2` để buổi trình diễn bắt đầu từ đó.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import time
import urllib.error
import urllib.request

from common import GOC, MAU, REPO, ghi

GOC_URL = "http://127.0.0.1:8031"
BO = "thue"
WS = GOC / "workspaces" / "demo"
CAU_BO = "Chủ hộ gửi hoá đơn của kỳ cho Sao Mai chậm nhất vào ngày 10 của tháng sau kỳ khai. "


def goi(method: str, path: str, body=None, raw: bytes | None = None, ctype: str = "application/json", van_ban=False):
    data = raw if raw is not None else (json.dumps(body).encode() if body is not None else None)
    req = urllib.request.Request(GOC_URL + path, data=data, method=method,
                                 headers={"sec-fetch-site": "same-origin", "content-type": ctype})
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            nd = r.read()
            return r.status, (nd.decode() if van_ban else json.loads(nd or b"{}"))
    except urllib.error.HTTPError as e:
        nd = e.read()
        return e.code, (nd.decode() if van_ban else json.loads(nd or b"{}"))


def tep(truong: str, ten: str, noi_dung: bytes) -> tuple[bytes, str]:
    bien = "----tn8"
    than = (f"--{bien}\r\nContent-Disposition: form-data; name=\"{truong}\"; filename=\"{ten}\"\r\n"
            f"Content-Type: application/octet-stream\r\n\r\n").encode() + noi_dung + f"\r\n--{bien}--\r\n".encode()
    return than, f"multipart/form-data; boundary={bien}"


def bang() -> dict:
    return goi("GET", f"/api/{BO}")[1]


def cho_xong() -> dict:
    t0 = time.time()
    while True:
        b = bang()
        if b["job"]["state"] != "dang_chay":
            return dict(b, giay=round(time.time() - t0))
        time.sleep(5)


def quyet(iid: str, viec: str, **them):
    return goi("POST", f"/api/{BO}/decide", dict({"item_id": iid, "action": viec}, **them))


def tom_co(b: dict) -> list[dict]:
    ten = {i["id"]: i["name"] for i in b["items"]}
    return [{"muc": f["item"], "ten_muc": ten.get(f["item"]), "trang_thai": f["status"], "ghi_chu": f.get("note"),
             "nguon": {k: f["source"][k] for k in ("file", "line", "quote")}} for f in b["flags"]]


def hoi_agent(cau: str) -> dict:
    cfg = {"mcpServers": {"onto": {"command": str(REPO / ".venv/bin/onto-mcp"), "args": [],
                                    "env": {"ONTO_DATA": str(WS)}}}}
    cmd = ["/opt/homebrew/bin/claude", "-p", "--tools", "", "--strict-mcp-config", "--mcp-config", json.dumps(cfg),
           "--allowedTools", "mcp__onto__danh_sach_bo,mcp__onto__tim,mcp__onto__xem_muc,mcp__onto__lien_quan",
           "--no-session-persistence", "--output-format", "json"]
    prompt = ("Bạn là trợ lý của công ty dịch vụ kê khai thuế Sao Mai. Chỉ trả lời bằng điều tra được trong ontology nghiệp "
              "vụ của bộ \"thue\" qua các công cụ mcp__onto__ (tim, xem_muc, lien_quan). Tra trước khi trả lời. Nếu "
              "ontology không có thì nói rõ là chưa có, không đoán. Trả lời ngắn, kèm câu trích nguồn nếu có.\n\n"
              f"CÂU HỎI: {cau}")
    env = {k: v for k, v in os.environ.items() if k not in ("ANTHROPIC_API_KEY", "ANTHROPIC_BASE_URL")}
    proc = subprocess.run(cmd, input=prompt, capture_output=True, text=True, timeout=600,
                          cwd=os.path.expanduser("~"), env=env)
    out = json.loads(proc.stdout)
    return {"cau_hoi": cau, "tra_loi": out.get("result"), "so_luot": out.get("num_turns"),
            "model": sorted((out.get("modelUsage") or {}).keys()), "chi_phi_usd": out.get("total_cost_usd")}


def main() -> None:
    kq: dict = {}
    # Bước 1: tạo bộ, tải ba tệp quy trình, đọc và lưu cấu trúc từ tệp .sql.
    b1 = {"tao_bo": goi("POST", "/api/domains", {"domain": BO, "title": "Dịch vụ thuế hộ kinh doanh (mẫu)"})[0], "tai_len": {}}
    for f in sorted(MAU.glob("*.md")):
        if f.name != "README.md":
            than, ct = tep("files", f.name, f.read_bytes())
            b1["tai_len"][f.name] = goi("POST", f"/api/{BO}/sources", raw=than, ctype=ct)[0]
    than, ct = tep("file", "he-thong-cu.sql", (MAU / "he-thong-cu.sql").read_bytes())
    ma, doc = goi("POST", f"/api/{BO}/cau-truc/file", raw=than, ctype=ct)
    b1["doc_sql"] = {"ma_http": ma, "bang": doc.get("bang")}
    b1["luu_sql"] = goi("POST", f"/api/{BO}/cau-truc/luu", {"ma": doc["ma"], "chon": [x["ten"] for x in doc["bang"]]})[0]
    b = bang()
    b1["tai_lieu"] = [s["name"] for s in b["sources"]]
    b1["cau_hinh_model"] = b["model"]
    kq["buoc1"] = b1

    # Bước 2: đề xuất có máy chấm.
    assert goi("POST", f"/api/{BO}/propose", {"cham": True})[0] == 200
    b = cho_xong()
    ten = {i["id"]: i["name"] for i in b["items"]}
    kq["buoc2"] = {"job": b["job"], "giay": b["giay"], "tong_ket": b["summary"], "co": tom_co(b),
                   "may_cham_da_xem": len(b["cham"]),
                   "may_cham_nghi_ngo": [{"muc": k, "ten_muc": ten.get(k), "ly_do": v["ly_do"], "by": v["by"]}
                                         for k, v in b["cham"].items() if v["nghi_ngo"]],
                   "muc_mau_thuan_trong_khoi": [i["id"] for i in b["items"] if i["certainty"] == "mau_thuan"]}
    ghi("tn8_kich_ban.json", kq)
    dich = GOC / "workspaces" / "demo-sau-buoc-2"
    if dich.exists():
        shutil.rmtree(dich)
    shutil.copytree(WS, dich)

    mo = [f for f in b["flags"] if f["status"] == "mo"]
    co_ma = {f["item"] for f in mo}
    # Bước 3: mục có chỗ nói khác.
    han = next((f["item"] for f in mo if "ngày 5" in f["source"]["quote"] or "ngày 10" in f["source"]["quote"]), mo[0]["item"] if mo else None)
    if han:
        kq["buoc3"] = {"muc": han, "ten_muc": ten[han], "dong_y_khong_can_cu": quyet(han, "dong_y"),
                       "dong_y_co_can_cu": quyet(han, "dong_y", note="Theo chính sách nội bộ đang hiệu lực")[0]}
        khac = next((f["item"] for f in mo if f["item"] != han), None)
        if khac:
            quyet(khac, "bo"), quyet(khac, "mo_lai")
            kq["buoc3"]["bo_roi_mo_lai_roi_dong_y_khong_can_cu"] = {"muc": khac, "ket_qua": quyet(khac, "dong_y")}
    # Bước 4: một mục lấy từ cấu trúc database đang có cờ (nếu có).
    tu_sql = [i for i in b["items"] if i["source"]["file"].endswith(".cau-truc")]
    kq["buoc4"] = {"so_muc_tu_sql": len(tu_sql),
                   "muc_tu_sql_co_co": [{"muc": i["id"], "ten": i["name"], "dinh_nghia": i["definition"], "trich": i["source"]["quote"],
                                         "co": [f["source"]["quote"] for f in mo if f["item"] == i["id"]]}
                                        for i in tu_sql if i["id"] in co_ma]}
    # Bước 5: sửa một mục máy chấm nghi ngờ.
    cho = {i["id"]: i for i in bang()["items"] if i["status"] == "de_xuat"}
    nghi = [k for k, v in b["cham"].items() if v["nghi_ngo"] and k in cho and k not in co_ma]
    if nghi:
        iid = nghi[0]
        kq["buoc5"] = {"muc": iid, "sua": quyet(iid, "sua", changes={"definition": cho[iid]["source"]["quote"]})[0],
                       "con_nhan_xet_may_cham": iid in bang()["cham"]}
    # Bước 6: duyệt, bỏ, duyệt tất cả các thực thể, rồi đề xuất lần hai.
    cho = [i for i in bang()["items"] if i["status"] == "de_xuat" and i["id"] not in co_ma and i["certainty"] != "mau_thuan"]
    mot_sql = next(i for i in cho if i["source"]["file"].endswith(".cau-truc") and i["kind"] == "thuc_the")
    mot_bo = next(i for i in cho if not i["source"]["file"].endswith(".cau-truc") and i["id"] != mot_sql["id"])
    b6 = {"dong_y_muc_tu_sql": {"muc": mot_sql["id"], "trich": mot_sql["source"]["quote"], "ma": quyet(mot_sql["id"], "dong_y")[0]},
          "bo": {"muc": mot_bo["id"], "ma": quyet(mot_bo["id"], "bo")[0]}}
    thuc_the = [i["id"] for i in bang()["items"] if i["status"] == "de_xuat" and i["kind"] == "thuc_the"]
    b6["duyet_tat_ca_thuc_the"] = {"gui": len(thuc_the), "ket_qua": goi("POST", f"/api/{BO}/duyet-tat-ca", {"ids": thuc_the})[1]}
    truoc_b = bang()
    truoc = {i["id"]: (i["status"], i["name"], i["definition"]) for i in truoc_b["items"]}
    da_xu_ly = {(f["item"], f["source"]["quote"]) for f in truoc_b["flags"] if f["status"] == "da_xu_ly"}
    so_co = len(truoc_b["flags"])
    assert goi("POST", f"/api/{BO}/propose", {"cham": False})[0] == 200
    b2 = cho_xong()
    sau = {i["id"]: (i["status"], i["name"], i["definition"]) for i in b2["items"]}
    b6["lan_hai"] = {"job": b2["job"], "giay": b2["giay"], "tong_ket": b2["summary"],
                     "muc_cu_bi_doi": sum(1 for k in truoc if sau.get(k) != truoc[k]),
                     "co_them": tom_co(b2)[so_co:],
                     "co_da_xu_ly_con_dong": all(f["status"] == "da_xu_ly" for f in b2["flags"]
                                                 if (f["item"], f["source"]["quote"]) in da_xu_ly),
                     "muc_da_duyet_co_co_mo": b2["mau_thuan_mo"]}
    kq["buoc6"] = b6
    ghi("tn8_kich_ban.json", kq)

    # Bước 7: chốt v1, duyệt thêm, chốt v2, so hai bản.
    b7 = {"chot_v1": goi("POST", f"/api/{BO}/versions", {"note": "Bản trình diễn 1"})}
    them = [i["id"] for i in bang()["items"] if i["status"] == "de_xuat" and i["kind"] in ("luat", "trang_thai")]
    b7["duyet_them"] = goi("POST", f"/api/{BO}/duyet-tat-ca", {"ids": them})[1]
    b7["chot_v2"] = goi("POST", f"/api/{BO}/versions", {"note": "Bản trình diễn 2"})
    d = goi("GET", f"/api/{BO}/diff?a=1&b=2")[1]
    b7["so_v1_v2"] = {"them": len(d["added"]), "bot": len(d["removed"]), "doi": d["changed"]}
    kq["buoc7"] = b7

    # Bước 8: agent thật đọc bản chốt qua onto-mcp; một câu có, một câu không có. Rồi xem danh sách lỗ hổng.
    b8 = {"co_trong_ontology": hoi_agent("Chủ hộ phải gửi hoá đơn của kỳ chậm nhất vào ngày nào?"),
          "khong_co_trong_ontology": hoi_agent("Gói Trọn gói có giá bao nhiêu tiền một kỳ khai?")}
    b8["lo_hong_hien_cho_nguoi_duyet"] = bang()["mcp_misses"]
    kq["buoc8"] = b8

    # Bước 9: tải lại một tài liệu sau khi xoá câu về hạn gửi hoá đơn.
    goc = (MAU / "chinh-sach-noi-bo.md").read_text(encoding="utf-8")
    assert CAU_BO in goc
    than, ct = tep("files", "chinh-sach-noi-bo.md", goc.replace(CAU_BO, "").encode())
    b9 = {"tai_len": goi("POST", f"/api/{BO}/sources", raw=than, ctype=ct)[0]}
    bb = bang()
    b9["lech"] = bb["lech"]
    if bb["lech"]:
        sha = next(i["source"]["sha256"] for i in bb["items"] if i["id"] == bb["lech"][0]["id"])
        ma, van = goi("GET", f"/api/{BO}/ghim/{sha}", van_ban=True)
        b9["mo_ban_luc_de_xuat"] = {"ma": ma, "co_cau_da_xoa": CAU_BO.strip() in van}
    kq["buoc9"] = b9
    print(ghi("tn8_kich_ban.json", kq))


if __name__ == "__main__":
    main()
