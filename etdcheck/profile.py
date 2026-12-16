"""Rule catalogue (profile) loading. The YAML holds text, params and severity; code holds logic."""

from __future__ import annotations

from dataclasses import dataclass, field
from importlib import resources
from pathlib import Path

import yaml

CHECK_TYPES = {"deterministic", "fuzzy", "llm", "manual"}
SEVERITIES = {"error", "warning", "info"}

# programme (chosen by the user) -> document type used in a rule's ``applies`` list
PROGRAMMES = {
    "taught_masters": "masters",
    "masters_monograph": "masters",
    "masters_publication": "masters",
    "phd": "phd",
    "phd_cumulative": "phd_cumulative",
}


@dataclass
class RuleSpec:
    id: str
    clause: str
    text: str
    check: str
    severity: str
    modality: str = ""
    inputs: list[str] = field(default_factory=list)
    applies: list[str] = field(default_factory=list)  # empty = all document types
    params: dict = field(default_factory=dict)
    status: str = "implementable"
    notes: str = ""
    fix: str = ""  # one-line "how to fix" shown to students

    @property
    def category(self) -> str:
        return self.id.split("-", 1)[0]


@dataclass
class Profile:
    id: str
    title: str
    categories: list[dict]
    rules: list[RuleSpec]
    short: str = ""  # e.g. "March 2015", shown in the web app
    message_clauses: dict[str, str] = field(default_factory=dict)  # 2024 clause cited in rule code -> this edition's
    kind: str = "thesis"  # thesis | proposal (a proposal's structure comes from its 24.x headings, SDD D28)

    def rule(self, rule_id: str) -> RuleSpec:
        for r in self.rules:
            if r.id == rule_id:
                return r
        raise KeyError(rule_id)


def available_profiles() -> list[str]:
    return sorted(p.name[:-5] for p in resources.files("etdcheck.profiles").iterdir() if p.name.endswith(".yaml"))


def load_profile(name_or_path: str = "unza-2024") -> Profile:
    p = Path(name_or_path)
    if p.suffix in (".yaml", ".yml") and p.exists():
        raw = yaml.safe_load(p.read_text(encoding="utf-8"))
    else:
        raw = yaml.safe_load(resources.files("etdcheck.profiles").joinpath(f"{name_or_path}.yaml").read_text(encoding="utf-8"))
    rules = []
    seen = set()
    for r in raw["rules"]:
        if r["id"] in seen:
            raise ValueError(f"Duplicate rule id {r['id']}")
        seen.add(r["id"])
        if r["check"] not in CHECK_TYPES:
            raise ValueError(f"{r['id']}: unknown check type {r['check']}")
        if r["severity"] not in SEVERITIES:
            raise ValueError(f"{r['id']}: unknown severity {r['severity']}")
        rules.append(
            RuleSpec(
                id=r["id"],
                clause=str(r["clause"]),
                text=r["text"],
                check=r["check"],
                severity=r["severity"],
                modality=r.get("modality", ""),
                inputs=r.get("inputs") or [],
                applies=r.get("applies") or [],
                params=r.get("params") or {},
                status=r.get("status", "implementable"),
                notes=" ".join(
                    x for x in (str(r.get("notes") or ""), str(r.get("decision") or "")) if x
                ),  # decision: Lighton's rule decisions (session 17)
                fix=r.get("fix", ""),
            )
        )
    prof = raw["profile"]
    return Profile(
        id=prof["id"],
        title=prof["title"],
        categories=raw["categories"],
        rules=rules,
        short=prof.get("short", ""),
        message_clauses=raw.get("message_clauses") or {},
        kind=prof.get("kind", "thesis"),
    )
