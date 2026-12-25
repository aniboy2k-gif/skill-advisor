# skill-advisor 설계 결정 기록

> **목차**: 핵심 결정 · Phase 1 Blocker (해결 완료) · SkillPatchProposal 스키마 v1.0 · 설계 결정 기록 · CSR #829 변경 (2026-05-24, P1 채택 — 6 보강 실증 완료) · CSR #825 G3' 축소 변경 (2026-05-24, DA chain Tier 1 N → 옵션 B 채택) · 변경 이력 (CHANGELOG)

DA chain 세션 로그: /tmp/da-chain-1776898517 (설계 검증), /tmp/da-chain-1776899602 (명칭 검증)

## 핵심 결정

| 결정 | 내용 | 근거 |
|------|------|------|
| 명칭 | /skill-advisor | 기능 전달력 최우선. /skill-health 탈락(건강 혼동), /skill-guide 탈락(수동 느낌) |
| Phase 1 범위 | --scan + --enrich dry-run | read-only 원칙. --apply는 Blocker 3개 해결 후 |
| SKILL.md 쓰기 권한 | skill-creator 단독 | Split-Brain 방지 |
| 자기 참조 | H1 경고 제외 | 의도적 수동 호출 전용 도구 |

## Phase 1 Blocker (해결 완료)

1. confidence 산출 기준: official README→high, 추론→medium, 로컬→low, 90일+→강등
2. SkillPatchProposal 스키마: schema_version, target_field, current_value, proposal_type 열거형 포함
3. Phase 2 진입 조건: SKILL.md 내 체크리스트 형태로 명시

## SkillPatchProposal 스키마 v1.0

```json
{
  "schema_version": "1.0",
  "skill": "string",
  "target_field": "file_path_globs | tool_events | description | utterance_patterns",
  "proposal_type": "add_glob | update_description | fix_path | update_utterance (Phase 1) | remove_glob | add_event | update_risk_level (Phase 2)",
  "value": "추가/변경할 값",
  "current_value": "현재 값 (롤백 기준)",
  "source": "official_readme | web_search | local_analysis",
  "source_url": "string (optional)",
  "fetched_at": "ISO8601",
  "confidence": "high | medium | low",
  "reason": "근거 설명"
}
```

---

## 설계 결정 기록

- **명칭**: `/skill-advisor` — DA 2회 Finalized (2026-04-23)
- **read-only 원칙**: `--scan`/`--enrich`/`--session-review` 는 SKILL.md 직접 수정 불가 — 그 제안의 자동 적용은 Phase 2 체크리스트 완료 후. `--update --apply`·`--listing-audit --apply` 는 확인 후 쓰는 별도 모드(머리말·「--update 모드」)
- **수동 전용 분류**: file_path_globs=[] + tool_events=[] + utterance_patterns 있음 → H1-M(info). 세 필드 모두 비어있으면 H0(high).
- **이벤트 전용 분류**: file_path_globs=[] + tool_events>0 → H1-E(info). 의도적 설계로 간주, H1 경고 제외.
- **skill-index.json fallback**: 파일 없거나 재생성 실패 시 직접 스캔으로 진행
- **Phase 1 M1 한계**: 동일 문자열 완전 일치만 감지. fnmatch 중첩 감지는 Phase 2.
- **exit code**: 기존 도구 관례 준수 (0=성공, 1=이슈/경고, 2=실행 실패)
- **OCP 허용**: file_path_globs=[] — 수동 호출 전용 도구
- **OPT-1 opt-out 방식**: whitelist 대신 opt-out(hook_no_opt: true) 채택 — 새 hook 스킬 추가 시 자동 감지, 예외만 명시 (ChatGPT DA H-1 반영, 2026-05)
- **"(hook)" placeholder 규약**: trigger_block + file_path_globs>0 스킬에 적용(utterance 보유·Tier A/B/C Hard Gate 는 제외 — CSR #969). `""` 사용 금지 (body fallback 버그). hook_no_opt: true로 억제 가능 (2026-05 세션 검증)
- **--listing-audit 범위**: settings.json 읽기(진단) + SKILL.md 수정(--apply). settings.json 수정은 제안만 — 적용은 /update-config 위임 (DA H-1 SRP 반영)
- **char_budget 공식**: 200K × 4 × fraction = 문자 예산 (바이너리 v2.1.142 검증, 2026-05 — 이후 버전 미재확인)
- **post-apply 자동 listing-audit**: `--update --apply` 완료 후 github_raw 1개+ 적용 시 `--listing-audit --apply` 자동 실행 (기본 ON). 억제: `--no-listing-audit` 플래그. 이유: 업스트림 업데이트가 로컬 "(hook)" 최적화를 덮어쓸 수 있음 (2026-05 실증)

---

## CSR #829 변경 (2026-05-24, P1 채택 — 6 보강 실증 완료)

본 SKILL.md + scripts/session-review.py 첫 사용자 실증 (session 33cb50b0) 발견 6 문제 보강. CSR #784·#808·#809·#827·#828 G-13 carry-forward에서 발견.

### 적용 변경
1. **`--session-scan` alias 추가** (#2): 사용자 typo 보호 — `--session-review` 동일 효과. argparse `dest="session_scan_alias"`. SKILL.md 사용법 섹션 명시.
2. **`--jsonl <path>` 절대 우선순위 보장** (#3): Track1 자동 detection skip 명시. stderr `[INFO] --jsonl 명시 사용` 가시성 로그.
3. **Phase 1.5 가속** (#1): `~/.claude/hooks/skill-auto-loader.sh` 로드 로그 추가 → `~/.claude/da-tools/skill-load.jsonl` JSONL (3-SID schema 포함, CSR #831 통합).
4. **UserPromptSubmit hook keyword detection** (#4): `~/.claude/hooks/skill-keyword-injector.sh` 신설 — csr-task utterance miss 회피 (paddo.dev Controllability Problem). Issue #38 opencode-skills 답습.
5. **wrapper command 트리거** (#5): `~/.claude/hooks/guide-board-detector.sh` 신설 (PreToolUse:Bash) + `hard-gates.json` `tool_events_bash_if` schema 확장. Bash:matches 정규식 미지원 발견 → Plan #11 정정 (Permission rule syntax 와일드카드).
6. **operator skip 자동 audit** (#6): `~/.claude/hooks/plan-skip-audit.sh` 신설 — plan 면제 키워드 + transcript edit count cross-check → `~/.claude/da-tools/plan-skip.jsonl` event `plan_skip_invalid|justified`.

### 인터넷 학습 근거
- [paddo.dev Controllability Problem](https://paddo.dev/blog/claude-skills-controllability-problem/) — utterance/wrapper miss 회피 근거
- [Issue #38 opencode-skills](https://github.com/malhashemi/opencode-skills/issues/38) — UserPromptSubmit hook 강제 evaluation 패턴
- [Anthropic Hooks reference](https://code.claude.com/docs/en/hooks) — `if: Bash(...)` Permission rule syntax 와일드카드 (Plan #11 정정 근거)

### cross-ref
- CSR #830: #4·#5·#6 직접 연계
- CSR #831: #1 skill-load.jsonl 3-SID schema 통합 (Anthropic Issue #26964 대응)

---

## CSR #825 G3' 축소 변경 (2026-05-24, DA chain Tier 1 N → 옵션 B 채택)

본 SKILL.md 및 `scripts/session-review.py` 의 G 통합 6 변경 중 3 변경만 채택 (A·E·F 축소). DA chain Tier 1 (4-AI 순차) 결과 N + 옵션 B (Layer 4 폐기) 적용.

### A — Detection 4 status + schema_version: 2

`build_hard_gate_candidates()` 출력 `detected` 필드를 4 string status 로 분리:

| Status | 정의 | 기존 (v1) |
|--------|------|----------|
| `"executed"` | slash_command_found 매칭 (실행 evidence) | `true` |
| `"triggered"` | triggered_by 비어있지 않음 (조건 매칭, 실행 미확인) | `false` (false negative) |
| `"artifact_confirmed"` | gate-artifacts/.done 마커 확인 | `"artifact"` |
| `"miss"` | 모든 조건 미매칭 | `false` |

**Backward compat**: `legacy_detected` 필드 보존 (60일 deprecation, drop 2026-07-23). `schema_version: 2` 필드 신규.

**핵심 회피**: CSR #823 본 세션 csr-task false negative 사례 (triggered_by 있는데 detected=false) — CSR #825 C-A1 해소.

### E — unified_skill_view + thresholds.json 외부화

`build_unified_skill_view()` 신규 함수 — Hard Gate + slash_command + file-glob + signal 통합 view.

**Ordering rule**:
1. Hard Gate (Tier A → B → C → D → ?)
2. slash_command (Hard Gate 미포함)
3. file-glob (skill_candidates)
4. signal_recommendations

**Top-N cap**: 기본 10 (CW-HIGH-2 visual complexity 회피).

**Thresholds 외부화**: `~/.claude/skill-advisor/thresholds.json` — signal_thresholds (large_change / refactor / tdd / da_chain) + default_mode: conservative.

User override: `--threshold-config <path>` flag.

### F (축소) — DA chain Tier 분리 + Composition reference

본 SKILL.md 변경 시 DA chain Tier 분리:

| 분류 | 기준 | DA chain Tier |
|------|------|:-------------:|
| **major** | frontmatter 변경 / ★ Hard Gate line 추가/삭제/수정 / tool 목록 변경 / trigger pattern 변경 | **Tier 1** (4-AI 순차) 의무 |
| **minor** | 본문 prose only / typo / formatting / CHANGELOG entry 추가 | **Tier 3 skip** (Claude 단독) |

**Semantic prose evasion warning** (DS-HIGH-3 carry-forward): 본문 prose 가 implicit trigger pattern 추가 시 minor 분류 위험 — reviewer 수동 격상 (Tier 2+) 권장.

**Composition reference (frontmatter metadata)**: CLAUDE.md anchor 회피 (CW-MED-3) — Composition 규칙 reference 는 SKILL.md frontmatter 또는 별도 metadata 박제. CLAUDE.md 직접 anchor 사용 금지.

### REJECT 4건 (삭제됨)

DA chain 결과 본 변경에서 제외된 항목:

| 안 | REJECT 이유 | 별건 carry-forward |
|----|-----------|-------------------|
| **B Phase 1.5 load log** | r2 ChatGPT — hook side effect catastrophic risk (skill-auto-loader.sh 변경) | `--analyze-recent-jsonl` subcommand 별건 (read-only post-hoc) |
| **C read-only redefine** | r2 ChatGPT — semantic drift, 기존 사용자 mental model 침해 | 본 원칙 유지 (트리거 immutable 의미) |
| **D Tool path validation** | r2 ChatGPT — scope creep (god-object risk) | `~/.claude/scripts/validate-skill-tools.sh` 별도 도구 |
| **Layer 4 skill-creator hard-block** | **r4 DeepSeek CRIT-1·2 — frontmatter flag self-referential guard violation** ("guard inside the guarded system") | External integrity store (별건 CSR — signed manifest 또는 OS permission 보호) |

**보호 mechanism (CSR #823 답습 procedural enforcement)**:
- Layer 1: 사용자 명시 검토 (Tier S, CSR #716 옵션 D) — 본 CSR #825 진행 시 적용
- Layer 2: DA chain Tier 1 통과 (현재 적용 완료)
- Layer 3: 본 변경 후 첫 `--session-review` self-application 사용자 검토 — 변경 후 의무

**삭제 (DA chain 결과)**: self-reference guard frontmatter flag · 4-layer hard enforcement · skill-creator hard-block · `skill_name == "skill-advisor"` 하드코드.

### 회귀 fixture (`tests/`)

- `fixture-A-detection-3-status.json` — 4 status 검증
- `fixture-E-unified-view.json` — ordering + top-10 cap
- `fixture-F-tier-classification.json` — major/minor 명시 기준

자동 검증: `bash tests/g-integrated-test.sh` (13/13 PASS Green)

## 변경 이력 (CHANGELOG)

| 일자 | 변경 |
|------|------|
| **2026-05-24** | **CSR #825 G3' 축소 — DA chain Tier 1 Conditional Y (옵션 B 채택)**. detection 4 status (executed/triggered/artifact_confirmed/miss) + schema_version: 2 + legacy_detected 60일 deprecation (drop 2026-07-23). unified_skill_view 신규 (ordering + top-10 cap). thresholds.json 외부화 (signal_thresholds + conservative mode). major/minor Tier 분리 명시 기준. **REJECT 4건**: B Phase 1.5 load log (hook side effect) / C read-only redefine (semantic drift) / D tool path validation (scope creep) / **Layer 4 skill-creator hard-block (DeepSeek r4 self-referential guard violation)**. **삭제**: self-reference guard frontmatter flag · 4-layer hard enforcement. 보호 mechanism = CSR #823 답습 procedural (사용자 검토 + DA chain + first self-application 검토). 신규 도구: `tests/g-integrated-test.sh` (13/13 PASS Green). 별건 carry-forward 6건 (External integrity store / DS-HIGH-1·2·3 / `--analyze-recent-jsonl` / `validate-skill-tools.sh`). claude_learn 3 글 박제 (self-referential guard violation / Monotonic MODIFY meta-pattern / Procedural vs Hard enforcement). DA session: `/tmp/da-chain-csr825-1779578551/` |
