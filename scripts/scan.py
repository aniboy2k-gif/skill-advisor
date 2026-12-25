#!/usr/bin/env python3
"""--scan 판정 (C1·C1-b·C2·H0·H1-*·M1·I1·OPT-1). 읽기 전용. 결과 JSON 을 stdout 에 낸다.

종료 코드 = SKILL.md 「I/O 계약」: 0 이슈 없음 · 1 critical/high/medium 있음 · 2 색인을 읽지 못함.
"""
import json, os, sys
from pathlib import Path

# CSR #1260: da-tools primary SSOT → /tmp legacy fallback
_idx = Path.home() / ".claude" / "da-tools" / "skill-index.json"
if not _idx.exists():
    _idx = Path("/tmp/skill-index.json")
if not _idx.exists():
    print("skill-index.json 이 없다 — zsh ~/.claude/hooks/skill-index.sh 를 돌린 뒤 다시 실행한다", file=sys.stderr)
    sys.exit(2)
data = json.load(open(_idx))
# v1/v2 하위 호환
if isinstance(data, list):
    skills = data
elif isinstance(data, dict):
    skills = data.get("skills", [])
else:
    skills = []

# hard-gates.json 로드 (C2·C1-b 판정용 SSOT). 없거나 스키마 미지원이면 빈 셋 fallback.
hard_gate_map = {}   # id → gate dict
hard_gate_ids_critical = set()  # Tier A/B/C id set
hg_path = Path(os.path.expanduser("~/.claude/hard-gates.json"))
if hg_path.exists():
    try:
        hg = json.loads(hg_path.read_text(encoding="utf-8"))
        for g in hg.get("gates", []):
            gid = g.get("id")
            if gid:
                hard_gate_map[gid] = g
                if g.get("tier") in ("A", "B", "C"):
                    hard_gate_ids_critical.add(gid)
    except (json.JSONDecodeError, OSError):
        pass

results = []
for item in skills:
    skill_name  = item.get("skill", "?")
    globs       = item.get("file_path_globs", [])
    events      = item.get("tool_events", [])
    desc        = item.get("description", "")
    utterances  = item.get("utterance_patterns", {})
    source_kind = item.get("source_kind", "trigger_block")
    has_utterances = bool(
        utterances.get("ko") or utterances.get("en")
    )

    issues = []

    # C1: 깨진 절대 경로 참조
    # glob 메타문자(* ? [)가 있으면 리터럴 경로가 아니라 패턴 — glob-expand 후
    # "매칭 0건일 때만" 경고한다. transient 패턴(/tmp/csr-*.md 등)은 현재 매칭이
    # 없어도 정상 트리거이므로 경고 제외 (CSR #969: C1 glob false-positive 수정).
    import glob as _glob
    for g in globs:
        if not g.startswith("/"):
            continue
        if any(ch in g for ch in "*?["):
            # 패턴: 디렉토리(부모)가 실재하고 transient(/tmp, /var/folders 등)면 정상
            parent = os.path.dirname(g.split("*")[0].rstrip("/")) or "/"
            is_transient = g.startswith("/tmp/") or "/T/" in g or g.startswith("/var/folders/")
            if not is_transient and not _glob.glob(g) and not Path(parent).exists():
                issues.append({"severity": "critical", "code": "C1",
                               "msg": f"깨진 glob (부모 경로 부재, 매칭 0): {g}"})
        elif not Path(g).exists():
            issues.append({"severity": "critical", "code": "C1",
                           "msg": f"깨진 참조: {g}"})

    # C2: Hard Gate 스킬이면서 source_kind=yaml_frontmatter — 자동 로드 불가
    if skill_name in hard_gate_ids_critical and source_kind == "yaml_frontmatter":
        gate = hard_gate_map.get(skill_name, {})
        tier = gate.get("tier", "?")
        issues.append({"severity": "critical", "code": "C2",
                       "msg": f"Hard Gate(Tier {tier}) 스킬이 yaml_frontmatter 전용 — 자동 로드 트리거 없음, 유명무실"})

    # H1-Y: yaml_frontmatter 스킬 — 수동 전용 (자동 로드 불가)
    if source_kind == "yaml_frontmatter":
        issues.append({"severity": "info", "code": "H1-Y",
                       "msg": "[YAML 수동 전용] trigger_conditions 없음 — /skill-creator로 추가 권장"})
    else:
        # 트리거 분류 (trigger_block 스킬만 해당)
        if len(globs) == 0 and len(events) == 0:
            if not has_utterances:
                issues.append({"severity": "high", "code": "H0",
                               "msg": "모든 트리거 없음 (유령 스킬) — 호출 방법이 없습니다"})
            else:
                issues.append({"severity": "info", "code": "H1-M",
                               "msg": "[수동 전용] utterance 기반 트리거만 존재 — 파일 기반 자동 로드 없음"})
        elif len(globs) == 0 and len(events) > 0:
            issues.append({"severity": "info", "code": "H1-E",
                           "msg": "[이벤트 전용] tool_events 기반 트리거만 존재 — 파일 경로 기반 자동 로드 없음"})

    # I1: description 비어있음 ("(hook)"은 valid placeholder — 제외)
    if not desc.strip() and desc != "(hook)":
        issues.append({"severity": "info", "code": "I1",
                       "msg": "description 비어있음 — 색인 품질 저하"})

    # OPT-1: trigger_block + file_path_globs>0 + description>100자 → "(hook)" 단축 권장
    # opt-out: SKILL.md YAML에 hook_no_opt: true 플래그 시 억제
    # CSR #969: utterance 보유 OR critical-tier(A/B/C) Hard Gate 는 제외 —
    #   이런 스킬의 description 은 invocation 라우팅 신호(파일 glob 자동 트리거가
    #   아니라 utterance/수동 호출 의존)라 "(hook)" 단축 시 discoverability 손상.
    #   (auto-loader 는 critical 미주입 → glob 자동 트리거도 불확실, #966 참조)
    skill_meta = item  # item이 곧 meta dict
    if (source_kind == "trigger_block"
            and len(globs) > 0
            and len(desc) > 100
            and desc != "(hook)"
            and not has_utterances
            and skill_name not in hard_gate_ids_critical
            and not skill_meta.get("hook_no_opt", False)):
        issues.append({"severity": "info", "code": "OPT-1",
                       "msg": f"[listing 최적화] hook 스킬이지만 description {len(desc)}자 — "
                              f"'(hook)' 단축 시 예산 절약. 억제: YAML에 hook_no_opt: true 추가"})

    results.append({
        "skill": skill_name,
        "source_kind": source_kind,
        "globs": len(globs),
        "events": len(events),
        "has_utterances": has_utterances,
        "issues": issues
    })

# C1-b: SSOT ↔ 설치 불일치 (스킬별이 아닌 전역 단계)
# hook 구현 게이트 제외 (CSR #969: C1-b hook-gate false-positive 수정).
# tool_events_bash_if 있음(=hook 강제) 또는 tier=D advisory면 SKILL.md file_path는
# 인벤토리 placeholder일 수 있음 — 미설치를 critical로 오탐하지 않는다.
installed_skill_ids = {item.get("skill") for item in skills}
for gate_id, gate in hard_gate_map.items():
    fp_raw = gate.get("file_path", "")
    fp = Path(os.path.expanduser(fp_raw)) if fp_raw else None
    is_hook_impl = bool(gate.get("tool_events_bash_if"))
    is_advisory = gate.get("tier") == "D"
    if fp and not fp.exists():
        if is_hook_impl or is_advisory:
            # hook/advisory 게이트 — file_path는 placeholder, INFO로 강등
            results.append({
                "skill": f"<SSOT:{gate_id}>", "source_kind": "ssot_only",
                "globs": 0, "events": 0, "has_utterances": False,
                "issues": [{"severity": "info", "code": "C1-b-hook",
                            "msg": f"SSOT file_path placeholder (hook/advisory 구현): {gate_id} → {fp_raw}"}]
            })
        else:
            # 진짜 critical: A/B/C tier + 비-hook 게이트가 미설치
            results.append({
                "skill": f"<SSOT:{gate_id}>", "source_kind": "ssot_only",
                "globs": 0, "events": 0, "has_utterances": False,
                "issues": [{"severity": "critical", "code": "C1-b",
                            "msg": f"SSOT 선언 Hard Gate 미설치: {gate_id} → {fp_raw}"}]
            })

# M1: 같은 glob 문자열을 2개 이상 스킬이 선언 (문자열 완전 일치만 — 경로 중첩은 보지 않는다)
owners = {}
for item in skills:
    for g in set(item.get("file_path_globs", [])):
        owners.setdefault(g, []).append(item.get("skill", "?"))
m1 = [{"severity": "medium", "code": "M1", "glob": g, "skills": sorted(s)}
      for g, s in sorted(owners.items()) if len(s) > 1]

print(json.dumps({"skills": results, "duplicate_globs": m1}, ensure_ascii=False, indent=2))
bad = bool(m1) or any(i["severity"] in ("critical", "high", "medium") for r in results for i in r["issues"])
sys.exit(1 if bad else 0)
