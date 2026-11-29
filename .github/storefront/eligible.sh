set -euo pipefail
repo="repos/$GITHUB_REPOSITORY"
test "$(gh api "$repo/branches/main" --jq 'select(.protected).commit.sha')" = "$GITHUB_SHA"
test "$(gh api "$repo/commits/$GITHUB_SHA" --jq '.parents[0].sha')" = "$BEFORE"
pr=$(gh api "$repo/commits/$GITHUB_SHA/pulls" | jq -er --arg sha "$GITHUB_SHA" '
  map(select(.base.ref=="main" and .merged_at and .merge_commit_sha==$sha)) |
  if length==1 then .[0].number else error("Expected one merged PR") end')
detail=$(gh api "$repo/pulls/$pr")
jq -e --arg allowed "$MERGERS" --arg sha "$GITHUB_SHA" '
  .merged and .merge_commit_sha==$sha and .merged_by.type=="User" and
  (.merged_by.login as $m | $allowed | split(",") | index($m)!=null)
' <<<"$detail" >/dev/null
head=$(jq -er .head.sha <<<"$detail")
author=$(jq -er .user.login <<<"$detail")
count=$(jq -er .changed_files <<<"$detail")
gh api --paginate --slurp "$repo/pulls/$pr/files?per_page=100" |
  jq -e --argjson count "$count" 'flatten | length==$count and length>0 and
    all(.[]; (.filename | startswith("src/store-front/")) and
    ((.previous_filename // .filename) | startswith("src/store-front/")))' >/dev/null
gh api --paginate --slurp "$repo/pulls/$pr/reviews?per_page=100" |
  jq -e --arg head "$head" --arg author "$author" 'flatten |
    map(select(.state!="COMMENTED" and .state!="PENDING")) | group_by(.user.login) |
    any(.[]; max_by(.id) | .state=="APPROVED" and .commit_id==$head and
        .user.type=="User" and .user.login!=$author and
        (.author_association=="MEMBER" or .author_association=="OWNER" or .author_association=="COLLABORATOR"))' >/dev/null
