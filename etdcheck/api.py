"""HTTP API for the web front end: uvicorn etdcheck.api:app

Routes are relative to the API root; on the server nginx maps /apps/etd-compliance/api/ to it.
  POST /jobs                              1..20 PDF/DOCX files (<= 50 MB each, <= 200 MB together), programme, profile
  GET  /jobs/{job}                        status of each file; report + page sizes once done
  GET  /jobs/{job}/files/{file}/pages/{index}.png   page render (index is 0-based, as in evidence)
  GET  /jobs/{job}/files/{file}/annotated.pdf?statuses=fail,warning&categories=TTL,PRD
                                          the thesis with every issue marked (layers = filters)
  GET  /jobs/{job}/results.json | results.csv       batch download
  GET  /profiles                          regulation editions (id, title, short name, rule count, default)
  POST /jobs/{id}/recheck                 the same files against another edition (form: profile); keeps the upload time
  GET  /rules?profile=                    categories and rules (clause, text, fix)
  POST /feedback                          "Report a wrong result" (JSON): kept 30 days, emailed to the DataLab team
  GET  /health
For local testing, ETDCHECK_WEB_DIR=web/out serves the static UI at /apps/etd-compliance/ and
the API at /apps/etd-compliance/api/ from one process (see ``dev_app``).
"""

from __future__ import annotations

import json
import os
import re
import shutil
import zipfile
from functools import lru_cache
from pathlib import Path
from typing import Annotated

from fastapi import Body, FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse

from . import __version__
from .feedback import RATE_N, FeedbackError, FeedbackStore, Mailer
from .feedback import Report as FeedbackReport
from .jobs import RETENTION_S, Store
from .profile import PROGRAMMES, available_profiles, load_profile
from .report import batch_csv

MAX_BYTES = 50 * 1024 * 1024
MAX_FILES = 20
DEFAULT_PROFILE = "unza-2024"
MAX_TOTAL = 200 * 1024 * 1024  # per check; the web server refuses larger requests (NFR-13, session 09)
DPI = 110
CHUNK = 1024 * 1024


@lru_cache(maxsize=4)
def _profile(pid: str):
    return load_profile(pid)


def _safe_name(name: str) -> str:
    name = Path(name or "upload").name
    name = re.sub(r"[^\w .()-]+", "_", name).strip() or "upload"
    return name[:160]


def _sniff(path: Path) -> str | None:
    with open(path, "rb") as fh:
        head = fh.read(1024)
    if b"%PDF-" in head:
        return "pdf"
    if head.startswith(b"PK\x03\x04"):
        try:
            with zipfile.ZipFile(path) as z:
                if "word/document.xml" in z.namelist():
                    return "docx"
        except zipfile.BadZipFile:
            return None
    return None


def create_app(store: Store | None = None, mailer: Mailer | None = None) -> FastAPI:
    app = FastAPI(title="ETD Compliance Checker API", version=__version__, docs_url="/docs", openapi_url="/openapi.json")
    app.state.store = store or Store()
    app.state.mailer = mailer or Mailer()
    app.state.feedback = FeedbackStore(app.state.store.root)
    origins = [o for o in os.environ.get("ETDCHECK_CORS", "").split(",") if o]
    if origins:  # only for development; production is same-origin behind nginx
        app.add_middleware(CORSMiddleware, allow_origins=origins, allow_methods=["*"], allow_headers=["*"])

    def st(request: Request) -> Store:
        return request.app.state.store

    @app.get("/health")
    def health():
        return {"ok": True, "version": __version__}

    @app.post("/feedback")
    def feedback(request: Request, data: Annotated[dict, Body()]):
        """'Report a wrong result' (FR-51): keep the report 30 days and email it; never the thesis."""
        if str(data.get("website") or "").strip():  # hidden trap field: bots fill it, people never see it
            return {"ok": True, "sent": True}
        fb: FeedbackStore = request.app.state.feedback
        client = fb.client_key(request.client.host if request.client else "unknown")
        if fb.recent(client) >= RATE_N:
            raise HTTPException(429, "Too many messages from this address; please try again in an hour")
        try:
            rep = FeedbackReport.from_form(data)
        except FeedbackError as e:
            raise HTTPException(422, str(e)) from e
        rep.client, rep.version = client, __version__
        mailer: Mailer = request.app.state.mailer
        if mailer.configured:
            try:
                mailer.send(rep)
                rep.sent = True
            except Exception as e:  # noqa: BLE001 - any SMTP or network failure: keep it, tell the user
                print(f"feedback {rep.id}: mail failed: {type(e).__name__}: {e}", flush=True)
        fb.save(rep)
        if not rep.sent:
            raise HTTPException(502, "We could not send this now. Please email lighton.phiri@unza.ac.zm.")
        return {"ok": True, "sent": True, "id": rep.id}

    @app.get("/profiles")
    def profiles():
        """Regulation editions the checker can use (the web app's chooser and the About page counts)."""
        out = []
        pids = sorted(available_profiles(), reverse=True)
        for pid in [x for x in pids if "proposal" not in x] + [x for x in pids if "proposal" in x]:  # theses, then proposals
            p = _profile(pid)
            out.append({"id": p.id, "title": p.title, "short": p.short, "rules": len(p.rules), "default": pid == DEFAULT_PROFILE})
        return {"profiles": out}

    @app.post("/jobs/{job_id}/recheck", status_code=202)
    def recheck(request: Request, job_id: str, profile: Annotated[str, Form()]):
        """Check the files of a job again against another edition, without uploading them again (FR-50)."""
        store = st(request)
        job = _job_or_404(store, job_id)
        if profile not in available_profiles():
            raise HTTPException(422, f"Unknown profile {profile}")
        new = store.create_job(job["programme"], profile, created=job["created"])
        out = []
        for f in store.files(job_id):
            src = store.upload_path(f)
            if not src.exists():
                continue
            g = store.add_file(new, f.seq, f.name, f.format, f.bytes)
            try:
                os.link(src, store.upload_path(g))
            except OSError:
                shutil.copyfile(src, store.upload_path(g))
            out.append({"id": g.id, "name": g.name, "format": g.format})
        if not out:
            store.delete_job(new)
            raise HTTPException(410, "The files of this check have been deleted; upload them again")
        return {"job": new, "files": out}

    @app.get("/rules")
    def rules(profile: str = "unza-2024"):
        if profile not in available_profiles():
            raise HTTPException(404, f"Unknown profile {profile}")
        p = _profile(profile)
        return {
            "profile": p.id,
            "title": p.title,
            "programmes": list(PROGRAMMES),
            "categories": p.categories,
            "rules": [
                {
                    "id": r.id,
                    "clause": r.clause,
                    "category": r.category,
                    "text": r.text,
                    "fix": r.fix,
                    "check": r.check,
                    "severity": r.severity,
                    "applies": r.applies,
                }
                for r in p.rules
            ],
        }

    @app.post("/jobs", status_code=202)
    async def create_job(
        request: Request,
        files: Annotated[list[UploadFile], File()],
        programme: Annotated[str, Form()],
        profile: Annotated[str, Form()] = "unza-2024",
    ):
        store = st(request)
        if programme not in PROGRAMMES:
            raise HTTPException(422, f"Choose a programme type: {', '.join(PROGRAMMES)}")
        if profile not in available_profiles():
            raise HTTPException(422, f"Unknown profile {profile}")
        if not files:
            raise HTTPException(422, "No files uploaded")
        if len(files) > MAX_FILES:
            raise HTTPException(422, f"At most {MAX_FILES} files per check")
        job_id = store.create_job(programme, profile)
        out = []
        total = 0
        try:
            for seq, up in enumerate(files):
                name = _safe_name(up.filename)
                tmp = store.job_dir(job_id) / f".incoming-{seq}"
                size = 0
                with open(tmp, "wb") as fh:
                    while chunk := await up.read(CHUNK):
                        size += len(chunk)
                        total += len(chunk)
                        if size > MAX_BYTES:
                            raise HTTPException(413, f"{name} is larger than 50 MB")
                        if total > MAX_TOTAL:
                            raise HTTPException(413, "The files together are larger than 200 MB; check them in smaller groups")
                        fh.write(chunk)
                fmt = _sniff(tmp)
                if fmt is None:
                    raise HTTPException(415, f"{name} is not a PDF or Word (.docx) file")
                f = store.add_file(job_id, seq, name, fmt, size)
                tmp.replace(store.upload_path(f))
                out.append({"id": f.id, "name": name, "format": fmt})
        except HTTPException:
            store.delete_job(job_id)  # all or nothing: nothing of a rejected upload is kept
            raise
        return {"job": job_id, "files": out}

    def _job_or_404(store: Store, job_id: str) -> dict:
        job = store.get_job(job_id) if re.fullmatch(r"[\w-]{10,40}", job_id) else None
        if job is None:
            raise HTTPException(404, "No such check (results are deleted 24 hours after upload)")
        return job

    @app.get("/jobs/{job_id}")
    def get_job(request: Request, job_id: str):
        store = st(request)
        job = _job_or_404(store, job_id)
        files = []
        for f in store.files(job_id):
            item = {"id": f.id, "name": f.name, "format": f.format, "bytes": f.bytes, "status": f.status, "error": f.error}
            if f.status == "queued":
                item["queue_position"] = store.queue_position(f)
            if f.status == "done":
                d = store.file_dir(job_id, f.id)
                item["report"] = json.loads((d / "report.json").read_text())
                item["page_sizes"] = json.loads((d / "pages.json").read_text())
            files.append(item)
        return {
            "job": job_id,
            "programme": job["programme"],
            "profile": job["profile"],
            "created": job["created"],
            "expires": job["created"] + RETENTION_S,
            "done": all(f["status"] in ("done", "error") for f in files),
            "files": files,
        }

    @app.get("/jobs/{job_id}/files/{file_id}/pages/{index}.png")
    def page_png(request: Request, job_id: str, file_id: str, index: int):
        store = st(request)
        _job_or_404(store, job_id)
        f = store.get_file(job_id, file_id)
        if f is None or f.status != "done":
            raise HTTPException(404, "File not checked yet")
        sizes = json.loads((store.file_dir(job_id, f.id) / "pages.json").read_text())
        if not 0 <= index < len(sizes):
            raise HTTPException(404, "No such page")
        cache = store.file_dir(job_id, f.id) / "pages" / f"{index}.png"
        if not cache.exists():
            import pymupdf

            cache.parent.mkdir(exist_ok=True)
            with pymupdf.open(store.render_source(f)) as doc:
                png = doc[index].get_pixmap(dpi=DPI).tobytes("png")
            tmp = cache.with_suffix(".tmp")
            tmp.write_bytes(png)
            tmp.replace(cache)
        return FileResponse(cache, media_type="image/png", headers={"Cache-Control": "private, max-age=86400"})

    @app.get("/jobs/{job_id}/files/{file_id}/annotated.pdf")
    def annotated_pdf(request: Request, job_id: str, file_id: str, statuses: str = "", categories: str = ""):
        from .annotate import ISSUE_STATUSES, annotate, annotated_name

        store = st(request)
        job = _job_or_404(store, job_id)
        f = store.get_file(job_id, file_id)
        if f is None or f.status != "done":
            raise HTTPException(404, "File not checked yet")
        prof = _profile(job["profile"])
        sts = sorted({x for x in statuses.split(",") if x}) or list(ISSUE_STATUSES)
        cats = sorted({x for x in categories.split(",") if x})
        known = {c["id"] for c in prof.categories}
        if any(x not in ISSUE_STATUSES for x in sts) or any(x not in known for x in cats):
            raise HTTPException(422, "Unknown status or category")
        d = store.file_dir(job_id, f.id)
        key = "-".join(sts) + ("_" + "-".join(cats) if cats else "")
        cache = d / "annotated" / f"{key}.pdf"
        if not cache.exists():
            report = json.loads((d / "report.json").read_text())
            pdf = annotate(store.render_source(f), report, prof, set(sts), set(cats) or None)
            cache.parent.mkdir(exist_ok=True)
            tmp = cache.with_suffix(".tmp")
            tmp.write_bytes(pdf)
            tmp.replace(cache)
        name = annotated_name(f.name)
        return FileResponse(cache, media_type="application/pdf", headers={"Content-Disposition": f'attachment; filename="{name}"'})

    def _reports(store: Store, job_id: str) -> list[dict]:
        reps = []
        for f in store.files(job_id):
            if f.status == "done":
                reps.append(json.loads((store.file_dir(job_id, f.id) / "report.json").read_text()))
            elif f.status == "error":
                reps.append({"file": f.name, "error": f.error, "results": []})
        return reps

    @app.get("/jobs/{job_id}/results.json")
    def results_json(request: Request, job_id: str):
        store = st(request)
        _job_or_404(store, job_id)
        return JSONResponse(_reports(store, job_id), headers={"Content-Disposition": 'attachment; filename="etd-compliance-results.json"'})

    @app.get("/jobs/{job_id}/results.csv")
    def results_csv(request: Request, job_id: str):
        store = st(request)
        _job_or_404(store, job_id)
        return PlainTextResponse(
            batch_csv(_reports(store, job_id)),
            media_type="text/csv",
            headers={"Content-Disposition": 'attachment; filename="etd-compliance-results.csv"'},
        )

    return app


def dev_app(web_dir: str) -> FastAPI:
    """UI and API under /apps/etd-compliance/ in one process, mirroring the nginx layout."""
    from fastapi.staticfiles import StaticFiles

    outer = FastAPI()
    outer.mount("/apps/etd-compliance/api", create_app())
    outer.mount("/apps/etd-compliance", StaticFiles(directory=web_dir, html=True))
    return outer


def __getattr__(name: str):  # uvicorn etdcheck.api:app builds the app on first use, not at import
    if name == "app":
        web = os.environ.get("ETDCHECK_WEB_DIR")
        globals()["app"] = dev_app(web) if web else create_app()
        return globals()["app"]
    raise AttributeError(name)
