#!/bin/sh
# Removes Bloodpad and its cache. Asks before it removes the app or your layout and settings. No sudo.
#
#   sh uninstall.sh          looks in /Applications and ~/Applications. BLOODPAD_DIR=FOLDER picks another folder.
#   --yes                    remove the app and its login item without asking. Your layout and settings are left alone.
set -eu

APP=Bloodpad.app
BUNDLE_ID=dev.bloodpad.bloodpad
PATH=/usr/bin:/bin:/usr/sbin:/sbin
export PATH

say() { printf '%s\n' "$*"; }
fail() { printf 'uninstall: %s\n' "$*" >&2; exit 1; }

ask() {
    [ -z "$yes" ] || return 1
    (: </dev/tty >/dev/tty) 2>/dev/null || return 1
    printf '%s [y/N] ' "$1" >/dev/tty
    read -r answer </dev/tty || return 1
    case "$answer" in y | Y | yes | Yes) return 0 ;; *) return 1 ;; esac
}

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
    wait_gone 10 || fail "Bloodpad doesn't quit. Quit it from its menu, then run this again. Nothing was removed."
}

# True if $1 is what this script makes in the Applications folder during an install, and nothing else.
is_stage() {
    [ -d "$1" ] && [ ! -L "$1" ] && [ -z "$(ls -A "$1" | grep -vxE 'pid|new|old')" ]
}

# Only the app itself can take itself off the login items, so this has to happen before it is deleted. It prints what it did.
remove_login_item() {
    if ! xattr -p com.apple.quarantine "$app" >/dev/null 2>&1; then # one that macOS blocks would only open a message
        out=$(mktemp "${TMPDIR:-/tmp}/bloodpad.XXXXXX")
        "$app/Contents/MacOS/Bloodpad" --remove-login-item >"$out" 2>/dev/null </dev/null &
        child=$!
        tries=20
        while kill -0 "$child" 2>/dev/null && [ "$tries" -gt 0 ]; do tries=$((tries - 1)); sleep 0.5; done
        kill -TERM "$child" 2>/dev/null || true
        status=0
        wait "$child" 2>/dev/null || status=$?
        answer=$(head -n 1 "$out")
        rm -f "$out"
        if [ "$status" = 0 ] && [ -n "$answer" ]; then say "Login item: $answer"; return 0; fi
    fi
    login_left=1
}

# What config.blood was built with, and the lock of the running app. Anything else in that folder isn't ours.
remove_cache() {
    cache=${BLOODPAD_CACHE:-$HOME/Library/Caches/bloodpad}
    if [ -L "$cache" ]; then say "Kept: $cache, a link to $(readlink "$cache")"; return 0; fi
    [ -d "$cache" ] || return 0
    rm -rf "$cache"/config-blood-*
    rm -f "$cache/running.lock" "$cache/.DS_Store"
    if rmdir "$cache" 2>/dev/null; then say "Removed: $cache, files Bloodpad can make again"; else say "Kept: $cache, it has files that aren't from Bloodpad"; fi
}

# The files Bloodpad writes, and what a save that was cut off may have left. Files that you added stay.
remove_config() {
    for name in layout.toml settings.toml shapes.toml first-run-done config.blood; do
        rm -f "$config/$name" "$config/.$name.blood-tmp-"*
    done
    rm -f "$config/.DS_Store"
    if rmdir "$config" 2>/dev/null; then say "Deleted: $config"; else say "Deleted: Bloodpad's files in $config. Your other files there stay."; fi
}

remove_from() {
    [ -e "$1/$APP" ] || return 0
    app=$(cd "$1" && pwd -P)/$APP
    if [ -L "$app" ]; then say "Left alone, a link to $(readlink "$app"): $app"; left=1; return 0; fi
    id=$(plutil -extract CFBundleIdentifier raw -o - "$app/Contents/Info.plist" 2>/dev/null || true)
    if [ "$id" != "$BUNDLE_ID" ]; then say "Left alone, a different app: $app"; return 0; fi
    found=1
    if [ -z "$yes" ] && ! ask "Remove $app and its login item?"; then say "Left alone: $app"; left=1; return 0; fi
    quit_running
    remove_login_item
    rm -rf "$app" || fail "Can't remove all of $app. If macOS said that an app was prevented from modifying other apps, drag it to the Trash instead."
    # What an interrupted install may have left.
    stage=$1/.bloodpad-install
    if is_stage "$stage" && [ -z "$(pgrep -F "$stage/pid" 2>/dev/null)" ]; then rm -rf "$stage"; fi
    removed=1
    say "Removed: $app"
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

main() {
    yes=''
    found=''
    removed=''
    left=''
    login_left=''
    case "${1:-}" in
        '') ;;
        --yes) yes=1 ;;
        *) fail "I don't know '$1'. Option: --yes" ;;
    esac
    [ "$(id -u)" != 0 ] || fail "Run this without sudo."

    if [ -n "${BLOODPAD_DIR:-}" ]; then
        remove_from "$BLOODPAD_DIR"
    else
        remove_from /Applications
        remove_from "$HOME/Applications"
    fi
    if [ "$found" ] && [ -z "$removed" ]; then fail "Nothing was removed. Without a terminal to answer in, use --yes."; fi
    [ "$found$left" ] || say "No Bloodpad found."

    [ "$left" ] || remove_cache

    config=${BLOODPAD_CONFIG:-$HOME/.config/bloodpad}
    if [ -L "$config" ]; then
        say "Kept: $config, a link to $(readlink "$config")"
    elif [ -d "$config" ]; then
        if [ -z "$left" ] && ask "Delete your layout and settings too, in $config? This can't be undone."; then
            remove_config
        else
            say "Kept: $config, your layout and settings"
        fi
    fi

    if [ "$login_left" ]; then
        say "Login item: this Bloodpad couldn't say that it is off the list. Look in System Settings > General > Login Items."
        say "If Bloodpad is there, select it and click the minus button."
    fi
    say "macOS keeps the permissions until you take them away. In System Settings > Privacy & Security, open Input Monitoring and"
    say "$(control_name "$(sw_vers -productVersion)"). If Bloodpad is there, select it and click the minus button."
}

main "$@"
