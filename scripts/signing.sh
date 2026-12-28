# Sourced by bundle.sh and release.sh: signing with a certificate. Both take it from the environment:
#
#   BLOODPAD_SIGN_IDENTITY    SHA-1 of the certificate, 40 digits
#   BLOODPAD_SIGN_KEYCHAIN    full path of the keychain that has it and its key, already unlocked
#
# macOS ties the permissions to the name and the certificate then, so they should outlive an update. DECISIONS.md says more.
# shellcheck shell=sh

# macOS ties permissions to this name, so it can't change after the first release. install.sh and uninstall.sh have it too.
BUNDLE_ID=dev.bloodpad.bloodpad
# The certificate of every release since 0.3.0. With another one, everybody has to allow both permissions again.
# shellcheck disable=SC2034 # for release.sh
RELEASE_CERTIFICATE=3ddc6e761985df84d449029b8888238eca8bd151

SIGN_IDENTITY=$(printf '%s' "${BLOODPAD_SIGN_IDENTITY:-}" | tr 'A-F' 'a-f')
SIGN_KEYCHAIN=${BLOODPAD_SIGN_KEYCHAIN:-}

# Prints why signing with the certificate can't work, or nothing. It looks at the lock itself: codesign and security would open a dialog.
signing_problem() {
    if [ -z "$SIGN_IDENTITY" ] || [ -z "$SIGN_KEYCHAIN" ]; then
        echo "BLOODPAD_SIGN_IDENTITY and BLOODPAD_SIGN_KEYCHAIN have to be set both, or neither."
    elif ! printf '%s\n' "$SIGN_IDENTITY" | grep -Eqx '[0-9a-f]{40}'; then
        echo "BLOODPAD_SIGN_IDENTITY has to be the SHA-1 of a certificate, 40 digits from 0 to f."
    elif [ "${SIGN_KEYCHAIN#/}" = "$SIGN_KEYCHAIN" ] || [ ! -f "$SIGN_KEYCHAIN" ]; then
        echo "BLOODPAD_SIGN_KEYCHAIN has to be the full path of a keychain. There is none at $SIGN_KEYCHAIN."
    else
        # The first bit of the status says that it is unlocked.
        state=$(osascript -l JavaScript -e 'function run(args) {
            ObjC.bindFunction("SecKeychainOpen", ["int", ["char *", "void **"]])
            ObjC.bindFunction("SecKeychainGetStatus", ["int", ["void *", "unsigned int *"]])
            ObjC.import("Security")
            const keychain = Ref(), status = Ref()
            if ($.SecKeychainOpen(args[0], keychain) !== 0 || $.SecKeychainGetStatus(keychain[0], status) !== 0) return "unreadable"
            return status[0] & 1 ? "unlocked" : "locked"
        }' "$SIGN_KEYCHAIN" 2>/dev/null) || state=unreadable
        if [ "$state" = locked ]; then
            echo "The keychain $SIGN_KEYCHAIN is locked. Unlock it first (security unlock-keychain)."
        elif [ "$state" != unlocked ]; then
            echo "$SIGN_KEYCHAIN can't be read as a keychain."
        elif ! security find-identity -p codesigning "$SIGN_KEYCHAIN" | tr 'A-F' 'a-f' | grep -qw "$SIGN_IDENTITY"; then
            echo "The keychain $SIGN_KEYCHAIN has no certificate $SIGN_IDENTITY with its key."
        fi
    fi
}

# True if the app $1 is intact, signed with the certificate $2, and macOS ties its permissions to exactly this name and certificate.
is_signed_with() {
    tie="identifier \"$BUNDLE_ID\" and certificate leaf = H\"$2\""
    [ "$(codesign -d -r- "$1" 2>/dev/null)" = "designated => $tie" ] && codesign --verify --deep --strict -R="$tie" "$1"
}
