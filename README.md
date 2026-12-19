# endfield-aic-skill

명일방주 엔드필드(Arknights: Endfield)의 공장(AIC) 계획을 Claude와 함께 짜는 스킬과 도구입니다.

- **비율 계산(`rates`)**
  - 목표 생산량으로 공정별 설비 대수, 가동률, 벨트·파이프 줄 수, 전력, 지역 채취 상한 대비 사용량을 계산합니다.
  - 최소 생산량(`target`)뿐 아니라, 가진 원자재 안에서 최대로 뽑는 계획(`maximize`)도 풉니다.
- **배치(`validate` + 도우미)**
  - Claude가 격자 배치(`layout.json`)를 직접 짭니다.
  - 검증기가 오류와 점수를 돌려줍니다. 오류에는 문제 칸과 고치는 방법이 붙습니다.
  - Claude는 그 결과를 보고 배치를 고치며 반복합니다.
  - 포트 칸 확인(`ports`), 벨트·파이프 경로 찾기(`route`), 전력 기둥 자리 제안(`poles`)은 필요할 때 쓰는 도우미입니다. 처음 출발점이 필요하면 자동 초안(`draft`)도 쓸 수 있습니다.
- **건설 안내서(`guide`)**
  - 최종 배치를 게임에서 그대로 따라 지을 수 있는 HTML 파일 하나로 만듭니다.
  - 순서는 전력 기둥 → 설비(위치·방향·레시피) → 벨트·파이프(칸 묶음·브릿지 위치)입니다.
  - 단계별로 넘기며 체크 표시를 할 수 있습니다.

원칙은 하나입니다. **숫자와 좌표는 코드가 내고, 배치는 검증기를 통과해야만 결과로 냅니다.** Claude가 비율이나 좌표를 머리로 계산해 답하지 않습니다.

## 필요한 것

- **Python 3:** 표준 라이브러리만 씁니다. 3.13에서 테스트했습니다.
  - Claude Code 플러그인의 MCP 서버는 `python3` 명령으로 실행합니다.
  - Windows에서 `python3`가 없으면 `.claude-plugin/plugin.json`의 `command`를 `python`으로 바꿔 주세요.
- **scipy:** 선택입니다. 있으면 `rates`가 자동으로 쓰고, 없으면 내장 풀이기를 씁니다.

## 설치

### 방법 1. Claude Code 플러그인 (권장)

Claude Code에서 다음을 실행합니다.

```
/plugin marketplace add jeong8652/endfield-aic-skill
/plugin install endfield-factory@endfield-aic
```

- 스킬 `endfield-factory`와 MCP 서버 `endfield`가 함께 설치됩니다. 설치 뒤 Claude Code를 다시 시작하세요.
- 저장소가 비공개인 동안에는 이 저장소에 접근할 수 있는 GitHub 인증이 필요합니다.
- 로컬 사본으로 설치할 때는 `/plugin marketplace add <저장소 경로>`를 씁니다.

### 방법 2. claude.ai 스킬 (zip 업로드)

```
./build_skill.sh
```

- `build/endfield-factory.zip`이 만들어집니다. 안에는 스킬 설명, 도구 코드, 데이터, 예시, 라이선스가 들어 있습니다.
- claude.ai 설정의 스킬(Skills) 메뉴에서 이 zip을 업로드합니다.
- 스킬이 스크립트를 실행하려면 코드 실행 기능이 켜져 있어야 합니다.

### 방법 3. 플러그인 없이 Claude Code 개인 스킬로

```
./build_skill.sh --install
```

`~/.claude/skills/endfield-factory`에 설치됩니다. MCP 도구 없이 스킬이 스크립트를 직접 실행합니다.

### 명령줄로 직접 쓰기

```
PYTHONPATH=src python3 -m endfield_factory.cli --help
```

## 사용법

### 대화 예시

플러그인이나 스킬을 설치한 뒤 Claude에게 평소 말로 요청하면 됩니다.

1. **비율 계산**
   > 무릉에서 고급 야침 주사약을 분당 5개 만들고 싶어. 필요한 설비랑 전력 계산해 줘.

   Claude가 `rates`를 실행해 공정 표를 보여 줍니다. 표에는 설비, 레시피, 대수, 가동률, 줄 수, 전력이 들어갑니다. 원자재 사용량과 지역 상한, 남는 양, 병목, 전력 수지도 함께 나옵니다.

   > 페리움 광석이랑 전력 남는 걸로 작동 부품을 최대한 많이 뽑으려면?

   이런 요청은 `maximize`로 풉니다. 외부 공급(`supply`)이나 쓰지 않을 설비(`forbid`)도 말로 지정할 수 있습니다.

2. **배치**
   > 이 계획으로 배치 짜 줘.

   Claude가 공정을 모듈로 나누고 다음 과정을 반복합니다.
   1. `layout.json`을 씁니다.
   2. `ports`·`route`·`poles`로 포트 칸, 경로, 전력 기둥을 채웁니다.
   3. `validate`로 검증합니다.
   4. 오류가 0이 되면 검증기가 짚은 "고칠 곳"을 위에서부터 하나씩 고치고, `--prev`로 이전 안과 층 비교해 나아진 안만 받아들입니다.

   결과로 검증 결과, 층 비교 값과 효율, 처음 안 대비 개선 폭을 알려 줍니다.

3. **건설 안내서**
   > 게임에서 따라 지을 수 있게 안내서 만들어 줘.

   `guide`가 HTML 파일 하나를 만듭니다. 브라우저로 열면 왼쪽에 격자 그림, 오른쪽에 단계 목록이 나옵니다. ←/→ 키로 넘기고, 체크 표시는 브라우저에 저장됩니다.

### 도구

| 도구 | 하는 일 |
| --- | --- |
| `rates` | 목표 PPM → 설비 대수·가동률·줄 수·전력·지역 채취 상한. `target`(하한), `maximize`(최대화), `supply`(외부 공급), `forbid`(금지 레시피·설비) |
| `validate` | `layout.json` 검증. 오류·경고마다 문제 칸과 고치는 방법을 붙입니다. 층 비교(오류 → 목표 미달 → 규칙 감점 → 면적 → 줄 칸 → 다리·기둥), 효율(면적 배율·활용률·줄 배율), 고칠 곳 목록(빈 사각형·빈 행·열·멀리 떨어진 짝·돌아가는 줄)과 글자 지도를 내고, 참고값으로 점수 `cost`도 냅니다. `--prev 이전.json`이면 이전 시도와 비교합니다 |
| `ports` | 설비 포트 목록. 줄이 시작·끝나야 할 칸, 방향, 연결 여부 |
| `route` | 두 끝점(`uid:포트`, `x,y`, `edge`) 사이 벨트·파이프 경로. 필요하면 브릿지를 넣고, `add`로 `layout.json`에 바로 추가 |
| `poles` | 전력 기둥 자리 제안. `add`로 바로 추가 |
| `split` | 한 출력을 분류기·컨트롤 포트로 여러 설비에 나누기(받는 설비 바로 앞에 컨트롤 포트) |
| `insert` | 이미 깐 줄의 직선 칸에 컨트롤 포트 끼우기 |
| `draft` | (선택) 자동 초안. 요청 JSON 또는 `rates` 결과에서 시작 |
| `guide` | 단계별 건설 안내서 HTML. 오른쪽 패널에 전체 입력·전체 출력(품목별 PPM) |
| `render` | SVG 그림과 좌표표·검증 결과(Markdown). 줄은 포트 면에서 시작해 화살촉이 설비에 닿고, 포트는 삼각형(입력 초록·출력 빨강, 파이프는 파란 테), 암관은 link와 짝 점선을 그립니다. 창고 출력 포트와 코어 출력 포트에는 꺼내는 품목을 적습니다(출력 포트는 양을 정할 수 없음). 브라우저에서 설비·줄을 누르면 정보 상자가 뜹니다 |

- **비교 기준:** 층 비교가 기준이고, `cost`는 참고값입니다(`src/endfield_factory/feedback.py`).
- **점수:** `cost` = 사용 면적 + 벨트 칸 + 파이프 칸 + 6×브릿지 + 4×전력 기둥 + 50×부지 경계에 걸친 설비 + 30×테두리 설비 + 50×테두리 암관 + 2×명회로 영역 낭비 칸 + 50×자연채취 출구 과다 + 100×목표 미달 PPM.
- **거점·창고:** `layout.json`에 `"base"`(거점)를 적으면 부지·테두리 규칙과 창고·코어 규칙이 검사됩니다. 코어는 뺄 수 없고, 최종 생산품은 창고로 넣어야 합니다. 창고와 오가는 벨트는 창고 입력·출력 포트를 창고 입출력 라인에 붙여 씁니다. 같은 지역의 거점은 창고를 공유합니다(`docs/09_bases.md`).
- **형식과 규칙:** `layout.json` 형식은 `skill/endfield-factory/reference/layout.md`에, 코드로 옮긴 게임 규칙은 `skill/endfield-factory/reference/rules.md`에 있습니다.
- **명령줄:** 같은 도구를 `efcli <도구>`로도 쓸 수 있습니다. 예: `python3 -m endfield_factory.cli validate layout.json`.

### 예시 파일

- `examples/canyon_demo_ok.json` / `canyon_demo_fail.json`: 4번 협곡 검증 데모(통과 / 실패)
- `examples/muleung_demo_ok.json`: 무릉 파이프·브릿지 데모
- `examples/layout/`: 자동 초안 예시와 건설 안내서
  - `canyon_battery_6.guide.html`: 협곡 배터리
  - `muleung_injection_5.guide.html`: 무릉 고급 야침 주사약 5/분

## 데이터 갱신

레시피와 채취 상한의 원본은 `source/`의 Markdown 문서입니다. `data/*.json`은 여기서 변환해 만듭니다.

| 원본 | 내용 | 변환 결과 |
| --- | --- | --- |
| `source/endfieldrecipies.md` | 레시피·설비·물류 표 | `data/recipes.json` |
| `source/muleung_extraction_limits.md` | 지역별 채취 상한 | `data/regions.json` |

갱신 순서:

1. `source/`의 md 파일을 고칩니다.
2. `python3 tools/convert_md.py --check`로 파일을 쓰지 않고 검증만 해 봅니다.
3. `python3 tools/convert_md.py`로 변환합니다. 실패 항목이 있으면 종료 코드 1로 끝납니다.
4. `docs/convert_report.md`를 확인합니다. 누락, 파싱 실패, 원본 내부 수치 불일치, 해석 플래그가 정리됩니다. 원본이 어긋나도 임의로 고치지 않고 보고서에 올립니다.
5. `python3 -m pytest -q tests`로 테스트를 돌립니다.
6. 스킬 zip을 쓰는 경우 `./build_skill.sh`로 다시 빌드합니다.

설비 크기·포트(`data/machines.json`)는 IndustrialPlanner에서 한 번 가져온 값입니다. 게임에서 확인한 설비에는 `verified.in_game: true`가 붙어 있습니다. 다시 가져올 때는 `tools/import_industrialplanner.py`를 씁니다(`--help` 참고).

## 저장소 구성

| 경로 | 내용 |
| --- | --- |
| `.claude-plugin/` | 플러그인·마켓플레이스 매니페스트 |
| `skill/endfield-factory/` | 스킬 설명(`SKILL.md`)과 규칙·형식 참고 문서 |
| `src/endfield_factory/` | 계산기, 검증기, 도우미, 안내서, MCP 서버 |
| `data/` | 변환된 데이터와 거점(공장 부지) 크기 참고 값(`bases.json`, `docs/09_bases.md`) |
| `source/` | 데이터 원본 문서 |
| `tools/` | 변환·가져오기·대조 스크립트 |
| `examples/` | 데모와 예시 |
| `docs/` | 설계·조사 기록(플러그인은 `docs/08_plugin.md`) |
| `tests/` | 테스트(`python3 -m pytest -q tests`) |

## 라이선스

이 저장소의 코드와 문서는 MIT 라이선스입니다(`LICENSE`, Copyright (c) 2026 JEONG8652). 함께 들어 있는 다른 프로젝트의 고지는 `THIRD_PARTY_NOTICES`에 있습니다. 게임 데이터의 권리는 원저작자에게 있습니다.

## 참고한 프로젝트

- [IndustrialPlanner](https://github.com/hsyhhssyy/IndustrialPlanner) (MIT): 설비 크기·포트 데이터를 가져왔습니다.
- [endfield-calc](https://github.com/jambochen/endfield-calc) (MIT): 비율 계산 결과를 대조했습니다.
- [anak1st/endfield-aic](https://github.com/anak1st/endfield-aic): 거점 크기를 IndustrialPlanner 값과 대조했습니다(수치만 참고, 코드·문서는 가져오지 않음).
