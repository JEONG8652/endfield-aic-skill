# endfield-calc 대조 보고 (개발용 임시, tools/crosscheck_calc.py)

endfield-calc 커밋 `49930bd` / 비교 대상: 우리 craft 레코드 313건, endfield-calc 레시피 372건(명회로 변환 제외)

- 완전 일치(설비·입출력·수량): 313건
- 시간 차이: 0건
- 환경 조건 차이: 0건
- 같은 설비·품목인데 수량 차이: 0건
- 우리에게만 있음: 0건
- endfield-calc 에만 있음: 59건
- 우리 품목 이름 중 endfield-calc 한국어 이름에 없는 것: 0개

## 지역 채취 상한

| 지역 | 자원 | 우리(원본 md) | endfield-calc |
| --- | --- | --- | --- |
| 4번 협곡 | 페리움 광석 | 1080.0 | 1080 |
| 4번 협곡 | 오리지늄 광물 | 560.0 | 560 |
| 4번 협곡 | 자수정 광석 | 240.0 | 240 |
| 무릉 | 적동 광석 | 600.0 | 600 |
| 무릉 | 비활성 기체 | 540.0 | 540 |
| 무릉 | 식양 기체 | 360.0 | 340 **차이** |
| 무릉 | 페리움 광석 | 120.0 | 120 |
| 무릉 | 오리지늄 광물 | 600.0 | 600 |

## 시간 차이

- 없음

## 환경 조건 차이

- 없음

## 수량 차이(같은 설비·같은 품목)

- 없음

## 우리에게만 있음

- 없음

## endfield-calc 에만 있음

- 부품 가공기: 실험용 식양 구리 덩어리 5 → 실험용 식양 구리 부품 1, 10초 (`component_activity_copper_poly_cmpt`)
- 부품 가공기: 식양 1 → 실험용 식양 부품 1, 2초 (`component_activity_xiranite_cmpt_1`)
- 부품 가공기: 중식양 1 → 실험용 중식양 부품 2, 20초 (`component_activity_xiranite_enr_cmpt_1`)
- 분해기: 적동 내압 캔(맑은 기체 휘동 담기 완료) 1 → 적동 내압 캔 1 + 맑은 기체 휘동 1, 2초 (`dismantler_copperjar_gas_copper_bright_clear_1`)
- 분해기: 적동 내압 캔(탁한 기체 휘동 담기 완료) 1 → 적동 내압 캔 1 + 탁한 기체 휘동 1, 2초 (`dismantler_copperjar_gas_copper_bright_turbid_1`)
- 분해기: 적동 내압 캔(기체 형동 담기 완료) 1 → 적동 내압 캔 1 + 기체 형동 1, 2초 (`dismantler_copperjar_gas_copper_enr_heng_1`)
- 분해기: 적동 내압 캔(기체 형식양 담기 완료) 1 → 적동 내압 캔 1 + 기체 형식양 1, 2초 (`dismantler_copperjar_xiranite_enr_heng_1`)
- 분해기: 실험용 중식양 병(야침 용액 담기 완료) 1 → 실험용 중식양 병 1 + 야침 용액 5, 10초 (`dismantler_xiranenr_grass_2_1`)
- 충진기: 페리움 병 1 + 푸른잎베리 1 → 병에 담긴 노을베리 음료 1, 10초 (`filling_bottled_drink_10_1`)
- 충진기: 페리움 병 1 + 우유 1 → 병에 담긴 우유 1, 10초 (`filling_bottled_drink_2_1`)
- 충진기: 페리움 병 1 + 사탕수수 1 → 병에 담긴 사탕수수 주스 1, 10초 (`filling_bottled_drink_4_1`)
- 충진기: 페리움 병 1 + 고급 우유 1 → 병에 담긴 고급 우유 1, 10초 (`filling_bottled_drink_7_1`)
- 충진기: 실험용 중식양 병 1 + 야침 용액 5 → 실험용 중식양 병(야침 용액 담기 완료) 1, 10초 (`filling_bottled_xiranenr_grass_2`)
- 충진기: 적동 내압 캔 1 + 맑은 기체 휘동 1 → 적동 내압 캔(맑은 기체 휘동 담기 완료) 1, 2초 (`filling_copperjar_gas_copper_bright_clear_1`)
- 충진기: 적동 내압 캔 1 + 탁한 기체 휘동 1 → 적동 내압 캔(탁한 기체 휘동 담기 완료) 1, 2초 (`filling_copperjar_gas_copper_bright_turbid_1`)
- 충진기: 적동 내압 캔 1 + 기체 형동 1 → 적동 내압 캔(기체 형동 담기 완료) 1, 2초 (`filling_copperjar_gas_copper_enr_heng_1`)
- 충진기: 적동 내압 캔 1 + 기체 형식양 1 → 적동 내압 캔(기체 형식양 담기 완료) 1, 2초 (`filling_copperjar_gas_xiranite_enr_heng_1`)
- 정련로: 중식양 1 → 실험용 중식양 덩어리 1, 10초 (`furnance_activity_xiranite_enr_nugget_1`)
- 정련로: 식양 1 → 실험용 식양 덩어리 1, 2초 (`furnance_activity_xiranite_nugget_1`)
- 정련로: 고운 메밀꽃 가루 1 → 고운 카본 가루 1, 2초 (`furnance_carbon_enr_powder_1`)
- 정련로: 고운 시트론 가루 1 → 고운 카본 가루 1, 2초 (`furnance_carbon_enr_powder_2`)
- 정련로: 자수정 가루 1 → 자수정 섬유 1, 2초 (`furnance_quartz_glass_2`)
- 기체 반응로: 적동 기체 2 + 식양 기체 1 → 실험용 기체 식양 구리 1, 2초 (`gas_reactor_activity_copper_poly_gas_1`)
- 분쇄기: 회보리 1 → 밀가루 3, 2초 (`grinder_Ingredient_flour_1`)
- 분쇄기: 쓴맛 나는 고추 1 → 고춧가루 3, 2초 (`grinder_Ingredient_paprika_1`)
- 분쇄기: 납작 감자 1 → 전분 3, 2초 (`grinder_Ingredient_starch_1`)
- 분쇄기: 사탕수수 1 → 설탕 3, 2초 (`grinder_Ingredient_sugar_1`)
- 분쇄기: 둥근 콩 껍질 1 → 둥근 콩 껍질 가루 3, 2초 (`grinder_byproduct_bean_moss_1`)
- 분쇄기: 납작 감자 잎 1 → 납작 감자 잎 가루 3, 2초 (`grinder_byproduct_potato_moss_1`)
- 정제기: 적동 기체 2 + 분리 필터 1 → 혁동 기체 2, 2초 (`liquid_purifier_gas_copper_enr_2`)
- 정제기: 식양 기체 2 + 분리 필터 1 → 중식양 기체 1, 2초 (`liquid_purifier_gas_xiranite_enr_2`)
- 고체 · 기체 전환기: 실험용 기체 식양 구리 1 → 실험용 식양 구리 덩어리 1, 2초 (`liquid_transmuter_2_activity_copper_poly_1`)
- 고체 · 기체 전환기: 실험용 식양 구리 덩어리 1 → 실험용 기체 식양 구리 1, 2초 (`liquid_transmuter_2_activity_copper_poly_gas_1`)
- 반응기: 유채꽃 1 + 청정수 1 → 유채기름 1, 2초 (`pool_Ingredient_oil_1`)
- 확장 반응기: 유채꽃 1 + 청정수 1 → 유채기름 1, 2초 (`pool_Ingredient_oil_1_2`)
- 반응기: 납작 감자 잎 가루 1 + 청정수 1 → 포만 사료 1, 2초 (`pool_ranch_fodder_1`)
- 확장 반응기: 납작 감자 잎 가루 1 + 청정수 1 → 포만 사료 1, 2초 (`pool_ranch_fodder_1_2`)
- 반응기: 둥근 콩 껍질 가루 1 + 청정수 1 → 복합 포만 사료 1, 2초 (`pool_ranch_fodder_2`)
- 확장 반응기: 둥근 콩 껍질 가루 1 + 청정수 1 → 복합 포만 사료 1, 2초 (`pool_ranch_fodder_2_2`)
- 씨앗 추출기: 둥근 콩 1 → 둥근 콩 씨앗 2, 2초 (`seedcollector_plant_bean_1`)
- 씨앗 추출기: 청경채 1 → 청경채 씨앗 2, 2초 (`seedcollector_plant_cabbage_1`)
- 씨앗 추출기: 유채꽃 1 → 유채꽃 씨앗 2, 2초 (`seedcollector_plant_canolaflower_1`)
- 씨앗 추출기: 다미버섯 1 → 다미버섯 포자 2, 2초 (`seedcollector_plant_mushroom_1`)
- 씨앗 추출기: 납작 감자 1 → 납작 감자 덩이줄기 2, 2초 (`seedcollector_plant_potato_1`)
- 씨앗 추출기: 푸른잎베리 1 → 푸른잎베리 씨앗 2, 2초 (`seedcollector_plant_strawberry_1`)
- 씨앗 추출기: 사탕수수 1 → 사탕수수 씨앗 2, 2초 (`seedcollector_plant_sugarcane_1`)
- 씨앗 추출기: 토마토 1 → 토마토 씨앗 2, 2초 (`seedcollector_plant_tomato_1`)
- 씨앗 추출기: 월과 1 → 월과 씨앗 2, 2초 (`seedcollector_plant_whitegourd_1`)
- 성형기: 식양 2 → 실험용 식양 병 1, 2초 (`shaper_activity_xiranite_bottle_1`)
- 성형기: 실험용 식양 덩어리 1 → 실험용 드래곤 버블 외피 1, 2초 (`shaper_activity_xiranite_box_1`)
- 성형기: 중식양 1 → 실험용 중식양 병 2, 20초 (`shaper_activity_xiranite_enr_bottle_1`)
- 성형기: 실험용 중식양 덩어리 1 + 비활성 기체 5 → 실험용 드래곤 버블 중외피 1, 10초 (`shaper_gas_activity_xiranite_enr_box_1`)
- 포장기: 실험용 식양 구리 부품 1 + 중식양 1 → 실험용 식양 구리 골격 1, 10초 (`tools_proc_activity_copper_poly_tool_1`)
- 포장기: 적동 부품 4 + 식양 1 → 실험용 구리 골격 1, 2초 (`tools_proc_activity_xiranite_copper_tool_1`)
- 포장기: 실험용 중식양 병(야침 용액 담기 완료) 1 + 실험용 옥동 발산기 1 → 식양 옥 호리병 1, 10초 (`tools_proc_activity_xiranite_enr_hulu_1`)
- 포장기: 실험용 드래곤 버블 중외피 1 + 실험용 식양 구리 골격 1 → 중식양 드래곤 버블 1, 10초 (`tools_proc_activity_xiranite_enr_lung`)
- 포장기: 실험용 중식양 부품 1 + 혁동 조각 1 → 실험용 옥동 발산기 1, 10초 (`tools_proc_activity_xiranite_enr_tool_1`)
- 포장기: 실험용 식양 병 5 + 실험용 식양 부품 5 → 식양 호리병 1, 10초 (`tools_proc_activity_xiranite_hulu_1`)
- 포장기: 실험용 드래곤 버블 외피 5 + 실험용 구리 골격 5 → 식양 드래곤 버블 1, 10초 (`tools_proc_activity_xiranite_lung`)

## 품목 이름(우리 이름이 endfield-calc 한국어 이름표에 없음)

없음

## 같은 게임 id, 다른 한국어 이름(참고: 우리 / endfield-calc)

- 고용량 무릉 배터리 / 대용량 무릉 배터리
- 고운 오리고 크러스트 가루 / 고밀도 오리고 크러스트 가루
- 고운 오리지늄 가루 / 고밀도 오리지늄 가루
- 고운 카본 가루 / 고밀도 카본 가루
- 고운 페리움 가루 / 고밀도 페리움 가루
- 산성 기체 / 기체 산성
- 식양 기체 / 기체 식양
- 액화 식양 / 액체 식양
- 액화 중식양 / 액체 중식양
- 작동 기체 / 기체 작동
- 적동 기체 / 기체 적동
- 중식양 기체 / 기체 중식양
- 혁동 기체 / 기체 혁동
