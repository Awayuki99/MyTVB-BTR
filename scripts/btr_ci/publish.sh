#!/usr/bin/env bash
# Run only from the trusted workflow revision. Never execute a file from the merge.
set -euo pipefail
candidate="$RUNNER_TEMP/candidate"
assets="$RUNNER_TEMP/assets"
mkdir -p "$assets"
if [[ "$REVISION" != "$GITHUB_SHA" ]]; then
  git fetch --no-tags "$candidate/update.bundle" refs/heads/btr-candidate
  test "$(git rev-parse FETCH_HEAD)" = "$REVISION"
  test "$(git rev-parse "$REVISION^1")" = "$GITHUB_SHA"
fi
git diff --exit-code "$GITHUB_SHA" "$REVISION" -- .github scripts/btr_ci
git show "$REVISION:version.json" > "$assets/version.json"
git show "$REVISION:RELEASE_NOTES.md" > "$RUNNER_TEMP/notes.md"
apk="MyTVB-BTR-v$VERSION.apk"
src="MyTVB-BTR-$VERSION-source.zip"
test "$(jq -er .version "$assets/version.json")" = "$VERSION"
test "$(jq -er .apk "$assets/version.json")" = "$apk"
git archive --format=zip --prefix="MyTVB-BTR-$VERSION/" -o "$assets/$src" "$REVISION"
cp "$RUNNER_TEMP/signed/$apk" "$assets/$apk"
printf '\nAPK SHA-256\n\n%s\n' "$(sha256sum "$assets/$apk" | cut -d' ' -f1)" >> "$RUNNER_TEMP/notes.md"
if [[ "$CHECK_ONLY" == true ]]; then
  echo "Rehearsal passed. No changes pushed or published." >> "$GITHUB_STEP_SUMMARY"
  exit 0
fi
test "$(git ls-remote origin refs/heads/main | cut -f1)" = "$GITHUB_SHA"
test -z "$(git ls-remote origin "refs/tags/$VERSION")"
# A retry can resume our own draft only. Never change an existing published release.
draft=$(gh api "repos/$GITHUB_REPOSITORY/releases?per_page=100" | jq -r --arg v "$VERSION" '.[] | select(.tag_name == $v) | .id')
if [[ -n "$draft" ]]; then
  gh api "repos/$GITHUB_REPOSITORY/releases/$draft" | jq -e --arg sha "$REVISION" '.draft and .target_commitish == $sha' >/dev/null
fi
git push origin "$REVISION:refs/heads/main"
if [[ -z "$draft" ]]; then
  draft=$(gh api --method POST "repos/$GITHUB_REPOSITORY/releases" -f tag_name="$VERSION" \
    -f target_commitish="$REVISION" -f name="MyTVB-BTR $VERSION" -F draft=true \
    -f body="$(cat "$RUNNER_TEMP/notes.md")" --jq '.id')
fi
for file in "$assets/"*; do
  name=$(basename "$file")
  endpoint="repos/$GITHUB_REPOSITORY/releases/$draft/assets"
  old=$(gh api "$endpoint" | jq -r --arg n "$name" '.[] | select(.name == $n) | .id')
  if [[ -n "$old" ]]; then
    gh api --method DELETE "repos/$GITHUB_REPOSITORY/releases/assets/$old"
  fi
  sha=$(sha256sum "$file" | cut -d' ' -f1)
  curl --fail-with-body --silent --show-error -H "Authorization: Bearer $GH_TOKEN" \
    -H 'Content-Type: application/octet-stream' --data-binary "@$file" \
    "https://uploads.github.com/$endpoint?name=$name" | jq -e --arg d "sha256:$sha" '.state == "uploaded" and .digest == $d' >/dev/null
done
test "$(git ls-remote origin refs/heads/main | cut -f1)" = "$REVISION"
gh api --method PATCH "repos/$GITHUB_REPOSITORY/releases/$draft" -F draft=false -F prerelease=false -f make_latest=true --jq '.html_url' >> "$GITHUB_STEP_SUMMARY"
for attempt in 1 2 3 4 5; do
  url="https://github.com/$GITHUB_REPOSITORY/releases/latest/download"
  if curl -fsSL "$url/version.json" -o "$RUNNER_TEMP/live.json" && cmp "$assets/version.json" "$RUNNER_TEMP/live.json" &&
     curl -fsSL "$url/$apk" -o "$RUNNER_TEMP/live.apk" && cmp "$assets/$apk" "$RUNNER_TEMP/live.apk"; then
    echo "Latest version.json and APK verified." >> "$GITHUB_STEP_SUMMARY"
    exit 0
  fi
  sleep 10
done
echo "Published but Latest verification failed." >&2
exit 1
