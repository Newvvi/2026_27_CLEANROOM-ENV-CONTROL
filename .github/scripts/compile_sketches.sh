#!/usr/bin/env bash
# 메가 스케치를 모두 컴파일해요 — firmware/ 안에서 "폴더 이름.ino"인 것 전부 (업로드는 안 해요)
# 내 컴퓨터에서 돌리기: bash .github/scripts/compile_sketches.sh   (arduino-cli · Git Bash)
set -uo pipefail
cd "$(git rev-parse --show-toplevel)" || exit 1

FQBN="${FQBN:-arduino:avr:mega}"
log="$(mktemp)"
trap 'rm -f "$log"' EXIT
ok=0 bad=0 skipped=0

note() { # note 종류 파일 글
  if [ "${GITHUB_ACTIONS:-}" = true ]; then echo "::$1 file=$2::$3"; fi
}

while IFS= read -r -d '' ino; do
  dir="$(dirname "$ino")"
  [ "$(basename "$dir")" = "$(basename "$ino" .ino)" ] || continue # 폴더 이름과 다르면 repo_check.py가 알려 줘요
  if arduino-cli compile --fqbn "$FQBN" "$dir" >"$log" 2>&1; then
    ok=$((ok + 1))
    echo "✅ $dir"
    grep -E 'Sketch uses|Global variables use' "$log" | sed 's/^/   /'
    continue
  fi
  # #include <이름.h>에서 못 찾은 것은 코드 잘못이 아니라 이 검사에 라이브러리를 안 적은 것
  lib="$(grep -B3 -A3 'No such file or directory' "$log" | grep -oE '#include *<[^>]+>' | head -1)"
  if [ -n "$lib" ]; then
    skipped=$((skipped + 1))
    msg="$lib 라이브러리가 검사 목록에 없어서 건너뛰었어요 → .github/workflows/code-check.yml의 LIBS에 더해요"
    echo "⏭ $dir · $msg"
    note warning "$ino" "$msg"
    continue
  fi
  bad=$((bad + 1))
  echo "❌ $dir"
  sed 's/^/   /' "$log"
  note error "$ino" "컴파일이 안 돼요 · 첫 오류: $(grep -m1 -E 'error:' "$log" || tail -1 "$log")"
done < <(git ls-files -z 'firmware/*.ino')

echo
echo "통과 $ok · 실패 $bad · 건너뜀 $skipped"
[ "$bad" -eq 0 ]
