"""'Report a wrong result' (FR-51): validate a report, keep it 30 days, email it to the DataLab team.

The thesis is never attached: a report carries only the finding (rule, clause, status, message, page),
the file name, the edition, the programme and the user's words.

Mail settings come from the environment; on the server systemd reads them from the root-only file
/etc/etdcheck/mail.env (EnvironmentFile=), so the password never sits in the repository:
  ETDCHECK_SMTP_HOST      e.g. smtp.gmail.com (empty: reports are kept but not emailed)
  ETDCHECK_SMTP_PORT      587 (STARTTLS) or 465 (TLS)
  ETDCHECK_SMTP_USER      the sending account
  ETDCHECK_SMTP_PASSWORD  its app password
  ETDCHECK_MAIL_FROM      defaults to ETDCHECK_SMTP_USER
  ETDCHECK_MAIL_TO        comma-separated; defaults to the two addresses below
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import secrets
import smtplib
import ssl
import time
from dataclasses import asdict, dataclass, field
from email.message import EmailMessage
from email.utils import formataddr, make_msgid
from pathlib import Path

DEFAULT_TO = ("datalab@unza.zm", "lighton.phiri@unza.ac.zm")
KEEP_S = 30 * 24 * 3600
RATE_N, RATE_S = 5, 3600  # per address per hour (NFR-17)
MAX_TEXT = 2000
KINDS = {
    "wrong": "The check is wrong (the thesis does comply)",
    "missed": "It missed a problem",
    "unclear": "The message or fix is unclear",
    "other": "Something else",
}
EMAIL_RE = re.compile(r"^[^@\s<>,;\"]{1,64}@[A-Za-z0-9.-]{1,190}\.[A-Za-z]{2,}$")


class FeedbackError(ValueError):
    """Invalid report (HTTP 422)."""


class RateLimited(Exception):
    """Too many reports from one address (HTTP 429)."""


def _one_line(s: object, n: int) -> str:
    return re.sub(r"\s+", " ", str(s or "")).strip()[:n]


@dataclass
class Report:
    kind: str
    text: str
    email: str = ""
    include: bool = True
    job: str = ""
    file: str = ""
    rule: str = ""
    clause: str = ""
    status: str = ""
    message: str = ""
    page: str = ""
    profile: str = ""
    programme: str = ""
    version: str = ""
    page_url: str = ""
    id: str = field(default_factory=lambda: secrets.token_hex(6))
    created: float = field(default_factory=time.time)
    client: str = ""  # salted hash of the address, for the rate limit only
    sent: bool = False

    @classmethod
    def from_form(cls, data: dict) -> Report:
        kind = str(data.get("kind") or "")
        if kind not in KINDS:
            raise FeedbackError("Choose what is wrong")
        text = str(data.get("text") or "").replace("\r\n", "\n").strip()
        if not text:
            raise FeedbackError("Tell us more about the problem")
        if len(text) > MAX_TEXT:
            raise FeedbackError(f"Please keep the message to {MAX_TEXT:,} characters")
        email = _one_line(data.get("email"), 254)
        if email and not EMAIL_RE.match(email):
            raise FeedbackError("The email address does not look right")
        include = str(data.get("include", "true")).lower() not in ("false", "0", "off", "")
        r = cls(kind=kind, text=text, email=email, include=include)
        if include:
            r.job = _one_line(data.get("job"), 40)
            r.file = _one_line(data.get("file"), 160)
            r.rule = _one_line(data.get("rule"), 12)
            r.clause = _one_line(data.get("clause"), 40)
            r.status = _one_line(data.get("status"), 20)
            r.message = _one_line(data.get("message"), 600)
            r.page = _one_line(data.get("page"), 40)
            r.profile = _one_line(data.get("profile"), 20)
            r.programme = _one_line(data.get("programme"), 40)
        r.page_url = _one_line(data.get("page_url"), 300)
        return r

    def subject(self) -> str:
        what = {"wrong": "Wrong result", "missed": "Missed problem", "unclear": "Unclear message", "other": "Feedback"}[self.kind]
        bits = [b for b in (self.profile, self.programme) if b]
        s = f"[ETD Checker] {what}"
        if self.rule:
            s += f": {self.rule}"
        if bits:
            s += f" ({', '.join(bits)})"
        if self.job:
            s += f" - job {self.job[:8]}"
        return s

    def body(self) -> str:
        lines = [f"Kind: {KINDS[self.kind]}"]
        if self.rule:
            lines.append(f"Rule: {self.rule}, clause {self.clause or '?'}, status {self.status or '?'}")
        if self.message:
            lines.append(f"Message shown: {self.message}")
        if self.profile or self.programme:
            lines.append(f"Regulations: {self.profile or '?'} · Programme: {self.programme or '?'}")
        if self.file:
            lines.append(f"File: {self.file}" + (f" ({self.page})" if self.page else ""))
        lines.append(f"Checker v{self.version}" + (f" · job {self.job}" if self.job else ""))
        if self.page_url:
            lines.append(f"Page: {self.page_url}")
        if not self.include:
            lines.append("(The user chose not to include the finding or the file name.)")
        lines += ["", "Their words:", self.text, ""]
        lines.append(f"Reply to: {self.email}" if self.email else "No reply address given.")
        lines += [
            "",
            "The thesis itself is not attached. The job and its files are deleted 24 hours after upload.",
            f"Report {self.id}, kept on the server for 30 days.",
        ]
        return "\n".join(lines)


class Mailer:
    def __init__(self, env: dict | None = None):
        e = os.environ if env is None else env
        self.host = e.get("ETDCHECK_SMTP_HOST", "")
        self.port = int(e.get("ETDCHECK_SMTP_PORT") or 587)
        self.user = e.get("ETDCHECK_SMTP_USER", "")
        self.password = e.get("ETDCHECK_SMTP_PASSWORD", "")
        self.sender = e.get("ETDCHECK_MAIL_FROM") or self.user
        self.to = [a.strip() for a in (e.get("ETDCHECK_MAIL_TO") or ",".join(DEFAULT_TO)).split(",") if a.strip()]

    @property
    def configured(self) -> bool:
        return bool(self.host and self.sender and self.to)

    def message(self, r: Report) -> EmailMessage:
        m = EmailMessage()
        m["From"] = formataddr(("ETD Compliance Checker", self.sender))
        m["To"] = ", ".join(self.to)
        if r.email:
            m["Reply-To"] = r.email
        m["Subject"] = r.subject()
        m["Message-ID"] = make_msgid(domain=self.sender.split("@")[-1] or None)
        m.set_content(r.body())
        return m

    def send(self, r: Report) -> None:
        msg = self.message(r)
        ctx = ssl.create_default_context()
        if self.port == 465:
            with smtplib.SMTP_SSL(self.host, self.port, timeout=20, context=ctx) as s:
                if self.user:
                    s.login(self.user, self.password)
                s.send_message(msg)
        else:
            with smtplib.SMTP(self.host, self.port, timeout=20) as s:
                s.starttls(context=ctx)
                if self.user:
                    s.login(self.user, self.password)
                s.send_message(msg)


class FeedbackStore:
    """One JSON file per report under <data>/feedback/, readable only by the service user."""

    def __init__(self, root: str | Path):
        self.dir = Path(root) / "feedback"
        self.dir.mkdir(parents=True, exist_ok=True)
        salt = self.dir / ".salt"
        if not salt.exists():
            salt.write_bytes(secrets.token_bytes(16))
        self._salt = salt.read_bytes()

    def client_key(self, address: str) -> str:
        return hashlib.sha256(self._salt + address.encode()).hexdigest()[:16]

    def _all(self):
        for p in sorted(self.dir.glob("*.json")):
            try:
                yield p, json.loads(p.read_text())
            except (OSError, ValueError):
                continue

    def recent(self, client: str, now: float | None = None) -> int:
        cut = (now or time.time()) - RATE_S
        return sum(1 for _, d in self._all() if d.get("client") == client and d.get("created", 0) >= cut)

    def save(self, r: Report) -> Path:
        p = self.dir / f"{int(r.created)}-{r.id}.json"
        tmp = p.with_suffix(".tmp")
        tmp.write_text(json.dumps(asdict(r), ensure_ascii=False, indent=1))
        tmp.replace(p)
        return p

    def cleanup(self, older_than_s: float = KEEP_S, now: float | None = None) -> int:
        cut = (now or time.time()) - older_than_s
        n = 0
        for p, d in list(self._all()):
            if d.get("created", 0) < cut:
                p.unlink(missing_ok=True)
                n += 1
        return n
