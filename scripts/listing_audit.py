#!/usr/bin/env python3
"""--listing-audit 측정 (설정 · description 분포 · OPT-1 후보). 결과 JSON 을 stdout 에 낸다.

옵션 없음      = 읽기 전용. `plan` = 후보 목록과 파일 내용의 확인값.
--apply <plan> --yes = 후보의 description 을 "(hook)" 으로 바꾼다. 사용자가 본 뒤 후보나 파일이 바뀌었으면 아무것도 쓰지 않는다(종료 3).
                 --yes = 사용자가 y 라고 답했거나 --yes 를 직접 준 경우에만 붙인다. 없으면 쓰지 않는다(종료 3).
                 못 고친 후보가 있으면 종료 1 (`skipped` 에 이유).
"""
import hashlib, re, tempfile
import json, os, sys
from pathlib import Path

settings_path = Path(os.path.expanduser("~/.claude/settings.json"))
settings = {}
if settings_path.exists():
    settings = json.loads(settings_path.read_text(encoding="utf-8"))

max_desc_chars = settings.get("skillListingMaxDescChars", 1536)
budget_fraction = settings.get("skillListingBudgetFraction", 0.01)

# char_budget 공식 (200K 고정 기준, × 4 multiplier)
char_budget = 200_000 * 4 * budget_fraction

# CSR #1260: da-tools primary SSOT → /tmp legacy fallback
_idx = Path.home() / ".claude" / "da-tools" / "skill-index.json"
if not _idx.exists():
    _idx = Path("/tmp/skill-index.json")
if not _idx.exists():
    print("skill-index.json 이 없다 — zsh ~/.claude/hooks/skill-index.sh 를 돌린 뒤 다시 실행한다", file=sys.stderr)
    sys.exit(2)
data = json.load(open(_idx))
skills = data.get("skills", data) if isinstance(data, dict) else data

desc_map = [(s.get("skill","?"), s.get("description",""), s.get("source_kind",""),
             s.get("file_path_globs",[]), s.get("skill_path",""),
             s.get("hook_no_opt", False),
             bool((s.get("utterance_patterns") or {}).get("ko")
                  or (s.get("utterance_patterns") or {}).get("en")))
            for s in skills]

total_chars = sum(len(d) for _,d,*_ in desc_map)
shortened_count = sum(1 for _,d,*_ in desc_map if len(d) > max_desc_chars)

# --scan 과 같은 Tier A/B/C Hard Gate 집합 (CSR #969 — 아래 OPT-1 제외 조건)
hard_gate_ids_critical = set()
_hg = Path.home() / ".claude" / "hard-gates.json"
if _hg.exists():
    try:
        _gates = json.loads(_hg.read_text(encoding="utf-8")).get("gates", [])
        hard_gate_ids_critical = {g.get("id") for g in _gates
                                  if g.get("id") and g.get("tier") in ("A", "B", "C")}
    except (json.JSONDecodeError, OSError):
        pass

# OPT-1 후보: --scan OPT-1 과 같은 규칙 (CSR #969) — trigger_block + globs>0 + desc>100
#   + desc!="(hook)" + not hook_no_opt + utterance 없음 + Tier A/B/C Hard Gate 아님
opt1_candidates = [
    (name, len(desc), path)
    for name, desc, src, globs, path, no_opt, has_utt in desc_map
    if src == "trigger_block" and len(globs) > 0
    and len(desc) > 100 and desc != "(hook)" and not no_opt
    and not has_utt and name not in hard_gate_ids_critical
]

# 예산 상태
budget_used_pct = (total_chars / char_budget * 100) if char_budget > 0 else 999


seen = {}   # 경로 → 확인값을 낼 때 읽은 내용. 쓰기 직전에 다시 대조한다


def fingerprint():
    h = hashlib.sha256()
    for name, _, path in sorted(opt1_candidates):
        try:
            data = Path(path).read_bytes()
        except OSError:
            data = b"-"   # 없거나 읽지 못하는 파일 — 쓸 때 skipped 로 보고된다
        seen[path] = data
        h.update(f"{name}\0{path}\0".encode() + data)
    return h.hexdigest()[:16]


def shorten(path):
    """머리말의 한 줄짜리 큰따옴표 description 만 바꾼다. 다른 모양이면 이유를 돌려주고 쓰지 않는다."""
    data, before = Path(path).read_bytes(), seen[path]
    if data != before:
        return "처리하는 사이에 파일이 바뀌었다"
    path = Path(path).resolve()
    text = data.decode("utf-8")   # 바이트로 읽고 쓴다 — 줄 끝(CRLF)을 바꾸지 않는다
    m = re.match(r"---\r?\n.*?\n---\r?\n", text, re.S)
    head = m.group(0) if m else ""
    if re.search(r"^hook_no_opt:[ \t]*true\b", head, re.M):   # 색인이 낡았어도 보호 표시는 파일에서 다시 본다
        return "hook_no_opt: true — 색인이 낡았다"
    new, n = re.subn(r'^description:[ \t]*"(?:[^"\\\n]|\\.)*"[ \t]*(?=\r?$)', 'description: "(hook)"', head, flags=re.M)
    if n != 1:
        return f"한 줄짜리 큰따옴표 description 이 {n}개 — 손으로 고친다"
    f = tempfile.NamedTemporaryFile(dir=path.parent, delete=False)
    try:
        with f:
            f.write((new + text[len(head):]).encode())
        os.chmod(f.name, path.stat().st_mode & 0o7777)
        os.replace(f.name, path)
    except OSError:
        os.unlink(f.name)
        raise
    return None


if len(sys.argv) > 1:
    if len(sys.argv) not in (3, 4) or sys.argv[1] != "--apply" or sys.argv[3:] not in ([], ["--yes"]):
        sys.exit("사용법: listing_audit.py [--apply <plan> --yes]")
    if sys.argv[3:] != ["--yes"]:
        print("사용자의 y 답이 없다 — 쓰지 않았다", file=sys.stderr)
        sys.exit(3)
    if sys.argv[2] != fingerprint():
        print("후보나 파일이 바뀌었다 — 쓰지 않았다. 옵션 없이 다시 돌려 새 목록을 보인다", file=sys.stderr)
        sys.exit(3)
    done, skipped = [], []
    for name, _, path in opt1_candidates:
        try:
            why = shorten(path)
        except (OSError, UnicodeDecodeError) as e:
            why = f"{type(e).__name__}: {e}"
        skipped.append({"skill": name, "reason": why}) if why else done.append(name)
    print(json.dumps({"changed": done, "skipped": skipped}, ensure_ascii=False, indent=2))
    sys.exit(1 if skipped else 0)

print(json.dumps({
    "settings": {"skillListingMaxDescChars": max_desc_chars, "skillListingBudgetFraction": budget_fraction,
                 "char_budget": char_budget},
    "stats": {"total_skills": len(skills), "total_desc_chars": total_chars,
              "budget_used_pct": round(budget_used_pct, 1), "shortened_count": shortened_count},
    "opt1_candidates": [{"skill": n, "desc_chars": c, "path": p} for n, c, p in opt1_candidates],
    "plan": fingerprint(),
}, ensure_ascii=False, indent=2))
