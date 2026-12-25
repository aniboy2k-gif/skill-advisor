---
name: skill-advisor
description: "설치된 스킬 진단·추천 도구. 스킬 커버리지·트리거 점검(--scan), 이번 세션에 로드됐어야 할 스킬·Hard Gate 누락 확인(--session-review), 업스트림 업데이트 확인·적용(--update), 스킬 목록 description 예산 진단(--listing-audit)이 필요할 때 사용. 스킬 점검·세션 리뷰·Hard Gate 확인 요청 시."
hook_no_opt: true   # CSR #2486 P8-H6: utterance-routed skill; OPT-1 must not shorten this description
argument-hint: '[--scan] | --scan --json | --enrich <skill-name> | --session-review [--confirm | --json | --jsonl <path>] | --update [<skill>] [--apply [--worktree <wt>]] [--yes] [--dry-run] [--json] [--keep-backup] [--no-listing-audit(절차 지시)] | --update --set-baseline <skill> [--hash sha256:…] [--ref <commit>] | --listing-audit [--apply [--yes]] [--json]'
---

<!--trigger_conditions
schema_version: "0.1"
utterance_patterns:
  ko: ["스킬 점검", "스킬 진단", "스킬 활용법", "스킬 커버리지", "스킬 분석", "스킬 상태", "설치된 스킬", "스킬 추천", "어떤 스킬", "스킬 리뷰", "스킬 확인", "스킬 현황", "작업 후 스킬", "세션 리뷰", "로드되지 않은 스킬", "Hard Gate 누락", "Hard Gate 확인", "게이트 점검", "세션 회고", "스킬 게이트"]
  en: ["skill check", "skill coverage", "skill audit", "skill usage", "skill advisor", "installed skills", "skill recommendation", "skill review", "session review", "missed skill", "post-work skill check", "hard gate", "hard gate missed", "hard gate check", "gate compliance", "session retrospective"]
file_path_globs:
  - "**/skill-advisor/scripts/**"
tool_events: []
risk_level: "low"
pinned: false
conflicts_with: []
-->

# /skill-advisor

> 설치된 스킬 커버리지 진단 + 활용법 안내 도구. **read-only 원칙** — SKILL.md를 직접 수정하지 않는다. 선언된 예외 = 이미 동작 중인 쓰기 모드 2개: `--update --apply`(`scripts/channels/github_raw.py` `apply()` 가 업스트림 내용으로 대상 SKILL.md 를 원자적 교체)와 `--listing-audit --apply`(OPT-1 후보의 description 을 `"(hook)"` 으로 교체) — 둘 다 계획 출력 + `y/N` 확인(`scripts/update.py` `prompt_confirm`) 뒤에만 쓴다(`--yes` = 확인 생략, CI 전용). 원칙 자체의 재정의는 CSR #825 에서 기각됨(REJECT C). skill-advisor 자신의 SKILL.md 는 어느 모드로도 고치지 않는다(아래 「--update 모드」).

---

## ARGUMENTS 없이 호출된 경우

ARGUMENTS가 비어 있으면 아래 메시지를 출력한 후 **기본 동작(--scan)을 실행**한다.

```
/skill-advisor  [--scan] | --scan --json | --enrich <skill-name> | --session-review [--confirm | --json | --jsonl <path>] | --update [<skill>] [--apply] [--yes] [--json]

Options:
  (없음 / --scan)                    설치된 전체 스킬 커버리지 진단 (기본)
  --scan --json                      JSON 형식으로 진단 결과 출력 (CI/자동화용)
  --enrich <skill-name>              특정 스킬 심층 분석 + SkillPatchProposal JSON 출력
  --session-review                   작업 후 편집 파일 기반 관련 스킬 후보 추천
  --session-review --confirm         JSONL 세션 직접 선택 (⚠ 대화형 터미널 전용)
  --session-review --json            JSON 형식으로 session-review 결과 출력
  --session-review --jsonl <path>    특정 JSONL 파일 분석 (절대 우선순위 — Track1 자동 detection skip)
  --session-scan                     alias for --session-review (CSR #829 #2, 2026-05-24)
  --update [<skill>]                 업스트림 URL 기반 업데이트 체크 (전체 또는 지정 스킬)
  --update --apply [<skill>]         업데이트 실제 적용 (trigger_conditions 자동 보존)
  --update --apply --yes             자동 진행 모드 (y/N 확인 생략, CI 전용)
  --update --json                    JSON 출력 (CI/자동화용)
  --update --keep-backup             apply 후 .bak 파일 보존
  --update --refresh-sources         skill-sources.json 재생성 안내
  --update --apply --worktree <wt>   쓰기 대상 = 운영 저장소의 연결 작업 트리 (운영 트리 쓰기는 거부)
  --update --set-baseline <skill>    기준 판 기록 (--hash 없으면 해시만 출력, 쓰지 않음)
  --update --no-listing-audit        apply 후 자동 listing-audit 실행 억제 (이 절차에 대한 지시 — update.py 옵션 아님)
  --listing-audit                    skillListing 예산 진단 (shortened 예측 + hook 최적화 후보)
  --listing-audit --apply            hook 스킬 description "(hook)"으로 원자적 수정
  --listing-audit --apply --yes      y/N 확인 생략
  --listing-audit --json             JSON 형식으로 진단 결과 출력
```

---

## 모드 진입 헤더 (각 모드 실행 전 출력)

ARGUMENTS가 있으면 해당 모드에 맞는 헤더를 한 줄 출력한 뒤 실행한다:

| ARGUMENTS | 헤더 출력 |
|-----------|---------|
| 없음 / `--scan` | `▶ /skill-advisor --scan  (전체 스킬 커버리지 진단)` |
| `--scan --json` | `▶ /skill-advisor --scan --json  (JSON 출력)` |
| `--enrich <name>` | `▶ /skill-advisor --enrich <name>  (심층 분석 + SkillPatchProposal)` |
| `--session-review` | `▶ /skill-advisor --session-review  (편집 파일 기반 스킬 후보 추천)` |
| `--session-review --confirm` | `▶ /skill-advisor --session-review --confirm  (세션 선택 후 분석)` |
| `--session-review --json` | `▶ /skill-advisor --session-review --json  (JSON 출력)` |
| `--session-review --jsonl <path>` | `▶ /skill-advisor --session-review --jsonl <path>  (지정 세션 분석)` |
| `--update [<skill>]` | `▶ /skill-advisor --update  (업스트림 업데이트 체크 및 적용)` |
| `--update --apply` | `▶ /skill-advisor --update --apply  (업데이트 적용 — y/N 확인, 완료 후 listing-audit --apply 자동 실행)` |
| `--update --apply --yes` | `▶ /skill-advisor --update --apply --yes  (자동 진행 모드, 완료 후 listing-audit --apply 자동 실행)` |
| `--listing-audit` | `▶ /skill-advisor --listing-audit  (skillListing 예산 진단)` |
| `--listing-audit --apply` | `▶ /skill-advisor --listing-audit --apply  (hook 스킬 description 최적화 — y/N 확인)` |

---

## 사용법

```
/skill-advisor              → 전체 스킬 현황 보고 (--scan 기본)
/skill-advisor --scan       → 커버리지 진단 (severity 분류)
/skill-advisor --scan --json → JSON 형식으로 출력
/skill-advisor --enrich [스킬명]  → 특정 스킬 분석 + SkillPatchProposal dry-run 출력
/skill-advisor --session-review   → 작업 후 편집 파일 기반 관련 스킬 후보 추천
```

## 역할 경계

| 역할 | 스킬 | 설명 |
|------|------|------|
| 생성·편집 | skill-creator | SKILL.md 신규 작성·수정 |
| 일괄 생성 | skill-factory | 템플릿 기반 스킬 생성 |
| 목록·CRUD | manage-skills | 스킬 설치·삭제·관리 |
| **진단·안내** | **skill-advisor** | **커버리지 분석 + 활용법 제안 (read-only)** |

## I/O 계약

| 항목 | 정의 |
|------|------|
| stdin | 없음 |
| stdout | 텍스트 보고서 (--json 시 JSON) |
| stderr | 실행 오류 메시지 |
| exit 0 | 성공 (이슈 없음) |
| exit 1 | 이슈/경고 발견 (CRITICAL·HIGH·MEDIUM 포함) |
| exit 2 | 실행 실패 (파일 접근 오류, 파싱 오류 등) |

---

## --scan 모드

설치된 전체 스킬의 트리거 커버리지를 진단한다. 먼저 [references/scan.md](references/scan.md) 를 끝까지 읽는다(검출 범위 · 색인이 없을 때 · 출력 형식 · severity 표). 판정은 스크립트가 한다 — 실행만 하고 소스는 읽지 않는다:

```bash
python3 ~/.claude/skills/skill-advisor/scripts/scan.py
```

종료 1 은 이슈를 찾았다는 뜻이지 고장이 아니다(2 = 색인을 읽지 못함). `--scan --json` 은 이 출력을 그대로 보인다. 아니면 severity 순(critical → high → medium → info) 보고서로 옮긴다.

---

## --listing-audit 모드

스킬 목록 description 예산과 단축 후보를 진단한다. 먼저 [references/listing-audit.md](references/listing-audit.md) 를 끝까지 읽는다(예산 공식 · 출력 형식 · `--apply` 확인 절차). 측정은 스크립트가 한다 — 실행만 하고 소스는 읽지 않는다:

```bash
python3 ~/.claude/skills/skill-advisor/scripts/listing_audit.py
```

`--apply` 는 후보를 보이고 `y` 답을 받았거나 `--yes` 가 있을 때만 쓴다.

---

## --enrich 모드

스킬 하나를 분석해 트리거 개선 제안을 SkillPatchProposal JSON 으로 낸다. 단계·출처별 웹 검색 허용 범위·JSON 형식 = [references/enrich.md](references/enrich.md) — 시작 전에 끝까지 읽는다. SKILL.md 를 직접 고치지 않는다.

---

## --session-review 모드

작업 완료 후 현재 Claude Code 세션의 활동을 분석하여 스킬 활용 현황을 진단한다.
Hard Gate 준수 여부(추정), 파일 편집 기반 스킬 후보, 도움이 됐을 스킬을 함께 보고한다.

```
/skill-advisor --session-review                      → 즉시 실행 (기본)
/skill-advisor --session-review --confirm            → JSONL 세션 선택 후 실행
/skill-advisor --session-review --max-edits 500      → 파일 변경 이벤트 최대 500개 분석
/skill-advisor --session-review --json               → JSON 출력 (Layer 1 원시 데이터)
/skill-advisor --session-review --jsonl [경로]       → 특정 JSONL 파일 분석
```

**핵심 원칙**: 확정 진단 금지 — 추정 기반 후보 탐지만 허용.
로드 이력은 대조하지 않는다 — 로드 로그 `~/.claude/da-tools/skill-load.jsonl` 은 `skill-auto-loader.sh` 가 이미 기록하지만 `session-review.py` 가 아직 읽지 않는다(아래 「Phase 1.5 의존성」).

### 두 트랙 동작

| | Track 1 | Track 2 |
|---|---|---|
| 조건 | `session-retrospective` 스킬 설치 + session_id 획득 가능 (hook stdin JSON 1순위 / env var fallback) | 자동 fallback |
| JSONL 소스 | `get-session.sh` (세션 ID 기반, 정확) | cwd 해시 기반 탐색 |
| 분석 내용 | **동일** | **동일** |
| 출력 | `[Track 1: session-retrospective]` | `[Track 2: built-in]` |

Track 1은 session-retrospective 설치 후 session_id 획득 가능한 세션에서 자동 활성화된다. session_id 는 hook stdin `.session_id` 가 1순위이고, `session-review.py` 가 읽는 환경변수는 `CLAUDE_CODE_SESSION_ID` 다. 옛 이름 `CLAUDE_SESSION_ID` 는 deprecated — 새로 쓰지 않는다.

### 실행 방법

Bash 툴로 아래를 실행한다:

```bash
python3 ~/.claude/skills/skill-advisor/scripts/session-review.py
```

`--confirm` 플래그가 있으면 분석 전 JSONL 후보 목록을 표시하고 사용자 선택을 받는다.

### Layer 2: Claude 해석 지시

`session-review.py`가 출력한 JSON을 받아 다음 섹션을 생성한다:

**섹션 3 — 트리거되었어야 할 스킬:**
- `hard_gate_candidates` 중 `detected=false`이고 `triggered_by`가 비어 있지 않은 항목
- Hard Gate(★) 기준 조건 감지됨 → 실행 미확인 상태를 표로 표시
- "이번 작업 상황": `edited_files` + `slash_commands_found` + `triggered_by`로 맥락 생성

```
⚠ Hard Gate (CLAUDE.md 기준, 트리거 감지됨 — 실행 미확인 [ESTIMATED])

| 스킬 | 트리거 조건 | 이번 작업 상황 | 결과 |
|------|-----------|--------------|------|
| verification-before-completion | ★ 완료 선언 전 필수 | SKILL.md 편집, /plan 실행 | 미확인 |
```

**섹션 4 — 도움이 됐을 스킬:**
- `skill_candidates` (file-glob 매칭 기반)
- `hard_gate_candidates` 중 `triggered_by` 있는 항목
- `signal_recommendations` (에러 신호 기반)

> ⚠ `hard_gate_candidates`는 JSONL 슬래시 커맨드 탐지 + 파일 신호 기반 추정 `[ESTIMATED]`.
> 로드 로그(`skill-load.jsonl`)와 대조하지 않으므로 신뢰도가 제한적이다.

### Known Limitations

- "이번 작업 상황" 컬럼은 Claude LLM 해석 — JSONL 데이터 품질에 의존
- Hard Gate 탐지는 JSONL user 텍스트 슬래시 커맨드 + 편집 파일 신호 기반 `[ESTIMATED]`
- Track 2: 프로젝트 경로 이동 시 JSONL 매칭 실패 가능
- CLAUDE.md 파싱은 특정 마크다운 형식(한글 ★ 게이트 표)에만 작동 — 다른 형식 사용자는 커스텀 게이트 누락 가능
- `--jsonl` 경로는 `~/.claude/projects/` 또는 `/tmp` 하위만 허용 (보안 제한)

### Phase 1.5 의존성

`skill-auto-loader.sh` 는 이미 로드 이벤트를 `~/.claude/da-tools/skill-load.jsonl` 에 기록한다(그 hook 의 `skill_load_jsonl` 변수 — 2026-11-01 확인, 파일 존재).
`--session-review` 는 이 로그를 아직 읽지 않는다 — "로드 이력 직접 대조"를 하려면 `scripts/session-review.py` 에 읽기 코드를 더하고, 같은 변경에서 이 SKILL.md 에 로그 형식을 적는다.

---

## Phase 2 진입 조건 (`--scan`/`--enrich` 제안 자동 적용)

`--scan`/`--enrich` 의 제안(proposal)을 SKILL.md 에 자동 적용하는 모드는 아직 없다(미구현). 아래 체크리스트가 모두 완료되면 Phase 2 진입. ★ 이것은 이미 동작하는 `--update --apply`·`--listing-audit --apply` 와 별개다 — 그 두 모드는 머리말 「쓰기 모드 2개」 규칙(계획 출력 + `y/N` 확인)대로 지금 쓴다:

- [ ] flock 기반 SKILL.md 파일 잠금 프로토콜 구현
- [ ] SKILL.md frontmatter에 `who_last_modified` 메타데이터 추가
- [ ] skill-creator에 `--apply-proposal [JSON파일]` 서브커맨드 구현
- [ ] 최소 테스트 케이스 각 proposal_type별 1개 이상 (`pytest ~/.claude/skills/skill-advisor/tests/`)
- [ ] 사용자 명시 승인 (ai-role-assignment-core.md §1 HIL 수락 기준)

---

## 실패 모드

| 상황 | 처리 | exit code |
|------|------|-----------|
| skill-index.json 없음 + skill-index.sh 성공 | 계속 진행 | 0 또는 1 |
| skill-index.json 없음 + skill-index.sh 실패 | 직접 스캔 fallback + 경고 | 1 |
| SKILL.md 읽기 실패 | 해당 스킬 skip + `[읽기 실패]` | 1 |
| 웹 검색 실패 | 로컬 분석만 + `[웹 검색 실패]` 표시 | 1 |
| JSON 파싱 오류 | 오류 메시지 stderr + 즉시 종료 | 2 |
| 파일 접근 권한 오류 | 오류 메시지 stderr + 즉시 종료 | 2 |

---

---

## --update 모드

> `--scan/--enrich/--session-review`는 **read-only 진단 도구** — SKILL.md 수정 절대 금지.
> `--update --apply`는 **업데이트 도구** — 사용자 확인 후 upstream 내용 적용 허용.
> skill-advisor 자신의 SKILL.md 업데이트는 자기 참조 방지를 위해 항상 금지.

### 채널별 동작 매트릭스

| 채널 (`upstream_type`) | check (기본) | apply |
|----------------------|-------------|-------|
| `github_raw` / `anthropic_official` / `microsoft` / `community` | 정규화 해시 비교 + 기준 판 비교 | 거부 규칙 통과 시 backup→apply→atomic rename + 기준 판 갱신 |
| `npm` | npm outdated + npm audit | v1.0: 명령어 출력만 (직접 설치 안 함) |
| `pip` | pip list --outdated + 메이저 버전 상승 경고(`major_bump`) | v1.0: 명령어 출력만 (직접 설치 안 함) |
| `local_custom` | 체크 없음 (항상 local-custom) | 해당 없음 |

**기준 판(baseline)·거부 규칙** — 「상류가 바뀜」과 「로컬에서 고침」을 `skill-sources.json` 의 스킬별 `baseline` 으로 가른다. 판정표·거부 규칙 8개·`--worktree`·`--set-baseline`·패치 세트 스킬 처리·한계 = [`references/update-baseline.md`](references/update-baseline.md) — `--update` 결과를 해석하거나 `--apply`·`--set-baseline` 을 쓰기 전에 연다.

- 일상 적용 경로 = 운영 저장소의 연결 작업 트리에서 `update.py <skill> --apply --worktree <wt>` → 커밋 + PR → 병합 → 운영 트리 `git pull --ff-only`. 운영 트리·서브모듈·패치 세트 스킬에는 쓰지 않는다.
  - 그 스킬에 기준 판이 **없으면** 위 명령은 (f) 로 거부된다(종료 2). 상류와의 차이를 검토한 뒤 같은 명령에 `--force-overwrite` 를 더한다(경고 줄 · .bak 보존). 채택하지 않기로 했으면 대신 `--set-baseline <skill> --hash <upstream_norm_hash>` 로 「검토함」을 기록한다(그 뒤 점검은 `up-to-date (local-modified)`).
- `--apply` 를 스킬 이름 없이, 또는 skill-sources.json 에 없는 이름으로 부르면 전 스킬이 대상이 된다 — 정확한 이름을 쓴다.

### 실행 단계

```bash
SKILL_DIR="<skill-advisor scripts 경로>"

# 1. check (기본)
python3 "$SKILL_DIR/update.py" [<skill>] [--json]

# 2. apply (github_raw 채널만 자동 적용; npm/pip는 명령어 출력)
python3 "$SKILL_DIR/update.py" [<skill>] --apply [--yes] [--keep-backup]
```

**실행 전 계획 출력**: `--apply` 전 채널별 동작·부작용 등급을 항상 표로 출력한 후 `y/N` 확인. `--yes` 플래그 시 확인 생략 (CI 모드).

### Post-apply 자동 listing-audit (기본 활성)

`--apply` 완료 후 github_raw 채널에서 1개 이상 적용됐으면 **자동으로 `--listing-audit --apply`를 실행**한다.

**이유**: 업스트림 업데이트는 로컬에서 `"(hook)"`으로 최적화한 description을 원래 값으로 복구할 수 있다. 자동 실행으로 OPT-1 후보를 즉시 재적용한다.

```bash
# --apply 완료 후 적용 수 확인
APPLIED_COUNT=$(결과에서 "→ 적용됨" 라인 수)
NO_LISTING_AUDIT_FLAG=false  # --no-listing-audit 플래그 여부

if [ "$APPLIED_COUNT" -ge 1 ] && [ "$NO_LISTING_AUDIT_FLAG" = "false" ]; then
  echo ""
  echo "━━━ 자동 실행: --listing-audit --apply ━━━"
  # --listing-audit --apply 모드 실행 — references/listing-audit.md 절차 1번(색인 새로 만들기)부터 (OPT-1 후보가 없으면 "최적화 대상 없음" 출력 후 종료)
fi
```

**억제**: `--no-listing-audit` 명시 시 자동 실행 건너뜀 — 이 절차(SKILL.md)에 대한 지시이며 `update.py` 옵션이 아니다(`update.py` 에 넘기면 인자 오류).

### exit code contract

| 코드 | 의미 |
|------|------|
| 0 | 성공 (최신 상태) |
| 1 | 업데이트 가능 항목 또는 `baseline-unconfirmed` 있음 |
| 2 | 실행 실패 (fetch 오류 등) · apply 거부 · `--worktree` 전제 불충족 · `--set-baseline` 거부 |
| 3 | apply 실패, rollback 완료 |
| 4 | apply 실패 + rollback 실패 (데이터 손실 위험 — .bak 경로 출력) |

### local_overrides 보존 (github_raw 채널)

1. 로컬 SKILL.md에서 `<!--trigger_conditions...-->` 블록 추출
2. upstream 내용으로 교체 (atomic rename)
3. trigger_conditions 블록을 YAML frontmatter 직후 재삽입

**npm 채널 주의**: node_modules 내 SKILL.md에 trigger_conditions가 있으면 `--apply` 차단.
`skill-creator`로 trigger_conditions를 기본 SKILL.md로 이전 후 재실행 필요.

### SSOT

`~/.claude/skill-sources.json` — 65개+ 스킬의 upstream URL·채널·상태 정보.
`scripts/update.py` 오케스트레이터, `scripts/channels/{github_raw,npm,pip}.py` 채널별 핸들러.

### Known Limitations (v1.0)

- npm/pip --apply: 명령어 출력만 (직접 실행 없음) → v2.0에서 지원 예정
- trigger_conditions 블록만 건드린 상류 변경은 보이지 않는다 — 기준 판 비교의 한계 전부 = [`references/update-baseline.md`](references/update-baseline.md) §8
- trigger_conditions SKILL.md 분리: skill-index.sh 리팩터링 후 v2.0에서 지원
- 동시 실행: `skill-sources.json` 쓰기는 `skill-sources.json.lock` 의 `fcntl` 잠금 안에서 바뀐 스킬 키만 병합한다 — 권고형 잠금이라 update.py 끼리만 조정하고 다른 쓰기 주체는 막지 않는다 (CSR #2415 r4 M2)

---

설계 결정과 변경 이력(이 스킬을 고칠 때만) = [references/design.md](references/design.md). SKILL.md 를 고치면 그 문서의 「F (축소) — DA chain Tier 분리」 기준으로 검증 단계를 정한다.
