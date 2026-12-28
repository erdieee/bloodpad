#!/bin/sh
# bundle.sh [PROGRAM [APP]]: makes Bloodpad.app around the built program, signs it, and checks the result.
# Default: build/Bloodpad into build/Bloodpad.app.
#
# It is signed ad hoc: that names no one, and macOS asks for the permissions again after each new build. With a certificate in the environment
# (see signing.sh) it is signed with that one, or not at all.
set -eu

NAME=Bloodpad
MIN_MACOS=15.0

say() { printf '%s\n' "$*"; }
fail() { printf 'bundle: %s\n' "$*" >&2; exit 1; }

root=$(cd "$(dirname "$0")/.." && pwd)
program=${1-$root/build/$NAME}
app=${2-$root/build/$NAME.app}
version=$(cat "$root/scripts/version.txt")
blood=$root/.toolchain/blood-0.0.23
# shellcheck source=signing.sh
. "$root/scripts/signing.sh"

# The old app at that place gets deleted, so it has to be one of ours.
case "$app" in *.app) ;; *) fail "$app has to end in .app. Nothing was changed." ;; esac
if [ -e "$app" ] || [ -L "$app" ]; then
    if [ -L "$app" ] || [ "$(plutil -extract CFBundleIdentifier raw -o - "$app/Contents/Info.plist" 2>/dev/null)" != "$BUNDLE_ID" ]; then
        fail "$app is there already and is not a Bloodpad. Move it away first. Nothing was changed."
    fi
fi

if [ "$SIGN_IDENTITY$SIGN_KEYCHAIN" ]; then
    problem=$(signing_problem)
    [ -z "$problem" ] || fail "$problem Nothing was changed."
fi
[ -f "$program" ] || fail "$program is missing. Build it first (scripts/release.sh does both)."
printf '%s\n' "$version" | grep -Eqx '[0-9]+\.[0-9]+\.[0-9]+' || fail "scripts/version.txt must hold a version like 0.1.0."
[ "$(lipo -archs "$program")" = arm64 ] || fail "$program is not an Apple silicon program."
[ "$(vtool -show-build "$program" | awk '$1 == "minos" { print $2 }')" = "$MIN_MACOS" ] || fail "$program is not built for macOS $MIN_MACOS."
if otool -L "$program" | sed 1d | grep -Ev '^[[:space:]]+(/usr/lib/|/System/Library/)'; then
    fail "$program needs the libraries above, which other Macs don't have."
fi

mkdir -p "$(dirname "$app")"
work=$(mktemp -d "$(dirname "$app")/.bundle.XXXXXX")
trap 'rm -rf "$work"' EXIT
trap 'exit 130' INT TERM HUP
new=$work/$NAME.app
mkdir -p "$new/Contents/MacOS" "$new/Contents/Resources/Licenses"
cp "$program" "$new/Contents/MacOS/$NAME"
chmod 755 "$new/Contents/MacOS/$NAME"

# The text in NSAppleEventsUsageDescription is shown by macOS the first time a layout's AppleScript controls another app.
cat > "$new/Contents/Info.plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
<key>CFBundleDevelopmentRegion</key><string>en</string>
<key>CFBundleExecutable</key><string>$NAME</string>
<key>CFBundleIconFile</key><string>$NAME</string>
<key>CFBundleIdentifier</key><string>$BUNDLE_ID</string>
<key>CFBundleInfoDictionaryVersion</key><string>6.0</string>
<key>CFBundleName</key><string>$NAME</string>
<key>CFBundlePackageType</key><string>APPL</string>
<key>CFBundleShortVersionString</key><string>$version</string>
<key>CFBundleVersion</key><string>$version</string>
<key>LSMinimumSystemVersion</key><string>$MIN_MACOS</string>
<key>LSUIElement</key><true/>
<key>NSAppleEventsUsageDescription</key><string>Bloodpad runs the AppleScripts in your layout. They can control other apps.</string>
<key>NSHighResolutionCapable</key><true/>
</dict></plist>
PLIST
plutil -lint -s "$new/Contents/Info.plist"

# Every size is drawn from the SVG, not scaled down from a big picture: small icons stay sharp.
icons=$work/$NAME.iconset
mkdir "$icons"
draw() {
    sed "s/<svg /&width=\"$1\" height=\"$1\" /" "$root/assets/logo/icon.svg" > "$work/icon.svg"
    sips -s format png "$work/icon.svg" --out "$icons/$2.png" >/dev/null
    [ "$(sips -g pixelWidth "$icons/$2.png" | awk 'END { print $2 }')" = "$1" ] || fail "Drawing the icon at $1 pixels failed."
}
for size in 16 32 128 256 512; do
    draw "$size" "icon_${size}x$size"
    draw "$((size * 2))" "icon_${size}x$size@2x"
done
iconutil --convert icns --output "$new/Contents/Resources/$NAME.icns" "$icons"

# The app contains parts of Blood: its licence and notices have to come along.
licences=$new/Contents/Resources/Licenses
cp "$blood/LICENSE" "$licences/Blood-LICENSE.txt"
cp "$blood/THIRD-PARTY-NOTICES.md" "$licences/Blood-THIRD-PARTY-NOTICES.md"
cp "$blood/UNICODE-LICENSE.txt" "$licences/UNICODE-LICENSE.txt"
if [ -f "$root/LICENSE" ]; then cp "$root/LICENSE" "$licences/Bloodpad-LICENSE.txt"; else say "bundle: warning: Bloodpad has no LICENSE file" >&2; fi

xattr -cr "$new"
if [ "$SIGN_IDENTITY" ]; then
    # No timestamp: that would ask a server of Apple.
    codesign --force --timestamp=none --keychain "$SIGN_KEYCHAIN" --sign "$SIGN_IDENTITY" "$new" \
        || fail "Signing with the certificate $SIGN_IDENTITY failed. Nothing was changed."
    is_signed_with "$new" "$SIGN_IDENTITY" || fail "The signature doesn't name the certificate $SIGN_IDENTITY. Nothing was changed."
else
    codesign --force --sign - "$new"
fi
codesign --verify --deep --strict "$new"
[ "$(codesign -dv "$new" 2>&1 | sed -n 's/^Identifier=//p')" = "$BUNDLE_ID" ] || fail "The signature has the wrong name."

# Only a finished app replaces the last one, which was checked at the start.
rm -rf "$app"
mv "$new" "$app"
if [ "$SIGN_IDENTITY" ]; then signed="signed with the certificate $SIGN_IDENTITY"; else signed="signed ad hoc"; fi
say "$app ($version), $signed"
