"""Job worker: python -m etdcheck.worker [--once] [--cleanup] [--data DIR].

Checks one queued file at a time (one process is enough for a department-scale tool; run more
processes for more throughput, the claim is atomic). ``--cleanup`` deletes jobs older than 24 h
and exits (a systemd timer runs it on the server).
"""

from __future__ import annotations

import argparse
import json
import logging
import shutil
import time
import traceback
from pathlib import Path

from .engine import check_document
from .extract.pdf import load_pdf
from .jobs import FileRow, Store
from .profile import load_profile

log = logging.getLogger("etdcheck.worker")


def process(store: Store, f: FileRow) -> None:
    job = store.get_job(f.job_id)
    d = store.file_dir(f.job_id, f.id)
    src = store.upload_path(f)
    if f.format == "docx":
        from .extract.docx import load_docx

        doc = load_docx(str(src), outdir=str(d))
        rendered = Path(doc.rendered_pdf)
        if rendered != d / "render.pdf":
            shutil.move(rendered, d / "render.pdf")
            doc.rendered_pdf = str(d / "render.pdf")
    else:
        doc = load_pdf(str(src))
    report = check_document(doc, load_profile(job["profile"]), job["programme"]).to_dict()
    report["file"] = f.name
    (d / "pages.json").write_text(json.dumps([[round(p.width, 2), round(p.height, 2)] for p in doc.pages]))
    (d / "report.json").write_text(json.dumps(report, ensure_ascii=False))


def run_once(store: Store) -> bool:
    f = store.claim_next()
    if f is None:
        return False
    t0 = time.time()
    try:
        process(store, f)
    except Exception as exc:
        log.error("file %s failed: %s", f.id, traceback.format_exc(limit=5))
        store.finish(f, f"{type(exc).__name__}: {exc}")
    else:
        store.finish(f)
        log.info("file %s (%s) done in %.1f s", f.id, f.format, time.time() - t0)
    return True


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m etdcheck.worker")
    ap.add_argument("--data", help="data directory (default $ETDCHECK_DATA or ./var)")
    ap.add_argument("--once", action="store_true", help="process the queue until empty, then exit")
    ap.add_argument("--cleanup", action="store_true", help="delete jobs older than 24 hours and feedback older than 30 days, then exit")
    ap.add_argument("--poll", type=float, default=1.0, help="seconds between queue polls")
    a = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    store = Store(a.data)
    if a.cleanup:
        n = store.cleanup()
        from .feedback import FeedbackStore

        m = FeedbackStore(store.root).cleanup()
        log.info("cleanup: %d job(s), %d feedback report(s) deleted", n, m)
        return 0
    while True:
        busy = run_once(store)
        if not busy:
            if a.once:
                return 0
            time.sleep(a.poll)


if __name__ == "__main__":
    raise SystemExit(main())
