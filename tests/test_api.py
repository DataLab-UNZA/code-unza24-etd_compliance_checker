"""Web API, job queue, worker and 24-hour clean-up (FastAPI TestClient; worker run in-process)."""

from __future__ import annotations

import io
import shutil
import time

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("multipart")
from builder import Spec, build  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from etdcheck import api as api_mod  # noqa: E402
from etdcheck.api import create_app  # noqa: E402
from etdcheck.jobs import Store  # noqa: E402
from etdcheck.worker import run_once  # noqa: E402


@pytest.fixture
def env(tmp_path):
    store = Store(tmp_path / "data")
    client = TestClient(create_app(store))
    return client, store, tmp_path


@pytest.fixture(scope="module")
def thesis_pdf(tmp_path_factory) -> bytes:
    return build(tmp_path_factory.mktemp("t") / "thesis.pdf", Spec()).read_bytes()


def _post(client, files, programme="taught_masters", **data):
    return client.post("/jobs", data={"programme": programme, **data}, files=[("files", f) for f in files])


def test_health_and_rules(env):
    client, _, _ = env
    assert client.get("/health").json()["ok"] is True
    body = client.get("/rules").json()
    assert body["profile"] == "unza-2024"
    assert [c["id"] for c in body["categories"]][:3] == ["PRE", "TTL", "CPY"]
    assert len(body["rules"]) == 60 and all(r["fix"] for r in body["rules"])
    assert client.get("/rules", params={"profile": "nope"}).status_code == 404


def test_job_lifecycle(env, thesis_pdf):
    client, store, _ = env
    r = _post(client, [("My thesis.pdf", thesis_pdf, "application/pdf")])
    assert r.status_code == 202
    job, fid = r.json()["job"], r.json()["files"][0]["id"]
    assert len(job) >= 20  # unguessable token

    q = client.get(f"/jobs/{job}").json()
    assert q["done"] is False and q["files"][0]["status"] == "queued" and q["files"][0]["queue_position"] == 0
    assert client.get(f"/jobs/{job}/files/{fid}/pages/0.png").status_code == 404  # not checked yet

    assert run_once(store) is True
    assert run_once(store) is False  # queue empty

    body = client.get(f"/jobs/{job}").json()
    f = body["files"][0]
    assert body["done"] and f["status"] == "done"
    rep = f["report"]
    assert rep["file"] == "My thesis.pdf" and rep["programme"] == "taught_masters" and rep["source_format"] == "pdf"
    assert len(f["page_sizes"]) == rep["pages"] and f["page_sizes"][0] == pytest.approx([595.28, 841.89], abs=0.5)
    assert {"PRD-05", "SUB-01"} <= {x["rule"] for x in rep["results"]}

    png = client.get(f"/jobs/{job}/files/{fid}/pages/0.png")
    assert png.status_code == 200 and png.content[:8] == b"\x89PNG\r\n\x1a\n"
    assert (store.file_dir(job, fid) / "pages" / "0.png").exists()  # cached
    assert client.get(f"/jobs/{job}/files/{fid}/pages/{rep['pages']}.png").status_code == 404

    csv = client.get(f"/jobs/{job}/results.csv")
    assert csv.status_code == 200 and csv.text.startswith("file,rule,")
    assert "My thesis.pdf,PRD-05" in csv.text
    js = client.get(f"/jobs/{job}/results.json").json()
    assert js[0]["file"] == "My thesis.pdf"


def test_batch_order_and_queue_positions(env, thesis_pdf):
    client, store, _ = env
    r = _post(client, [(f"t{i}.pdf", thesis_pdf, "application/pdf") for i in range(3)], programme="phd")
    job = r.json()["job"]
    files = client.get(f"/jobs/{job}").json()["files"]
    assert [f["name"] for f in files] == ["t0.pdf", "t1.pdf", "t2.pdf"]
    assert [f["queue_position"] for f in files] == [0, 1, 2]
    run_once(store)
    files = client.get(f"/jobs/{job}").json()["files"]
    assert [f["status"] for f in files] == ["done", "queued", "queued"]
    assert files[1]["queue_position"] == 0


@pytest.mark.parametrize(
    "files,programme,code,needle",
    [
        ([("a.pdf", b"%PDF-1.7 x", "application/pdf")], "bachelor", 422, "programme"),
        ([("a.txt", b"hello world", "text/plain")], "taught_masters", 415, "not a PDF"),
        ([("fake.docx", b"PK\x03\x04 not a zip", "application/octet-stream")], "taught_masters", 415, "not a PDF"),
        ([(f"a{i}.pdf", b"%PDF-1.7", "application/pdf") for i in range(21)], "taught_masters", 422, "At most 20"),
    ],
)
def test_rejected_uploads(env, files, programme, code, needle):
    client, store, _ = env
    r = _post(client, files, programme=programme)
    assert r.status_code == code and needle in r.json()["detail"]
    assert not [d for d in (store.root / "jobs").iterdir()]  # nothing kept


def test_too_large_upload_is_rejected_and_removed(env, monkeypatch, thesis_pdf):
    client, store, _ = env
    monkeypatch.setattr(api_mod, "MAX_BYTES", 1000)
    r = _post(client, [("ok.pdf", b"%PDF-1.7 small", "application/pdf"), ("big.pdf", thesis_pdf, "application/pdf")])
    assert r.status_code == 413 and "big.pdf" in r.json()["detail"]
    assert not [d for d in (store.root / "jobs").iterdir()]
    assert store.claim_next() is None  # the accepted first file was rolled back too


def test_too_large_together_is_rejected_and_removed(env, monkeypatch, thesis_pdf):
    client, store, _ = env
    monkeypatch.setattr(api_mod, "MAX_TOTAL", len(thesis_pdf) + 10)
    r = _post(client, [("a.pdf", thesis_pdf, "application/pdf"), ("b.pdf", thesis_pdf, "application/pdf")])
    assert r.status_code == 413 and "200 MB" in r.json()["detail"]
    assert not [d for d in (store.root / "jobs").iterdir()]


def test_unknown_job(env):
    client, _, _ = env
    assert client.get("/jobs/does-not-exist-at-all").status_code == 404
    assert client.get("/jobs/../../etc").status_code == 404


def test_broken_file_is_reported_not_fatal(env):
    client, store, _ = env
    job = _post(client, [("broken.pdf", b"%PDF-1.7\nthis is not really a pdf", "application/pdf")]).json()["job"]
    run_once(store)
    f = client.get(f"/jobs/{job}").json()["files"][0]
    assert f["status"] == "error" and f["error"]
    assert client.get(f"/jobs/{job}/results.json").json()[0]["error"]


def test_stale_running_file_is_requeued(env, thesis_pdf):
    client, store, _ = env
    _post(client, [("a.pdf", thesis_pdf, "application/pdf")])
    f = store.claim_next()
    assert f is not None and store.claim_next() is None
    with store._conn() as c:
        c.execute("UPDATE files SET started = ? WHERE id = ?", (time.time() - 3600, f.id))
    again = store.claim_next()
    assert again is not None and again.id == f.id


def test_cleanup_deletes_after_24_hours(env, thesis_pdf):
    client, store, _ = env
    job = _post(client, [("a.pdf", thesis_pdf, "application/pdf")]).json()["job"]
    run_once(store)
    assert store.cleanup() == 0 and store.job_dir(job).exists()
    assert store.cleanup(now=time.time() + 24 * 3600 + 5) == 1
    assert not store.job_dir(job).exists()
    assert client.get(f"/jobs/{job}").status_code == 404


def test_worker_cli_cleanup(tmp_path):
    from etdcheck.worker import main

    assert main(["--data", str(tmp_path / "d"), "--cleanup"]) == 0
    assert main(["--data", str(tmp_path / "d"), "--once"]) == 0


@pytest.mark.skipif(shutil.which("soffice") is None, reason="LibreOffice not installed")
def test_docx_job(env):
    from docx_builder import build_docx

    client, store, tmp = env
    path = build_docx(tmp / "t.docx")
    job = _post(client, [("Thesis draft.docx", path.read_bytes(), "application/octet-stream")]).json()["job"]
    run_once(store)
    f = client.get(f"/jobs/{job}").json()["files"][0]
    assert f["status"] == "done", f.get("error")
    assert f["format"] == "docx" and f["report"]["source_format"] == "docx" and f["report"]["notes"]
    assert (store.file_dir(job, f["id"]) / "render.pdf").exists()
    png = client.get(f"/jobs/{job}/files/{f['id']}/pages/0.png")
    assert png.status_code == 200


def test_upload_stream_is_bytesio_safe(env):
    """Multipart parts arrive in chunks; a 3 MB PDF-looking upload is stored whole."""
    client, store, _ = env
    data = b"%PDF-1.7\n" + b"0" * (3 * 1024 * 1024)
    r = _post(client, [("big.pdf", io.BytesIO(data), "application/pdf")])
    job, fid = r.json()["job"], r.json()["files"][0]["id"]
    f = store.get_file(job, fid)
    assert store.upload_path(f).stat().st_size == len(data)


def test_annotated_pdf_download(env, tmp_path):
    client, store, _ = env
    bad = build(tmp_path / "bad.pdf", Spec(left_mm=30, size=11)).read_bytes()
    r = _post(client, [("Bad thesis.pdf", bad, "application/pdf")])
    job, fid = r.json()["job"], r.json()["files"][0]["id"]
    url = f"/jobs/{job}/files/{fid}/annotated.pdf"
    assert client.get(url).status_code == 404  # not checked yet
    run_once(store)
    got = client.get(url)
    assert got.status_code == 200 and got.content.startswith(b"%PDF-")
    assert 'filename="Bad thesis-annotated.pdf"' in got.headers["content-disposition"]
    cached = list((store.file_dir(job, fid) / "annotated").iterdir())
    assert [p.name for p in cached] == ["fail-warning.pdf"]
    assert client.get(url, params={"statuses": "fail", "categories": "PRD"}).status_code == 200
    assert (store.file_dir(job, fid) / "annotated" / "fail_PRD.pdf").exists()
    assert client.get(url, params={"statuses": "pass"}).status_code == 422
    assert client.get(url, params={"categories": "XYZ"}).status_code == 422
    assert client.get(f"/jobs/{job}/files/nope/annotated.pdf").status_code == 404
    store.cleanup(older_than_s=0, now=time.time() + 1)  # deleted with the job
    assert not store.file_dir(job, fid).exists()


def test_profiles_and_recheck(env, thesis_pdf):
    client, store, _ = env
    body = client.get("/profiles").json()["profiles"]
    assert [(p["id"], p["short"], p["rules"], p["default"]) for p in body] == [
        ("unza-2024", "February 2024", 60, True),
        ("unza-2015", "March 2015", 50, False),
        ("unza-2024-proposal", "Research proposal", 25, False),
    ]
    assert len(client.get("/rules", params={"profile": "unza-2015"}).json()["rules"]) == 50

    r = _post(client, [("a.pdf", thesis_pdf, "application/pdf")])
    job = r.json()["job"]
    run_once(store)
    again = client.post(f"/jobs/{job}/recheck", data={"profile": "unza-2015"})
    assert again.status_code == 202
    new = again.json()["job"]
    assert new != job and store.get_job(new)["created"] == store.get_job(job)["created"]  # same 24-hour clock
    run_once(store)
    q = client.get(f"/jobs/{new}").json()
    assert q["profile"] == "unza-2015" and q["programme"] == "taught_masters"
    assert q["files"][0]["report"]["profile"] == "unza-2015" and len(q["files"][0]["report"]["results"]) == 50
    assert client.post(f"/jobs/{job}/recheck", data={"profile": "nope"}).status_code == 422
    assert client.post("/jobs/doesnotexist123/recheck", data={"profile": "unza-2015"}).status_code == 404
    store.delete_job(job)
    store.delete_job(new)
