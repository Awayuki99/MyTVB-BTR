"""Prepare a tested Git merge, without pushing or invoking upstream build scripts."""
import json
import os
import re
import subprocess
import tempfile
import urllib.request
from pathlib import Path

UPSTREAM = "qianxuntudou-ops/MyTVB"
FORK = "Awayuki99/MyTVB-BTR"
GRADLE = "app/build.gradle.kts"
OWNER_FILES = [".github", "scripts/btr_ci", "scripts/verify_release_assets.sh",
               "README.md", "SYNC.md", "RELEASE_NOTES.md", "CHANGELOG.md", "version.json"]
PLAYER = "app/src/main/java/com/mytvb/feature/player/"
CODES = r"(?m)^([ \t]*versionCode[ \t]*=[ \t]*)([0-9]+)[ \t]*$"
NAMES = r'(?m)^([ \t]*versionName[ \t]*=[ \t]*)"([0-9.]+)"[ \t]*$'


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def git(*args):
    return subprocess.check_output(["git", *args]).decode().replace("\r\n", "\n").rstrip("\n")


def ancestor(a, b):
    result = subprocess.run(["git", "merge-base", "--is-ancestor", a, b])
    require(result.returncode in (0, 1), "Cannot compare revisions")
    return result.returncode == 0


def log(text):
    print(text, flush=True)
    if "GITHUB_STEP_SUMMARY" in os.environ:
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
            print(text, file=f)


def latest(repo):
    url = f"https://api.github.com/repos/{repo}/releases/latest"
    req = urllib.request.Request(url, headers={"Authorization": "Bearer " + os.environ["GH_TOKEN"]})
    with urllib.request.urlopen(req, timeout=30) as r:
        data = json.load(r)
    require(not data["prerelease"] and not data["draft"], "Expected a public stable release")
    return data["tag_name"]


def numeric(version):
    require(re.fullmatch(r"[0-9]+(?:\.[0-9]+){2,3}", version), "Unexpected version: " + version)
    return tuple(map(int, version.split(".")))


def versions(source):
    names, codes = re.findall(NAMES, source), re.findall(CODES, source)
    require(len(names) == len(codes) == 1, "Unexpected Gradle version declarations")
    return names[0][1], int(codes[0][1])


def set_version(source, name, code):
    versions(source)
    source = re.sub(CODES, lambda m: m[1] + str(code), source)
    return re.sub(NAMES, lambda m: m[1] + '"' + name + '"', source)


def merge_gradle(base, ours, theirs):
    # Only undo fork version bumps. Any other overlapping change needs human review.
    ours = set_version(ours, *versions(base))
    with tempfile.TemporaryDirectory() as d:
        paths = [Path(d) / n for n in ("fork", "base", "upstream")]
        for p, content in zip(paths, (ours, base, theirs)):
            p.write_bytes((content + "\n").encode())
        result = subprocess.run(["git", "merge-file", "-p", *paths], stdout=subprocess.PIPE)
        require(result.returncode == 0, f"Conflict in {GRADLE} outside version fields")
        return result.stdout.decode()


def check_wiring():
    for path, tokens in {
        GRADLE: ['"com.mytvb.speedboost.preview"', 'appName.set("MyTVB-BTR")'],
        PLAYER + "SeamlessDashMediaSourceFactory.kt": ["BtrParallelDataSourceFactory", "BtrDashChunkSourceFactory"],
        PLAYER + "VideoPlayerDashMediaSourceFactory.kt": ["BtrCdnResolver.expand", "SeamlessDashMediaSourceFactory"],
        PLAYER + "VideoPlayerStreamResolver.kt": ["BtrParallelDataSourceFactory"],
        PLAYER + "VideoPlayerCdnFailoverDataSource.kt": ["BTR_ROUTE_FLAG", "BtrRouteProvider"],
        PLAYER + "VideoPlayerViewModel.kt": ["BtrHttpDispatcher.create"],
        PLAYER + "PlayerInstancePool.kt": ["BtrSettingsStore.load()"],
        PLAYER + "view/MyPlayerSettingView.kt": ["ITEM_BTR", "ITEM_DM_DENSITY"],
        PLAYER + "view/MyPlayerView.kt": ["BtrPlaybackClock.update", "BtrRuntimeDiagnostics"],
        PLAYER + "danmaku/DanmakuModels.kt": ["DanmakuDensity"],
        "app/src/main/java/com/mytvb/feature/settings/SettingsFragment.kt": ["buttonSettingBtr", "KEY_DM_DENSITY"],
        "app/src/main/res/layout/fragment_settings.xml": ["button_setting_btr"],
        "app/src/main/res/layout-port/fragment_settings.xml": ["button_setting_btr"],
        "app/src/main/res/values/strings.xml": ['name="app_name">MyTVB-BTR<'],
        "app/src/main/java/com/mytvb/core/common/update/ApkUpdater.kt": [
            'GITHUB_OWNER = "Awayuki99"', 'GITHUB_REPO = "MyTVB-BTR"'],
    }.items():
        text = Path(path).read_text(encoding="utf-8")
        for token in tokens:
            require(token in text, f"Missing {token} in {path}")
    for path in (PLAYER + "btr/BtrDownloader.kt", PLAYER + "btr/BtrSettingsStore.kt",
                 "app/src/main/assets/licenses/BTR-MIT.txt", "app/src/main/assets/licenses/BTR-Desktop-MIT.txt"):
        require(Path(path).is_file(), "Missing " + path)


def prepare_merge(up, version, day):
    base = git("merge-base", "HEAD", up)
    original = git("show", "HEAD:" + GRADLE)
    current, code = versions(original)
    incoming = git("show", up + ":" + GRADLE)
    name, upcode = versions(incoming)
    require(name == version and len(numeric(name)) == 3, "Upstream tag and Gradle disagree")
    fork_version = version + ".1"
    require(numeric(fork_version) > numeric(current), "Refusing a downgrade or duplicate release")
    merged = merge_gradle(git("show", base + ":" + GRADLE), original, incoming)
    data = json.loads(git("show", up + ":version.json"))
    require(data["version"] == version and isinstance(data["notes"], str), "Bad upstream version.json")
    result = subprocess.run(["git", "merge", "--no-commit", "--no-ff", up])
    require(result.returncode in (0, 1) and git("rev-parse", "MERGE_HEAD") == up, "Merge failed")
    git("restore", "--source=HEAD", "--staged", "--worktree", "--", *OWNER_FILES, GRADLE)
    conflicts = git("diff", "--name-only", "--diff-filter=U")
    if conflicts:
        log("### Manual merge required\n\n" + "\n".join(" - " + f for f in conflicts.splitlines()))
        raise RuntimeError("Merge conflicts. Nothing pushed.")
    Path(GRADLE).write_bytes(set_version(merged, fork_version, max(code + 1, upcode + 1)).encode())
    # Keep the fork's package, signing configuration, update host and latest asset naming.
    notes = f"同步 MyTVB {version}，保留 BTR 點播加速與彈幕設定。"
    data.update(version=fork_version, apk=f"MyTVB-BTR-v{fork_version}.apk",
                notes=notes + "\n" + data["notes"].strip())
    Path("version.json").write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    entry = (f"## v{fork_version} ({day})\n\n- {notes}\n"
             f"- [原版更新說明](https://github.com/{UPSTREAM}/releases/tag/v{version})\n")
    Path("RELEASE_NOTES.md").write_text(entry, encoding="utf-8")
    Path("CHANGELOG.md").write_text(entry + "\n" + git("show", "HEAD:CHANGELOG.md") + "\n", encoding="utf-8")
    git("add", "--", GRADLE, "version.json", "CHANGELOG.md", "RELEASE_NOTES.md")
    # An upstream deletion of a fork feature must not slip through a clean Git merge.
    require(not git("diff", "--cached", "--name-only", "--", PLAYER + "btr", "tools/btr",
                    "app/src/test/java/com/mytvb/feature/player/btr", "app/src/test/resources/btr-parity.json"),
            "Changes to BTR internals need review")
    check_wiring()
    git("commit", "-m", f"Sync MyTVB v{version} and release MyTVB-BTR {fork_version}")
    return git("rev-parse", "HEAD")


def main():
    import datetime
    tag = latest(UPSTREAM)
    require(re.fullmatch(r"v[0-9]+\.[0-9]+\.[0-9]+", tag), "Unexpected upstream release tag")
    start = git("rev-parse", "HEAD")
    require(start == os.environ["GITHUB_SHA"], "Unexpected checkout")
    git("fetch", "--no-tags", "https://github.com/" + UPSTREAM + ".git",
        f"refs/tags/{tag}:refs/btr/incoming", "refs/heads/main:refs/btr/main")
    up = git("rev-parse", "refs/btr/incoming^{commit}")
    require(ancestor(up, "refs/btr/main"), "Release tag is outside upstream main")
    current, _ = versions(git("show", "HEAD:" + GRADLE))
    require(json.loads(git("show", "HEAD:version.json"))["version"] == current, "Fork metadata mismatch")
    published = latest(FORK).removeprefix("v")
    check = os.getenv("CHECK_ONLY") == "true"
    log(f"Upstream {tag} ({up[:12]}), fork {current}, published {published}.")
    rev = start
    if ancestor(up, start):
        if check:
            check_wiring()
        elif current == published:
            log("Already up to date. No build, push or release.")
            return
        else:
            # A prior run may have pushed the tested merge before the upload failed.
            require(current == tag[1:] + ".1" and numeric(current) > numeric(published)
                    and git("rev-parse", "HEAD^2") == up, "Review unpublished changes manually")
            check_wiring()
    else:
        require(current == published, "Resolve pending release before merging a newer tag")
        rev = prepare_merge(up, tag[1:], datetime.datetime.now(datetime.timezone.utc).date())
    meta = json.loads(Path("version.json").read_text(encoding="utf-8"))
    version = meta["version"]
    numeric(version)
    require(meta["apk"] == f"MyTVB-BTR-v{version}.apk", "Unexpected APK name")
    staging = Path(os.environ["RUNNER_TEMP"]) / "candidate"
    staging.mkdir()
    if start != rev:
        git("update-ref", "refs/heads/btr-candidate", rev)
        git("bundle", "create", str(staging / "update.bundle"), "refs/heads/btr-candidate", "^" + start)
    for name in ("version.json", "RELEASE_NOTES.md"):
        (staging / name).write_bytes(git("show", rev + ":" + name).encode() + b"\n")
    with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as f:
        print(f"revision={rev}\nversion={version}\ncode={versions(git('show', rev + ':' + GRADLE))[1]}", file=f)
    log(f"Prepared MyTVB-BTR {version} at {rev[:12]}.")


if __name__ == "__main__":
    main()
