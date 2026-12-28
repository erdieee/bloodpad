#!/bin/sh
# Installs Bloodpad, or updates it. No sudo, and no files outside the Applications folder. An update that is signed with the same certificate
# should keep the two permissions. If it replaces a build that is signed in another way, or finds no Bloodpad there, it also removes old entries of
# Bloodpad from the lists of these permissions, so that macOS asks again.
#
#   sh install.sh                    download the latest release, check it, install it
#   sh install.sh --zip FILE.zip     the same without a download; SHA256SUMS.txt of the release must be next to the zip
#   --open, --no-open                open Bloodpad at the end, or don't. Without these it asks.
#
# Apple has not checked Bloodpad: it is not notarized and has no Developer ID. The checksum shows that the download is undamaged. It can't
# show who made it, as it comes from the same place.
#
# It goes to /Applications, or to ~/Applications if you can't write there. BLOODPAD_DIR=FOLDER picks another folder.
set -eu

REPO=erdieee/bloodpad # the GitHub repository
APP=Bloodpad.app
BUNDLE_ID=dev.bloodpad.bloodpad
PATH=/usr/bin:/bin:/usr/sbin:/sbin
export PATH

work=''
stage=''
app=''

say() { printf '%s\n' "$*"; }
fail() { printf 'install: %s\n' "$*" >&2; exit 1; }

# Yes only if there is someone to say so: with `curl ... | sh` the answers come from the terminal, not from the pipe.
ask() {
    (: </dev/tty >/dev/tty) 2>/dev/null || return 1
    printf '%s [y/N] ' "$1" >/dev/tty
    read -r answer </dev/tty || return 1
    case "$answer" in y | Y | yes | Yes) return 0 ;; *) return 1 ;; esac
}

plist() { plutil -extract "$2" raw -o - "$1/Contents/Info.plist" 2>/dev/null || true; }

# Process ids of the Bloodpad in $app that this user runs. Compared as files, not as text: the same path can be spelled in several ways.
# macOS starts a blocked download from an AppTranslocation folder instead. In the C locale ps would garble letters like "e" with an accent.
running() {
    LC_ALL=en_US.UTF-8 ps -ww -x -U "$(id -u)" -o pid=,comm= | while read -r pid path; do
        # shellcheck disable=SC3013 # sh, bash, dash and zsh all have -ef
        case "$path" in
            */AppTranslocation/*"/$APP/Contents/MacOS/Bloodpad") echo "$pid" ;;
            */Bloodpad) if [ "$path" -ef "$app/Contents/MacOS/Bloodpad" ]; then echo "$pid"; fi ;;
        esac
    done
}

wait_gone() {
    tries=$1
    while [ -n "$(running)" ]; do
        [ "$tries" -gt 0 ] || return 1
        tries=$((tries - 1))
        sleep 0.5
    done
}

quit_running() {
    [ -n "$(running)" ] || return 0
    say "Bloodpad is running. Asking it to quit."
    # shellcheck disable=SC2046 # one word per process
    osascript -l JavaScript -e 'function run(pids) {
        ObjC.import("AppKit")
        pids.forEach(pid => $.NSRunningApplication.runningApplicationWithProcessIdentifier(Number(pid)).terminate)
    }' $(running) >/dev/null 2>&1 || true
    wait_gone 20 && return 0
    say "It is still running. Ending it."
    # shellcheck disable=SC2046 # one word per process
    kill -TERM $(running) 2>/dev/null || true
    wait_gone 10 || fail "Bloodpad doesn't quit. Quit it from its menu, then run this again. Nothing was changed."
}

# True if $1 is what this script makes in the Applications folder during an install, and nothing else.
is_stage() {
    [ -d "$1" ] && [ ! -L "$1" ] && [ -z "$(ls -A "$1" | grep -vxE 'pid|new|old')" ]
}

# Clears the work folder in the Applications folder. If an install was cut off between its last two steps, the old app goes back first.
tidy() {
    if [ -e "$stage/old/$APP" ] && [ ! -e "$app" ]; then
        mv "$stage/old/$APP" "$app" || { say "install: your Bloodpad is in $stage/old. Move it back by hand." >&2; return 0; }
        say "The Bloodpad you had is back in place."
    fi
    rm -rf "$stage"
}

cleanup() {
    [ -z "$work" ] || rm -rf "$work"
    [ -z "$stage" ] || tidy
}

download() {
    curl --fail --silent --show-error --location --proto "$proto" --proto-redir '=https' --retry 2 --output "$2" "$1"
}

# The checksum has to be on a line for a Bloodpad zip. The file's own name doesn't count: browsers rename downloads.
check_sum() {
    sum=$(shasum -a 256 "$1" | cut -d ' ' -f 1)
    grep -Eq "^$sum [ *]Bloodpad-[0-9A-Za-z._-]+-macos-arm64\.zip\$" "$2" \
        || fail "The checksum of the zip is not in $(basename "$2"). The file is damaged, or not from this release. Nothing was changed."
}

# What macOS ties the two permissions of $1 to, if that is Bloodpad's name and one certificate: they count for every app that fulfils it.
# Prints nothing for an app signed ad hoc, which is tied to its one build, and for anything else.
tie() {
    codesign -d -r- "$1" 2>/dev/null \
        | sed -n "s/^designated => \(identifier \"$BUNDLE_ID\" and certificate leaf = H\"[0-9a-f]\{40\}\"\)\$/\1/p"
}

# Different for every build.
identity() { codesign -dvvv "$1" 2>&1 | sed -n 's/^CDHash=//p'; }

# Permissions given to an app that is signed in another way don't count for this one, but System Settings goes on showing them as on. Without
# them macOS asks again.
# Only for Bloodpad: the entries of other apps stay.
forget_permissions() {
    forgotten=0
    for permission in ListenEvent Accessibility; do forget "$permission" || forgotten=1; done
    return "$forgotten"
}

# Uses $control, the name of the second permission.
repair_hint() {
    say "If it is in the lists of Input Monitoring and $control but doesn't work, remove it there with the minus button,"
    say "add it again with the plus button, and click Reopen Bloodpad in its welcome window."
}

# tccutil fails while macOS is still registering the app that was just put in place, so this tries for a few seconds.
forget() {
    tries=1
    until tccutil reset "$1" "$BUNDLE_ID" >/dev/null 2>&1; do
        [ "$tries" -lt 6 ] || return 1
        tries=$((tries + 1))
        sleep 1
    done
}

# What macOS $1 calls the permission to press keys and move windows.
control_name() {
    major=${1%%.*}
    minor=${1#"$major"}
    minor=${minor#.}
    minor=${minor%%.*}
    case "$major" in '' | *[!0-9]*) major=0 ;; esac
    case "$minor" in '' | *[!0-9]*) minor=0 ;; esac
    if [ "$major" -gt 27 ] || { [ "$major" -eq 27 ] && [ "$minor" -ge 3 ]; }; then
        echo "System & App Protection Override"
    elif [ "$major" -eq 27 ]; then
        echo "Device Control and Data Access"
    else
        echo "Accessibility"
    fi
}

choose_folder() {
    if [ -n "${BLOODPAD_DIR:-}" ]; then
        dir=$BLOODPAD_DIR
    elif [ -w /Applications ] && { [ -e "/Applications/$APP" ] || [ ! -e "$HOME/Applications/$APP" ]; }; then
        dir=/Applications
    else
        dir=$HOME/Applications
        [ ! -e "/Applications/$APP" ] || say "Note: there is another Bloodpad in /Applications that you can't change."
        mkdir -p "$dir" || fail "Can't make the folder $dir."
    fi
    [ -d "$dir" ] || fail "The folder $dir doesn't exist."
    [ -w "$dir" ] || fail "You can't write to $dir."
    dir=$(cd "$dir" && pwd -P)
}

main() {
    zip=''
    open=ask
    while [ $# -gt 0 ]; do
        case "$1" in
            --zip) [ $# -gt 1 ] || fail "--zip needs a file."; zip=$2; shift ;;
            --open) open=yes ;;
            --no-open) open=no ;;
            *) fail "I don't know '$1'. Options: --zip FILE, --open, --no-open" ;;
        esac
        shift
    done

    [ "$(uname -s)" = Darwin ] || fail "Bloodpad runs on macOS only."
    [ "$(sysctl -n hw.optional.arm64 2>/dev/null)" = 1 ] || fail "Bloodpad needs a Mac with Apple silicon."
    [ "$(sw_vers -productVersion | cut -d . -f 1)" -ge 15 ] || fail "Bloodpad needs macOS 15 or later."
    [ "$(id -u)" != 0 ] || fail "Run this without sudo."

    trap cleanup EXIT
    trap 'exit 130' INT TERM HUP
    choose_folder

    work=$(mktemp -d "${TMPDIR:-/tmp}/bloodpad.XXXXXX")
    if [ -n "$zip" ]; then
        [ -f "$zip" ] || fail "There is no file $zip."
        sums=$(dirname "$zip")/SHA256SUMS.txt
        [ -f "$sums" ] || fail "SHA256SUMS.txt is missing. Download it from the same release and put it next to the zip."
    else
        proto='=https'
        if [ -n "${BLOODPAD_DOWNLOAD:-}" ]; then # another place with the same files, for a mirror or a test
            from=$BLOODPAD_DOWNLOAD
            proto='=https,file'
        else
            case "$REPO" in OWNER/*) fail "This copy of install.sh doesn't know its GitHub repository yet. Use --zip FILE." ;; esac
            from=https://github.com/$REPO/releases/latest/download
        fi
        say "Downloading Bloodpad"
        sums=$work/SHA256SUMS.txt
        download "$from/SHA256SUMS.txt" "$sums" || fail "The download failed. Nothing was changed."
        name=$(sed -nE 's/^[0-9a-f]{64} [ *](Bloodpad-[0-9A-Za-z._-]+-macos-arm64\.zip)$/\1/p' "$sums" | head -n 1)
        [ -n "$name" ] || fail "The release has no Bloodpad for this kind of Mac. Nothing was changed."
        zip=$work/$name
        download "$from/$name" "$zip" || fail "The download failed. Nothing was changed."
    fi
    check_sum "$zip" "$sums"
    say "Checksum: right. The download is undamaged; this doesn't show who made it."
    say "Apple has not checked this app: it is not notarized and has no Developer ID. Trust it as much as the place you got it from."

    app=$dir/$APP
    if [ -e "$app" ] && [ "$(plist "$app" CFBundleIdentifier)" != "$BUNDLE_ID" ]; then
        fail "$app is a different app. Move it away first. Nothing was changed."
    fi

    # Unpacked next to its final place, so that the last step is a rename and not a copy.
    folder=$dir/.bloodpad-install
    if [ -e "$folder" ] || [ -L "$folder" ]; then
        is_stage "$folder" || fail "$folder is not from this script. Move it away first. Nothing was changed."
        other=$(cat "$folder/pid" 2>/dev/null || true)
        case "$(ps -p "${other:-0}" -o comm= 2>/dev/null || true)" in *sh) fail "Another install is running. Nothing was changed." ;; esac
        stage=$folder
        tidy
        stage=
    fi
    mkdir "$folder" || fail "Can't write to $dir. Nothing was changed."
    stage=$folder
    echo $$ > "$stage/pid" || fail "The disk is full. Nothing was changed."

    size=$(unzip -l "$zip" | awk 'END { print int($1 / 1024) + 2048 }')
    free=$(df -Pk "$dir" | awk 'NR == 2 { for (i = 2; i <= NF; i++) if ($i ~ /^[0-9]+%$/) { print $(i - 1); exit } }')
    [ "$free" -ge "$size" ] || fail "Not enough space in $dir: $((size / 1024)) MB needed, $((free / 1024)) MB free. Nothing was changed."
    ditto -x -k "$zip" "$stage/new" || fail "Unpacking failed. Nothing was changed."
    new=$stage/new/$APP
    if [ "$(plist "$new" CFBundleIdentifier)" != "$BUNDLE_ID" ] || ! codesign --verify --deep --strict "$new" 2>/dev/null; then
        fail "The zip doesn't contain an intact Bloodpad. Nothing was changed."
    fi
    version=$(plist "$new" CFBundleShortVersionString)

    quit_running

    keeps=''
    if [ -e "$app" ]; then
        say "Replacing version $(plist "$app" CFBundleShortVersionString) with $version"
        # Read now, while the old app is still in its place.
        old_tie=$(tie "$app")
        if [ -n "$old_tie" ] && codesign --verify --deep --strict -R="$old_tie" "$new" 2>/dev/null; then keeps=1; fi
    fi
    if [ -n "$(tie "$new")" ]; then
        why="because it is signed in another way than the one before. Later updates should keep them."
    else
        why="because without a certificate macOS ties them to one build."
    fi
    mkdir "$stage/old"
    # From here until the old permissions are gone Ctrl-C has to wait: the next run couldn't tell that they are still there.
    # If the second step of the swap fails, `tidy` puts the old app back.
    trap '' INT TERM HUP
    hint="If macOS said that an app was prevented from modifying other apps, allow your terminal in System Settings > Privacy & Security > App Management."
    if [ -e "$app" ] || [ -L "$app" ]; then mv "$app" "$stage/old/$APP" || fail "Can't replace the old version, it is unchanged. $hint"; fi
    mv "$new" "$app" || fail "Can't put the new version in place. $hint"

    say "Installed: $app ($version)"
    if xattr -p com.apple.quarantine "$app" >/dev/null 2>&1; then
        say "The zip came from a browser, so macOS blocks the first start: Apple has not checked this app. Easiest: run this script again without --zip"
        say "(macOS doesn't check what a script downloads, so only do that if you trust this project). Or open"
        say "Bloodpad once, close the message, go to System Settings > Privacy & Security, scroll to Security and click Open Anyway."
    fi
    if [ -d "$stage/old/$APP" ]; then
        control=$(control_name "$(sw_vers -productVersion)")
        if [ "$(identity "$stage/old/$APP")" = "$(identity "$app")" ]; then
            say "It is the same build as before, so the permissions should stay."
            repair_hint
        elif [ "$keeps" ]; then
            say "It is signed with the same certificate as before, so the permissions should stay."
            repair_hint
        elif forget_permissions; then
            say "Bloodpad needs Input Monitoring and $control again, $why"
            say "The old entries are removed."
            say "Allow both in the welcome window, then click Reopen Bloodpad there."
        else
            say "Bloodpad needs Input Monitoring and $control again, $why"
            repair_hint
        fi
    elif [ -z "${BLOODPAD_DIR:-}" ]; then
        forget_permissions || true # of a Bloodpad that was deleted earlier
    fi
    trap 'exit 130' INT TERM HUP
    if [ "$open" = yes ] || { [ "$open" = ask ] && ask "Open Bloodpad now?"; }; then
        open "$app"
    else
        say "Open it from the Applications folder when you want to. Its icon appears in the menu bar."
    fi
}

# The last line: a download that was cut off does nothing.
main "$@"
