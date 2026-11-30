import hashlib
from html.parser import HTMLParser
from pathlib import Path
import re

from fastapi import HTTPException
from fastapi.testclient import TestClient
import pytest
from starlette.requests import Request

from studio.app import app, vendor_file

UI = Path(__file__).resolve().parent.parent / "studio" / "ui"
VENDOR = UI / "vendor"


class _TagRefParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.refs: list[tuple[str, str]] = []

    def handle_starttag(self, tag, attrs):
        d = dict(attrs)
        if tag == "link" and "href" in d:
            self.refs.append(("link", d["href"]))
        elif tag == "script" and "src" in d:
            self.refs.append(("script", d["src"]))


def _fake_request() -> Request:
    return Request({"type": "http", "headers": [(b"host", b"127.0.0.1:8030")]})


@pytest.fixture
def c():
    return TestClient(app, base_url="http://127.0.0.1:8030")


def test_vendor_phuc_vu_va_cache(c):
    for rel in (
        "fonts.css",
        "lucide.min.js",
        "cytoscape.min.js",
        "fonts/be-vietnam-pro-vietnamese-400-normal.woff2",
        "fonts/jetbrains-mono-vietnamese-400-normal.woff2",
    ):
        r = c.get(f"/vendor/{rel}")
        assert r.status_code == 200, rel
        assert r.headers.get("cache-control"), rel

    assert c.get("/vendor/khong-ton-tai.js").status_code == 404
    assert c.get("/vendor/fonts").status_code == 404


def test_vendor_chan_path_traversal(c):
    req = _fake_request()
    for bad in ("../index.html", "../../studio/app.py", "/etc/passwd", "."):
        with pytest.raises(HTTPException) as exc:
            vendor_file(req, bad)
        assert exc.value.status_code == 404

    for url in ("/vendor/%2e%2e%2findex.html", "/vendor/%2e%2e/index.html", "/vendor/..%2findex.html"):
        r = c.get(url)
        assert r.status_code == 404, url


def test_index_khong_cdn():
    html = (UI / "index.html").read_text(encoding="utf-8")
    parser = _TagRefParser()
    parser.feed(html)
    assert parser.refs, "Phải có thẻ <link> hoặc <script> nạp tài nguyên cục bộ"
    for tag, url in parser.refs:
        assert not re.match(r"^(https?:)?//", url), f"Thẻ <{tag}> trỏ ra ngoài: {url}"
        assert url.startswith("/vendor/"), f"Thẻ <{tag}> không trỏ /vendor/: {url}"

    for css_text in [html, (VENDOR / "fonts.css").read_text(encoding="utf-8")]:
        for m in re.finditer(r"url\(\s*['\"]?([^'\")\s]+)['\"]?\s*\)", css_text):
            u = m.group(1)
            assert not re.match(r"^(https?:)?//", u), f"CSS url() trỏ ra ngoài: {u}"
            if u.startswith("/vendor/"):
                assert (VENDOR / u.removeprefix("/vendor/")).is_file(), f"Thiếu file CSS trỏ tới: {u}"


def test_nguon_md_day_du_va_dung_sha256():
    nguon = (VENDOR / "NGUON.md").read_text(encoding="utf-8")
    rows = []
    for line in nguon.splitlines():
        if line.startswith("| `"):
            cols = [col.strip() for col in line.strip("|").split("|")]
            rel = cols[0].strip("`")
            sha = cols[5].strip("`")
            rows.append((rel, sha))

    assert len(rows) >= 20
    listed = {rel for rel, _ in rows}
    assert "lucide.min.js" in listed
    assert "cytoscape.min.js" in listed
    assert "fonts.css" in listed

    for rel, expected_sha in rows:
        p = VENDOR / rel
        assert p.is_file(), f"Thiếu file trong NGUON.md: {rel}"
        actual_sha = hashlib.sha256(p.read_bytes()).hexdigest()
        assert actual_sha == expected_sha, f"Sai SHA-256 cho {rel}"
