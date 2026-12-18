# 7-1. IndustrialPlanner 설비 정의 위치·형식 조사 (2026-12-18)

코드 작성 전 조사 보고입니다. 이 문서에는 설비 데이터 자체를 복사하지 않고, 위치·형식·해석 규칙과 대표 사례만 기록합니다.

## 대상
- 저장소: github.com/hsyhhssyy/IndustrialPlanner (MIT)
- 조사 커밋: `46b0491749740b232f9bc352a1990c6135a6c1b1` (2026-12-12)
- 데이터 근거: 정의 파일 주석에 `AKEData 1.5.3`(40곳), `1.6.3`(2곳), `1.7.2`(5곳) 정정 기록. 1.7 신규 설비(명회로 계열 등)는 1.7 배치로 반영됨. changelog는 v1.7.1까지 존재.

## 1. 정의 파일 위치
| 내용 | 파일 | 형식 |
|---|---|---|
| 설비(크기·포트·전력·범위) | `src/registry/entity-definition.ts` (약 268KB, 정의 103개) | TypeScript 코드. `createEntityDefinition({...})` / `createEmptyEntityDefinition({...})` 호출 배열 |
| 레시피 | `src/registry/recipe-definition.ts` (`machineId` 416건) | TS 객체 리터럴: `id, durationSeconds, inputs[{itemId,amount}], outputs[...], machineId, recipeType` |
| 아이템 | `src/registry/item-definition.ts` | TS |
| 이름(영/중) | `src/shared/i18n/en-us/registry.ts`, `zh-cn/registry.ts` | `"registry.entity.<id>.name": "..."` 키-값. **한국어 없음** |
| 좌표·회전 규칙 | `src/shared/geometry/port.ts`, `src/domain/shared/grid.ts` | TS 함수 |
| 필드 의미 | `src/domain/registry/types/entity-definition.ts` | TS 인터페이스(주석 포함) |
| 물류 설비 id | `src/registry/logistics-definition-ids.ts` | 벨트/파이프 × 분류기·합류기·브릿지(connector)·준입구(admission) |

JSON 데이터 파일이 아니라 **TS 코드 안에 헬퍼 함수 호출과 `[0,1,2].map(x => createPort(..., 2-(x), 0, "N"))` 같은 식으로** 들어 있어 정규식 파싱은 취약합니다.

## 2. 필드 매핑 (→ machines 스키마)
| IndustrialPlanner | 우리 스키마 | 비고 |
|---|---|---|
| `id` (예: `furnance_1`) | `id` | 원 철자(furnance) 유지, names에 한국어 매핑 |
| `footprint {width,height}` | `size [w,h]` | 회전 0 기준 |
| `powerDemand`, `requiresPower` | `power` | `requiresPower=false`면 전력망 밖에서도 작동(전력망 안이면 소비) |
| `portGroups[].ports[] {localCellX, localCellY, edge}` + 그룹의 `isPipe`, `direction` | `ports [{side, offset, kind, dir}]` | 아래 3절 규칙으로 변환 |
| `ranges[] {id, localRect, coverage, placementRule}` | `area` | 명회로·전력 기둥·살수기 등 |
| `placementWhitelist`, tags `"武陵"` | `region` | 무릉 전용 설비 표시 |

## 3. 좌표·포트 해석 규칙 (코드로 확인됨)
- 화면 좌표: x 오른쪽 +, **y 아래쪽 +**. `NORTH` = (0,−1), `EAST` = (1,0), `SOUTH` = (0,1), `WEST` = (−1,0).
- 포트 = 설비 내부 칸 `(localCellX, localCellY)` + 그 칸이 바라보는 변 `edge`. 연결 상대 칸은 `칸 + delta(edge)`.
- 회전(시계 방향, 0/90/180/270): `90 → (h−1−y, x)`, `180 → (w−1−x, h−1−y)`, `270 → (y, w−1−x)`, 변은 N→E→S→W 순으로 회전.
- **포트 id 이름(`in_s_*`, `out_w_*` 등)은 좌표·변과 반대인 경우가 많습니다(과거 명명 잔재).** 반드시 좌표와 `edge`만 사용하고 이름은 무시해야 합니다.
- 기본 방향은 주석상 "AKEData 1.5.3 + transmuter_1 게임 실측으로 X=x, Y=depth−1−z 정정"입니다. 1.7 신규 설비의 포트는 실측 기록이 없어 **in_game 미확인**으로 둡니다.

## 4. 물류 규칙 근거
- 벨트 칸: 1칸 1슬롯, 운반 주기 2초 → **30개/분** (명세와 일치).
- 파이프 칸: 1초 주기, 2개 우선·1개 보조 → **120/분** (명세와 일치).
- 분류기/합류기/브릿지/준입구: 벨트·파이프 각각 `log_splitter / log_converger / log_connector / log_admission`, `pipe_*`. 세부 분배 규칙(라운드로빈, 우선순위 그룹 기본 5)은 포트의 `priorityGroup`, `roundRobinSeed`에 있음 — 2단계에서 상세 확인 필요.

## 5. 재희 님 확인 대상 설비 (초안 값)
| 명세 이름 | 후보 id | 영/중 이름 | 크기 | 전력 | 포트(회전 0, 좌표=(x,y) 변) |
|---|---|---|---|---|---|
| 정련로 | `furnance_1` | Refining Unit / 精炼炉 | 3×3 | 5 | 벨트 입력 3: y=0 행 전부, N / 벨트 출력 3: y=2 행 전부, S |
| 정련로(액체형) | `furnance_1_liquid` | 동일, 무릉 전용 | 3×3 | 5 | 위 + 파이프 입력 (0,1) W, 파이프 출력 (2,1) E |
| 반응기 | `mix_pool_1` | Reactor Crucible / 反应池 | 5×5 | 50 | 벨트 입력 (1,0)(3,0) N / 벨트 출력 (1,4)(3,4) S / 파이프 입력 (0,1)(0,3) W / 파이프 출력 (4,1),(4,3) E (각각 별도 그룹) |
| 반응기(확장) | `mix_pool_2` | Expanded Crucible / 扩容反应池 | 6×5 | 100 | 별도 확인 필요 |
| 천화로 | `xiranite_oven_1` **(대응 미확인)** | Forge of the Sky / 天有洪炉 | 5×5 | 50 | 벨트 입력 5: y=0, N / 벨트 출력 5: y=4, S / 파이프(액체) 입력 (0,2) W |
| 균형로 | `magic_balancer_1` | Forge of Equilibrium / 平衡炉 | 5×5 | 50 | 벨트 입력 5: y=0, N / 벨트 출력 5: y=4, S |
| 명회로 | `magic_spawner_1` | Forge of Luminance / 明晦炉 | 5×5 | 0 (전력 불필요) | 파이프(息壤气 전용) 입력 (2,0) N. **영역: localRect x=9, y=0, 5×5** (동쪽, 설비와 4칸 간격), coverage=intersects, 중첩 규칙 `disjoint-or-equal`(그룹 stacked-environment-transformation), 영역 위 허용 구조물: 벨트·파이프 |
| 명회로(분영) | `magic_spawner_2` | Bipolar Forge of Luminance / 分影明晦炉 | 5×5 | 0 | 영역 2개(동쪽·남쪽), 기체 소모·위상 공유 |
| 전력 기둥 | `power_diffuser_1` | Electric Pylon / 供电桩 | 2×2 | 0(빈 정의 기본값) | 공급 범위 localRect (−5,−5) 12×12 = 설비 중심 기준 각 방향 5칸 |
| 열에너지 뱅크 | `power_sta_1` | Thermal Bank / 热能池 | 2×2 | — | 벨트 입력 1 |

## 6. 애매한 점 (추측하지 않고 "미확인"으로 둘 것)
1. **천화로 ↔ `xiranite_oven_1`(天有洪炉)** 대응 여부. 한국어 공식 명칭 자료가 저장소에 없습니다.
2. `mix_pool_1` 출력 포트에 `acceptRule: none`이 붙어 있습니다(출력 전용 의미로 추정되나 미확인).
3. 명회로 영역의 "명/회/형 판정", "층 수"는 entity 정의에 없고 레시피 채널(`east`, 수동 위상)과 시뮬레이터 쪽 코드에 있습니다. 5×5 완전 중첩 규칙은 `disjoint-or-equal`(겹치지 않거나 완전히 같아야 함)로 표현되어 명세와 부합합니다.
4. 빈 정의(`createEmptyEntityDefinition`: 전력 기둥, 채굴기 등)는 포트가 레시피 쪽에서 주입되므로 별도 확인이 필요합니다.
5. 1.7 신규 설비의 포트 기본 방향은 게임 실측 기록이 없습니다.

## 7. 가져오기 스크립트 방식 제안
- **권장**: clone한 IndustrialPlanner 안에서 Node + `tsx`(devDependency에 이미 있음)로 `ENTITY_DEFINITIONS`를 import해 JSON으로 덤프 → Python `tools/import_industrialplanner.py`가 그 JSON을 `data/machines.json` 초안으로 변환(출처 `{name, ref: commit, date}` 기록, `verified.in_game=false`).
  - 장점: `.map()`·헬퍼 함수·상수 참조를 실제로 평가하므로 정확. 단점: Node와 `npm ci`가 필요(개인 PC·Claude Code에서만 실행, 스킬 런타임에는 불필요).
- 대안: Python 정규식 파싱 — 의존성 없음, 그러나 `.map()` 식 평가가 필요해 취약. 권장하지 않습니다.
- 라이선스: 코드 MIT, 데이터는 게임 추출. 비공개 저장소에서 개인용으로만 `data/machines.json`을 커밋하고, 공개 시에는 스크립트만 남깁니다.
