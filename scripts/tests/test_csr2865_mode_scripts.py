"""scan.py · listing_audit.py — SKILL.md 안에 있던 판정 코드를 옮긴 스크립트의 동작 고정 (CSR #2865)."""
import json
import subprocess
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent.parent
LONG = "d" * 150


def skill(name, **kw):
    base = {"skill": name, "description": "ok", "file_path_globs": [], "tool_events": [], "skill_path": f"/x/{name}/SKILL.md",
            "utterance_patterns": {"ko": ["부르기"], "en": []}, "source_kind": "trigger_block"}
    return {**base, **kw}


def run(tmp_path, script, skills, gates=(), settings=None):
    c = tmp_path / ".claude"
    (c / "da-tools").mkdir(parents=True)
    (c / "da-tools" / "skill-index.json").write_text(json.dumps({"skills": skills}))
    (c / "hard-gates.json").write_text(json.dumps({"gates": list(gates)}))
    (c / "settings.json").write_text(json.dumps(settings or {}))
    return subprocess.run([sys.executable, str(SCRIPTS / script)], env={"HOME": str(tmp_path)}, capture_output=True, text=True)


def codes(out):
    return {r["skill"]: [i["code"] for i in r["issues"]] for r in json.loads(out)["skills"]}


def test_scan_reports_each_code_and_exit_1(tmp_path):
    none = {"ko": [], "en": []}
    r = run(tmp_path, "scan.py", [
        skill("broken", file_path_globs=["/no/such/file"]),
        skill("transient", file_path_globs=["/tmp/none-*.md"]),
        skill("ghost", utterance_patterns=none),
        skill("events", tool_events=["Edit"]),
        skill("yaml", source_kind="yaml_frontmatter"),
        skill("gate", source_kind="yaml_frontmatter"),
        skill("empty", description=""),
        skill("long", description=LONG, file_path_globs=["**/*.a"], utterance_patterns=none),
        skill("optout", description=LONG, file_path_globs=["**/*.b"], utterance_patterns=none, hook_no_opt=True),
        skill("dup1", file_path_globs=["**/*.c"]), skill("dup2", file_path_globs=["**/*.c"]),
    ], gates=[{"id": "gate", "tier": "A"}, {"id": "missing", "tier": "B", "file_path": "/no/gate.md"},
              {"id": "hooked", "tier": "A", "file_path": "/no/hook.md", "tool_events_bash_if": "x"}])
    assert r.returncode == 1, r.stderr
    c = codes(r.stdout)
    assert c["broken"] == ["C1"] and c["transient"] == [] and c["ghost"] == ["H0"] and c["events"] == ["H1-E"]
    assert c["yaml"] == ["H1-Y"] and c["gate"] == ["C2", "H1-Y"] and c["empty"] == ["H1-M", "I1"]
    assert c["long"] == ["OPT-1"] and c["optout"] == []
    assert c["<SSOT:missing>"] == ["C1-b"] and c["<SSOT:hooked>"] == ["C1-b-hook"]
    assert [(d["glob"], d["skills"]) for d in json.loads(r.stdout)["duplicate_globs"]] == [("**/*.c", ["dup1", "dup2"])]


def test_scan_exit_0_when_only_info(tmp_path):
    assert run(tmp_path, "scan.py", [skill("manual")]).returncode == 0


def test_listing_audit_counts_and_exclusions(tmp_path):
    none = {"ko": [], "en": []}
    g = {"description": LONG, "file_path_globs": ["**/*.a"], "utterance_patterns": none}
    r = run(tmp_path, "listing_audit.py", [
        skill("cand", **g), skill("optout", **g, hook_no_opt=True), skill("gate", **g),
        skill("routed", description=LONG, file_path_globs=["**/*.a"]),
    ], gates=[{"id": "gate", "tier": "C"}], settings={"skillListingMaxDescChars": 100, "skillListingBudgetFraction": 0.001})
    assert r.returncode == 0, r.stderr
    d = json.loads(r.stdout)
    assert d["opt1_candidates"] == [{"skill": "cand", "desc_chars": 150, "path": "/x/cand/SKILL.md"}]
    assert d["stats"] == {"total_skills": 4, "total_desc_chars": 600, "budget_used_pct": 75.0, "shortened_count": 4}
