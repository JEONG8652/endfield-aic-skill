# IndustrialPlanner 청사진 출력 (2단계 1·2)

IP 커밋 `46b04917` 기준. IP의 "파일에서 청사진 가져오기"가 읽는 `BlueprintDocument` JSON(schemaVersion 7)을 만듭니다.

## 형식 요약 (IP `src/domain/document/blueprint-document.ts`, `world-document.ts`)
| 필드 | 내용 | 우리 값 |
| --- | --- | --- |
| `schemaVersion` | 7 | 7 |
| `baseId` | 거점 id | 무릉 `wuling_protocol_core`, 4번 협곡 `valley4_protocol_core` (`--base`로 변경) |
| `initialGridPoint` | 놓을 때 기준점 | `{x:0, y:0}` |
| `entities{id → {definitionId, position, rotation, config, tags}}` | 설비·물류 | 아래 |
| `entityOrder` | 엔티티 순서 | 넣은 순서 |
| `slotLinks`, `regions` | 창고 연결, 영역 표시 | 빈 배열 |

- `position`은 회전한 뒤 차지하는 사각형의 왼쪽 위, `rotation`은 시계 방향 0/90/180/270입니다. 우리 layout.json과 같은 규칙이라 그대로 옮깁니다.
- 레시피는 `config.channelRecipes.default = <IP 레시피 id>`입니다(`data/ip_map.json`). 반응기(`mix_pool_1/2`)는 채널 이름이 `ch1`…이라 `channelRecipes.ch1`에 넣고, 출력 포트마다 내보낼 품목을 `portGroups[g].ports[p].acceptRule`로 정합니다(정하지 않으면 아무것도 나가지 않음).
- 벨트·파이프는 칸마다 1×1 엔티티입니다. 회전 0일 때:
  - 직선(`belt_straight_1x1`): 서쪽에서 들어와 동쪽으로 나감
  - 시계 방향 꺾임(`belt_turn_cw_1x1`): 동쪽 면으로 들어와(서쪽으로 진행) 북쪽으로 나감
  - 반시계 방향 꺾임(`belt_turn_ccw_1x1`): 북쪽 면으로 들어와(남쪽으로 진행) 동쪽으로 나감
  - 파이프도 같습니다(`pipe_*`).
- 브릿지 칸에는 브릿지(`log_connector` / `pipe_connector`)만 둡니다.
- 줄의 첫 칸·끝 칸 방향은 연결된 포트 면에서 정합니다. 외부 공급/반출 줄은 끝이 비어 있으므로, IP에서 창고 반입·반출구를 직접 이어야 합니다.

## 대응표 `data/ip_map.json` (`tools/import_ip_map.py`가 생성)
- 품목 이름 244개: 1단계 IP 대조의 대응표 209개(`docs/xcheck_ip_recipes.md`, endfield-calc 대조로 확인됨) + 1.7 농업·식재료 35개(IP 영문 이름으로 하나씩 확인).
- 레시피 338 / 346개를 IP 레시피 id에 대응시켰습니다(설비·품목·수량·시간이 같은 것).

## 원본 md와 다른 점 (확인 요청)
| # | 내용 | 처리 |
| --- | --- | --- |
| X-1 | IP(46b04917)에 **기체 캔 4종**(맑은/탁한 기체 휘동, 기체 형동, 기체 형식양) 충진·분해 레시피 8개가 없음 | 레시피 없이 설비만 내보내고 알림. IP에서 직접 지정 필요 |
| X-2 | **기체 반응로**: 원본은 한 레시피의 확률 출력(맑은 50% / 탁한 50%), IP는 맑은·탁한 두 레시피로 나눔 | 청사진에는 맑은 쪽 레시피를 넣고 알림 |
| X-3 | **내산성 양수기 II**가 IP에 없음 | 크기·포트가 같은 양수기(`water_pump_1`)로 내보내고 알림 |

## 시험용 공급원·소각기 (`--test-fixtures`)
외부 공급 줄 시작 칸 앞에 IP 치트 설비 `cheat_infinite_solid/liquid/gas`(공급 품목 고정, 분당 공급량 = 줄의 `rate`)를 두고, 외부 반출 줄 끝 칸 뒤에는 같은 설비를 소각기로 둡니다. IP 시뮬레이션으로 흐름을 확인하는 용도이며, 게임용 배치에는 넣지 않습니다. 재배기에는 씨앗 50개를 미리 넣어(`storageSlotGroups[0]`) 씨앗 순환이 시작되게 합니다.

## IP 왕복 검사 (`tools/ip_roundtrip.py`)
layout → 청사진(시험용 설비 포함) → IP 시뮬레이션(240초, 뒤 절반 평균) → 우리 검증기와 비교합니다.
- 검사 항목: IP가 파일을 읽는지, IP 위상 진단 0건, 전력 수요가 같은지, 줄마다 유량 차이 0.5 PPM 이하인지.
- IP 코드는 저장소에 복사하지 않습니다. `tools/ip/ip_check.ts`를 IP clone에 잠시 넣어 실행하고 지웁니다.
- 결과(2026-12-18):

| 예시 | 내용 | 결과 |
| --- | --- | --- |
| `examples/canyon_demo_ok.json` | 분류기·정련로 2대·합류기·부품 가공기, 벨트 19칸 | 줄 7개 모두 일치, 전력 30 = 30 |
| `examples/muleung_demo_ok.json` | 90° 회전한 정련로(액체), 파이프 2줄(꺾임 포함), 벨트 브릿지 교차, 오염수 처리기 | 줄 4개 모두 일치, 전력 55 = 55 |

- 벨트 한 칸을 일부러 거꾸로 돌리면 모든 줄 유량이 0이 되어 검사가 실패하는 것도 확인했습니다.
- `EF_IP_REPO=<IP clone> python -m pytest`로 테스트에 포함됩니다(없으면 건너뜀).

## 참고: IP 자체 자동 배치기
IP에는 `src/blueprint-planner/`(EDA)라는 자체 자동 배치기가 있습니다. 명세대로 우리 `layout.py`는 따로 만들며, IP 배치기 코드는 쓰지 않습니다.
