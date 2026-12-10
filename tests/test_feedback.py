"""'Report a wrong result' form (FR-51, NFR-17): validation, trap field, rate limit, 30-day store, email."""

from __future__ import annotations

import json
import time

import pytest

pytest.importorskip("fastapi")
from fastapi.testclient import TestClient  # noqa: E402

from etdcheck import worker  # noqa: E402
from etdcheck.api import create_app  # noqa: E402
from etdcheck.feedback import DEFAULT_TO, FeedbackStore, Mailer, Report  # noqa: E402
from etdcheck.jobs import Store  # noqa: E402


class FakeMailer(Mailer):
    def __init__(self, fail: bool = False):
        super().__init__({"ETDCHECK_SMTP_HOST": "smtp.example.org", "ETDCHECK_SMTP_USER": "checker@example.org"})
        self.sent: list = []
        self.fail = fail

    def send(self, r):
        if self.fail:
            raise OSError("connection refused")
        self.sent.append(self.message(r))


FINDING = {
    "kind": "wrong",
    "text": "My statement is above my name but split over two lines.",
    "email": "student@example.com",
    "job": "7f3c" * 8,
    "file": "thesis_final.pdf",
    "rule": "TTL-06",
    "clause": "25.1(a)",
    "status": "warning",
    "message": "The statement was not found above “by”.",
    "page": "page 1",
    "profile": "unza-2024",
    "programme": "phd",
}


@pytest.fixture
def env(tmp_path):
    store = Store(tmp_path / "data")
    mailer = FakeMailer()
    return TestClient(create_app(store, mailer)), store, mailer


def _saved(store):
    return [json.loads(p.read_text()) for p in (store.root / "feedback").glob("*.json")]


def test_report_is_emailed_to_both_addresses_and_kept(env):
    client, store, mailer = env
    r = client.post("/feedback", json=FINDING)
    assert r.status_code == 200 and r.json()["sent"] is True
    (m,) = mailer.sent
    assert m["To"] == ", ".join(DEFAULT_TO) == "datalab@unza.zm, lighton.phiri@unza.ac.zm"
    assert m["Reply-To"] == "student@example.com"
    assert m["Subject"].startswith("[ETD Checker] Wrong result: TTL-06 (unza-2024, phd) - job 7f3c7f3c")
    body = m.get_content()
    assert "Rule: TTL-06, clause 25.1(a), status warning" in body and "split over two lines" in body
    assert "thesis itself is not attached" in body
    assert not m.is_multipart()  # never an attachment
    (saved,) = _saved(store)
    assert saved["sent"] is True and saved["rule"] == "TTL-06" and saved["client"] and "testclient" not in json.dumps(saved)


def test_without_the_finding_only_the_words_go(env):
    client, _, mailer = env
    assert client.post("/feedback", json={**FINDING, "include": False, "email": ""}).status_code == 200
    m = mailer.sent[0]
    assert "Reply-To" not in m and "TTL-06" not in m["Subject"] and "thesis_final" not in m.get_content()


@pytest.mark.parametrize(
    "bad",
    [{"kind": "nonsense"}, {"text": "   "}, {"text": "x" * 2001}, {"email": "not-an-address"}, {"email": "a@b.com\nBcc: x@y.z"}],
)
def test_invalid_reports_are_refused(env, bad):
    client, store, mailer = env
    assert client.post("/feedback", json={**FINDING, **bad}).status_code == 422
    assert not mailer.sent and not _saved(store)


def test_header_injection_in_finding_fields_is_flattened(env):
    client, _, mailer = env
    assert client.post("/feedback", json={**FINDING, "rule": "TTL-06\r\nBcc: evil@example.org"}).status_code == 200
    m = mailer.sent[0]
    assert "Bcc" not in m and "\n" not in m["Subject"]


def test_trap_field_is_silently_dropped(env):
    client, store, mailer = env
    assert client.post("/feedback", json={**FINDING, "website": "http://spam"}).json()["sent"] is True
    assert not mailer.sent and not _saved(store)


def test_rate_limit_five_per_hour(env):
    client, _, mailer = env
    codes = [client.post("/feedback", json=FINDING).status_code for _ in range(6)]
    assert codes == [200] * 5 + [429] and len(mailer.sent) == 5


def test_mail_failure_keeps_the_report_and_says_so(tmp_path):
    store = Store(tmp_path / "d")
    client = TestClient(create_app(store, FakeMailer(fail=True)))
    r = client.post("/feedback", json=FINDING)
    assert r.status_code == 502 and "lighton.phiri@unza.ac.zm" in r.json()["detail"]
    assert _saved(store)[0]["sent"] is False


def test_unconfigured_mailer_keeps_and_reports_failure(tmp_path):
    store = Store(tmp_path / "d")
    client = TestClient(create_app(store, Mailer({})))
    assert client.post("/feedback", json=FINDING).status_code == 502
    assert len(_saved(store)) == 1


def test_reports_are_deleted_after_30_days(tmp_path, monkeypatch):
    store = Store(tmp_path / "d")
    fb = FeedbackStore(store.root)
    old = Report(kind="other", text="old")
    old.created = time.time() - 31 * 24 * 3600
    fb.save(old)
    fb.save(Report(kind="other", text="new"))
    assert worker.main(["--data", str(store.root), "--cleanup"]) == 0
    left = [json.loads(p.read_text())["text"] for p in fb.dir.glob("*.json")]
    assert left == ["new"]


def test_mailer_reads_settings_from_environment():
    m = Mailer(
        {
            "ETDCHECK_SMTP_HOST": "smtp.gmail.com",
            "ETDCHECK_SMTP_PORT": "465",
            "ETDCHECK_SMTP_USER": "a@b.org",
            "ETDCHECK_MAIL_TO": "x@y.org, z@y.org",
        }
    )
    assert m.configured and m.port == 465 and m.sender == "a@b.org" and m.to == ["x@y.org", "z@y.org"]
