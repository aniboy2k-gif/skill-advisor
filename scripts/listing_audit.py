#!/usr/bin/env python3
"""--listing-audit 측정 (설정 · description 분포 · OPT-1 후보). 읽기 전용. 결과 JSON 을 stdout 에 낸다.

후보를 고치는 --apply 는 여기에 없다 — references/listing-audit.md 의 확인 절차로만 한다.
"""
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

print(json.dumps({
    "settings": {"skillListingMaxDescChars": max_desc_chars, "skillListingBudgetFraction": budget_fraction,
                 "char_budget": char_budget},
    "stats": {"total_skills": len(skills), "total_desc_chars": total_chars,
              "budget_used_pct": round(budget_used_pct, 1), "shortened_count": shortened_count},
    "opt1_candidates": [{"skill": n, "desc_chars": c, "path": p} for n, c, p in opt1_candidates],
}, ensure_ascii=False, indent=2))
