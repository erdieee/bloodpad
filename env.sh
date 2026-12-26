# Source this: pinned Blood, offline, no automatic toolchain downloads. Blood's own packages come from a local clone of the same release.
_bp_root="${BLOODPAD_ROOT:-$(git rev-parse --show-toplevel)}"
export BLOOD_BIN="$_bp_root/.toolchain/blood-0.0.22/blood"
export BLOOD_CC="$(xcrun -f clang)"
export BLOOD_OFFLINE=1 BLOOD_TOOLCHAIN=local BLOOD_TOOLCHAIN_AUTO=0
unset BLOOD_CALLS BLOOD_PKG_OFFICIAL_REPO BLOOD_PKG_CACHE BLOOD_PKG_ALLOW_LOCAL
# `blood pkg fetch` makes a filtered clone of blood-src. If that is a shallow or partial copy, git looks for the missing commits by starting
# itself again and again, until the Mac has no processes left. So those settings are only made for a full copy.
_bp_src="$_bp_root/.toolchain/blood-src"
if [ ! -e "$_bp_src/.git" ]; then
    echo "env.sh: Blood's packages are missing. Run: sh scripts/setup-dev.sh" >&2
    return 1
elif [ "$(git -C "$_bp_src" rev-parse --is-shallow-repository)" != false ] \
    || git -C "$_bp_src" config --get-regexp '^(remote\..*\.(promisor|partialclonefilter)|extensions\.partialclone)$' >/dev/null; then
    echo "env.sh: $_bp_src is a shallow or partial copy. With it, 'blood pkg fetch' would start processes without end," >&2
    echo "so the settings for Blood's packages are off. Move that folder away, then run: sh scripts/setup-dev.sh" >&2
    return 1
fi
export BLOOD_PKG_OFFICIAL_REPO="$_bp_src" BLOOD_PKG_CACHE="$_bp_root/.toolchain/pkgs" BLOOD_PKG_ALLOW_LOCAL=1
