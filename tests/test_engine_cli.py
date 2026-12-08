import json

from builder import Spec, build

from etdcheck.cli import main
from etdcheck.engine import check_file
from etdcheck.extract.pdf import parse_page_number, roman_to_int
from etdcheck.profile import load_profile
from etdcheck.report import STATUSES


def test_profile_loads():
    prof = load_profile("unza-2024")
    assert len(prof.rules) == 60
    assert {c["id"] for c in prof.categories} >= {r.category for r in prof.rules}
    assert all(isinstance(c["name"], str) for c in prof.categories)


def test_report_schema(tmp_path):
    rep = check_file(build(tmp_path / "t.pdf"), programme="taught_masters").to_dict()
    assert list(rep)[:7] == ["file", "profile", "programme", "engine_version", "pages", "scanned", "summary"]
    assert len(rep["results"]) == 60
    assert sum(rep["summary"].values()) == 60
    for r in rep["results"]:
        assert r["status"] in STATUSES
        assert {"rule", "clause", "category", "severity", "status", "message", "measured", "evidence"} <= set(r)
    by_id = {r["rule"]: r for r in rep["results"]}
    assert by_id["SUB-01"]["status"] == "manual"
    assert by_id["TXT-03"]["status"] == "na"  # cumulative-PhD rule, Master's programme
    assert not [r["rule"] for r in rep["results"] if r["status"] == "not_implemented"]  # full coverage since session 10
    assert not [r["rule"] for r in rep["results"] if r["status"] == "engine_error"]
    json.dumps(rep)


def test_scanned_pdf_not_checkable(tmp_path):
    import pymupdf

    src = build(tmp_path / "t.pdf")
    scan = pymupdf.open()
    with pymupdf.open(src) as d:
        for pg in d:
            pix = pg.get_pixmap(dpi=40)
            new = scan.new_page(width=pg.rect.width, height=pg.rect.height)
            new.insert_image(new.rect, pixmap=pix)
    scan.save(tmp_path / "scan.pdf")
    rep = check_file(tmp_path / "scan.pdf")
    assert rep.scanned
    assert {r.status for r in rep.results} <= {"not_checkable", "manual", "not_implemented"}


def test_page_number_parsing():
    assert parse_page_number("12", 100) == ("arabic", 12, "12")
    assert parse_page_number("- 7 -", 100)[1] == 7
    assert parse_page_number("Page 3 of 9", 100)[1] == 3
    assert parse_page_number("xiv", 100) == ("roman_lower", 14, "xiv")
    assert parse_page_number("IV", 100)[0] == "roman_upper"
    assert parse_page_number("2024", 150) is None  # a year, not a page number
    assert parse_page_number("Chapter 2", 100) is None
    assert roman_to_int("iiii") is None


def test_cli_check_and_batch(tmp_path, capsys):
    build(tmp_path / "a.pdf")
    build(tmp_path / "b.pdf", Spec(left_mm=30))
    out = tmp_path / "r.json"
    assert main(["check", str(tmp_path / "a.pdf"), "--format", "json", "--out", str(out)]) == 0
    assert json.loads(out.read_text())["summary"]["fail"] == 0
    assert main(["check", str(tmp_path / "b.pdf"), "--strict"]) == 1
    jl = tmp_path / "r.jsonl"
    assert main(["batch", str(tmp_path), "--out", str(jl), "--csv", str(tmp_path / "r.csv"), "--jobs", "2"]) == 0
    lines = [json.loads(x) for x in jl.read_text().splitlines()]
    assert sorted(x["file"] for x in lines) == ["a.pdf", "b.pdf"]
    assert (tmp_path / "r.csv").read_text().count("\n") == 121
    assert main(["rules", "--pending"]) == 0
