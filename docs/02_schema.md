# 2. 데이터 스키마 (v1, 2026-12-18)

명세 §2 초안을 원본 md 구조에 맞춰 확정한 안입니다. 형식은 **JSON**입니다(명세 §4: 스킬 환경에서 외부 패키지 없이 읽기 위함). 이름은 원본 한국어 표기를 그대로 키로 씁니다. 내부 영문 id 대응은 `names.json`(후속)에서 관리합니다.

## data/recipes.json  ← `tools/convert_md.py`가 생성
```
{ "meta": {schema_version, game_version, generated_by, source, source_sha256},
  "recipes": [ Record, ... ] }   # 원본 표의 데이터 행 1개 = Record 1개
```
공통 필드
| 필드 | 뜻 |
| --- | --- |
| id | `설비:입력+입력>출력+출력` (원본 이름 그대로, 중복 시 `#n`) |
| kind | `extract` 채취 / `logistics` 물류 / `craft` 가공 / `env_conversion` 명·회·형 변환 / `special` 기타(열에너지 뱅크·기체 분산기·명회로·분화 명회로·정수 노드) |
| section, region, machine | 원본 섹션·해금 지역·생산 시설명 |
| source_line | 원본 md 줄 번호 |
| raw | 원본 셀 원문(머리글 → 문자열). 해석값을 다시 대조하는 근거 |
| tier, power, notes | 원본 값 |

`craft`/`extract`
| 필드 | 뜻 |
| --- | --- |
| inputs | `[{item, qty}]` 회당 소모. 순서는 원본 `A & B` 순서 그대로 |
| outputs | `[{item, qty, prob?}]` 회당 생산. `prob`는 확률 출력(기댓값 = qty × prob) |
| time_s | 1회 시간(초) |
| env | `stable` / `acid` / `null` (비고의 "…환경 내에서만") |
| node | (extract) 채취 지점 이름 |
| rules | 비고에서 **명시적 문장만** 구조화: `env_effects`(안정 환경 분리 필터 ×0.5), `reversible`, `upkeep [{item, ppm}]`(전환기 상시 소모), `fuel_power`(배터리 발전량), `machine_limit`(천화로 16대), `slots {capacity, used?}` |

역방향 레코드(전환기, 자동 생성): 원본 행이 아니라 `raw`가 없고 `derived: {from, rule: "reverse"}`가 붙습니다. `source_line`은 원래 행 번호입니다.

`logistics`: `time_s, per_cycle, ppm, medium (belt|pipe)` + notes 원문.
`env_conversion`/`special`: 수치가 문장으로 된 행이라 `inputs_raw/outputs_raw/notes` 원문 보존. 규칙(중첩 확률표, n = 영역 내 벨트 칸 ÷ 5 등)은 `reference/rules.md`와 코드 상수로 옮깁니다(후속).

## data/regions.json  ← `tools/convert_md.py`가 생성
```
{ "regions": { "무릉": {"extraction_ppm": {"식양 기체": {"ppm": 340, "machine": "기체 수집기", "notes": "...", "source_line": 21}, ...}},
               "4번 협곡": {...} } }
```
표에 없는 자원 = 0. 단, `unlimited` 목록의 액체류(양수기 채취 대상)는 **상한 없음**(2026-12-18 확인)으로 검사하지 않습니다.

## data/machines.json (`tools/import_industrialplanner.py`로 생성)
IP의 `ENTITY_DEFINITIONS`를 `npx tsx`로 덤프해 옮깁니다. 비공개 저장소에서 개인용으로만 씁니다(IP MIT 라이선스, 명세 §5).

설비 항목 필드
- `id`: IP 설비 id
- `name_ko`: 원본 md 설비 이름 목록(지역 변형 1:N)
- `name_en`, `name_zh`
- `w`, `h`, `power`
- `ports[]`: `{pos:[x,y], face:N|E|S|W, dir:input|output, lane:belt|pipe, group}`
- `ranges[]`: `{id, kind:power|gas|env|irrigation, rects:[{x,y,w,h}], coverage, overlap?}`
- `variant_of`, `variant`: IP 포트 변형(액체/기체 포트판)
- `region_tags`: `武陵` = 무릉 전용
- `verified`: `{in_game, date}`

명세 초안에서 바꾼 점
- `area`: `{side, size, mode}` 대신 `ranges[].rects`(회전 0 기준, 설비 원점 상대 좌표)로 둡니다.
  - IP 기준 명회로 영역은 설비에 붙어 있지 않고 4칸 떨어져 있어서(`x=9`), 방향만으로는 위치를 나타낼 수 없습니다.
  - `mode`(명/회)는 배치(layout) 쪽 속성으로 옮겼습니다.
- `ports[].pos + face`: 명세의 `side + offset`보다 회전 계산이 단순합니다.
- `names.json`은 따로 두지 않았습니다. `name_ko`, `name_en`, `name_zh`를 설비 항목에 함께 둡니다.

대응 결과와 §6 게임 확인 표는 `docs/machines_report.md`에 있습니다.

## layout.json
`skill/endfield-factory/reference/layout.md` 참고. 명세 §2에서 추가한 필드는 다음과 같습니다.
- 명회로 `mode`
- 기체 분산기 `gas`
- 열에너지 뱅크 `item`
- 컨트롤 포트 `rate`
- 벨트 `from`/`to: "external"` + `rate`
- `power.base` / `power.extra`

## data/logistics.json (후속)
벨트 30/분, 파이프 120/분, 분류기·합류기 2/3갈래 시간, 컨트롤 포트(6~120, 6 단위), 브릿지 — `recipes.json`의 `logistics` 레코드에서 생성.
