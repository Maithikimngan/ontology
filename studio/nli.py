"""Nhãn NLI cho từng mục: câu trích (tiền đề) có kéo theo tên + định nghĩa của mục (giả thuyết) không.

Chỉ gắn nhãn để người duyệt nhìn thấy; không loại mục, không chặn duyệt. Đây là lớp kiểm thứ hai, khác loại với so khớp
chuỗi: so khớp chuỗi chỉ biết câu trích có trong tài liệu, không biết định nghĩa có đúng với câu trích hay không.

Mô hình chạy trên máy (CPU), cần extra `nli` (`uv sync --extra nli`). Không cài thì `san_sang()` trả False và ứng dụng
chạy như cũ.
"""
from __future__ import annotations

import importlib.util
import threading
from typing import Callable

from . import store

MO_HINH = "MoritzLaurer/mDeBERTa-v3-base-xnli-multilingual-nli-2mil7"
LO = 16
DUOI_CAU_TRUC = ".cau-truc"  # tài liệu cấu trúc dữ liệu do studio/cau_truc.py lưu
NHAN = ("keo_theo", "trung_lap", "mau_thuan")
_TEN_NHAN = {"entailment": "keo_theo", "neutral": "trung_lap", "contradiction": "mau_thuan"}
_NHAN_LOAI = {"thuc_the": "là", "thuoc_tinh": "có thuộc tính", "quan_he": "liên quan tới", "trang_thai": "ở trạng thái",
              "luat": "theo luật", "quy_dinh": "theo quy định"}

MoHinh = Callable[[list[tuple[str, str]]], list[dict]]  # [(tiền đề, giả thuyết)] -> [{"nhan", "diem"}]
_NAP: MoHinh | None = None
_KHOA_NAP = threading.Lock()
_KHOA_CHAY = threading.Lock()  # tokenizer (Rust) và mô hình dùng chung cả tiến trình: hai bộ chạy cùng lúc phải xếp hàng


def san_sang() -> bool:
    try:
        return all(importlib.util.find_spec(m) is not None
                   for m in ("transformers", "torch", "sentencepiece", "google.protobuf"))
    except ModuleNotFoundError:  # find_spec("google.protobuf") khi không có gói google
        return False


def _mo_hinh_mac_dinh() -> MoHinh:
    """Nạp mô hình một lần cho cả tiến trình (vài trăm MB, mất vài giây)."""
    global _NAP
    with _KHOA_NAP:
        if _NAP is not None:
            return _NAP
        import torch
        from transformers import AutoModelForSequenceClassification, AutoTokenizer

        tok = AutoTokenizer.from_pretrained(MO_HINH)
        model = AutoModelForSequenceClassification.from_pretrained(MO_HINH).eval()
        nhan_theo_so = {i: _TEN_NHAN[str(t).lower()] for i, t in model.config.id2label.items()}

        def chay(cap: list[tuple[str, str]]) -> list[dict]:
            ra: list[dict] = []
            for i in range(0, len(cap), LO):
                lo = cap[i:i + LO]
                with _KHOA_CHAY, torch.no_grad():
                    vao = tok([p for p, _ in lo], [h for _, h in lo], truncation=True, max_length=512,
                              padding=True, return_tensors="pt")
                    xs = torch.softmax(model(**vao).logits, dim=-1)
                for hang in xs:
                    k = int(hang.argmax())
                    ra.append({"nhan": nhan_theo_so[k], "diem": round(float(hang[k]), 4)})
            return ra

        _NAP = chay
        return _NAP


def gia_thuyet(item: dict, theo_ma: dict[str, dict]) -> str:
    """Câu để mô hình xét. Quan hệ dùng tên hai đầu (mã snake_case làm mô hình đọc lệch)."""
    dn = item.get("definition") or ""
    if item.get("kind") == "quan_he":
        a = (theo_ma.get(item.get("from")) or {}).get("name") or item.get("from") or ""
        b = (theo_ma.get(item.get("to")) or {}).get("name") or item.get("to") or ""
        dau = f"{a} {_NHAN_LOAI['quan_he']} {b}"
    else:
        dau = item.get("name") or ""
    return f"{dau}: {dn}" if dn else dau


def chu(item: dict, theo_ma: dict[str, dict]) -> str:
    """Phần chữ mà nhãn nói về: câu trích và giả thuyết (với quan hệ, gồm cả tên hai đầu lúc gắn nhãn).
    Khác lúc ghi là nhãn đã cũ, không ghi."""
    return f"{(item.get('source') or {}).get('quote') or ''}\n{gia_thuyet(item, theo_ma)}"


def phan_loai(cap: list[tuple[str, str]], *, mo_hinh: MoHinh | None = None) -> list[dict]:
    if not cap:
        return []
    ra = (mo_hinh or _mo_hinh_mac_dinh())(cap)
    return [{"nhan": r["nhan"], "diem": r["diem"], "mo_hinh": MO_HINH} for r in ra]


def gan_nli(domain: str, ids: list[str] | None = None, *, mo_hinh: MoHinh | None = None) -> dict:
    """Gắn nhãn cho mục chưa có nhãn (trong `ids` nếu có). Bỏ mục đã bỏ, mục không có câu trích, và mục lấy từ tài liệu
    cấu trúc dữ liệu: câu trích ở đó là dòng `CỘT bảng.cột: kiểu, khoá chính`, không phải câu văn, mô hình NLI đọc sai
    (chạy thử trên bộ mẫu: 4/4 nhãn mâu thuẫn và 28/54 nhãn trung lập rơi vào loại mục này)."""
    doc = store.load(domain)
    theo_ma = {i["id"]: i for i in doc["items"]}
    can = set(ids) if ids is not None else None
    chon = [i for i in doc["items"]
            if "nli" not in i and i.get("status") != "da_bo" and (i.get("source") or {}).get("quote")
            and not str(i["source"].get("file") or "").endswith(DUOI_CAU_TRUC) and i.get("kind") != "anh_xa"
            and (can is None or i["id"] in can)]
    gt = [gia_thuyet(i, theo_ma) for i in chon]
    kq = phan_loai([(i["source"]["quote"], h) for i, h in zip(chon, gt)], mo_hinh=mo_hinh)
    ghi = {i["id"]: dict(r, chu=chu(i, theo_ma)) for i, r in zip(chon, kq)}
    da_ghi = store.set_nli(domain, ghi, chu)
    dem = [ghi[k]["nhan"] for k in da_ghi]
    return {"da_gan": len(da_ghi), "mau_thuan": dem.count("mau_thuan"), "trung_lap": dem.count("trung_lap")}
