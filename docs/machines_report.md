# IndustrialPlanner 설비 가져오기 보고 (import_industrialplanner.py)

IP 커밋: `46b04917` / 설비 69개 (치트·농지·울타리·시험용 제외)

## 원본 md 설비 ↔ IP 대응

| 원본 md 설비 | IP id | 크기 | IP 전력 | md 전력 | 포트(입/출) | 범위 |
| --- | --- | --- | --- | --- | --- | --- |
| 고체-기체 전환기 | `transmuter_2_gastrans` | 5×5 | 50 | 50 | 3/2 | - |
| 고체-기체 전환기 | `transmuter_2_solidtrans` | 5×5 | 50 | 50 | 3/2 | - |
| 균형로 | `magic_balancer_1` | 5×5 | 50 | 50 | 5/5 | - |
| 기체 반응로 | `gas_reactor_1` | 5×5 | 50 | 50 | 2/2 | - |
| 기체 분산기 | `vaporizer_1` | 3×3 | 0 | - | 1/0 | gas {'x': -5, 'y': -5, 'w': 13, 'h': 13} |
| 기체 수집기 | `gas_pump_1` | 3×3 | 0 | 0 | 0/1 | - |
| 내산성 양수기 II | `water_pump_acid_2` | 3×3 | 20 | 20 | 0/1 | - |
| 명 환경(명회로) | (대응 없음) | - | - | 0 | - | - |
| 명회로 | `magic_spawner_1` | 5×5 | 0 | - | 1/0 | env {'x': 9, 'y': 0, 'w': 5, 'h': 5} |
| 물류 브릿지 | `log_connector` | 1×1 | 0 | - | 4/4 | - |
| 반응기 | `mix_pool_1` | 5×5 | 50 | 50 | 4/4 | - |
| 부품 가공기 | `cmpt_mc_1` | 3×3 | 20 | 20 | 3/3 | - |
| 부품 가공기(무릉) | `cmpt_mc_1` | 3×3 | 20 | 20 | 3/3 | - |
| 분류기 | `log_splitter` | 1×1 | 0 | - | 1/3 | - |
| 분쇄기 | `grinder_1` | 3×3 | 5 | 5 | 3/3 | - |
| 분쇄기(무릉) | `grinder_1` | 3×3 | 5 | 5 | 3/3 | - |
| 분해기 | `dismantler_1` | 6×4 | 20 | 20 | 6/7 | - |
| 분화 명회로 | `magic_spawner_2` | 5×5 | 0 | - | 1/0 | env {'x': 9, 'y': 0, 'w': 5, 'h': 5}, env {'x': 0, 'y': 9, 'w': 5, 'h': 5} |
| 성형기 | `shaper_1` | 3×3 | 10 | 10 | 3/3 | - |
| 성형기(무릉) | `shaper_1` | 3×3 | 10 | 10 | 3/3 | - |
| 성형기(무릉) | `shaper_1_gas` | 3×3 | 10 | 10 | 4/3 | - |
| 수력 채굴기 | `miner_4` | 3×3 | 0 | 0 | 0/0 | - |
| 씨앗추출기 | `seedcol_1` | 5×5 | 10 | 10 | 5/5 | - |
| 아이템 컨트롤 포트 | `log_admission` | 1×1 | 0 | - | 1/1 | - |
| 액체-기체 전환기 | `transmuter_1_gastrans` | 5×5 | 50 | 50 | 3/2 | - |
| 액체-기체 전환기 | `transmuter_1_liquidtrans` | 5×5 | 50 | 50 | 3/2 | - |
| 양수기 | `water_pump_1` | 3×3 | 10 | 10 | 0/1 | - |
| 연마기 | `thickener_1` | 6×4 | 50 | 50 | 6/6 | - |
| 열에너지 뱅크 | `power_sta_1` | 2×2 | 0 | - | 2/0 | - |
| 오염수 처리기 | `liquid_cleaner_1` | 3×3 | 50 | 50 | 1/0 | - |
| 장비 부품 합성기(4번 협곡) | `winder_1` | 6×4 | 10 | 10 | 6/6 | - |
| 장비 부품 합성기(무릉) | `winder_1` | 6×4 | 10 | 10 | 6/6 | - |
| 재배기(기본) | `planter_1` | 5×5 | 20 | 20 | 5/5 | - |
| 재배기(액체) | `planter_1_liquid` | 5×5 | 20 | 20 | 6/5 | - |
| 전동 채굴기 | `miner_2` | 3×3 | 5 | 5 | 0/0 | - |
| 전동 채굴기 II | `miner_3` | 3×3 | 10 | 10 | 0/0 | - |
| 전력 기둥 | `power_diffuser_1` | 2×2 | 0 | - | 0/0 | power {'x': -5, 'y': -5, 'w': 12, 'h': 12} |
| 정련로 | `furnance_1` | 3×3 | 5 | 5 | 3/3 | - |
| 정련로(액체) | `furnance_1_liquid` | 3×3 | 5 | 5 | 4/4 | - |
| 정수 노드 | `water_purifier_node_1` | 27×3 | 0 | - | 3/1 | - |
| 정제기 | `liquid_purifier_1` | 5×5 | 50 | 50 | 2/2 | - |
| 정제기 | `liquid_purifier_1_gas` | 5×5 | 50 | 50 | 6/2 | - |
| 천화로 | `xiranite_oven_1` | 5×5 | 50 | 50 | 6/5 | - |
| 충진기(기본) | `filling_pd_mc_1` | 6×4 | 20 | 20 | 6/6 | - |
| 충진기(기체) | `filling_pd_mc_1_liquid` | 6×4 | 20 | 20 | 7/6 | - |
| 충진기(액체) | `filling_pd_mc_1_liquid` | 6×4 | 20 | 20 | 7/6 | - |
| 컨베이어 벨트 | `belt_straight_1x1` | 1×1 | 0 | - | 1/1 | - |
| 파이프 | `pipe_straight_1x1` | 1×1 | 0 | - | 1/1 | - |
| 파이프 물류 브릿지 | `pipe_connector` | 1×1 | 0 | - | 4/4 | - |
| 파이프 분류기 | `pipe_splitter` | 1×1 | 0 | - | 1/3 | - |
| 파이프 컨트롤 포트 | `pipe_admission` | 1×1 | 0 | - | 1/1 | - |
| 파이프 합류기 | `pipe_converger` | 1×1 | 0 | - | 3/1 | - |
| 포장기(4번 협곡) | `tools_asm_mc_1` | 6×4 | 20 | 20 | 6/6 | - |
| 포장기(무릉) | `tools_asm_mc_1` | 6×4 | 20 | 20 | 6/6 | - |
| 합류기 | `log_converger` | 1×1 | 0 | - | 3/1 | - |
| 형 영역(명·회 혼합 중첩) | (대응 없음) | - | - | 0 | - | - |
| 확장 반응기 | `mix_pool_2` | 6×5 | 100 | 100 | 6/6 | - |
| 회 환경(명회로) | (대응 없음) | - | - | 0 | - | - |
| 휴대용 오리지늄 채굴기 | (대응 없음) | - | - | 0 | - | - |

## 전력 차이(원본 md ↔ IP)

- 없음

## 원본 md에 없는 IP 설비(이름 대응 없음)

`belt_turn_cw_1x1`, `belt_turn_ccw_1x1`, `pipe_turn_cw_1x1`, `pipe_turn_ccw_1x1`, `udpipe_loader_1`, `udpipe_unloader_1`, `udpipe_loader_2`, `udpipe_unloader_2`, `liquid_storager_1`, `gas_storager_1`, `dumper_1`, `squirter_1`, `wonder_supply_port_1`

창고·코어 7종(`sp_hub_1` 프로토콜 코어, `sp_sub_hub_1` 서브 코어, `storager_1` 프로토콜 저장함, `loader_1` 창고 입력 포트, `unloader_1` 창고 출력 포트, `log_hongs_bus` 창고 입출력 라인 기초 장치, `log_hongs_bus_source` 창고 입출력 핵심 장치)은 재희 님이 알려 준 정식 명칭을 붙였습니다(2026-12-18).

## 명세 §6 게임 확인 요청(크기·포트·범위)

| 설비 | IP 크기 | 포트(회전 0, [x,y] 면 방향 종류) | 범위 | 게임 확인 |
| --- | --- | --- | --- | --- |
| 정련로 (`furnance_1`) | 3×3 | 입 [2, 0] N belt<br>입 [1, 0] N belt<br>입 [0, 0] N belt<br>출 [2, 2] S belt<br>출 [1, 2] S belt<br>출 [0, 2] S belt | - | 2026-12-18 |
| 정련로(액체) (`furnance_1_liquid`) | 3×3 | 입 [2, 0] N belt<br>입 [1, 0] N belt<br>입 [0, 0] N belt<br>입 [0, 1] W pipe<br>출 [2, 1] E pipe<br>출 [2, 2] S belt<br>출 [1, 2] S belt<br>출 [0, 2] S belt | - | 2026-12-18 |
| 반응기 (`mix_pool_1`) | 5×5 | 출 [3, 4] S belt<br>출 [1, 4] S belt<br>입 [3, 0] N belt<br>입 [1, 0] N belt<br>출 [4, 3] E pipe<br>출 [4, 1] E pipe<br>입 [0, 3] W pipe<br>입 [0, 1] W pipe | - | 2026-12-18 |
| 천화로 (`xiranite_oven_1`) | 5×5 | 입 [4, 0] N belt<br>입 [3, 0] N belt<br>입 [2, 0] N belt<br>입 [1, 0] N belt<br>입 [0, 0] N belt<br>입 [0, 2] W pipe<br>출 [4, 4] S belt<br>출 [3, 4] S belt<br>출 [2, 4] S belt<br>출 [1, 4] S belt<br>출 [0, 4] S belt | - | 2026-12-18 |
| 명회로 (`magic_spawner_1`) | 5×5 | 입 [2, 0] N pipe | env x=9 y=0 5×5 | 2026-12-18 |
| 분화 명회로 (`magic_spawner_2`) | 5×5 | 입 [2, 0] N pipe | env x=9 y=0 5×5<br>env x=0 y=9 5×5 | 2026-12-18 |
| 균형로 (`magic_balancer_1`) | 5×5 | 입 [0, 0] N belt<br>입 [1, 0] N belt<br>입 [2, 0] N belt<br>입 [3, 0] N belt<br>입 [4, 0] N belt<br>출 [0, 4] S belt<br>출 [1, 4] S belt<br>출 [2, 4] S belt<br>출 [3, 4] S belt<br>출 [4, 4] S belt | - | 2026-12-18 |
| 전력 기둥 (`power_diffuser_1`) | 2×2 | - | power x=-5 y=-5 12×12 | 2026-12-18 |
| 내산성 양수기 II (`water_pump_acid_2`) | 3×3 | 출 [2, 1] E pipe | - | 2026-12-18 |
