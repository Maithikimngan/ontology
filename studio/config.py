"""Nơi lưu dữ liệu. Mỗi bộ ontology (domain) là một thư mục trong ONTO_DATA (mặc định ./workspaces)."""
from __future__ import annotations

import os
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
_SLUG = re.compile(r"^[a-z0-9][a-z0-9-]{0,40}$")


def data_dir() -> Path:
    return Path(os.environ.get("ONTO_DATA") or ROOT / "workspaces")


def domain_dir(domain: str) -> Path:
    if not _SLUG.match(domain or ""):
        raise ValueError(f"Tên bộ không hợp lệ: {domain!r}. Chỉ dùng chữ thường không dấu, số và dấu gạch ngang.")
    return data_dir() / domain


def atomic_write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)
