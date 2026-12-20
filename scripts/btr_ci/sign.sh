#!/usr/bin/env bash
# This runner has never run Gradle or checked out the candidate revision.
set -euo pipefail
tools="$ANDROID_HOME/build-tools/35.0.0"
keystore="$RUNNER_TEMP/btr-signing.keystore"
output="$RUNNER_TEMP/signed/MyTVB-BTR-v$VERSION.apk"
umask 077
mkdir -p "$RUNNER_TEMP/signed"
trap 'rm -f -- "$keystore"' EXIT
printf '%s' "$BTR_ANDROID_KEYSTORE" | base64 --decode > "$keystore"
unset BTR_ANDROID_KEYSTORE
# The local 2.1.40.1 signer uses the Android debug keystore format.
# apksigner replaces the throwaway build-runner signature on the release variant.
"$tools/apksigner" sign --ks "$keystore" --ks-key-alias androiddebugkey \
  --ks-pass pass:android --key-pass pass:android --out "$output" "$RUNNER_TEMP/apk/app-release.apk"
rm -f -- "$output.idsig"
"$tools/apksigner" verify --print-certs "$output" > "$RUNNER_TEMP/cert.txt"
grep -Fx 'Signer #1 certificate SHA-256 digest: 5fae9029de98c6926c161f20d7189e9ebc7e3f32366e908897521e9fd8664909' "$RUNNER_TEMP/cert.txt"
"$tools/aapt" dump badging "$output" > "$RUNNER_TEMP/badging.txt"
grep -F "package: name='com.mytvb.speedboost.preview' versionCode='$CODE' versionName='$VERSION'" "$RUNNER_TEMP/badging.txt"
grep -Fx "application-label:'MyTVB-BTR'" "$RUNNER_TEMP/badging.txt"
if grep -q '^application-debuggable' "$RUNNER_TEMP/badging.txt"; then exit 1; fi
for abi in arm64-v8a armeabi-v7a x86 x86_64; do
  grep '^native-code:' "$RUNNER_TEMP/badging.txt" | grep -F "'$abi'" >/dev/null
done
sha256sum "$output"
echo "Verified signing certificate, application ID, ABI list and version $VERSION." >> "$GITHUB_STEP_SUMMARY"
