# endfield-aic-skill

명일방주 엔드필드(Arknights: Endfield) 공장(AIC) 계획 도구입니다. 목표 생산량으로 설비 대수·유량·전력·지역 채취 상한을 계산하고(`rates`), Claude가 격자 배치(layout.json)를 직접 짜면서 검증기(`validate`)의 오류·점수를 보고 고쳐 나가도록 돕고(`ports`·`route`·`poles`, 선택형 자동 초안 `draft`), 게임에서 따라 지을 단계별 건설 안내서(`guide`, HTML 한 파일)를 만듭니다. Python 표준 라이브러리만 씁니다(3.13에서 테스트, scipy가 있으면 rates가 자동으로 사용).

## 설치

### Claude Code 플러그인(스킬 + MCP 서버)
```
/plugin marketplace add jeong8652/endfield-aic-skill
/plugin install endfield-factory@endfield-aic
```
설치하면 스킬 `endfield-factory`와 MCP 서버 `endfield`(도구 `rates`, `validate`, `ports`, `route`, `poles`, `draft`, `guide`, `render`)가 함께 들어옵니다. MCP 서버는 `python3`로 실행합니다. 자세한 내용은 `docs/08_plugin.md`를 보세요.

### claude.ai 스킬
```
./build_skill.sh            # build/endfield-factory.zip 을 만든다 → claude.ai 설정의 스킬에 업로드
./build_skill.sh --install  # ~/.claude/skills/endfield-factory 에 설치(플러그인 없이 Claude Code 에서 쓸 때)
```

### 명령줄
```
PYTHONPATH=src python3 -m endfield_factory.cli --help
```

## 구성
- `data/`: 레시피·지역 채취 상한(`recipes.json`, `regions.json`, 원본은 `source/`의 문서)과 설비 크기·포트(`machines.json`)
- `src/endfield_factory/`: 계산기, 검증기, 도우미, 안내서, MCP 서버
- `skill/endfield-factory/`: 스킬 설명(SKILL.md)과 규칙·형식 참고 문서
- `examples/`: 검증 데모와 배치·안내서 예시
- `docs/`: 설계·조사 기록

## 라이선스
이 저장소의 코드와 문서는 MIT 라이선스입니다(`LICENSE`, Copyright (c) 2026 JEONG8652). 함께 들어 있는 다른 프로젝트의 고지는 `THIRD_PARTY_NOTICES`에 있습니다.

## 참고한 프로젝트
설비 크기·포트 데이터는 [IndustrialPlanner](https://github.com/hsyhhssyy/IndustrialPlanner)에서 가져왔고, 계산 결과는 [endfield-calc](https://github.com/jambochen/endfield-calc)와 대조했습니다. 두 프로젝트 모두 MIT 라이선스이며, 고지 전문은 `THIRD_PARTY_NOTICES`에 있습니다. 게임 데이터의 권리는 원저작자에게 있습니다.
