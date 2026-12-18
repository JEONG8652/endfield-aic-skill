#!/usr/bin/env bash
# 스킬 패키지 빌드.
#   ./build_skill.sh            build/endfield-factory/ 와 build/endfield-factory.zip (claude.ai 업로드용)
#   ./build_skill.sh --install  위 빌드 + ~/.claude/skills/endfield-factory 에 설치(Claude Code)
set -euo pipefail
cd "$(dirname "$0")"
OUT=build/endfield-factory
rm -rf "$OUT" build/endfield-factory.zip
mkdir -p "$OUT/scripts" "$OUT/data" "$OUT/examples"
cp -r skill/endfield-factory/. "$OUT/"
cp -r src/endfield_factory "$OUT/scripts/"
find "$OUT/scripts" -name '__pycache__' -prune -exec rm -rf {} +
cp data/recipes.json data/regions.json data/machines.json data/bases.json "$OUT/data/"
cp LICENSE THIRD_PARTY_NOTICES "$OUT/"
cp examples/*.json "$OUT/examples/"
mkdir -p "$OUT/examples/layout" && cp examples/layout/*.json examples/layout/*.html "$OUT/examples/layout/"
# 동작 확인: 패키지 안에서 데모 검증
( cd "$OUT/scripts" && python3 -m endfield_factory.cli validate ../examples/canyon_demo_ok.json >/dev/null )
( cd build && python3 -c "import shutil; shutil.make_archive('endfield-factory', 'zip', '.', 'endfield-factory')" )
echo "빌드: $OUT, build/endfield-factory.zip"
if [[ "${1:-}" == "--install" ]]; then
  DEST="$HOME/.claude/skills/endfield-factory"
  rm -rf "$DEST"; mkdir -p "$(dirname "$DEST")"; cp -r "$OUT" "$DEST"
  echo "설치: $DEST"
fi
