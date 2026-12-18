# 원본 레시피 ↔ IndustrialPlanner 대조 (IP 커밋 `46b0491`)

- 원본 제작 레시피 272건: 완전 일치 266, 대칭이라 짝 미확정(내용은 일치) 1, IP에 같은 구조 없음 5
- IP 레시피 중 원본에 짝이 없는 것(대응 설비 한정): 73
- 추정된 아이템 이름 대응: 193개 (기준점 10개는 영문 이름으로 확인)

## 원본에만 있거나 IP와 수치가 다른 레시피

- L369 재배기(액체): 금초 씨앗 1 → 금초 2 (2초)
- L370 재배기(액체): 야침 씨앗 1 → 야침 2 (2초)
- L495 포장기(무릉): 명형 적동 부품 10 + 명형 식양 5 → 적동 명양 부품 1 (10초)
- L597 고체-기체 전환기: 혁동 조각 1 → 혁동 기체 1 (2초)
- L603 기체 반응로: 기체 형식양 1 + 기체 형동 1 → 맑은 기체 휘동 2 + 탁한 기체 휘동 2 (2초)

## IP에만 있는 레시피 (원본 이름으로 바꿀 수 있는 것은 바꿔 표시)

- `liquid_cleaner_1` `r_chrono_wastewater_treatment_void_turbid_lucidolite_gas_basic`: - → - (2초)
- `furnance_1` `furnance_activity_xiranite_nugget_1`: 식양 1 → item_activity_xiranite_nugget 1 (2초)
- `furnance_1` `furnance_activity_xiranite_enr_nugget_1`: 중식양 1 → item_activity_xiranite_enr_nugget 1 (10초)
- `furnance_1` `r_furnace_quartz_glass_from_quartz_powder_basic`: 자수정 가루 1 → 자수정 섬유 1 (2초)
- `furnance_1` `r_furnace_carbon_enr_powder_from_moss_enr_powder_1_basic`: 고운 메밀꽃 가루 1 → 고운 카본 가루 1 (2초)
- `furnance_1` `r_furnace_carbon_enr_powder_from_moss_enr_powder_2_basic`: 고운 시트론 가루 1 → 고운 카본 가루 1 (2초)
- `cmpt_mc_1` `r_component_activity_xiranite_cmpt_from_xiranite_powder_basic`: 식양 1 → item_activity_xiranite_cmpt 1 (2초)
- `cmpt_mc_1` `r_component_activity_xiranite_enr_cmpt_from_xiranite_enr_powder_basic`: 중식양 1 → item_activity_xiranite_enr_cmpt 2 (20초)
- `shaper_1` `shaper_activity_xiranite_box_1`: item_activity_xiranite_nugget 1 → item_activity_xiranite_box 1 (2초)
- `shaper_1_gas` `shaper_gas_activity_xiranite_enr_box_1`: item_activity_xiranite_enr_nugget 1 + 비활성 기체 5 → item_activity_xiranite_enr_box 1 (10초)
- `cmpt_mc_1` `component_activity_copper_poly_cmpt`: item_activity_copper_poly 5 → item_activity_copper_poly_cmpt 1 (10초)
- `tools_asm_mc_1` `r_packaging_activity_xiranite_enr_tool_from_activity_xiranite_enr_cmpt_and_copper_enr_basic`: item_activity_xiranite_enr_cmpt 1 + 혁동 조각 1 → item_activity_xiranite_enr_tool 1 (10초)
- `tools_asm_mc_1` `r_packaging_activity_xiranite_hulu_from_activity_xiranite_bottle_and_activity_xiranite_cmpt_basic`: item_activity_xiranite_bottle 5 + item_activity_xiranite_cmpt 5 → item_activity_xiranite_hulu 1 (10초)
- `tools_asm_mc_1` `r_packaging_activity_xiranite_enr_hulu_from_activity_xiranite_enr_bottle_filled_liquid_plant_grass_2_and_activity_xiranite_enr_tool_basic`: item_activity_xiranite_enr_bottle_filled_liquid_plant_grass_2 1 + item_activity_xiranite_enr_tool 1 → item_activity_xiranite_enr_hulu 1 (10초)
- `tools_asm_mc_1` `tools_proc_activity_xiranite_copper_tool_1`: 적동 부품 4 + 식양 1 → item_activity_copper_xiranite_tool 1 (2초)
- `tools_asm_mc_1` `tools_proc_activity_xiranite_lung`: item_activity_xiranite_box 5 + item_activity_copper_xiranite_tool 5 → item_activity_xiranite_lung 1 (10초)
- `tools_asm_mc_1` `tools_proc_activity_copper_poly_tool_1`: item_activity_copper_poly_cmpt 1 + 중식양 1 → item_activity_copper_poly_tool 1 (10초)
- `tools_asm_mc_1` `tools_proc_activity_xiranite_enr_lung`: item_activity_xiranite_enr_box 1 + item_activity_copper_poly_tool 1 → item_activity_xiranite_enr_lung 1 (10초)
- `filling_pd_mc_1_liquid` `r_liquid_filling_iron_bottle_copper_hidden`: 페리움 병 1 + 적동 용액 1 → item_iron_bottle_filled_liquid_copper 1 (2초)
- `filling_pd_mc_1_liquid` `r_liquid_filling_iron_bottle_copper_enr_hidden`: 페리움 병 1 + 혁동 용액 1 → item_iron_bottle_filled_liquid_copper_enr 1 (2초)
- `filling_pd_mc_1_liquid` `r_liquid_filling_glass_bottle_copper_hidden`: 자수정 병 1 + 적동 용액 1 → item_glass_bottle_filled_liquid_copper 1 (2초)
- `filling_pd_mc_1_liquid` `r_liquid_filling_glass_bottle_copper_enr_hidden`: 자수정 병 1 + 혁동 용액 1 → item_glass_bottle_filled_liquid_copper_enr 1 (2초)
- `filling_pd_mc_1_liquid` `r_liquid_filling_glass_enr_bottle_copper_hidden`: 크리스톤 병 1 + 적동 용액 1 → item_glass_enr_bottle_filled_liquid_copper 1 (2초)
- `filling_pd_mc_1_liquid` `r_liquid_filling_glass_enr_bottle_copper_enr_hidden`: 크리스톤 병 1 + 혁동 용액 1 → item_glass_enr_bottle_filled_liquid_copper_enr 1 (2초)
- `filling_pd_mc_1_liquid` `r_liquid_filling_iron_enr_bottle_copper_hidden`: 강철 병 1 + 적동 용액 1 → item_iron_enr_bottle_filled_liquid_copper 1 (2초)
- `filling_pd_mc_1_liquid` `r_liquid_filling_iron_enr_bottle_copper_enr_hidden`: 강철 병 1 + 혁동 용액 1 → item_iron_enr_bottle_filled_liquid_copper_enr 1 (2초)
- `filling_pd_mc_1_liquid` `r_liquid_filling_copper_bottle_copper_hidden`: 적동 병 1 + 적동 용액 1 → item_copper_bottle_filled_liquid_copper 1 (2초)
- `filling_pd_mc_1_liquid` `r_liquid_filling_copper_bottle_copper_enr_hidden`: 적동 병 1 + 혁동 용액 1 → item_copper_bottle_filled_liquid_copper_enr 1 (2초)
- `filling_pd_mc_1_liquid` `r_liquid_filling_copper_enr_bottle_copper_hidden`: 혁동 병 1 + 적동 용액 1 → item_copper_enr_bottle_filled_liquid_copper 1 (2초)
- `filling_pd_mc_1_liquid` `r_liquid_filling_copper_enr_bottle_copper_enr_hidden`: 혁동 병 1 + 혁동 용액 1 → item_copper_enr_bottle_filled_liquid_copper_enr 1 (2초)
- `filling_pd_mc_1_liquid` `r_filling_activity_xiranite_enr_bottle_grass_2_basic`: item_activity_xiranite_enr_bottle 1 + 야침 용액 5 → item_activity_xiranite_enr_bottle_filled_liquid_plant_grass_2 1 (10초)
- `dismantler_1` `r_dismantling_activity_xiranite_enr_bottle_grass_2_basic`: item_activity_xiranite_enr_bottle_filled_liquid_plant_grass_2 1 → item_activity_xiranite_enr_bottle 1 + 야침 용액 5 (10초)
- `dismantler_1` `r_liquid_dismantling_iron_bottle_copper_hidden`: item_iron_bottle_filled_liquid_copper 1 → 페리움 병 1 + 적동 용액 1 (2초)
- `dismantler_1` `r_liquid_dismantling_iron_bottle_copper_enr_hidden`: item_iron_bottle_filled_liquid_copper_enr 1 → 페리움 병 1 + 혁동 용액 1 (2초)
- `dismantler_1` `r_liquid_dismantling_glass_bottle_copper_hidden`: item_glass_bottle_filled_liquid_copper 1 → 자수정 병 1 + 적동 용액 1 (2초)
- `dismantler_1` `r_liquid_dismantling_glass_bottle_copper_enr_hidden`: item_glass_bottle_filled_liquid_copper_enr 1 → 자수정 병 1 + 혁동 용액 1 (2초)
- `dismantler_1` `r_liquid_dismantling_glass_enr_bottle_copper_hidden`: item_glass_enr_bottle_filled_liquid_copper 1 → 크리스톤 병 1 + 적동 용액 1 (2초)
- `dismantler_1` `r_liquid_dismantling_glass_enr_bottle_copper_enr_hidden`: item_glass_enr_bottle_filled_liquid_copper_enr 1 → 크리스톤 병 1 + 혁동 용액 1 (2초)
- `dismantler_1` `r_liquid_dismantling_iron_enr_bottle_copper_hidden`: item_iron_enr_bottle_filled_liquid_copper 1 → 강철 병 1 + 적동 용액 1 (2초)
- `dismantler_1` `r_liquid_dismantling_iron_enr_bottle_copper_enr_hidden`: item_iron_enr_bottle_filled_liquid_copper_enr 1 → 강철 병 1 + 혁동 용액 1 (2초)
- `dismantler_1` `r_liquid_dismantling_copper_bottle_copper_hidden`: item_copper_bottle_filled_liquid_copper 1 → 적동 병 1 + 적동 용액 1 (2초)
- `dismantler_1` `r_liquid_dismantling_copper_bottle_copper_enr_hidden`: item_copper_bottle_filled_liquid_copper_enr 1 → 적동 병 1 + 혁동 용액 1 (2초)
- `dismantler_1` `r_liquid_dismantling_copper_enr_bottle_copper_hidden`: item_copper_enr_bottle_filled_liquid_copper 1 → 혁동 병 1 + 적동 용액 1 (2초)
- `dismantler_1` `r_liquid_dismantling_copper_enr_bottle_copper_enr_hidden`: item_copper_enr_bottle_filled_liquid_copper_enr 1 → 혁동 병 1 + 혁동 용액 1 (2초)
- `shaper_1` `r_shaper_activity_xiranite_bottle_from_xiranite_powder_basic`: 식양 2 → item_activity_xiranite_bottle 1 (2초)
- `shaper_1` `r_shaper_activity_xiranite_enr_bottle_from_xiranite_enr_powder_basic`: 중식양 1 → item_activity_xiranite_enr_bottle 2 (20초)
- `planter_1_liquid` `r_hydro_planter_grass_1_from_seed_1_and_water_basic`: 금초 씨앗 1 + 청정수 1 → 금초 2 (2초)
- `planter_1_liquid` `r_hydro_planter_grass_2_from_seed_2_and_water_basic`: 야침 씨앗 1 + 청정수 1 → 야침 2 (2초)
- `dismantler_1` `dismantler_copperjar_gas_copper_enr2_1`: item_gasjar_copper_gas_copper_enr2 1 → 적동 내압 캔 1 + 작동 기체 1 (2초)
- `filling_pd_mc_1_liquid` `filling_copperjar_copper_enr2_1`: 적동 내압 캔 1 + 작동 기체 1 → item_gasjar_copper_gas_copper_enr2 1 (2초)
- `gas_reactor_1` `gas_reactor_activity_copper_poly_gas_1`: 적동 기체 2 + 식양 기체 1 → item_activity_copper_poly_gas 1 (2초)
- `liquid_purifier_1_gas` `liquid_purifier_gas_copper_enr_2`: 적동 기체 2 + 분리 필터 1 → 혁동 기체 2 (2초)
- `liquid_purifier_1_gas` `liquid_purifier_gas_xiranite_enr_2`: 식양 기체 2 + 분리 필터 1 → 중식양 기체 1 (2초)
- `transmuter_1_liquidtrans` `liquid_transmuter_1_liquid_liquid_acid_1`: 산성 기체 1 → 산성 침적물 1 (2초)
- `transmuter_1_liquidtrans` `liquid_transmuter_1_liquid_liquid_copper_1`: 적동 기체 1 → 적동 용액 2 (2초)
- `transmuter_1_liquidtrans` `liquid_transmuter_1_liquid_liquid_copper_enr_1`: 혁동 기체 1 → 혁동 용액 1 (2초)
- `transmuter_1_liquidtrans` `liquid_transmuter_1_liquid_liquid_water_1`: 수증기 1 → 청정수 1 (2초)
- `transmuter_1_liquidtrans` `liquid_transmuter_1_liquid_liquid_xiranite_1`: 식양 기체 1 → 액화 식양 1 (2초)
- `transmuter_1_liquidtrans` `liquid_transmuter_1_liquid_liquid_xiranite_enr_1`: 중식양 기체 5 → 액화 중식양 2 (10초)
- `transmuter_2_gastrans` `liquid_transmuter_2_gas_gas_copper_enr_1`: 혁동 조각 1 → 혁동 기체 2 (2초)
- `transmuter_2_gastrans` `liquid_transmuter_2_activity_copper_poly_gas_1`: item_activity_copper_poly 1 → item_activity_copper_poly_gas 1 (2초)
- `transmuter_2_solidtrans` `liquid_transmuter_2_solid_copper_enr2_1`: 작동 기체 1 → 작동 조각 1 (2초)
- `transmuter_2_solidtrans` `liquid_transmuter_2_activity_copper_poly_1`: item_activity_copper_poly_gas 1 → item_activity_copper_poly 1 (2초)
- `transmuter_2_solidtrans` `liquid_transmuter_2_solid_copper_enr_1`: 혁동 기체 2 → 혁동 조각 1 (2초)
- `transmuter_2_solidtrans` `liquid_transmuter_2_solid_copper_nugget_1`: 적동 기체 1 → 적동 조각 2 (2초)
- `transmuter_2_solidtrans` `liquid_transmuter_2_solid_xiranite_powder_1`: 식양 기체 1 → 식양 1 (2초)
- `transmuter_2_solidtrans` `liquid_transmuter_2_solid_xiranite_enr_powder_1`: 중식양 기체 5 → 중식양 2 (10초)
- `tools_asm_mc_1` `tools_proc_copper_xiranite_ming`: 명형 적동 부품 10 + item_xiranite_ming 5 → item_copper_xiranite_ming 5 (10초)
- `transmuter_2_solidtrans` `liquid_transmuter_2_copper_enr_heng_1`: 기체 형동 1 → 형동 2 (2초)
- `transmuter_2_solidtrans` `liquid_transmuter_2_xiranite_enr_heng_1`: 기체 형식양 1 → 형식양 2 (2초)
- `transmuter_2_gastrans` `liquid_transmuter_2_gas_copper_bright_clear_1`: 휘동 2 → 맑은 기체 휘동 2 (2초)
- `gas_reactor_1` `gas_reactor_gas_copper_bright_clear_1`: 기체 형동 1 + 기체 형식양 1 → 맑은 기체 휘동 2 (2초)
- `gas_reactor_1` `gas_reactor_gas_copper_bright_turbid_1`: 기체 형동 1 + 기체 형식양 1 → 탁한 기체 휘동 2 (2초)

## 추정 이름 대응

| 원본 이름 | IP id |
| --- | --- |
| 강철 병 | `item_iron_enr_bottle` |
| 강철 병(금초 용액 담기 완료) | `item_iron_enr_bottle_filled_liquid_plant_grass_1` |
| 강철 병(불활성 양정 폐액 담기 완료) | `item_iron_enr_bottle_filled_liquid_xiranite_lowpoly` |
| 강철 병(산성 침적물 담기 완료) | `item_iron_enr_bottle_filled_liquid_acid` |
| 강철 병(액화 식양 담기 완료) | `item_iron_enr_bottle_filled_liquid_xiranite` |
| 강철 병(액화 중식양 담기 완료) | `item_iron_enr_bottle_filled_liquid_xiranite_enr` |
| 강철 병(야침 용액 담기 완료) | `item_iron_enr_bottle_filled_liquid_plant_grass_2` |
| 강철 병(양정 폐액 담기 완료) | `item_iron_enr_bottle_filled_liquid_xiranite_poly` |
| 강철 병(오염수 담기 완료) | `item_iron_enr_bottle_filled_liquid_sewage` |
| 강철 병(청정수 담기 완료) | `item_iron_enr_bottle_filled_water` |
| 강철 부품 | `item_iron_enr_cmpt` |
| 강철 조각 | `item_iron_enr` |
| 고급 금초 청량음료 | `item_bottled_food_5` |
| 고급 야침 주사약 | `item_bottled_rec_hp_5` |
| 고용량 무릉 배터리 | `item_proc_battery_6` |
| 고운 메밀꽃 가루 | `item_plant_moss_enr_powder_1` |
| 고운 시트론 가루 | `item_plant_moss_enr_powder_2` |
| 고운 오리고 크러스트 가루 | `item_crystal_enr_powder` |
| 고운 오리지늄 가루 | `item_originium_enr_powder` |
| 고운 카본 가루 | `item_carbon_enr_powder` |
| 고운 페리움 가루 | `item_iron_enr_powder` |
| 공업 폭발물 | `item_proc_bomb_1` |
| 금석벼 | `item_plant_sp_4` |
| 금석벼 씨앗 | `item_plant_sp_seed_4` |
| 금초 | `item_plant_grass_1` |
| 금초 가루 | `item_plant_grass_powder_1` |
| 금초 씨앗 | `item_plant_grass_seed_1` |
| 금초 용액 | `item_liquid_plant_grass_1` |
| 금초 청량음료 | `item_bottled_food_4` |
| 기체 형동 | `item_gas_copper_enr_heng` |
| 기체 형식양 | `item_gas_xiranite_enr_heng` |
| 대용량 협곡 배터리 | `item_proc_battery_3` |
| 맑은 기체 휘동 | `item_gas_copper_bright_clear` |
| 메밀꽃 | `item_plant_moss_1` |
| 메밀꽃 가루 | `item_plant_moss_powder_1` |
| 메밀꽃 씨앗 | `item_plant_moss_seed_1` |
| 메밀꽃 치유 캡슐 | `item_bottled_rec_hp_1` |
| 메밀꽃 치유 캡슐(대) | `item_bottled_rec_hp_3` |
| 메밀꽃 치유 캡슐(중) | `item_bottled_rec_hp_2` |
| 명형 적동 | `item_copper_ming` |
| 명형 적동 부품 | `item_copper_ming_cmpt` |
| 버든비스트의 배설물 | `item_muck_feces_1` |
| 분리 필터 | `item_filter_core` |
| 불활성 양정 폐액 | `item_liquid_xiranite_lowpoly` |
| 비활성 기체 | `item_gas_inert` |
| 산성 기체 | `item_gas_acid` |
| 산성 침적물 | `item_liquid_acid` |
| 샌드리프 | `item_plant_moss_3` |
| 샌드리프 가루 | `item_plant_moss_powder_3` |
| 샌드리프 씨앗 | `item_plant_moss_seed_3` |
| 수증기 | `item_gas_water` |
| 시트론 | `item_plant_moss_2` |
| 시트론 가루 | `item_plant_moss_powder_2` |
| 시트론 씨앗 | `item_plant_moss_seed_2` |
| 시트론 통조림 | `item_bottled_food_1` |
| 시트론 통조림(대) | `item_bottled_food_3` |
| 시트론 통조림(중) | `item_bottled_food_2` |
| 식양 | `item_xiranite_powder` |
| 식양 기체 | `item_gas_xiranite` |
| 식양 장비 부품 | `item_equip_script_4` |
| 쓴맛 나는 고추 | `item_plant_sp_2` |
| 쓴맛 나는 고추 씨앗 | `item_plant_sp_seed_2` |
| 아케톤 | `item_plant_bbflower_1` |
| 아케톤 가루 | `item_plant_bbflower_powder_1` |
| 아케톤 씨앗 | `item_plant_bbflower_seed_1` |
| 안정된 카본 조각 | `item_carbon_enr` |
| 액화 식양 | `item_liquid_xiranite` |
| 액화 중식양 | `item_liquid_xiranite_enr` |
| 야침 | `item_plant_grass_2` |
| 야침 가루 | `item_plant_grass_powder_2` |
| 야침 씨앗 | `item_plant_grass_seed_2` |
| 야침 용액 | `item_liquid_plant_grass_2` |
| 야침 주사약 | `item_bottled_rec_hp_4` |
| 양정 | `item_xiranite_poly` |
| 양정 폐액 | `item_liquid_xiranite_poly` |
| 오리고 크러스트 | `item_crystal_shell` |
| 오리고 크러스트 가루 | `item_crystal_powder` |
| 오리지늄 가루 | `item_originium_powder` |
| 오리지늄 광물 | `item_originium_ore` |
| 오염수 | `item_liquid_sewage` |
| 원목 | `item_plant_tundra_wood` |
| 자수정 가루 | `item_quartz_powder` |
| 자수정 광석 | `item_quartz_sand` |
| 자수정 병 | `item_glass_bottle` |
| 자수정 병(금초 용액 담기 완료) | `item_glass_bottle_filled_liquid_plant_grass_1` |
| 자수정 병(불활성 양정 폐액 담기 완료) | `item_glass_bottle_filled_liquid_xiranite_lowpoly` |
| 자수정 병(산성 침적물 담기 완료) | `item_glass_bottle_filled_liquid_acid` |
| 자수정 병(액화 식양 담기 완료) | `item_glass_bottle_filled_liquid_xiranite` |
| 자수정 병(액화 중식양 담기 완료) | `item_glass_bottle_filled_liquid_xiranite_enr` |
| 자수정 병(야침 용액 담기 완료) | `item_glass_bottle_filled_liquid_plant_grass_2` |
| 자수정 병(양정 폐액 담기 완료) | `item_glass_bottle_filled_liquid_xiranite_poly` |
| 자수정 병(오염수 담기 완료) | `item_glass_bottle_filled_liquid_sewage` |
| 자수정 병(청정수 담기 완료) | `item_glass_bottle_filled_water` |
| 자수정 부품 | `item_glass_cmpt` |
| 자수정 섬유 | `item_quartz_glass` |
| 자수정 장비부품 | `item_equip_script_1` |
| 작동 기체 | `item_gas_copper_enr2` |
| 작동 부품 | `item_copper_enr2_cmpt` |
| 작동 장비 부품 | `item_equip_script_4_3` |
| 작동 조각 | `item_copper_enr2` |
| 저용량 무릉 배터리 | `item_proc_battery_4` |
| 저용량 협곡 배터리 | `item_proc_battery_1` |
| 적동 가루 | `item_copper_powder` |
| 적동 광석 | `item_copper_ore` |
| 적동 기체 | `item_gas_copper` |
| 적동 내압 캔 | `item_copper_jar` |
| 적동 내압 캔(비활성 기체 담기 완료) | `item_gasjar_copper_gas_inert` |
| 적동 내압 캔(산성 기체 담기 완료) | `item_gasjar_copper_gas_acid` |
| 적동 내압 캔(수증기 담기 완료) | `item_gasjar_copper_gas_water` |
| 적동 내압 캔(식양 기체 담기 완료) | `item_gasjar_copper_gas_xiranite` |
| 적동 내압 캔(적동 기체 담기 완료) | `item_gasjar_copper_gas_copper` |
| 적동 내압 캔(중식양 기체 담기 완료) | `item_gasjar_copper_gas_xiranite_enr` |
| 적동 내압 캔(혁동 기체 담기 완료) | `item_gasjar_copper_gas_copper_enr` |
| 적동 병 | `item_copper_bottle` |
| 적동 병(금초 용액 담기 완료) | `item_copper_bottle_filled_liquid_plant_grass_1` |
| 적동 병(불활성 양정 폐액 담기 완료) | `item_copper_bottle_filled_liquid_xiranite_lowpoly` |
| 적동 병(산성 침적물 담기 완료) | `item_copper_bottle_filled_liquid_acid` |
| 적동 병(액화 식양 담기 완료) | `item_copper_bottle_filled_liquid_xiranite` |
| 적동 병(액화 중식양 담기 완료) | `item_copper_bottle_filled_liquid_xiranite_enr` |
| 적동 병(야침 용액 담기 완료) | `item_copper_bottle_filled_liquid_plant_grass_2` |
| 적동 병(양정 폐액 담기 완료) | `item_copper_bottle_filled_liquid_xiranite_poly` |
| 적동 병(오염수 담기 완료) | `item_copper_bottle_filled_liquid_sewage` |
| 적동 병(청정수 담기 완료) | `item_copper_bottle_filled_water` |
| 적동 부품 | `item_copper_cmpt` |
| 적동 용액 | `item_liquid_copper` |
| 적동 장비 부품 | `item_equip_script_4_1` |
| 적동 조각 | `item_copper_nugget` |
| 적동 중장갑 부품 | `item_copper_xiranite_hui` |
| 정련된 오리고 크러스트 | `item_crystal_enr` |
| 중식양 | `item_xiranite_enr_powder` |
| 중식양 기체 | `item_gas_xiranite_enr` |
| 중용량 무릉 배터리 | `item_proc_battery_5` |
| 중용량 협곡 배터리 | `item_proc_battery_2` |
| 청정수 | `item_liquid_water` |
| 카본 가루 | `item_carbon_powder` |
| 카본 조각 | `item_carbon_mtl` |
| 크리스톤 가루 | `item_quartz_enr_powder` |
| 크리스톤 병 | `item_glass_enr_bottle` |
| 크리스톤 병(금초 용액 담기 완료) | `item_glass_enr_bottle_filled_liquid_plant_grass_1` |
| 크리스톤 병(불활성 양정 폐액 담기 완료) | `item_glass_enr_bottle_filled_liquid_xiranite_lowpoly` |
| 크리스톤 병(산성 침적물 담기 완료) | `item_glass_enr_bottle_filled_liquid_acid` |
| 크리스톤 병(액화 식양 담기 완료) | `item_glass_enr_bottle_filled_liquid_xiranite` |
| 크리스톤 병(액화 중식양 담기 완료) | `item_glass_enr_bottle_filled_liquid_xiranite_enr` |
| 크리스톤 병(야침 용액 담기 완료) | `item_glass_enr_bottle_filled_liquid_plant_grass_2` |
| 크리스톤 병(양정 폐액 담기 완료) | `item_glass_enr_bottle_filled_liquid_xiranite_poly` |
| 크리스톤 병(오염수 담기 완료) | `item_glass_enr_bottle_filled_liquid_sewage` |
| 크리스톤 병(청정수 담기 완료) | `item_glass_enr_bottle_filled_water` |
| 크리스톤 부품 | `item_glass_enr_cmpt` |
| 크리스톤 섬유 | `item_quartz_enr` |
| 크리스톤 장비부품 | `item_equip_script_3` |
| 탁한 기체 휘동 | `item_gas_copper_bright_turbid` |
| 팽지박 | `item_muck_xiranite_1` |
| 페리움 가루 | `item_iron_powder` |
| 페리움 광석 | `item_iron_ore` |
| 페리움 병 | `item_iron_bottle` |
| 페리움 병(금초 용액 담기 완료) | `item_iron_bottle_filled_liquid_plant_grass_1` |
| 페리움 병(불활성 양정 폐액 담기 완료) | `item_iron_bottle_filled_liquid_xiranite_lowpoly` |
| 페리움 병(산성 침적물 담기 완료) | `item_iron_bottle_filled_liquid_acid` |
| 페리움 병(액화 식양 담기 완료) | `item_iron_bottle_filled_liquid_xiranite` |
| 페리움 병(액화 중식양 담기 완료) | `item_iron_bottle_filled_liquid_xiranite_enr` |
| 페리움 병(야침 용액 담기 완료) | `item_iron_bottle_filled_liquid_plant_grass_2` |
| 페리움 병(양정 폐액 담기 완료) | `item_iron_bottle_filled_liquid_xiranite_poly` |
| 페리움 병(오염수 담기 완료) | `item_iron_bottle_filled_liquid_sewage` |
| 페리움 병(청정수 담기 완료) | `item_iron_bottle_filled_water` |
| 페리움 부품 | `item_iron_cmpt` |
| 페리움 장비부품 | `item_equip_script_2` |
| 페리움 조각 | `item_iron_nugget` |
| 혁동 기체 | `item_gas_copper_enr` |
| 혁동 병 | `item_copper_enr_bottle` |
| 혁동 병(금초 용액 담기 완료) | `item_copper_enr_bottle_filled_liquid_plant_grass_1` |
| 혁동 병(불활성 양정 폐액 담기 완료) | `item_copper_enr_bottle_filled_liquid_xiranite_lowpoly` |
| 혁동 병(산성 침적물 담기 완료) | `item_copper_enr_bottle_filled_liquid_acid` |
| 혁동 병(액화 식양 담기 완료) | `item_copper_enr_bottle_filled_liquid_xiranite` |
| 혁동 병(액화 중식양 담기 완료) | `item_copper_enr_bottle_filled_liquid_xiranite_enr` |
| 혁동 병(야침 용액 담기 완료) | `item_copper_enr_bottle_filled_liquid_plant_grass_2` |
| 혁동 병(양정 폐액 담기 완료) | `item_copper_enr_bottle_filled_liquid_xiranite_poly` |
| 혁동 병(오염수 담기 완료) | `item_copper_enr_bottle_filled_liquid_sewage` |
| 혁동 병(청정수 담기 완료) | `item_copper_enr_bottle_filled_water` |
| 혁동 부품 | `item_copper_enr_cmpt` |
| 혁동 용액 | `item_liquid_copper_enr` |
| 혁동 장비 부품 | `item_equip_script_4_2` |
| 혁동 조각 | `item_copper_enr` |
| 형동 | `item_copper_enr_heng` |
| 형식양 | `item_xiranite_enr_heng` |
| 홍옥 인삼 | `item_plant_sp_3` |
| 홍옥 인삼 씨앗 | `item_plant_sp_seed_3` |
| 회보리 | `item_plant_sp_1` |
| 회보리 씨앗 | `item_plant_sp_seed_1` |
| 회형 적동 | `item_copper_hui` |
| 회형 적동 부품 | `item_copper_hui_cmpt` |
| 휘동 | `item_copper_bright` |
| 휘동 부품 | `item_copper_bright_cmpt` |
| 휘동 에너지 블록 | `item_copper_bright_cube` |
