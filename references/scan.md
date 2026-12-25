# --scan 모드

설치된 전체 스킬의 트리거 커버리지를 진단한다.

## Phase 1 검출 범위

**검출 가능:**
- C1: 절대 경로 glob이 존재하지 않는 파일 참조
- C1-b: `hard-gates.json`에 선언된 Hard Gate의 file_path가 미설치 상태 (SSOT ↔ 설치 불일치)
- C2: Hard Gate(Tier A/B/C) 스킬이 `source_kind=yaml_frontmatter`로만 존재 — 자동 로드 트리거 없음
- H0: 모든 트리거 없음 (유령 스킬) — globs + events + utterances 모두 비어있음
- H1: file_path_globs=0, tool_events=0 — 파일 기반 자동 트리거 없음 (utterance 있는 경우)
- H1-Y: `source_kind=yaml_frontmatter` — YAML frontmatter만 있는 수동 전용 스킬 (INFO)
- M1: 동일 glob 문자열을 2개 이상 스킬이 선언 (문자열 완전 일치만 감지)
- I1: description 비어있음
- OPT-1: `trigger_block` + `file_path_globs>0` + `description>100자` — hook 스킬 description 단축 권장 (`"(hook)"` 최적화 후보)

**검출 불가 (Phase 2 예정):**
- fnmatch 기반 실제 경로 중첩 충돌 (예: `*.ts` vs `src/**/*.ts`)
- confidence 캐시 기반 신선도 검증
- source_type 외부 신뢰 검증 (사칭 감지)

> ⚠ M1 주의: 동일 문자열 완전 일치만 감지하며, fnmatch 경로 중첩 충돌은 감지하지 않습니다. "M1 없음 = 충돌 없음"이 아닙니다.

## 실행 단계

**1단계 — 스킬 인덱스 로드**

```bash
SKILL_INDEX="$HOME/.claude/da-tools/skill-index.json"   # CSR #1260: da-tools primary SSOT
[ -f "$SKILL_INDEX" ] || SKILL_INDEX="/tmp/skill-index.json"   # legacy /tmp fallback
FALLBACK_MODE=false

if [ ! -f "$SKILL_INDEX" ]; then
  echo "⚠ skill-index.json 없음 — skill-index.sh 재실행 시도..."
  if ! zsh ~/.claude/hooks/skill-index.sh 2>/dev/null; then
    echo "⚠ skill-index.sh 실패 — ~/.claude/skills/** 직접 스캔으로 fallback"
    FALLBACK_MODE=true
  fi
fi
```

fallback 모드(색인을 만들지 못했을 때만): `scan.py` 는 색인이 있어야 하므로 쓰지 않는다. `~/.claude/skills/*/SKILL.md` 를 직접 glob 으로 읽어 위 「Phase 1 검출 범위」 규칙으로 판정한다. 이 경우 보고서 상단에 `[인덱스 없음 — 직접 스캔]` 경고 표시.

**2단계 — 스킬 분류 + 체크리스트 실행**

```bash
python3 ~/.claude/skills/skill-advisor/scripts/scan.py
```

읽지 말고 실행한다. 출력 = `skills`(스킬별 이슈)와 `duplicate_globs`(M1) JSON, 종료 코드 0·1·2 = SKILL.md 「I/O 계약」.

**3단계 — M1 중복 glob 감지**

2단계 출력의 `duplicate_globs` 를 MEDIUM 경고로 옮긴다.

**4단계 — 결과 출력**

severity 순 (critical → high → medium → info):

```
## /skill-advisor --scan 결과 (2026-04-23)
⚠ M1 주의: 동일 문자열 완전 일치만 감지 (fnmatch 중첩 감지는 Phase 2)

### 스킬별 현황
| 스킬 | globs | events | 분류 | 이슈 |
|------|-------|--------|------|------|
| doc-coauthoring  | 8 | 10 | 정상 | — |
| skill-creator    | 7 | 12 | 정상 | — |
| skill-advisor    | 0 |  0 | 수동 전용 | ℹ H1-M |
...

### 이슈 목록
[CRITICAL] skill-name: C1 깨진 참조: /path/to/file
[HIGH]     skill-name: H0 유령 스킬 — 모든 트리거 없음
[HIGH]     skill-name: H1 file_path_globs 없음
[MEDIUM]   skill-a, skill-b: M1 동일 glob "**/SKILL.md" — 2개 스킬 선언
[INFO]     skill-name: I1 description 비어있음
```

## severity 정의

| 코드 | severity | 의미 | 자동 분류 예외 |
|------|----------|------|--------------|
| C1 | critical | 존재하지 않는 절대 경로 참조 | — |
| C1-b | critical | SSOT(hard-gates.json) 선언 Hard Gate가 파일 시스템에 미설치 | — |
| C2 | critical | Hard Gate(Tier A/B/C) 스킬이 source_kind=yaml_frontmatter 전용 — 자동 로드 트리거 없음 | — |
| H0 | high | 모든 트리거 없음 (유령 스킬) | — |
| H1-E | info | 이벤트 전용 (tool_events>0, globs=0) | 의도적 설계로 간주, H1-M과 동일 처리 |
| H1-M | info | 수동 전용 (utterance만 있고 globs=events=0) | skill-advisor 자신 포함 |
| H1-Y | info | YAML frontmatter 수동 전용 (source_kind=yaml_frontmatter) | 커뮤니티 스킬 기본값 — /skill-creator로 trigger_conditions 추가 권장 |
| M1 | medium | 동일 glob 문자열 중복 선언 | — |
| I1 | info | description 비어있음 | `"(hook)"` placeholder는 제외 |
| OPT-1 | info | hook 스킬(trigger_block+globs) description > 100자 — `"(hook)"` 단축 권장 | YAML `hook_no_opt: true` 시 억제 |
