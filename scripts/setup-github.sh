#!/usr/bin/env bash
# 🏷 라벨 · 마일스톤을 이 저장소 기준으로 맞추기 (다시 실행해도 안전)
# 준비: GitHub CLI 설치 후 `gh auth login` · 실행: 저장소 폴더에서 `bash scripts/setup-github.sh`
# 기준: AGENTS.md 2장 (파트 이름) · CONTRIBUTING.md (라벨 표)
set -e

repo=${GH_REPO:-$(gh repo view --json nameWithOwner -q .nameWithOwner)}
export GH_REPO="$repo"
label() { gh label create "$1" --color "$2" --description "$3" --force >/dev/null && echo "🏷 $1"; }
rename() { gh label edit "$1" --name "$2" >/dev/null 2>&1 && echo "↪ $1 → $2" || true; }
drop() { gh label delete "$1" --yes >/dev/null 2>&1 && echo "🗑 $1" || true; }

# 파트 (예전 한국어 이름 → 파트 이름)
rename "공기·청정" "air-clean"
rename "온습도" "temp-humid"
rename "통합·관제" "integration"
rename "공통" "common"
label "air-clean"   "5B9BD5" "🌬 공기·청정 · 차압 · 팬 · 필터 · 먼지 · 임건우"
label "temp-humid"  "ED7D31" "🌡 온습도 · 제습 · 재가열 · 가습 · 허남현"
label "integration" "7030A0" "🧩 통합·관제 · 파이 · 관제 · 출입 · 전기 · 구조 · 박지원"
label "common"      "A5A5A5" "공통 · 전원 · 배선 · 부품 · 핀 · 결정"

# 종류
label "bug"      "D73A4A" "동작 오류"
label "feature"  "0E8A16" "새 기능 · 새 스케치"
label "docs"     "0075CA" "문서 · 기록"
label "hardware" "FBCA04" "배선 · 부품 · 기구"
label "data"     "1D76DB" "측정 데이터"
label "question" "D876E3" "기술 질문 · 논의"

# 단계 (마일스톤과 같음)
label "0차" "FFE699" "전기 작업"
label "1차" "F4B183" "센서 측정"
label "2차" "9DC3E6" "제어 · 통합 · 우드락"
label "3차" "A9D18E" "본체 · 시연"

# 쓰지 않는 GitHub 기본 라벨
for l in documentation enhancement duplicate "good first issue" "help wanted" invalid wontfix accessibility; do drop "$l"; done

# 마일스톤 (제목으로 찾아 고치고, 없으면 만듦)
ms() {
  local title="$1" desc="$2" due="$3"
  local num
  num=$(gh api "repos/$repo/milestones?state=all&per_page=100" -q ".[] | select(.title==\"$title\") | .number")
  if [ -n "$num" ]; then
    if [ -n "$due" ]; then
      gh api -X PATCH "repos/$repo/milestones/$num" -f description="$desc" -f due_on="$due" >/dev/null
    else
      gh api -X PATCH "repos/$repo/milestones/$num" -f description="$desc" -F due_on=null >/dev/null
    fi
  else
    gh api "repos/$repo/milestones" -f title="$title" -f description="$desc" ${due:+-f due_on="$due"} >/dev/null
  fi
  echo "🎯 $title"
}
ms "0차 전기" "전원 · 전기 부품 · 배선 (배선도 v3.5) · 전기 부품 도착 뒤 박지원 주도로 3명 진행 · 완료 시 v0.1" ""
ms "1차 측정" "센서별 단독 측정 · 1/15 1차 목표 (청정 구역 구성 · 차압 / 기화식 가습기) · 완료 시 v0.2" "2027-01-15T23:59:59Z"
ms "2차"      "차압 · 온습도 제어 · 통합 · 우드락으로 전체 구성 · 완료 시 v0.3" "2027-02-28T23:59:59Z"
ms "3차"      "본체 제작 · 전체 통합 · 시연 · 캡스톤 디자인 · 완료 시 v1.0" ""

# ⚙️ 저장소 설정 · 보호 규칙 (저장소 관리자 계정 · 박지원)
gh api -X PATCH "repos/$repo" \
  -f description="클린룸 환경 자동 유지 및 통합 관제 시스템 · Cleanroom environment auto-maintenance & integrated monitoring (Arduino Mega + Raspberry Pi 4)" \
  -f homepage="https://newvvi.github.io/2026_27_CLEANROOM-ENV-CONTROL/3d/cleanroom_3d_editor.html" \
  -F has_wiki=false -F has_projects=false \
  -F allow_merge_commit=true -F allow_squash_merge=false -F allow_rebase_merge=false \
  -F delete_branch_on_merge=false >/dev/null && echo "⚙️ 설명 · 홈페이지 · Wiki/Projects 끔 · merge commit만 · 자동 삭제 끔"
gh api -X PUT "repos/$repo/topics" \
  -f "names[]=cleanroom" -f "names[]=iot" -f "names[]=arduino" -f "names[]=raspberry-pi" \
  -f "names[]=environment-monitoring" -f "names[]=differential-pressure" -f "names[]=student-project" >/dev/null && echo "🏷 주제 태그"

# 보호 규칙: 이름으로 찾아 고치고, 없으면 만듦 (관리자는 우회 가능)
ruleset() {
  local name="$1" body="$2" id
  id=$(gh api "repos/$repo/rulesets" -q ".[] | select(.name==\"$name\") | .id")
  if [ -n "$id" ]; then
    echo "$body" | gh api -X PUT "repos/$repo/rulesets/$id" --input - >/dev/null
  else
    echo "$body" | gh api -X POST "repos/$repo/rulesets" --input - >/dev/null
  fi
  echo "🔒 $name"
}
ruleset "main 보호" '{"name":"main 보호","target":"branch","enforcement":"active",
 "conditions":{"ref_name":{"include":["~DEFAULT_BRANCH"],"exclude":[]}},
 "bypass_actors":[{"actor_id":5,"actor_type":"RepositoryRole","bypass_mode":"always"}],
 "rules":[{"type":"deletion"},{"type":"non_fast_forward"},
  {"type":"pull_request","parameters":{"required_approving_review_count":1,"dismiss_stale_reviews_on_push":false,
   "require_code_owner_review":true,"require_last_push_approval":false,"required_review_thread_resolution":false}}]}'
ruleset "파트 브랜치 보호" '{"name":"파트 브랜치 보호","target":"branch","enforcement":"active",
 "conditions":{"ref_name":{"include":["refs/heads/part/*"],"exclude":[]}},
 "bypass_actors":[{"actor_id":5,"actor_type":"RepositoryRole","bypass_mode":"always"}],
 "rules":[{"type":"deletion"},{"type":"non_fast_forward"}]}'

echo "✅ 완료"
