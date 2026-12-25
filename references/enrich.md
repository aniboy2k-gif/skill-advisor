# --enrich 모드

특정 스킬을 분석하여 트리거 개선 제안을 SkillPatchProposal JSON으로 출력한다.

## 실행 단계

**1단계 — 스킬 조회**

`--enrich [스킬명]`: 인덱스에서 skill_path 조회.
중복이면 목록 출력 + 선택 요청. absolute skill_path로 직접 지정 가능.

**2단계 — SKILL.md 완독**

인덱스에서 skill_path 획득 후 Read 툴로 전체 읽기.

**3단계 — source_type 판단**

```python
def get_source_type(skill_path: str, skill_meta: dict) -> str:
    # 1순위: frontmatter source 필드
    if skill_meta.get("source") == "anthropic":
        return "official"
    # 2순위: 경로 휴리스틱 (fallback)
    if "anthropics/skills" in skill_path:
        return "official"
    elif ".claude/skills" in skill_path or "claude-forge/skills" in skill_path:
        return "local"
    return "third_party"
```

> ⚠ Phase 1 한계: source_type 판별은 경로 패턴 기반이며, official 사칭을 감지하지 못합니다.

| source_type | 웹 검색 | 설명 |
|-------------|---------|------|
| official | 허용 | anthropics/skills GitHub README 검색 |
| local | 불허 | 로컬 SKILL.md 분석만 |
| third_party | 불허 | 분석 제외 (신뢰성 불명) |

**4단계 — 웹 검색 (official 한정)**

```
WebSearch: "anthropics/skills {스킬명} github trigger conditions"
WebSearch: "anthropics/skills {스킬명} site:github.com"
```

**5단계 — 개선 제안 생성 + confidence 산출**

confidence 기준:
- `high`: official README에서 직접 인용한 패턴
- `medium`: 웹 검색 결과 추론 / 로컬 SKILL.md 내용 기반
- `low`: 파일 구조·경로명에서 추론

Phase 1: 캐시 없이 매번 검색. fetched_at은 현재 실행 시각으로 채움.

**6단계 — SkillPatchProposal JSON 출력**

```json
[
  {
    "schema_version": "1.0",
    "skill": "doc-coauthoring",
    "target_field": "file_path_globs",
    "proposal_type": "add_glob",
    "value": "**/*.mdx",
    "current_value": ["**/*.md", "**/*-spec.md"],
    "source": "official_readme",
    "source_url": "https://github.com/anthropics/skills/...",
    "fetched_at": "2026-04-23T10:00:00+0900",
    "confidence": "high",
    "reason": "GitHub README에서 MDX 파일 처리 명시"
  }
]
```

**Phase 1 지원 proposal_type (4개):**
- `add_glob`: file_path_globs에 패턴 추가
- `update_description`: description 텍스트 개선
- `fix_path`: 깨진 경로 수정
- `update_utterance`: utterance_patterns ko/en 업데이트

**Phase 2 예정 (3개):** `remove_glob`, `add_event`, `update_risk_level`

미지원 제안 표시: `"status": "unsupported_in_phase1"`

**스키마 버전 정책 (v1.0):**
- 마이너 변경(1.x → 1.y): 하위 호환 (신규 필드 optional)
- 메이저 변경(1.x → 2.x): breaking — skill-creator --apply-proposal 업데이트 필요

> **승인 게이트**: SkillPatchProposal 출력 후 사용자에게 "이 제안을 skill-creator를 통해 적용할까요?"를 묻는다. 직접 SKILL.md를 수정하지 않는다.
