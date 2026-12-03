"""Chạy đề xuất ở nền (mất vài phút), mỗi bộ một việc tại một thời điểm. Kết quả lần gần nhất lưu last_job.json."""
from __future__ import annotations

import json
import threading
from datetime import datetime, timezone

from . import extract
from .config import atomic_write, domain_dir

_STATE: dict[str, dict] = {}
_LOCK = threading.Lock()


class DangChay(ValueError):
    """Đã có một việc nền đang chạy cho bộ này."""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def status(domain: str) -> dict:
    with _LOCK:
        if domain in _STATE:
            return dict(_STATE[domain])
    f = domain_dir(domain) / "last_job.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else {"state": "chua_chay"}


def _chay_nen(domain: str, by: str, mo_dau: str, loai: str, ten_luong: str,
              lam) -> dict:
    with _LOCK:
        if _STATE.get(domain, {}).get("state") == "dang_chay":
            raise DangChay("Đang chạy việc cho bộ này, chờ xong đã.")
        _STATE[domain] = {"state": "dang_chay", "loai": loai, "started_at": _now(), "message": mo_dau, "by": by}

    def progress(msg: str) -> None:
        with _LOCK:
            _STATE[domain]["message"] = msg

    tep = domain_dir(domain) / "last_job.json"  # lấy đường dẫn ngay, không đọc lại cấu hình từ thread nền

    def work() -> None:
        try:
            final = lam(progress)
        except Exception as exc:  # noqa: BLE001 - báo lỗi cho người dùng thấy
            final = {"state": "loi", "loai": loai, "message": str(exc)[:500]}
        with _LOCK:
            final["started_at"] = _STATE[domain]["started_at"]
            final["by"] = by
            final["finished_at"] = _now()
        # Ghi kết quả ra tệp rồi mới bỏ trạng thái đang chạy: bỏ trước thì có một khoảng `status` đọc phải tệp của lần
        # chạy trước (hoặc chưa có tệp).
        atomic_write(tep, json.dumps(final, ensure_ascii=False, indent=2))
        with _LOCK:
            _STATE.pop(domain, None)

    t = threading.Thread(target=work, daemon=True, name=ten_luong)
    t.start()
    return {"state": "dang_chay"}


def start(domain: str, names: list[str] | None = None, runner=None, by: str = "nguoi-duyet", cham: bool = False,
          cham_runner=None, ra_soat: bool = False) -> dict:
    """Bắt đầu đề xuất ở nền; `by` là tên người bấm Đề xuất, lưu vào trạng thái và last_job.json.
    `ra_soat`: đề xuất xong thì rà mâu thuẫn toàn bộ trước khi máy chấm đọc.
    `cham`: cho máy chấm đọc lại các mục chờ duyệt (thêm lời gọi model)."""
    def lam(progress) -> dict:
        kw = {"progress": progress}
        if runner:
            kw["runner"] = runner
        res = extract.propose(domain, names, **kw)
        message = f"Thêm {res['added']} mục, loại {len(res['rejected'])}"
        if res.get("flags"):
            message += f", {res['flags']} chỗ nói khác mục đã có"
        if ra_soat:
            try:
                kw_rs = {"progress": progress}
                if runner:
                    kw_rs["runner"] = runner
                kq_rs = extract.ra_soat_mau_thuan(domain, **kw_rs)
                res["ra_soat"] = kq_rs
                message += f", rà mâu thuẫn: {kq_rs['co_moi']} cờ mới"
            except Exception as exc:  # noqa: BLE001 - rà mâu thuẫn hỏng không được làm mất kết quả đề xuất
                res["ra_soat"] = {"loi": str(exc)[:300]}
                message += ", rà mâu thuẫn bị lỗi"
        if cham:
            try:
                kw_cham = {"progress": progress}
                if cham_runner:
                    kw_cham["runner"] = cham_runner
                res["cham"] = extract.cham(domain, **kw_cham)
                message += f", máy chấm nghi ngờ {res['cham']['nghi_ngo']} mục"
            except Exception as exc:  # noqa: BLE001 - máy chấm hỏng không được làm mất kết quả đề xuất
                res["cham"] = {"loi": str(exc)[:300]}
                message += ", máy chấm bị lỗi"
        final: dict = {"state": "xong", "result": res, "message": message}
        if ra_soat:
            final["ra_soat"] = res["ra_soat"]
        return final

    return _chay_nen(domain, by, "Bắt đầu", "de_xuat", f"propose-{domain}", lam)


def start_ra_soat(domain: str, runner=None, by: str = "nguoi-duyet") -> dict:
    """Chạy riêng lượt rà mâu thuẫn toàn bộ các mục chưa bỏ ở nền."""
    def lam(progress) -> dict:
        kw = {"progress": progress}
        if runner:
            kw["runner"] = runner
        kq = extract.ra_soat_mau_thuan(domain, **kw)
        message = f"{kq['co_moi']} cờ mới"
        if kq["co_ke_thua"]:
            message += f" ({kq['co_ke_thua']} cờ kế thừa)"
        return {"state": "xong", "loai": "ra_soat", "result": kq, "ra_soat": kq, "message": message}

    return _chay_nen(domain, by, "Bắt đầu rà mâu thuẫn", "ra_soat", f"ra-soat-{domain}", lam)


def start_nli(domain: str, by: str = "nguoi-duyet", mo_hinh=None) -> dict:
    """Gắn nhãn NLI cho các mục chưa có nhãn, ở nền (nạp mô hình lần đầu mất vài giây, CPU chậm với bộ lớn)."""
    from . import nli

    def lam(progress) -> dict:
        progress("Đang nạp mô hình NLI")
        kq = nli.gan_nli(domain, mo_hinh=mo_hinh)
        return {"state": "xong", "loai": "nli", "result": {"nli": kq},
                "message": f"Gắn nhãn {kq['da_gan']} mục, {kq['mau_thuan']} mục câu trích nói ngược định nghĩa"}

    return _chay_nen(domain, by, "Bắt đầu gắn nhãn NLI", "nli", f"nli-{domain}", lam)


def start_cap_nhat(domain: str, name: str, runner=None, by: str = "nguoi-duyet") -> dict:
    """Đối chiếu mục với bản mới của tài liệu `name` và đề xuất trên vùng đổi, ở nền."""
    def lam(progress) -> dict:
        kw = {"progress": progress}
        if runner:
            kw["runner"] = runner
        kq = extract.cap_nhat(domain, name, **kw)
        message = (f"{kq['muc_mat_trich']} mục mất câu trích về hàng duyệt, {kq['muc_doi_dong']} mục đổi dòng, "
                   f"{kq['added']} mục mới, {kq['thay']} mục đề xuất lại")
        return {"state": "xong", "loai": "cap_nhat", "result": kq, "message": message, "tai_lieu": name}

    return _chay_nen(domain, by, f"Bắt đầu cập nhật theo bản mới của {name}", "cap_nhat", f"cap-nhat-{domain}", lam)


def start_gan_mien(domain: str, runner=None, by: str = "nguoi-duyet") -> dict:
    """Gán miền cho mục chưa gán (luật trước, model sau), ở nền."""
    from . import mien

    def lam(progress) -> dict:
        kw = {"progress": progress}
        if runner:
            kw["runner"] = runner
        kq = mien.gan_mien(domain, **kw)
        return {"state": "xong", "loai": "gan_mien", "result": kq,
                "message": f"Gán theo luật {kq['luat']} mục, theo model {kq['llm']} mục ({kq['khong_ro']} chưa rõ)"}

    return _chay_nen(domain, by, "Bắt đầu gán miền", "gan_mien", f"gan-mien-{domain}", lam)


def start_de_xuat_anh_xa(domain: str, *, runner=None, dung_llm: bool = True, ids: list[str] | None = None,
                         by: str = "nguoi-duyet") -> dict:
    """Đề xuất ánh xạ mục nghiệp vụ ↔ bảng/cột (lớp luật rồi lớp LLM) ở nền."""
    def lam(progress) -> dict:
        kw: dict = {"progress": progress, "dung_llm": dung_llm}
        if runner:
            kw["runner"] = runner
        if ids is not None:
            kw["ids"] = ids
        kq = extract.de_xuat_anh_xa(domain, **kw)
        message = (f"Thêm {kq['added']} ánh xạ (luật: {kq['luat']}, LLM: {kq['llm']}), "
                   f"loại {len(kq['rejected'])}")
        return {"state": "xong", "loai": "anh_xa", "result": kq, "message": message}

    return _chay_nen(domain, by, "Bắt đầu đề xuất ánh xạ", "anh_xa", f"anh-xa-{domain}", lam)


def start_ra_soat_lech(domain: str, *, runner=None, dung_llm: bool = True, by: str = "nguoi-duyet") -> dict:
    """Rà lệch giữa tài liệu và cấu trúc dữ liệu (luật rồi model) ở nền."""
    def lam(progress) -> dict:
        kw: dict = {"progress": progress, "dung_llm": dung_llm}
        if runner:
            kw["runner"] = runner
        kq = extract.ra_soat_lech_cau_truc(domain, **kw)
        message = f"Xét {kq['cap']} ánh xạ, thêm {kq['co_moi']} cờ lệch (luật: {kq['luat']}, LLM: {kq['llm']})"
        return {"state": "xong", "loai": "ra_soat_lech", "result": kq, "message": message}

    return _chay_nen(domain, by, "Bắt đầu rà lệch cấu trúc", "ra_soat_lech", f"ra-soat-lech-{domain}", lam)
