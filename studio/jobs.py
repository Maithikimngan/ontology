"""Chạy đề xuất ở nền (mất vài phút), mỗi bộ một việc tại một thời điểm. Kết quả lần gần nhất lưu last_job.json."""
from __future__ import annotations

import json
import threading
from datetime import datetime, timezone

from . import extract
from .config import atomic_write, domain_dir

_STATE: dict[str, dict] = {}


class DangChay(ValueError):
    """Bộ đang có việc chạy nền. Route trả 409 (khác lỗi dữ liệu 400)."""


_LOCK = threading.Lock()


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def status(domain: str) -> dict:
    with _LOCK:
        if domain in _STATE:
            return dict(_STATE[domain])
    f = domain_dir(domain) / "last_job.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else {"state": "chua_chay"}


def start(domain: str, names: list[str] | None = None, runner=None, by: str = "nguoi-duyet", cham: bool = False,
          cham_runner=None) -> dict:
    """Bắt đầu đề xuất ở nền; `by` là tên người bấm Đề xuất, lưu vào trạng thái và last_job.json.
    `cham`: đề xuất xong thì cho máy chấm đọc lại các mục chờ duyệt (thêm lời gọi model)."""
    with _LOCK:
        if _STATE.get(domain, {}).get("state") == "dang_chay":
            raise DangChay("Đang đề xuất cho bộ này, chờ xong đã.")
        _STATE[domain] = {"state": "dang_chay", "started_at": _now(), "message": "Bắt đầu", "by": by}

    def progress(msg: str) -> None:
        with _LOCK:
            _STATE[domain]["message"] = msg

    def work() -> None:
        try:
            kw = {"progress": progress}
            if runner:
                kw["runner"] = runner
            res = extract.propose(domain, names, **kw)
            message = f"Thêm {res['added']} mục, loại {len(res['rejected'])}"
            if res.get("flags"):
                message += f", {res['flags']} chỗ nói khác mục đã có"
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
            final = {"state": "xong", "result": res, "message": message}
        except Exception as exc:  # noqa: BLE001 - báo lỗi cho người dùng thấy
            final = {"state": "loi", "message": str(exc)[:500]}
        with _LOCK:
            final["started_at"] = _STATE[domain]["started_at"]
            final["by"] = by
            final["finished_at"] = _now()
        # Ghi kết quả ra tệp rồi mới bỏ trạng thái đang chạy: bỏ trước thì có một khoảng `status` đọc phải tệp của lần
        # chạy trước (hoặc chưa có tệp).
        atomic_write(domain_dir(domain) / "last_job.json", json.dumps(final, ensure_ascii=False, indent=2))
        with _LOCK:
            _STATE.pop(domain, None)

    t = threading.Thread(target=work, daemon=True, name=f"propose-{domain}")
    t.start()
    return {"state": "dang_chay"}


def _chay_nen(domain: str, by: str, ten: str, viec) -> dict:
    """Chạy `viec(progress) -> (result, message)` ở nền theo cùng khoá một-việc-mỗi-bộ như đề xuất."""
    with _LOCK:
        if _STATE.get(domain, {}).get("state") == "dang_chay":
            raise DangChay("Đang có việc chạy cho bộ này, chờ xong đã.")
        _STATE[domain] = {"state": "dang_chay", "started_at": _now(), "message": "Bắt đầu", "by": by, "viec": ten}

    def progress(msg: str) -> None:
        with _LOCK:
            _STATE[domain]["message"] = msg

    tep = domain_dir(domain) / "last_job.json"  # lấy đường dẫn ngay, không đọc lại cấu hình từ thread nền

    def work() -> None:
        try:
            res, message = viec(progress)
            final = {"state": "xong", "result": res, "message": message}
        except Exception as exc:  # noqa: BLE001 - báo lỗi cho người dùng thấy
            final = {"state": "loi", "message": str(exc)[:500]}
        with _LOCK:
            final.update(started_at=_STATE[domain]["started_at"], by=by, viec=ten, finished_at=_now())
        atomic_write(tep, json.dumps(final, ensure_ascii=False, indent=2))
        with _LOCK:
            _STATE.pop(domain, None)

    threading.Thread(target=work, daemon=True, name=f"{ten}-{domain}").start()
    return {"state": "dang_chay"}


def start_nli(domain: str, by: str = "nguoi-duyet", mo_hinh=None) -> dict:
    """Gắn nhãn NLI cho các mục chưa có nhãn, ở nền (nạp mô hình lần đầu mất vài giây, CPU chậm với bộ lớn)."""
    from . import nli

    def viec(progress):
        progress("Đang nạp mô hình NLI")
        kq = nli.gan_nli(domain, mo_hinh=mo_hinh)
        return {"nli": kq}, f"Gắn nhãn {kq['da_gan']} mục, {kq['mau_thuan']} mục câu trích nói ngược định nghĩa"

    return _chay_nen(domain, by, "nli", viec)
