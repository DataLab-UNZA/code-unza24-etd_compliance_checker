"""SQLite job queue and on-disk storage for the web service.

Layout under the data directory (ETDCHECK_DATA, default ./var):
  jobs.sqlite3
  jobs/<job_id>/<file_id>/upload.pdf|upload.docx   the student's file
                          render.pdf                DOCX only: the LibreOffice rendering
                          report.json               engine report (file = original name)
                          pages.json                [[width_pt, height_pt], ...] for the page viewer
                          pages/<index>.png         cached page renders
  feedback/<time>-<id>.json                         "Report a wrong result" messages (FR-51), kept 30 days
Everything under jobs/<job_id> and its rows are deleted 24 hours after upload (``cleanup``).
"""

from __future__ import annotations

import os
import secrets
import shutil
import sqlite3
import time
from dataclasses import dataclass
from pathlib import Path

RETENTION_S = 24 * 3600
STALE_RUNNING_S = 30 * 60  # a file left "running" this long (worker crash) goes back to the queue

SCHEMA = """
CREATE TABLE IF NOT EXISTS jobs (
  id TEXT PRIMARY KEY,
  created REAL NOT NULL,
  programme TEXT NOT NULL,
  profile TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS files (
  id TEXT PRIMARY KEY,
  job_id TEXT NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
  seq INTEGER NOT NULL,
  name TEXT NOT NULL,
  format TEXT NOT NULL,
  bytes INTEGER NOT NULL,
  status TEXT NOT NULL DEFAULT 'queued',
  error TEXT,
  created REAL NOT NULL,
  started REAL,
  finished REAL
);
CREATE INDEX IF NOT EXISTS files_queue ON files(status, created, seq);
CREATE INDEX IF NOT EXISTS files_job ON files(job_id, seq);
"""


def new_id() -> str:
    return secrets.token_urlsafe(16)  # 128 bits: the job link is the only access control


@dataclass
class FileRow:
    id: str
    job_id: str
    seq: int
    name: str
    format: str
    bytes: int
    status: str
    error: str | None
    created: float
    started: float | None
    finished: float | None


class Store:
    def __init__(self, root: str | Path | None = None):
        self.root = Path(root or os.environ.get("ETDCHECK_DATA", "var")).resolve()
        (self.root / "jobs").mkdir(parents=True, exist_ok=True)
        self.db_path = self.root / "jobs.sqlite3"
        with self._conn() as c:
            c.executescript(SCHEMA)

    def _conn(self) -> sqlite3.Connection:
        c = sqlite3.connect(self.db_path, timeout=30, isolation_level=None)
        c.row_factory = sqlite3.Row
        c.execute("PRAGMA journal_mode=WAL")
        c.execute("PRAGMA foreign_keys=ON")
        return c

    # ---- paths -------------------------------------------------------------------------------
    def job_dir(self, job_id: str) -> Path:
        return self.root / "jobs" / job_id

    def file_dir(self, job_id: str, file_id: str) -> Path:
        return self.job_dir(job_id) / file_id

    def upload_path(self, f: FileRow) -> Path:
        return self.file_dir(f.job_id, f.id) / f"upload.{f.format}"

    def render_source(self, f: FileRow) -> Path:
        """The PDF the layout rules ran on (and the page viewer shows)."""
        d = self.file_dir(f.job_id, f.id)
        return d / "render.pdf" if f.format == "docx" else d / "upload.pdf"

    # ---- jobs --------------------------------------------------------------------------------
    def create_job(self, programme: str, profile: str, created: float | None = None) -> str:
        """``created`` is the upload time; a re-check keeps the original one so the 24-hour deletion still holds."""
        job_id = new_id()
        with self._conn() as c:
            c.execute("INSERT INTO jobs VALUES (?, ?, ?, ?)", (job_id, created or time.time(), programme, profile))
        self.job_dir(job_id).mkdir(parents=True, exist_ok=True)
        return job_id

    def add_file(self, job_id: str, seq: int, name: str, fmt: str, nbytes: int) -> FileRow:
        fid = new_id()
        now = time.time()
        with self._conn() as c:
            c.execute(
                "INSERT INTO files (id, job_id, seq, name, format, bytes, created) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (fid, job_id, seq, name, fmt, nbytes, now),
            )
        self.file_dir(job_id, fid).mkdir(parents=True, exist_ok=True)
        return self.get_file(job_id, fid)

    def get_job(self, job_id: str) -> dict | None:
        with self._conn() as c:
            row = c.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
        return dict(row) if row else None

    def files(self, job_id: str) -> list[FileRow]:
        with self._conn() as c:
            rows = c.execute("SELECT * FROM files WHERE job_id = ? ORDER BY seq", (job_id,)).fetchall()
        return [FileRow(**dict(r)) for r in rows]

    def get_file(self, job_id: str, file_id: str) -> FileRow | None:
        with self._conn() as c:
            row = c.execute("SELECT * FROM files WHERE job_id = ? AND id = ?", (job_id, file_id)).fetchone()
        return FileRow(**dict(row)) if row else None

    def queue_position(self, f: FileRow) -> int:
        """Files ahead of this one (queued earlier, or running)."""
        with self._conn() as c:
            (n,) = c.execute(
                "SELECT COUNT(*) FROM files WHERE status = 'running' OR (status = 'queued' AND (created < ? OR (created = ? AND seq < ?)))",
                (f.created, f.created, f.seq),
            ).fetchone()
        return n

    def delete_job(self, job_id: str) -> None:
        with self._conn() as c:
            c.execute("DELETE FROM jobs WHERE id = ?", (job_id,))
        shutil.rmtree(self.job_dir(job_id), ignore_errors=True)

    # ---- worker side -------------------------------------------------------------------------
    def claim_next(self) -> FileRow | None:
        now = time.time()
        c = self._conn()
        try:
            c.execute("BEGIN IMMEDIATE")
            c.execute(
                "UPDATE files SET status = 'queued', started = NULL WHERE status = 'running' AND started < ?", (now - STALE_RUNNING_S,)
            )
            row = c.execute("SELECT * FROM files WHERE status = 'queued' ORDER BY created, seq LIMIT 1").fetchone()
            if row is None:
                c.execute("COMMIT")
                return None
            c.execute("UPDATE files SET status = 'running', started = ? WHERE id = ?", (now, row["id"]))
            c.execute("COMMIT")
        except Exception:
            c.execute("ROLLBACK")
            raise
        finally:
            c.close()
        f = FileRow(**dict(row))
        f.status, f.started = "running", now
        return f

    def finish(self, f: FileRow, error: str | None = None) -> None:
        with self._conn() as c:
            c.execute(
                "UPDATE files SET status = ?, error = ?, finished = ? WHERE id = ?",
                ("error" if error else "done", error, time.time(), f.id),
            )

    # ---- privacy -----------------------------------------------------------------------------
    def cleanup(self, older_than_s: float = RETENTION_S, now: float | None = None) -> int:
        """Delete jobs (rows and files) uploaded more than ``older_than_s`` ago; also stray folders."""
        cutoff = (now or time.time()) - older_than_s
        with self._conn() as c:
            old = [r["id"] for r in c.execute("SELECT id FROM jobs WHERE created < ?", (cutoff,)).fetchall()]
            known = {r["id"] for r in c.execute("SELECT id FROM jobs").fetchall()}
        for job_id in old:
            self.delete_job(job_id)
        for d in (self.root / "jobs").iterdir():  # folders with no row (e.g. a crash mid-upload)
            if d.is_dir() and d.name not in known and d.stat().st_mtime < cutoff:
                shutil.rmtree(d, ignore_errors=True)
        return len(old)
