"""Chạy kịch bản trình diễn qua đúng đường của giao diện (API của Studio đang chạy), bằng model thật.

Khác tn5: không gọi thẳng hàm. Studio phải đang chạy trên workspace `workspaces/demo` MỚI, với máy chấm dùng model riêng:

    rm -rf workspaces/demo && ../ontology/.venv/bin/python tn6_demo_giao_dien.py nap
    (cd ../ontology && ONTO_DATA=$PWD/../experiments/workspaces/demo ONTO_CHAM_MODEL=haiku ONTO_PORT=8031 scripts/run.sh) &
    ../ontology/.venv/bin/python tn6_demo_giao_dien.py buoc2      # đề xuất có máy chấm (nút "Đề xuất ontology")
    ../ontology/.venv/bin/python tn6_demo_giao_dien.py con_lai    # duyệt, đề xuất lần hai, chốt, đổi tài liệu
"""
from __future__ import annotations

import json
import sys
import time
import urllib.error
import urllib.request

from common import GOC, KQ, MAU, ghi, nap_bo

GOC_URL = "http://127.0.0.1:8031"
BO = "thue"
WS = GOC / "workspaces" / "demo"


def goi(method: str, path: str, body=None, raw: bytes | None = None, ctype: str = "application/json"):
    data = raw if raw is not None else (json.dumps(body).encode() if body is not None else None)
    req = urllib.request.Request(GOC_URL + path, data=data, method=method,
                                 headers={"sec-fetch-site": "same-origin", "content-type": ctype})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.status, json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}")


def bang():
    return goi("GET", f"/api/{BO}")[1]


def cho_xong() -> dict:
    t0 = time.time()
    while True:
        b = bang()
        if b["job"]["state"] != "dang_chay":
            return dict(b, giay=round(time.time() - t0))
        time.sleep(5)


def tai_len(ten: str, noi_dung: bytes) -> int:
    bien = "----tn6"
    than = (f"--{bien}\r\nContent-Disposition: form-data; name=\"files\"; filename=\"{ten}\"\r\n"
            f"Content-Type: text/markdown\r\n\r\n").encode() + noi_dung + f"\r\n--{bien}--\r\n".encode()
    return goi("POST", f"/api/{BO}/sources", raw=than, ctype=f"multipart/form-data; boundary={bien}")[0]


def tom(b: dict) -> dict:
    ten = {i["id"]: i["name"] for i in b["items"]}
    return {"job": b["job"], "giay": b.get("giay"), "tong_ket": b["summary"],
            "co": [{"muc": f["item"], "ten_muc": ten.get(f["item"]), "trang_thai": f["status"], "ghi_chu": f.get("note"),
                    "nguon": {k: f["source"][k] for k in ("file", "line", "quote")}} for f in b["flags"]],
            "may_cham_nghi_ngo": [{"muc": k, "ten_muc": ten.get(k), "ly_do": v["ly_do"], "by": v["by"]}
                                  for k, v in b["cham"].items() if v["nghi_ngo"]],
            "so_muc_may_cham_da_xem": len(b["cham"]),
            "muc_mau_thuan_trong_khoi": [i["id"] for i in b["items"] if i["certainty"] == "mau_thuan"],
            "lech": b["lech"], "mau_thuan_mo": b["mau_thuan_mo"]}


def buoc2() -> None:
    assert goi("POST", f"/api/{BO}/propose", {"cham": True})[0] == 200
    b = cho_xong()
    print(ghi("tn6_buoc2.json", tom(b)))
    print(b["job"]["message"], b["giay"], "giây")


def con_lai() -> None:
    out: dict = {}
    b = bang()
    mo = [f for f in b["flags"] if f["status"] == "mo"]
    # Bước 3: mục có chỗ nói khác. Đồng ý không căn cứ bị từ chối; có căn cứ thì được, cờ đóng.
    if mo:
        iid = mo[0]["item"]
        out["buoc3"] = {"muc": iid,
                        "dong_y_khong_can_cu": goi("POST", f"/api/{BO}/decide", {"item_id": iid, "action": "dong_y"}),
                        "dong_y_co_can_cu": goi("POST", f"/api/{BO}/decide", {
                            "item_id": iid, "action": "dong_y", "note": "Theo chính sách nội bộ đang hiệu lực"})[0]}
    # Đường vòng Bỏ rồi Mở lại trên một mục có cờ khác: vẫn phải bị từ chối.
    if len(mo) > 1:
        iid = mo[1]["item"]
        goi("POST", f"/api/{BO}/decide", {"item_id": iid, "action": "bo"})
        goi("POST", f"/api/{BO}/decide", {"item_id": iid, "action": "mo_lai"})
        out["bo_roi_mo_lai_roi_dong_y_khong_can_cu"] = goi("POST", f"/api/{BO}/decide",
                                                           {"item_id": iid, "action": "dong_y"})
    # Bước 4: sửa một mục máy chấm nghi ngờ.
    nghi = [k for k, v in b["cham"].items() if v["nghi_ngo"]]
    cho = {i["id"]: i for i in bang()["items"] if i["status"] == "de_xuat"}
    nghi = [k for k in nghi if k in cho and not any(f["item"] == k for f in mo)]
    if nghi:
        iid = nghi[0]
        dn = cho[iid]["source"]["quote"]
        out["buoc4"] = {"muc": iid, "sua": goi("POST", f"/api/{BO}/decide", {
            "item_id": iid, "action": "sua", "changes": {"definition": dn}})[0]}
        out["buoc4"]["con_nhan_xet_may_cham"] = iid in bang()["cham"]
    # Bước 5: đồng ý một mục lấy từ cấu trúc database, bỏ một mục, rồi đề xuất lần hai.
    cho = [i for i in bang()["items"] if i["status"] == "de_xuat" and not any(f["item"] == i["id"] for f in mo)
           and i["certainty"] != "mau_thuan"]
    sql = next(i for i in cho if i["source"]["file"].endswith(".cau-truc"))
    khac = next(i for i in cho if not i["source"]["file"].endswith(".cau-truc"))
    out["buoc5"] = {"muc_tu_sql": {k: sql[k] for k in ("id", "kind", "name", "definition")} | {"nguon": sql["source"]},
                    "dong_y": goi("POST", f"/api/{BO}/decide", {"item_id": sql["id"], "action": "dong_y"})[0],
                    "bo": {"muc": khac["id"], "ma": goi("POST", f"/api/{BO}/decide", {"item_id": khac["id"], "action": "bo"})[0]}}
    truoc = {i["id"]: (i["status"], i["name"], i["definition"]) for i in bang()["items"]}
    co_truoc = len(bang()["flags"])
    assert goi("POST", f"/api/{BO}/propose", {"cham": False})[0] == 200
    b2 = cho_xong()
    sau = {i["id"]: (i["status"], i["name"], i["definition"]) for i in b2["items"]}
    out["buoc5"]["lan_hai"] = {"job": b2["job"], "giay": b2["giay"],
                               "muc_cu_bi_doi": sum(1 for k in truoc if sau.get(k) != truoc[k]),
                               "co_them": len(b2["flags"]) - co_truoc,
                               "co_da_xu_ly_bi_mo_lai": sum(1 for f in b2["flags"][:co_truoc] if f["status"] == "mo"
                                                            and f.get("xu_ly"))}
    out["sau_lan_hai"] = tom(b2)
    # Bước 6: chốt v1.
    out["buoc6_chot"] = goi("POST", f"/api/{BO}/versions", {"note": "Bản trình diễn"})
    # Bước 9: tải lại một tài liệu sau khi xoá câu về hạn gửi hoá đơn.
    goc = (MAU / "chinh-sach-noi-bo.md").read_text(encoding="utf-8")
    cau = "Chủ hộ gửi hoá đơn của kỳ cho Sao Mai chậm nhất vào ngày 10 của tháng sau kỳ khai. "
    assert cau in goc
    out["buoc9"] = {"tai_len": tai_len("chinh-sach-noi-bo.md", goc.replace(cau, "").encode()),
                    "lech": bang()["lech"]}
    print(ghi("tn6_con_lai.json", out))


if __name__ == "__main__":
    viec = sys.argv[1]
    if viec == "nap":
        print(nap_bo(WS))
    elif viec == "buoc2":
        buoc2()
    else:
        con_lai()
