"""Máy chủ cục bộ: http://127.0.0.1:8030. Chỉ nhận yêu cầu từ chính máy này; thao tác ghi chỉ từ chính trang."""
from __future__ import annotations

from pathlib import Path
import re
from typing import Any

from fastapi import FastAPI, File, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, PlainTextResponse
from pydantic import BaseModel

from . import config, graph, jobs, mcp_log, models, query, sources, store

app = FastAPI(title="Ontology Studio")
_LOCAL = ("127.0.0.1", "localhost", "[::1]")
UI = Path(__file__).parent / "ui" / "index.html"
VENDOR = Path(__file__).parent / "ui" / "vendor"


def _local(request: Request) -> None:
    host = (request.headers.get("host") or "").rsplit(":", 1)[0]
    if host not in _LOCAL:
        raise HTTPException(403, "Chỉ mở trên máy này.")
    origin = request.headers.get("origin")
    if origin and origin.split("://", 1)[-1].rsplit(":", 1)[0] not in _LOCAL:
        raise HTTPException(403, "Trang khác không được gọi vào.")
    if request.headers.get("sec-fetch-site") == "cross-site":
        raise HTTPException(403, "Trang khác không được gọi vào.")


def _write_ok(request: Request) -> None:
    _local(request)
    if request.headers.get("sec-fetch-site") not in (None, "same-origin"):
        raise HTTPException(403, "Chỉ chính trang này được ghi.")


def _guard(fn, *a, **kw):
    try:
        return fn(*a, **kw)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc


@app.get("/", response_class=HTMLResponse, include_in_schema=False)
def page(request: Request) -> HTMLResponse:
    _local(request)
    return HTMLResponse(UI.read_text(encoding="utf-8"), headers={"cache-control": "no-store"})


@app.get("/vendor/{path:path}", include_in_schema=False)
def vendor_file(request: Request, path: str) -> FileResponse:
    _local(request)
    target = (VENDOR / path).resolve()
    if not target.is_relative_to(VENDOR.resolve()) or not target.is_file():
        raise HTTPException(404)
    return FileResponse(target, headers={"cache-control": "public, max-age=31536000"})


@app.get("/api/domains")
def list_domains(request: Request) -> list[dict]:
    _local(request)
    return store.domains()


class NewDomain(BaseModel):
    domain: str
    title: str = ""


@app.post("/api/domains")
def new_domain(request: Request, body: NewDomain) -> dict:
    _write_ok(request)
    return _guard(store.create, body.domain, body.title)


@app.get("/api/{domain}")
def board(request: Request, domain: str) -> dict[str, Any]:
    _local(request)
    doc = _guard(store.load, domain)
    versions = store.versions(domain)
    mcp_misses = mcp_log.cau_truot(domain, lambda k: query.con_truot(domain, k)) if versions else []
    # Số thay đổi đã duyệt mà agent chưa thấy: so như nút "Xem khác nhau" (bản mới nhất với hiện tại), nên quan hệ treo
    # và mục chờ duyệt không bị tính.
    chua_chot = 0
    if versions:
        d = store.diff(domain, versions[-1]["version"])
        chua_chot = len(d["added"]) + len(d["removed"]) + len(d["changed"])
    return {"domain": domain, "title": doc.get("title", domain), "items": doc["items"],
            "summary": store.summary(domain, doc), "sources": sources.listing(domain),
            "versions": versions, "job": jobs.status(domain), "model": models.thong_tin(),
            "approved_yaml": store.export_yaml(domain, doc), "mcp_misses": mcp_misses, "chua_chot": chua_chot,
            "mcp_cmd": f"claude mcp add ontology-studio -- uv --directory {config.ROOT} run onto-mcp"}


@app.post("/api/{domain}/sources")
async def upload(request: Request, domain: str, files: list[UploadFile] = File(...)) -> dict:
    _write_ok(request)
    _guard(store.load, domain)
    out = []
    for f in files:
        out.append(_guard(sources.add, domain, f.filename or "", await f.read()))
    return {"added": out}


@app.delete("/api/{domain}/sources/{name}")
def delete_source(request: Request, domain: str, name: str) -> dict:
    _write_ok(request)
    _guard(sources.remove, domain, name)
    return {"ok": True}


class Propose(BaseModel):
    names: list[str] | None = None


@app.post("/api/{domain}/propose")
def propose(request: Request, domain: str, body: Propose) -> dict:
    _write_ok(request)
    _guard(store.load, domain)
    if not sources.listing(domain):
        raise HTTPException(400, "Chưa có tài liệu nào.")
    return _guard(jobs.start, domain, body.names)


class Decision(BaseModel):
    item_id: str
    action: str
    changes: dict[str, str] | None = None
    note: str = ""


@app.post("/api/{domain}/decide")
def decide(request: Request, domain: str, body: Decision) -> dict:
    _write_ok(request)
    item = _guard(store.decide, domain, body.item_id, body.action, by="nguoi-duyet", changes=body.changes,
                  note=body.note)
    return {"item": item, "summary": store.summary(domain)}


class Freeze(BaseModel):
    note: str = ""


@app.post("/api/{domain}/versions")
def freeze(request: Request, domain: str, body: Freeze) -> dict:
    _write_ok(request)
    return _guard(store.freeze, domain, body.note, "nguoi-duyet")


@app.get("/api/{domain}/diff")
def diff(request: Request, domain: str, a: int, b: int | None = None) -> dict:
    _local(request)
    return _guard(store.diff, domain, a, b)


@app.get("/api/{domain}/graph")
def get_graph(request: Request, domain: str, version: str | None = None, chua_duyet: bool = False) -> dict:
    _local(request)
    phien_ban: int | None = None
    if version is not None:
        if not re.fullmatch(r"[1-9]\d*", version):
            raise HTTPException(400, "Phiên bản phải là số nguyên dương.")
        phien_ban = int(version)
    return _guard(graph.du_lieu, domain, phien_ban, chua_duyet)


@app.get("/api/{domain}/export.yaml", response_class=PlainTextResponse)
def export(request: Request, domain: str, version: int | None = None) -> PlainTextResponse:
    _local(request)
    text = _guard(store.version_yaml, domain, version) if version else _guard(store.export_yaml, domain)
    name = f"{domain}-v{version}.yaml" if version else f"{domain}.yaml"
    return PlainTextResponse(text, media_type="application/x-yaml",
                             headers={"content-disposition": f'attachment; filename="{name}"'})
