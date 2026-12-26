#!/bin/sh
# Runs a command in the current folder like an app that someone uses: sh .github/run-as-app.sh 'COMMAND'
#
# GitHub runs its jobs as a background service. macOS saves power there and lets short waits take up to 75 ms longer, so tests that measure
# time fail. A job of launchd with the type Interactive gets the exact timers that apps get. Ends with the exit code of the command.
set -eu

label=dev.bloodpad.tests
work=$(mktemp -d)
work=$(cd "$work" && pwd -P)

{
    printf 'cd "%s"\n' "$PWD"
    printf '(\n%s\n)\n' "$1"
    printf 'echo $? >"%s/code.new"\nmv "%s/code.new" "%s/code"\n' "$work" "$work" "$work"
} >"$work/job.sh"
: >"$work/out.txt"

cat >"$work/job.plist" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<plist version="1.0">
<dict>
<key>Label</key><string>$label</string>
<key>ProgramArguments</key><array><string>/bin/sh</string><string>$work/job.sh</string></array>
<key>EnvironmentVariables</key><dict><key>PATH</key><string>$PATH</string></dict>
<key>ProcessType</key><string>Interactive</string>
<key>RunAtLoad</key><true/>
<key>StandardOutPath</key><string>$work/out.txt</string>
<key>StandardErrorPath</key><string>$work/out.txt</string>
</dict>
</plist>
EOF

tail -n +1 -f "$work/out.txt" &
tail_pid=$!
trap 'launchctl bootout "gui/$(id -u)/$label" 2>/dev/null || true; kill "$tail_pid" 2>/dev/null || true' EXIT
launchctl bootstrap "gui/$(id -u)" "$work/job.plist"

# The time limit of the workflow ends this if the command never does.
while [ ! -f "$work/code" ]; do sleep 1; done
sleep 1 # for the last lines
exit "$(cat "$work/code")"
