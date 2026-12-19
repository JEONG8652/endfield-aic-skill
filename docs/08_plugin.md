# 08. Claude Code 플러그인 / MCP 서버 (5단계)

## 구성
저장소 최상위가 곧 플러그인입니다.

| 파일 | 역할 |
| --- | --- |
| `.claude-plugin/plugin.json` | 플러그인 `endfield-factory`: 스킬 폴더(`./skill/`)와 MCP 서버 `endfield` 등록 |
| `.claude-plugin/marketplace.json` | 마켓플레이스 `endfield-aic`(플러그인 1개, source `./`) |
| `src/endfield_factory/mcp_server.py` | stdio MCP 서버(표준 라이브러리, 줄 단위 JSON-RPC 2.0) |

MCP 서버는 `python3 -m endfield_factory.mcp_server`로 뜨고, `PYTHONPATH=${CLAUDE_PLUGIN_ROOT}/src`로 패키지를 찾습니다. 데이터는 `data/`(패키지 기준 `../../data`)에서 읽습니다.

## 도구
efcli 명령과 1:1이고, 같은 함수를 같은 인자로 실행해 화면 출력을 그대로 돌려줍니다.

| 도구 | 필수 인자 | 선택 인자 |
| --- | --- | --- |
| `rates` | | `region`, `target[]`, `maximize[]`, `supply[]`, `forbid[]`, `no_split_forge`, `no_power_balance`, `json`, `save_json`(JSON 결과 저장 경로) |
| `validate` | `layout` | `json` |
| `ports` | `layout` | `uid`, `json` |
| `route` | `layout`, `from`, `to` | `lane`, `item`, `id`, `rate`, `add`, `out` |
| `poles` | `layout` | `add`, `out` |
| `split` | `layout`, `from`, `to[]` | `item`, `total`, `out` |
| `insert` | `layout`, `line`, `rate` | `near`, `out` |
| `draft` | `request` | `out`, `from_rates`, `region` |
| `guide` | `layout` | `out` |
| `render` | `layout` | `out` |

- 경로는 절대 경로를 권합니다. 상대 경로는 `CLAUDE_PROJECT_DIR`(없으면 서버의 현재 폴더) 기준입니다.
- `isError`는 실행 자체가 잘못된 경우(인자 오류, 파일 없음, 경로를 못 찾음 등)에만 켭니다. `validate`·`render`의 "검증 실패"와 `rates`의 "해 없음"은 정상 결과로 돌려줍니다.
- 모르는 인자는 거부합니다(오타를 조용히 무시하지 않기 위해).

## 설치
```
/plugin marketplace add jeong8652/endfield-aic-skill   # 비공개 저장소이므로 GitHub 인증이 필요
/plugin install endfield-factory@endfield-aic
```
로컬 사본으로는 `/plugin marketplace add <저장소 경로>`도 됩니다.

## 확인한 것
- `claude plugin validate .`: 매니페스트·마켓플레이스 통과. 공개 디렉터리 제출용 검사에서 걸리던 README·LICENSE는 추가했습니다.
- 임시 설정 폴더에 마켓플레이스 추가 → 설치 → `claude plugin details`로 스킬 1개, MCP 서버 1개 확인. 설치된 캐시 사본에서 서버를 띄워 `initialize`와 `rates` 호출 확인.
- `tests/test_mcp_server.py`: 프로토콜(initialize·tools/list·알림·파싱 오류), 도구(검증 통과/실패, 인자 오류, rates 저장, ports→route→poles→validate→guide를 도구로만 수행), 플러그인과 같은 방식의 하위 프로세스 왕복.

## 실행 명령
`python3`로 둡니다. 재희 님 Windows PC에서 `python`과 `python3`가 모두 되고 `py`는 안 된다는 것을 확인했습니다(2026-12-18). macOS·Linux에서도 `python3`가 기본입니다. 다른 PC에서 `python3`가 없으면 `plugin.json`의 `command`를 `python`으로 바꾸면 됩니다.

## 라이선스
MIT, 저작권자 JEONG8652, 2026(재희 님 결정 2026-12-18). 저장소 최상위 `LICENSE`, `plugin.json`의 `license: "MIT"`, README에 표기했습니다. 스킬 zip에도 `LICENSE`와 `THIRD_PARTY_NOTICES`를 넣습니다.
