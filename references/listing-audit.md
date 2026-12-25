# --listing-audit 모드

> **목차**: 배경 지식 (바이너리 검증) · 실행 단계 · --listing-audit --apply (OPT-1 후보 자동 수정) · --listing-audit --json

`skillListingMaxDescChars`·`skillListingBudgetFraction` 설정 상태와 실제 스킬 description 분포를 진단하여 "N skill descriptions shortened" 문제를 사전 탐지하고 최적화 후보를 제안한다.

## 배경 지식 (바이너리 검증)

Claude Code의 스킬 목록 예산 공식 (v2.1.142 바이너리에서 확인 — 이후 버전에서는 재확인하지 않았다. 수치를 근거로 쓰기 전에 현재 버전에서 다시 확인):
```
char_budget = (contextTokens ?? 200_000) × 4 × skillListingBudgetFraction
```
- 기본값: `skillListingMaxDescChars=1536`, `skillListingBudgetFraction=0.01`
- `"N descriptions shortened"`: description이 `skillListingMaxDescChars`를 초과 시 발생
- `"N descriptions dropped"`: 총 description 합이 `char_budget`을 초과 시 발생 (더 심각)

**hook 스킬 description 규약** (`"(hook)"` 패턴):
- `trigger_block` + `file_path_globs > 0` 스킬은 파일 경로 기반으로 자동 트리거
- 이런 스킬의 description은 시스템 목록에 불필요 → `"(hook)"` (6자) 사용 권장
- 단, `utterance_patterns` 가 있거나 Tier A/B/C Hard Gate 인 스킬은 제외 — 그 description 은 호출 라우팅 신호다(`--scan` OPT-1 과 같은 규칙, CSR #969)
- **주의**: `description: ""` (빈 문자열)은 사용 금지 — Claude Code가 SKILL.md body 첫 줄을 description으로 fallback하여 `<!--trigger_conditions` 노출 버그 발생

## 실행 단계

**1·2단계 — 설정과 스킬 색인 측정**

```bash
python3 ~/.claude/skills/skill-advisor/scripts/listing_audit.py
```

읽지 말고 실행한다. 출력 = 설정·분포·OPT-1 후보 JSON.

**3단계 — 결과 출력**

```
▶ /skill-advisor --listing-audit  (skillListing 예산 진단)

## skillListing 예산 진단 결과

### 현재 설정
| 항목 | 현재값 | 기본값 | 권장 범위 | 상태 |
|------|--------|--------|-----------|------|
| skillListingMaxDescChars | 2000 | 1536 | 1536~2000 | ✅ |
| skillListingBudgetFraction | 0.05 | 0.01 | 0.03~0.05 | ✅ |
| char_budget | 40,000자 | — | — | — |

### description 분포
| 항목 | 값 |
|------|-----|
| 전체 스킬 수 | 68개 |
| 전체 description 합계 | 16,137자 |
| 예산 사용률 | 40% (16,137 / 40,000자) |
| shortened 예상 | 0개 (max_desc_chars=2000 기준) |
| dropped 예상 | 없음 (예산 충분) |

### OPT-1 최적화 후보 (hook 스킬 description 단축 권장)
| 스킬 | description 길이 | 절약 가능 |
|------|----------------|---------|
| (없음) | — | — |

✅ 현재 설정 최적 상태 — 조치 불필요

---
💡 적용하려면: /skill-advisor --listing-audit --apply
```

**4단계 — settings 권장값 제안 출력**

```
### settings.json 권장값 (참고용 — 적용은 /update-config 사용)
{
  "skillListingMaxDescChars": 2000,   // 현재: 2000 ✅ (변경 불필요)
  "skillListingBudgetFraction": 0.05  // 현재: 0.05 ✅ (변경 불필요)
}
```

> settings.json 직접 수정은 `/update-config` 스킬을 사용한다. skill-advisor는 제안만 출력.

## --listing-audit --apply (OPT-1 후보 자동 수정)

1. `zsh ~/.claude/hooks/skill-index.sh` 로 색인을 새로 만든 뒤, 옵션 없이 `python3 ~/.claude/skills/skill-advisor/scripts/listing_audit.py` 를 돌려 `opt1_candidates` 를 표로 보인다(스킬 · 지금 글자 수 → 6자). 후보가 없으면 "최적화 대상 없음" 을 출력하고 끝낸다.
2. 쓰기 허락: 사용자가 `--yes` 를 줬거나, 「계속하시겠습니까? (y/N)」 를 묻고 **멈춘 뒤** `y` 답을 받았을 때만 있다. 그 밖에는 쓰지 않고 끝낸다.
3. 허락이 있을 때만 1번 출력의 `plan` 값과 `--yes` 로 쓴다(`--yes` 가 없으면 스크립트가 거부한다):

```bash
python3 ~/.claude/skills/skill-advisor/scripts/listing_audit.py --apply <plan> --yes
```

종료 0 = 모두 바꿈 · 1 = `skipped` 에 적힌 스킬은 못 바꿈(이유를 그대로 보고) · 3 = 허락 표시가 없거나 그 사이 후보나 파일이 바뀌어 아무것도 쓰지 않음(1번부터 다시).

**쓰기 방식**: 파일마다 쓰기 직전에 내용을 다시 대조하고 임시 파일 → 교체(atomic rename). 여러 파일을 한꺼번에 되돌리지는 않는다 — 중간에 멈추면 앞에서 바꾼 파일은 바뀐 채 남는다.

## --listing-audit --json

JSON 형식 출력:

```json
{
  "settings": {"skillListingMaxDescChars": 2000, "skillListingBudgetFraction": 0.05, "char_budget": 40000.0},
  "stats": {"total_skills": 68, "total_desc_chars": 16137, "budget_used_pct": 40.3, "shortened_count": 0},
  "opt1_candidates": [{"skill": "<이름>", "desc_chars": 150, "path": "<SKILL.md 경로>"}],
  "plan": "<--apply 에 넘길 확인값>"
}
```
