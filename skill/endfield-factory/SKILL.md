---
name: endfield-factory
description: 명일방주 엔드필드(Arknights Endfield) 공장(AIC) 계획 도구. 목표 생산량으로 설비 대수·유량·전력·지역 채취 상한을 계산하고(rates), 격자 배치(layout.json)를 Claude가 직접 짜고 검증기(validate)의 오류·점수를 보며 고쳐 가며 최적 배치를 찾고(ports·route·poles 도우미), 게임에서 따라 지을 단계별 건설 안내서(guide)를 만든다. 엔드필드 공장, 생산 라인, 비율 계산, 배치, 무릉·4번 협곡, 명회로, 배터리, 벨트 PPM 질문에 사용한다.
---

# 엔드필드 공장 스킬

## 원칙
- **숫자와 좌표는 스크립트가 낸다.** 비율, 대수, 전력, PPM, 좌표를 직접 계산해서 답하지 않는다. 반드시 아래 명령의 출력을 인용한다.
- **배치는 Claude가 짠다. 검증기는 틀린 답을 막고 점수를 준다.** `validate`를 통과해야만 결과로 낸다. 실패하면 오류(칸·고치는 방법 포함)를 읽고 layout.json을 고친 뒤 다시 검증한다. 통과하지 못한 배치를 정답처럼 보여 주지 않는다.
- **좌표를 머리로 맞추지 않는다.** 포트 칸은 `ports`로 확인하고, 벨트·파이프 경로는 `route`로 받고, 전력 기둥은 `poles`로 받는다. 직접 적은 좌표는 반드시 validate로 확인한다.
- 레시피·채취 상한의 원본은 `data/recipes.json`과 `data/regions.json`이다(재희 님의 레시피 문서 1.7에서 변환). 설비 크기·포트는 `data/machines.json`이다(IndustrialPlanner에서 가져옴). 재희 님이 게임에서 확인한 설비는 `verified.in_game: true`로 표시돼 있다. 나머지는 IP 값을 그대로 쓴다.
- 데이터와 다른 정보를 사용자가 주면, 임의로 고치지 않는다. 차이를 정리해 보고하고 확인을 받는다.

## 실행
두 가지 설치 방식이 있다. 도구와 인자는 같다.
- **Claude Code 플러그인**(`endfield-factory`): MCP 서버 `endfield`의 도구 `rates`, `validate`, `ports`, `route`, `poles`, `draft`, `guide`, `render`를 부른다. 인자 이름은 아래 명령의 옵션과 같다(`--from` → `from`, `--add` → `add: true`, `-t` 여러 번 → `target: [..]`, `-o` → `out`, rates 결과 저장은 `save_json`). 경로는 절대 경로로 준다.
- **claude.ai 스킬 zip**: 스킬 폴더의 `scripts/`에서 아래 명령을 실행한다(표준 라이브러리만 사용, scipy가 있으면 자동으로 씀).

```
cd <스킬 폴더>/scripts
python -m endfield_factory.cli rates -t "작동 부품=20" -m "고용량 무릉 배터리=1" --supply "고운 오리지늄 가루=25"
python -m endfield_factory.cli validate layout.json            # 오류·경고(칸, 고치는 방법)와 점수
python -m endfield_factory.cli ports    layout.json --uid F1   # 포트: 줄이 시작/끝나야 할 칸, 방향, 연결 여부
python -m endfield_factory.cli route    layout.json --from F1:3 --to P1:1 --item "페리움 조각" --add
python -m endfield_factory.cli route    layout.json --from edge --to F1:0 --item "페리움 광석" --rate 30 --add
python -m endfield_factory.cli route    layout.json --from P1:4 --to edge --item "페리움 부품" --add
python -m endfield_factory.cli poles    layout.json --add
python -m endfield_factory.cli draft    rates.json --from-rates --region 무릉 -o layout.json   # (선택) 자동 초안
python -m endfield_factory.cli guide    layout.json -o 안내서.html   # 게임에서 따라 짓는 단계별 안내서
```

## 작업 순서
1. **요청 해석**: 지역(무릉 / 4번 협곡), 목표 품목과 PPM, 최대화할 품목, 외부 공급(무재고전송 등), 금지 설비를 정한다. 애매하면 묻는다.
2. **rates**
   - `-t 품목=PPM`: 하한(최소 생산량)
   - `-m 품목=가중치`: 가용 원자재(지역 상한 + `--supply`) 안에서 최대화. 여러 품목이면 가중치로 우선순위를 준다.
   - `--supply 품목=PPM`: 외부 공급
   - `--forbid 레시피id|설비`: 특정 레시피나 설비를 쓰지 않음
   - `--no-split-forge`: 분화 명회로를 배치할 수 없을 때
   - 기본값은 다음과 같다.
     - 전력은 자급한다: 기본 200에 열에너지 뱅크로 배터리를 태운 발전을 더한다.
     - 분화 명회로를 우선 쓴다.
     - 자연 채취 액체는 청정수와 산성 침적물뿐이다.
3. **모듈·거점 나누기**: rates 결과를 공정 묶음(예: 광석 정련, 명회로 변환, 포장)으로 나눈다. 모듈마다 layout.json을 만든다. 목표 반출량을 `"targets": {"품목": PPM}`으로 적으면 점수에 미달량이 들어간다.
   - **창고는 같은 지역(무릉 / 4번 협곡)의 모든 거점이 공유한다.** 한 거점이 좁으면 중간품까지 만드는 공정을 다른 거점에 두고, 중간품을 창고에 넣은 뒤 이 거점에서 꺼내 쓴다. 이때 그 중간품은 이 거점 rates에서 `--supply`(창고에서 꺼내 쓰는 양)로 준다.
   - **최종 생산품은 반드시 창고로 넣는다**(창고 입력 포트, 코어 입력 포트, 프로토콜 저장함).
4. **배치안 작성 → 검증 → 수정 반복** (최적해를 찾는 것은 Claude의 몫)
   0. 거점이 정해졌으면 layout.json에 `"base"`(예: `valley4_refugee_shelter`, `무릉성`)를 적는다. 부지 크기·테두리·창고·코어 규칙이 검증에 들어간다(`reference/layout.md`의 거점, 창고·코어).
      - **코어를 먼저 넣는다**(거점마다 1개, 뺄 수 없음, 9×9). 통합핵심구역·무릉성은 프로토콜 코어(`sp_hub_1`), 나머지는 서브 코어(`sp_sub_hub_1`).
      - **창고와 오가는 벨트는 창고 포트로.** 창고 출력 포트(`unloader_1`, 꺼냄)와 창고 입력 포트(`loader_1`, 넣음)를 창고 입출력 라인에 붙인다. 4번 협곡은 라인이 테두리(북쪽, 통합핵심구역은 북·서)에 깔려 있고, 무릉은 창고 입출력 핵심 장치와 기초 장치를 직접 놓는다. 코어 입출력 포트와 프로토콜 저장함(공정 끝, 생산품 1종에 1개)도 쓸 수 있다.
   1. 설비를 놓는다: 공정 앞쪽을 위(또는 왼쪽)에, 입력 포트가 공급 쪽을 보게 회전. 줄이 지나갈 2~4칸 간격을 둔다. 형식은 `reference/layout.md`.
      처음부터 막막하면 `draft`로 자동 초안을 받아 출발점으로 써도 된다(초안은 정답이 아니라 고칠 대상).
   2. `ports`로 포트 칸을 확인하고, 줄마다 `route ... --add`로 경로를 넣는다. 외부 공급은 `--from edge`(필요하면 `--rate`), 외부 반출은 `--to edge`. 거점 배치의 벨트에서 `edge`는 창고를 뜻하고, 창고 포트 자리를 함께 골라 넣는다.
      같은 품목을 여러 줄로 내면 설비가 줄마다 똑같이 나눈다. 한 줄 용량(벨트 30, 파이프 120 PPM)을 넘으면 나눈다.
      상시 소모(전환기의 식양 기체 6 PPM 등)는 그 설비의 `consume_input` 포트로 따로 넣는다.
   3. `poles --add`로 전력 기둥을 넣는다.
   4. `validate`를 돌린다. **오류가 있으면** 메시지의 칸과 `→` 뒤 고치는 방법대로 고친다(설비 이동, 줄 다시 찾기, 브릿지, 줄 나누기). 고친 줄은 layout.json에서 지우고 `route`로 다시 받는 것이 가장 빠르다.
   5. **오류가 0이면** 점수 `cost`(사용 면적 + 벨트·파이프 칸 + 6×브릿지 + 4×기둥 + 50×부지 경계 걸침 + 100×목표 미달 PPM, 낮을수록 좋음)를 본다. 설비 순서 바꾸기, 간격 줄이기, 교차 줄이기, 회전 바꾸기로 한두 가지씩 고쳐 보고, cost가 내려가면 받아들이고 오르면 되돌린다.
   6. 멈춤: 오류 0이고, 연속 3번 고쳐도 cost가 내려가지 않거나 10번 반복했으면 멈춘다. 받아들인 안마다 파일을 따로 저장해(`v1.json`, `v2.json` …) 되돌릴 수 있게 한다.
   - 경고(입력 부족, 정체, 포화, 부분 변환)는 원인을 설명하고 남길지 정한다.
5. **guide**: 최종 배치로 건설 안내서(HTML)를 만들어 전달한다. 필요하면 `render`로 SVG·좌표표(Markdown)도 만든다.

## 출력 형식
- **비율**: rates 표(공정, 대수, 가동률, 줄 수, 전력), 원자재 사용/상한/남은 양, 병목, 전력 수지
- **배치**
  - 검증 결과("검증 통과" 또는 오류 목록)와 점수(cost, 면적, 벨트 칸, 브릿지), 처음 안 대비 얼마나 줄었는지
  - 건설 안내서 HTML(단계별: 기둥 → 설비(위치·방향·레시피) → 벨트·파이프(칸 묶음·브릿지))
  - 필요하면 SVG·좌표표
- 기본값과 다른 가정(외부 전력, 일반 명회로 등)을 썼으면 맨 위에 적는다.

## 참고
- `reference/rules.md`: 코드로 옮긴 게임 규칙 요약(환경, 명회로 중첩, 컨트롤 포트, 창고·코어, 정수 노드, 슬롯, 투입 대기)
- `reference/layout.md`: layout.json 형식과 좌표·회전 규칙
- `examples/`(플러그인은 저장소 최상위 `examples/`): 4번 협곡 데모(통과 / 실패), 무릉 파이프·브릿지 데모, `layout/`(초안 예시와 건설 안내서)
