#!/bin/sh
# release.sh [--dirty]: tests, builds and packs a release into build/release/. Publishes nothing.
# A release is signed with the certificate that is named in signing.sh, which also says how to hand it over.
# --dirty: only for trying things out. Goes on although changes aren't committed, the repository's name or the licence is missing, the
# version was released already, or the certificate is another one. Without any certificate it signs ad hoc.
set -eu

say() { printf '%s\n' "$*"; }
fail() { printf 'release: %s\n' "$*" >&2; exit 1; }

dirty=
case "${1:-}" in
    '') ;;
    --dirty) dirty=1 ;;
    *) fail "usage: sh scripts/release.sh [--dirty]" ;;
esac

root=$(cd "$(dirname "$0")/.." && pwd)
cd "$root"
changes=$(git status --porcelain) || fail "This has to run in the git repository."
version=$(cat scripts/version.txt)
# shellcheck source=signing.sh
. "$root/scripts/signing.sh"

problems=0
problem() { say "- $*" >&2; problems=$((problems + 1)); }
[ -z "$changes" ] || problem "These changes aren't committed:
$changes"
case "$(sed -n 's/^REPO=\([^ ]*\).*/\1/p' scripts/install.sh)" in
    OWNER/* | '') problem "REPO in scripts/install.sh is not filled in, so nobody could install this." ;;
esac
[ -s LICENSE ] || problem "There is no LICENSE file."
if git rev-parse --quiet --verify "refs/tags/v$version" >/dev/null; then problem "Tag v$version exists already. Raise scripts/version.txt."; fi
if [ -z "$SIGN_IDENTITY$SIGN_KEYCHAIN" ]; then
    problem "There is no certificate to sign with: BLOODPAD_SIGN_IDENTITY and BLOODPAD_SIGN_KEYCHAIN are not set."
else
    # Now, not after the long tests. bundle.sh looks once more, as a keychain can lock itself.
    unable=$(signing_problem)
    [ -z "$unable" ] || fail "$unable"
    [ "$SIGN_IDENTITY" = "$RELEASE_CERTIFICATE" ] || problem "BLOODPAD_SIGN_IDENTITY is not the certificate of the releases, $RELEASE_CERTIFICATE."
fi
if [ "$problems" -gt 0 ]; then
    [ "$dirty" ] || fail "Not ready for a release, see above. --dirty goes on anyway, to try things out."
    say "Going on because of --dirty. Don't publish this one."
    [ "$SIGN_IDENTITY" ] || say "Signing: ad hoc, without a certificate. macOS will ask for the permissions again after an update to this one."
fi

# Every package of the workspace, so that a new one can't be forgotten.
members=$(tr '\n' ' ' < workspace.blood | sed -n 's/.*members: *\[\([^]]*\)\].*/\1/p' | tr -d '" ' | tr ',' ' ')
case " $members " in *" app "*) ;; *) fail "The app package is not in workspace.blood, so its tests would be left out." ;; esac
for member in $members; do
    [ -f "$member/package.blood" ] || fail "workspace.blood lists $member, but there is no such package."
done

[ -x .toolchain/blood-0.0.23/blood ] || fail "The compiler is missing. Run sh scripts/setup-dev.sh first."
export BLOODPAD_ROOT="$root"
# shellcheck source=../env.sh
. "$root/env.sh" || fail "The compiler's files are not right, see above."

out=$root/build/release
zip=Bloodpad-$version-macos-arm64.zip
# The last release gets replaced, so the folder may hold nothing else.
if [ -L "$out" ] || { [ -e "$out" ] && [ -n "$(ls -A "$out" | grep -vxE 'Bloodpad-[0-9.]+-macos-arm64\.zip|SHA256SUMS\.txt|\.DS_Store')" ]; }; then
    fail "$out has files that are not from this script. Move them away first."
fi

for member in $members; do
    # Blood refuses to test a package without tests.
    if ! grep -qE '^test "' "$member"/*.blood; then say "No tests in $member"; continue; fi
    say "Testing $member"
    "$BLOOD_BIN" test "$member" || fail "Tests of $member failed. Nothing was packed."
done

say "Building"
mkdir -p build
"$BLOOD_BIN" build app --release -o build/Bloodpad || fail "The build failed. Nothing was packed."

work=$(mktemp -d "$root/build/.release.XXXXXX")
trap 'rm -rf "$work"' EXIT
trap 'exit 130' INT TERM HUP
sh scripts/bundle.sh "$root/build/Bloodpad" "$work/Bloodpad.app"
if grep -aq -e "$root" -e "$HOME/" "$work/Bloodpad.app/Contents/MacOS/Bloodpad"; then
    fail "The program contains the path of a folder on this Mac. Nothing was packed."
fi

say "Packing"
mkdir "$work/out" "$work/try"
ditto -c -k --norsrc --noextattr --noacl --noqtn --keepParent "$work/Bloodpad.app" "$work/out/$zip"
(cd "$work/out" && shasum -a 256 "$zip" > SHA256SUMS.txt)

# The way users get it: the real install script, into an empty folder.
BLOODPAD_DIR=$work/try sh scripts/install.sh --zip "$work/out/$zip" --no-open >/dev/null </dev/null || fail "The packed app can't be installed."
[ "$dirty" ] || SIGN_IDENTITY=$RELEASE_CERTIFICATE
if [ "$SIGN_IDENTITY" ]; then
    is_signed_with "$work/try/Bloodpad.app" "$SIGN_IDENTITY" || fail "The packed app is not signed with the certificate $SIGN_IDENTITY."
fi

rm -rf "$out"
mv "$work/out" "$out"
if [ "$SIGN_IDENTITY" ]; then say "Signed with the certificate $SIGN_IDENTITY"; else say "Signed ad hoc: not for publishing"; fi
say "Ready, not published:"
say "  $out/$zip"
say "  $out/SHA256SUMS.txt"
say "To publish: a GitHub release with tag v$version and these two files. install.sh takes the latest release."
