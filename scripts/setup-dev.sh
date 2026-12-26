#!/bin/sh
# setup-dev.sh: gets what building Bloodpad needs: the pinned Blood compiler and the source of Blood's packages, both into .toolchain/.
# Only checksummed files are kept, and nothing that was downloaded is run. Safe to run again: what is already right stays.
set -eu

VERSION=0.0.23
ARCHIVE=blood-$VERSION-macos-arm64.tar.gz
# The first one is from the release's SHA256SUMS.txt. The second one is the `blood` program inside the archive, to check a copy that is already unpacked.
ARCHIVE_SHA=f211878a859e2c230a952092a10b07979783afc18d68ab321f4ea927c3e34355
PROGRAM_SHA=afa1d66753c45e036ff0764befcddab2395ea34f7819cd72b9e70ff7fcab03e3
# The commit behind tag v0.0.23, as in package.lock.
COMMIT=f3fc22cb0beab5bef698feaf274a7d472deb61af

# Other addresses are for tests, and only then may they be local files. The checks stay the same.
curl_from='=https'
[ -z "${BLOOD_ARCHIVE_URL:-}" ] || curl_from='=https,file'
GIT_ALLOW_PROTOCOL=https
[ -z "${BLOOD_SOURCE_URL:-}" ] || GIT_ALLOW_PROTOCOL=https:file
export GIT_ALLOW_PROTOCOL
ARCHIVE_URL=${BLOOD_ARCHIVE_URL:-https://github.com/anomalyco/blood/releases/download/v$VERSION/$ARCHIVE}
SOURCE_URL=${BLOOD_SOURCE_URL:-https://github.com/anomalyco/blood.git}

say() { printf '%s\n' "$*"; }
fail() { printf 'setup-dev: %s\n' "$*" >&2; exit 1; }
sha() { shasum -a 256 "$1" | cut -d ' ' -f 1; }

root=$(cd "$(dirname "$0")/.." && pwd)
tools=$root/.toolchain
blood=$tools/blood-$VERSION
source=$tools/blood-src

[ "$(uname -s)" = Darwin ] || fail "Bloodpad builds on macOS only."
[ "$(sysctl -n hw.optional.arm64 2>/dev/null)" = 1 ] || fail "Bloodpad needs a Mac with Apple silicon."
[ "$(sw_vers -productVersion | cut -d . -f 1)" -ge 15 ] || fail "Bloodpad needs macOS 15 or later."
if ! xcode-select -p >/dev/null 2>&1 || ! xcrun -f clang >/dev/null 2>&1 || ! xcrun -f git >/dev/null 2>&1; then
    fail "Apple's command line tools are missing. Run 'xcode-select --install', wait until it is done, then run this again."
fi
say "Apple's command line tools: found"

mkdir -p "$tools"
work=$(mktemp -d "$tools/.setup.XXXXXX")
trap 'rm -rf "$work"' EXIT
trap 'exit 130' INT TERM HUP

# The compiler.
if [ -f "$blood/blood" ] && [ "$(sha "$blood/blood")" = "$PROGRAM_SHA" ]; then
    say "Blood $VERSION: already there"
elif [ -e "$blood" ]; then
    fail "$blood is not the pinned Blood $VERSION. Move or delete that folder, then run this again."
else
    archive=$tools/dl/$ARCHIVE
    if [ -f "$archive" ] && [ "$(sha "$archive")" = "$ARCHIVE_SHA" ]; then
        say "Blood $VERSION: using the archive that is already downloaded"
    else
        say "Blood $VERSION: downloading 128 MB"
        curl --proto "$curl_from" --proto-redir '=https' --fail --location --show-error --progress-bar --output "$work/$ARCHIVE" "$ARCHIVE_URL" \
            || fail "The download failed. Check the connection and the free space (about 500 MB), then run this again."
        got=$(sha "$work/$ARCHIVE")
        [ "$got" = "$ARCHIVE_SHA" ] || fail "The download is not the pinned Blood, so it was deleted.
  expected $ARCHIVE_SHA
  got      $got"
        mkdir -p "$tools/dl"
        mv -f "$work/$ARCHIVE" "$archive"
    fi
    mkdir "$work/blood"
    tar -xzf "$archive" -C "$work/blood" || fail "Unpacking failed. Is the disk full? It needs about 230 MB."
    [ "$(sha "$work/blood/blood")" = "$PROGRAM_SHA" ] || fail "The compiler in the archive is not the pinned one."
    mv "$work/blood" "$blood"
    say "Blood $VERSION: ready"
fi

# Blood's packages. This has to be a full clone, without --depth or --filter: `blood pkg fetch` makes a filtered clone of it, and from a
# shallow copy git then looks for the missing commits by starting itself again and again, until the Mac has no processes left.
export GIT_NO_LAZY_FETCH=1 GIT_TERMINAL_PROMPT=0
whole() { # env.sh checks the same
    [ "$(git -C "$1" rev-parse --is-shallow-repository)" = false ] \
        && ! git -C "$1" config --get-regexp '^(remote\..*\.(promisor|partialclonefilter)|extensions\.partialclone)$' >/dev/null
}
if [ -e "$source" ]; then
    [ -d "$source/.git" ] && [ "$(git -C "$source" rev-parse HEAD)" = "$COMMIT" ] && [ -z "$(git -C "$source" status --porcelain)" ] \
        || fail "$source is not a clean copy of tag v$VERSION. Move or delete that folder, then run this again."
    whole "$source" || fail "$source is a shallow or partial copy, which can make 'blood pkg fetch' start processes without end.
Move or delete that folder, then run this again."
    say "Blood's packages: already there"
else
    say "Blood's packages: downloading the source of tag v$VERSION with its history"
    git -c core.hooksPath=/dev/null clone --quiet --no-checkout --single-branch --branch "v$VERSION" "$SOURCE_URL" "$work/source" 2>"$work/log" \
        || { cat "$work/log" >&2; fail "Getting Blood's source failed. Check the connection and the free space, then run this again."; }
    got=$(git -C "$work/source" rev-parse "v$VERSION^{commit}")
    [ "$got" = "$COMMIT" ] || fail "Tag v$VERSION is not the pinned commit any more, so the copy was deleted.
  expected $COMMIT
  got      $got"
    whole "$work/source" || fail "The source came without its full history, so the copy was deleted."
    git -C "$work/source" -c core.hooksPath=/dev/null -c advice.detachedHead=false checkout --quiet "$COMMIT"
    mv "$work/source" "$source"
    say "Blood's packages: ready"
fi

say "Done. Next, in this folder:"
say "  . ./env.sh"
say "  \"\$BLOOD_BIN\" pkg fetch    # once"
say "  \"\$BLOOD_BIN\" test"
