#!/bin/sh
# Writes bundled.blood again. Run it after a change in the samples, in pad/ or in the model of core/; a test notices when it is needed.
cd "$(dirname "$0")/.." || exit 1
text() { printf 'priv const %s: str = r##"' "$1"; cat "$2"; printf '"##\n\n'; }
{
    echo '/// Written by bundle.sh, not by hand: the files Bloodpad carries with it.'
    echo 'namespace bloodpad.config'
    echo
    printf '/// The one of scripts/version.txt.\npub const VERSION: str = "%s"\n\n' "$(cat scripts/version.txt)"
    text SAMPLE_LAYOUT docs/samples/layout.toml
    text SAMPLE_SETTINGS docs/samples/settings.toml
    text SAMPLE_BLOOD docs/samples/config.blood
    text READY_MEDIA docs/samples/pads/media.toml
    text READY_WINDOWS docs/samples/pads/windows.toml
    text READY_BROWSER docs/samples/pads/browser.toml
    text READY_VIDEO docs/samples/pads/video.toml
    text READY_THIRDS docs/samples/pads/thirds.toml
    text READY_CALLS docs/samples/pads/calls.toml
    text READY_CODING docs/samples/pads/coding.toml
    text READY_DRAWING docs/samples/pads/drawing.toml
    text CORE_PACKAGE core/package.blood
    text CORE_GEOMETRY core/geometry.blood
    text CORE_MODEL core/model.blood
    text CORE_WINDOWS core/windows.blood
    text CORE_MODIFIERS core/modifiers.blood
    text PAD_PACKAGE pad/package.blood
    text PAD_PAD pad/pad.blood
    text PAD_WIRE pad/wire.blood
    text PAD_WORDS pad/words.blood
    text HELPER_PACKAGE pad/helper/package.blood
    text HELPER_MAIN pad/helper/main.blood
    text USER_PACKAGE docs/samples/package.blood
} > config/bundled.blood.new && mv config/bundled.blood.new config/bundled.blood
