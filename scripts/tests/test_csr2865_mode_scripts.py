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
    assert d["plan"]
    assert d["stats"] == {"total_skills": 4, "total_desc_chars": 600, "budget_used_pct": 75.0, "shortened_count": 4}


def audit(home, *args):
    return subprocess.run([sys.executable, str(SCRIPTS / "listing_audit.py"), *args], env={"HOME": str(home)}, capture_output=True, text=True)


def write_skill(tmp_path, name, head):
    p = tmp_path / "skills" / name / "SKILL.md"
    p.parent.mkdir(parents=True)
    p.write_text(f"---\nname: {name}\n{head}\n---\n본문\ndescription: \"{LONG}\"\n")
    return p, skill(name, description=LONG, file_path_globs=["**/*.a"], utterance_patterns={"ko": [], "en": []}, skill_path=str(p))


def test_apply_changes_only_frontmatter_and_reports_unsupported(tmp_path):
    good, s1 = write_skill(tmp_path, "good", f'description: "{LONG}"')
    folded, s2 = write_skill(tmp_path, "folded", f"description: >-\n  {LONG}")
    good.chmod(0o640)
    before = folded.read_text()
    plan = json.loads(run(tmp_path, "listing_audit.py", [s1, s2]).stdout)["plan"]
    r = audit(tmp_path, "--apply", plan, "--yes")
    assert r.returncode == 1 and json.loads(r.stdout)["changed"] == ["good"]
    assert [x["skill"] for x in json.loads(r.stdout)["skipped"]] == ["folded"]
    assert good.read_text() == f'---\nname: good\ndescription: "(hook)"\n---\n본문\ndescription: "{LONG}"\n'
    assert good.stat().st_mode & 0o777 == 0o640 and folded.read_text() == before
    assert sorted(p.name for p in good.parent.iterdir()) == ["SKILL.md"]


def test_apply_refuses_when_target_changed_after_plan(tmp_path):
    p, s = write_skill(tmp_path, "one", f'description: "{LONG}"')
    plan = json.loads(run(tmp_path, "listing_audit.py", [s]).stdout)["plan"]
    p.write_text(p.read_text() + "남의 편집\n")
    now = p.read_text()
    assert audit(tmp_path, "--apply", plan, "--yes").returncode == 3 and p.read_text() == now
    assert audit(tmp_path, "--apply").returncode == 1 and p.read_text() == now


def test_apply_reports_missing_file_and_still_handles_the_rest(tmp_path):
    good, s1 = write_skill(tmp_path, "good", f'description: "{LONG}"')
    gone = skill("gone", description=LONG, file_path_globs=["**/*.a"], utterance_patterns={"ko": [], "en": []}, skill_path="/no/SKILL.md")
    locked, s3 = write_skill(tmp_path, "locked", f'description: "{LONG}"')
    locked.chmod(0)
    plan = json.loads(run(tmp_path, "listing_audit.py", [gone, s1, s3]).stdout)["plan"]
    r = audit(tmp_path, "--apply", plan, "--yes")
    d = json.loads(r.stdout)
    assert r.returncode == 1 and d["changed"] == ["good"] and [x["skill"] for x in d["skipped"]] == ["gone", "locked"]


def test_apply_rechecks_opt_out_in_the_file_when_index_is_stale(tmp_path):
    p, s = write_skill(tmp_path, "kept", f'description: "{LONG}"\nhook_no_opt: true')
    before = p.read_text()
    plan = json.loads(run(tmp_path, "listing_audit.py", [s]).stdout)["plan"]
    r = audit(tmp_path, "--apply", plan, "--yes")
    assert r.returncode == 1 and json.loads(r.stdout)["changed"] == [] and p.read_text() == before


def test_apply_keeps_crlf(tmp_path):
    p, s = write_skill(tmp_path, "crlf", f'description: "{LONG}"')
    p.write_bytes(p.read_bytes().replace(b"\n", b"\r\n"))
    want = p.read_bytes().replace(f'description: "{LONG}"'.encode(), b'description: "(hook)"', 1)
    plan = json.loads(run(tmp_path, "listing_audit.py", [s]).stdout)["plan"]
    assert audit(tmp_path, "--apply", plan, "--yes").returncode == 0 and p.read_bytes() == want


def test_shorten_refuses_when_file_changes_mid_run(tmp_path):
    p, s = write_skill(tmp_path, "mid", f'description: "{LONG}"')
    run(tmp_path, "listing_audit.py", [s])
    src = (SCRIPTS / "listing_audit.py").read_text().split("if len(sys.argv) > 1:")[0]
    code = src + "\nfingerprint()\nPath(sys.argv[1]).write_text(Path(sys.argv[1]).read_text() + 'x')\nprint(shorten(sys.argv[1]))"
    r = subprocess.run([sys.executable, "-", str(p)], input=code, env={"HOME": str(tmp_path)}, capture_output=True, text=True)
    assert "바뀌었다" in r.stdout and '"(hook)"' not in p.read_text(), r.stderr


def test_apply_without_yes_writes_nothing(tmp_path):
    p, s = write_skill(tmp_path, "ask", f'description: "{LONG}"')
    before = p.read_text()
    plan = json.loads(run(tmp_path, "listing_audit.py", [s]).stdout)["plan"]
    assert audit(tmp_path, "--apply", plan).returncode == 3 and p.read_text() == before
