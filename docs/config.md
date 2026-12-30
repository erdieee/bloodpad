# Settings files

You don't need any of this to use Bloodpad: the settings window changes the same files. They are here for people who like to edit text, keep their
setup in Git, or want to share a layout.

Everything is in `~/.config/bloodpad/`. **Open Config Folder** in the menu takes you there.

| File | What is in it | Who writes it |
|---|---|---|
| `layout.toml` | Keys, zones, shapes, apps and macros | You or the settings window |
| `settings.toml` | What belongs to this Mac: popups, ticks, times, safety limits, scripts | You or the settings window |
| `shapes.toml` | The shapes you recorded | Bloodpad only |
| `config.blood` | Optional: a layout written in Blood, instead of `layout.toml` | You |

Bloodpad uses a change as soon as you save the file. If something is wrong, it tells you the file, the line and the reason, and keeps the last layout
that worked. The settings window leaves your comments alone. Each file can be 256 kB at most.

`layout.toml` and `settings.toml` are [TOML](https://toml.io): text in quotes, `true` or `false`, numbers, and `[headings]`.

- [layout.toml](#layouttoml)
- [settings.toml](#settingstoml)
- [config.blood](#configblood)
- [A pad as a file](#a-pad-as-a-file)

## layout.toml

The complete default file, with comments, is [`samples/layout.toml`](samples/layout.toml). The ready-made pads of the settings window are files too, in
[`samples/pads`](samples/pads). The examples in this part form one valid file when you put them together.

```toml
version = 1
```

`version` is always `1`, and has to be there.

### Layers

A layer is what the trackpad turns into while you hold a key. The settings window calls it a pad.

```toml
[layer.media]
hold = "left_option"

[layer.windows]
hold = "fn+left_option"
```

| Setting | Values |
|---|---|
| `hold` | `left_cmd`, `right_cmd`, `left_option`, `right_option`, `left_shift`, `right_shift`, `left_ctrl`, `right_ctrl`, `fn`, or several joined with `+` |

The name after `layer.` is yours to choose. Two layers can't have the same keys. There can be up to 32 layers, each with up to 64 zones and 64 shapes.

### Zones

A zone is one part of the trackpad.

```toml
[layer.media.zone.volume]
kind = "slider"
rect = [0.9, 0.0, 0.1, 1.0]
controls = "volume"

[layer.media.zone.play_pause]
kind = "button"
rect = [0.33, 0.0, 0.34, 0.18]
press = "light"
action = { media = "play_pause" }

[layer.media.zone.next]
kind = "button"
rect = [0.67, 0.0, 0.33, 0.18]
action = { media = "next" }

[layer.media.zone.draw_here]
kind = "draw"
rect = [0.2, 0.2, 0.6, 0.6]
```

For every zone:

| Setting | Values | If left out |
|---|---|---|
| `kind` | `"slider"`, `"button"` or `"draw"` | has to be there |
| `rect` | `[left, top, width, height]` as fractions of the trackpad, from 0 to 1. `0.0, 0.0` is the top left corner, next to the keyboard | has to be there |
| `fingers` | How many fingers it takes, 1 to 5 | `1` |
| `press` | `"any"`, `"light"` or `"firm"` | `"any"` |

Only for buttons:

| Setting | Values | If left out |
|---|---|---|
| `action` | What a tap does, see [Actions](#actions) | has to be there |
| `double` | What a double tap does, also an action | nothing |
| `long` | What press and hold does, also an action | nothing |

```toml
[layer.media.zone.previous]
kind = "button"
rect = [0.0, 0.0, 0.33, 0.18]
action = { media = "previous" }
double = { media = "mute" }
long = { open_app = "Music" }
```

A button with `double` waits a moment after a single tap, because a second one might follow. `long` acts while the finger still rests, with a tick to
feel. How long both take is in [settings.toml](#settingstoml). A button with `press = "firm"` can't have them.

Only for sliders:

| Setting | Values | If left out |
|---|---|---|
| `controls` | `"volume"`, `"brightness"`, `"scroll"`, `"zoom"`, `"tabs"`, `"apps"` or `"keys"` | has to be there |
| `up`, `down` | Only with `"keys"`: what one step up or right presses, and one step down or left. Written like the action [`keys`](#actions) | have to be there |
| `step` | How much one tick changes, 0.001 to 1. `0.02` is 2 %. With `"keys"`, `"tabs"` and `"apps"`: the part of the zone's length for one press or one app | `0.02`, with `"keys"` and `"tabs"` `0.05`, with `"apps"` `0.1` |
| `sensitivity` | 0.01 to 100. `2.0` needs half the finger movement | `1.0` |
| `fine` | Slow fingers make smaller changes | `true`, with `"keys"`, `"tabs"` and `"apps"` `false` |
| `reverse` | Turns the direction around | `false` |
| `ticks` | A small tap at every step, unless `haptics` is `"off"` in `settings.toml` | `true` |

A slider follows the longer side of its zone: up and down in a tall one, left and right in a wide one. A finger that goes across it doesn't
start it. Zoom presses ⌘+ and ⌘−.

A slider for keys works with every app that has shortcuts. This one undoes and redoes:

```toml
[layer.windows.zone.undo_redo]
kind = "slider"
rect = [0.0, 0.0, 0.22, 1.0]
controls = "keys"
up = "cmd+shift+z"
down = "cmd+z"
step = 0.1
```

A slider for tabs goes to the next tab for every step up or right, and back for every step down or left. It presses ⌃⇥ and ⌃⇧⇥, which change tabs in
nearly every app:

```toml
[layer.windows.zone.tabs]
kind = "slider"
rect = [0.22, 0.0, 0.78, 0.2]
controls = "tabs"
```

A slider for apps switches to another app that is open. The default layout has one in the bottom row:

```toml
[layer.media.zone.switch_apps]
kind = "slider"
rect = [0.1, 0.82, 0.8, 0.18]
controls = "apps"
```

- The apps are in the order in which you used them last, and the app in front comes first. One step up or right goes on to the app you used before, one
  step down or left goes back. It stops at both ends. Hidden apps and apps with minimised windows are there too, but only apps with an icon in the Dock.
  If the app in front has no such icon, the row begins with the app you used last, and one step chooses it.
- A row of icons shows which app is chosen. It also comes when `overlay` or `cards` is `false` in [settings.toml](#settingstoml), because you
  can't use the slider without it.
- Lift the finger or let go of the key, and the chosen app comes to the front. Go back to where you began, or press any other key, and nothing changes.
- Bloodpad never starts an app this way. If the app has quit meanwhile, nothing happens.

Zones may overlap. A button can share its place with a slider or a drawing area: a tap or a firm press is for the button, a movement for the other one.
In the example, `next` lies over the top of `volume`. A finger that moved more than 3 mm, or more than 1.5 mm once 200 ms have passed, slides or
draws and doesn't press the button any more.

Of two buttons in one place, the one that is written last gets the tap. Of two sliders or drawing areas, the one that is written last gets the
movement. Bloodpad gives you a hint about both. Zones that differ in `fingers`, or in light and firm `press`, can share a place on purpose:

```toml
[layer.media.zone.fast_volume]
kind = "slider"
rect = [0.9, 0.0, 0.1, 1.0]
fingers = 2
controls = "volume"
step = 0.05
sensitivity = 2.0
fine = false
reverse = false
ticks = true
```

### Shapes

What happens when you draw something in a `draw` zone of that layer.

```toml
[layer.media.shapes]
circle = { open_app = "Safari" }
check = { macro = "new_note" }
line_left = { window = "left_half" }
```

These work without training: `circle`, `check`, `triangle`, `square`, `zigzag`, `caret`, `line_left`, `line_right`, `line_up`, `line_down`.

So do nine capital letters: `letter_c`, `letter_l`, `letter_m`, `letter_n`, `letter_s`, `letter_u`, `letter_v`, `letter_w`, `letter_z`. Write each one in
one stroke, without lifting the finger. For O, use `circle`.

- **C** starts at the top. Leave it clearly open: a C that is nearly closed is a circle, and the default pad uses the circle.
- **M and N** may start at the bottom, or with a stroke down and up again. Begin inside the drawing area: in the bottom row of the default pad, the
  same movement switches apps.
- **U** ends at the top, without a last stroke down.

Some shapes look alike. If a layer uses two of them, Bloodpad may take one for the other, or do nothing. So don't use `letter_v` and `check` in the same
layer, and don't use `zigzag` together with `letter_m`, `letter_n`, `letter_w` or `letter_z`. The settings window warns you about such pairs,
but not about a shape that you add for a single app only.

Any other name is a shape that you record under **Shapes** in the settings window by drawing it three times.
Names have up to 32 letters (a to z), digits, `_` or `-`.

### Actions

An action is one of these. Several things at once need a [macro](#macros).

| Action | What it does |
|---|---|
| `{ open_app = "Safari" }` | Opens an app, by its name or bundle id. Not by path |
| `{ open_url = "https://example.com" }` | Opens an address. Allowed: `https`, `http`, `mailto`, `maps`, `x-apple.systempreferences` |
| `{ open_file = "~/notes.txt" }` | Opens a file or folder. The path starts with `/` or `~/`. See the limits below |
| `{ keys = "cmd+shift+t" }` | Presses keys, see below |
| `{ text = "Hello" }` | Types text, up to 10,000 bytes |
| `{ media = "play_pause" }` | `previous`, `play_pause`, `next`, `mute`, `volume_up`, `volume_down` |
| `{ mac = "lock_screen" }` | Does something with the Mac itself, see below |
| `{ window = "left_half" }` | Does something with the window in front, see below |
| `{ window = { x = 0, y = 0, width = 60, height = 100 } }` | Puts the window in front in a place of your own, see below |
| `{ shortcut = "My Shortcut" }` | Runs a shortcut from Apple's Shortcuts app |
| `{ macro = "new_note" }` | Runs a [macro](#macros) |
| `{ applescript = "beep" }` | Runs AppleScript. Only if you allowed scripts |
| `{ shell = "say hi" }` | Runs a command with `/bin/sh` in your home folder. Only if you allowed scripts |

**Keys.** Any of `cmd`, `option`, `shift`, `ctrl` and `fn`, then one key, joined with `+`. The key is a character, such as `t` or `.`, or one of `return`,
`tab`, `space`, `delete`, `forward_delete`, `escape`, `home`, `end`, `page_up`, `page_down`, `left`, `right`, `up`, `down`, `f1` to `f20`, `plus`,
`minus`, `equal`, `comma`, `period`, `slash`.

**The Mac.** Mission Control, App Exposé and Show Desktop are window places, further below.

| Name | What it does |
|---|---|
| `lock_screen` | Locks the screen |
| `display_off` | Turns the display off. The Mac goes on working |
| `dark_mode` | Turns dark mode on or off |
| `keep_awake` | Keeps the Mac awake. Using this action again lets it sleep as before |
| `screenshot` | Takes a picture of the whole screen |
| `screenshot_window` | Takes a picture of the window in front, with the Mac's own window screenshot. The pointer jumps to the window for a moment and comes back |
| `screenshot_area` | Lets you choose a part of the screen and takes a picture of it |
| `screenshot_bar` | Opens the bar of macOS for screenshots and recordings |
| `next_desktop` | Goes to the desktop on the right |
| `previous_desktop` | Goes to the desktop on the left |
| `microphone` | Turns the microphone off, or on again. This is the microphone chosen in System Settings, Sound: an app that uses another one goes on recording |
| `sound_output` | Switches to the next speaker or headphones |

**Windows.** The American spellings `center`, `maximize` and `minimize` work too, also inside a name such as `center_third`.

| | Names |
|---|---|
| Halves | `left_half`, `centre_half`, `right_half`, `top_half`, `bottom_half` |
| Quarters | `top_left`, `top_right`, `bottom_left`, `bottom_right` |
| Thirds | `first_third`, `centre_third`, `last_third`, `first_two_thirds`, `centre_two_thirds`, `last_two_thirds` |
| Fourths | `first_fourth`, `second_fourth`, `third_fourth`, `last_fourth`, `first_three_fourths`, `last_three_fourths` |
| Sixths | `top_left_sixth`, `top_centre_sixth`, `top_right_sixth`, `bottom_left_sixth`, `bottom_centre_sixth`, `bottom_right_sixth` |
| Size | `maximise`, `almost_maximise` (90 %), `maximise_height`, `larger`, `smaller`, `restore` |
| Move without a new size | `centre`, `move_left`, `move_right`, `move_up`, `move_down`, `next_display`, `previous_display` |
| Window and tabs | `minimise`, `close`, `next_tab`, `previous_tab` |
| The whole Mac | `mission_control`, `app_expose`, `show_desktop` |

- Thirds and fourths go from left to right, and on a screen that is higher than wide from top to bottom.
- Use a half again, and the window gets the next size: first half of the screen, then two thirds, then one third, then half again. It stays at the
  same edge, and `centre_half` stays in the middle. It starts at half again if you moved the window yourself or used another place in between. In
  a macro a half is always a half. To turn this off, set `next_size = false` or switch off **Tap again for the next size** under General.
- `larger` and `smaller` change width and height by a tenth of the screen, around the middle of the window. `smaller` stops at a fifth of the screen.
- `restore` puts the window back where you had it before Bloodpad moved it. If you move it yourself, that is the new place to go back to. If its
  title bar would be out of reach there, for example because a display is gone, the window is moved inside a screen. Bloodpad remembers the
  last 32 windows, only until it quits.
- A place of your own has four numbers in percent: `x` and `y`, from 0 to 100, say where its left and top edge are, and `width` and `height`, from 1
  to 100, how large it is. It has to fit on the screen. The menu bar and the Dock don't count as a part of the screen.
- Some apps refuse a size. Their windows then keep the size they want, but stay on the screen. A window in full screen is left alone.

**Files.** While scripts are off, `open_file` only opens folders, apps in an Applications folder, and common documents, pictures, music and videos. A
file that could run something is refused.

**Scripts.** `applescript` and `shell` do nothing until you turn on **Allow scripts** under General, Advanced. A layout can't turn that on by itself.
While `settings.toml` has a mistake, scripts are off. A script or shortcut that runs longer than 60 seconds is stopped.

### Apps

What is different while an app is in front. Everything you don't mention stays as in the layer.

```toml
[app.safari]
bundle_id = "com.apple.Safari"

[app.safari.layer.media]
remove = ["next"]

[app.safari.layer.media.zone.play_pause]
action = { keys = "cmd+shift+t" }

[app.safari.layer.media.shapes]
circle = { keys = "cmd+t" }
```

| Setting | Values |
|---|---|
| `bundle_id` | The app's identifier. The settings window fills it in for you; `osascript -e 'id of app "Safari"'` in Terminal shows it |
| `layer.NAME.remove` | A list of zones that are off in this app |
| `layer.NAME.zone.ZONE` | Any zone settings to change. A name that the layer doesn't have adds a new zone, which needs a `kind` and a `rect` |
| `layer.NAME.shapes` | Shapes that do something else here, or only work here |

The ready-made pads for video calls ([`calls.toml`](samples/pads/calls.toml)) and coding ([`coding.toml`](samples/pads/coding.toml)) have such parts for
some apps, with zones that only one app has. Adding one of these pads adds these parts too. An app that your file has already keeps all it has and gets the
new part. In the settings window, **Apps** shows the zones that only one app has, and you can change or delete them there.

### Macros

Several actions, one after the other.

```toml
[macro.new_note]
timeout_ms = 3000
steps = [
    { open_app = "Notes" },
    { wait_ms = 400 },
    { if_app = "com.apple.Notes", keys = "cmd+n" },
]
```

| Setting | Values | If left out |
|---|---|---|
| `timeout_ms` | Gives up after this many milliseconds, 1 to 60000 | `5000` |
| `steps` | A list of 1 to 64 steps | has to be there |

A step is an action, a wait (`{ wait_ms = 400 }`, 1 to 60000), or an action that only runs while an app is in front (`if_app` with its bundle id, next
to the action). A macro can't run another macro.

Another one from the default layout: Safari on the left half of the screen, Notes on the right. The waits give the apps time to open a window. An app
that is still too slow gets no window step, because `if_app` leaves it out, and no other window moves in its place. Once a step was left out like
this, all later `if_app` steps for the same app are left out too until the macro ends. Bloodpad tells you once at the end how many steps were left out,
and which app was not in front. It only does so if the macro had already opened that app with `open_app` when it first left out a step for it.

```toml
[macro.side_by_side]
timeout_ms = 15000
steps = [
    { open_app = "Safari" },
    { wait_ms = 1500 },
    { if_app = "com.apple.Safari", window = "left_half" },
    { open_app = "Notes" },
    { wait_ms = 1500 },
    { if_app = "com.apple.Notes", window = "right_half" },
]
```

If a step fails, the macro stops there. A macro with a mistake in it does nothing at all.

## settings.toml

These belong to your Mac and are never part of a layout, so a layout from somebody else can't change them.

```toml
version = 1

layout = "toml"
blood = ""
scripts = false
haptics = "medium"
double_ms = 300
long_ms = 500
next_size = true

idle_limit_s = 10
hold_limit_s = 60

overlay = true
cards = true
map = true
map_ms = 1500
blocks_input = false
dock = false

palm_size = 5.2
palm_width = 21.0
firm_on = 157.0
firm_off = 128.0
```

Everything may be left out. These are the defaults.

| Setting | What it does |
|---|---|
| `layout` | Where the layout comes from: `"toml"` is `layout.toml`, `"blood"` is `config.blood` |
| `blood` | Path of the Blood compiler for `config.blood`. Empty: Bloodpad looks for it |
| `scripts` | Whether layouts may run shell commands and AppleScript. Turn it on only if you know every one in your layout |
| `haptics` | How strong the small taps are that you feel at every step of a slider, and when press and hold works: `"off"`, `"light"`, `"medium"` or `"strong"` |
| `double_ms` | The second tap of a double tap has to follow within this time, 150 to 600 milliseconds |
| `long_ms` | Press and hold works after this time, 300 to 1200 milliseconds |
| `next_size` | Using a window half again gives the next size, see [Windows](#actions). `false`: a half is always a half |
| `idle_limit_s` | The pointer comes back after this many seconds without a finger on the trackpad, 1 to 10 |
| `hold_limit_s` | The pointer comes back after this many seconds in any case, 1 to 60 |
| `overlay` | Popups. `false`: Bloodpad shows nothing on the screen while a key is held, whatever the next three lines say. Only the row of apps still comes while you switch apps with a slider. Problems are then in the menu bar menu |
| `cards` | The small card that says what was done |
| `map` | Shows the zones when you hold the key without touching the trackpad |
| `map_ms` | How long that takes, 200 to 3000 milliseconds |
| `blocks_input` | Experimental: keeps clicks and scrolling from the app below while a layer is open |
| `dock` | The icon is in the Dock while a window of Bloodpad is open. `true` keeps it there all the time |
| `palm_size`, `palm_width` | Contacts larger than this are ignored as a palm. The width is in millimetres |
| `firm_on`, `firm_off` | When a press becomes firm, and when it stops being firm. `firm_off` can't be more than `firm_on` |

You can shorten the two time limits, but not lengthen them or switch them off. The last four numbers were measured on one Mac, with
one hand. **Set up** next to **How hard a firm press is** under General, Advanced, measures your firm press.

## config.blood

For people who write code: the layout as a small program in [Blood](https://github.com/anomalyco/blood). It can do what `layout.toml` does, and also
decide something at the moment you draw a shape or press a button.

It needs the Blood compiler, version 0.0.23, and Apple's command line tools (`xcode-select --install`). Choose **config.blood** for **Layout comes
from** under General, Advanced. Bloodpad then puts a complete example there ([`samples/config.blood`](samples/config.blood)) and builds it again every time you save.
While it is in use, the settings window shows the layout but can't change it.

```blood
namespace config

fn layout(mut pad: Pad) {
    pad.layer("left_option") { media =>
        media.slider("volume", rect(0.9, 0.0, 0.1, 1.0), step: 0.02, sensitivity: 1.5)
        media.button("play_pause", rect(0.4, 0.0, 0.2, 0.18)) { ctx => ctx.media("play_pause") }
        media.button_with("mute", rect(0.6, 0.0, 0.2, 0.18), .{ press: .Firm }) { ctx => ctx.media("mute") }
        media.double_tap("play_pause") { ctx => ctx.media("next") }
        media.long_press("play_pause") { ctx => ctx.open_app("Music") }
        media.key_slider("undo_redo", rect(0.0, 0.0, 0.1, 1.0), "cmd+shift+z", "cmd+z", .{ step: 0.1 })

        media.draw_area(rect(0.2, 0.2, 0.6, 0.8))
        media.shape("check") { ctx => ctx.run_macro("new_note") }
        // Decided when you draw it.
        media.shape("circle") { ctx =>
            if ctx.front_app() == "com.apple.Safari" { ctx.open_app("Notes") } else { ctx.open_app("Safari") }
        }
    }

    pad.app("com.apple.Safari", "left_option") { safari =>
        safari.remove("mute")
        safari.button("play_pause") { ctx => ctx.keys("cmd+shift+t") }
    }

    pad.steps("new_note", .{ timeout_ms: 3000 }) { it =>
        it.run(open_app("Notes"))
        it.wait(400)
        it.if_app("com.apple.Notes", press_keys("cmd+n"))
    }
}
```

| Where | What there is |
|---|---|
| `pad` | `layer(hold)`, `app(bundle_id, hold)`, `steps(name, .{ timeout_ms })` |
| In a layer | `slider(controls, rect, ..)`, `key_slider(name, rect, up, down, ..)`, `tab_slider(name, rect, ..)`, `app_slider(name, rect, ..)`, `button(name, rect)`, `button_with(name, rect, .{ fingers, press })`, `double_tap(button)`, `long_press(button)`, `draw_area(rect)`, `shape(name)` |
| Options of a slider | `fingers`, `press`, `step`, `sensitivity`, `fine`, `reverse`, `ticks`, as in `layout.toml` |
| In an app | `remove(zone)`, `button(name)`, `double_tap(button)`, `long_press(button)`, `zone(change)`, `shape(name)` |
| In a button or shape (`ctx`) | `front_app()`, `open_app`, `open_url`, `open_file`, `keys`, `text`, `media`, `mac`, `window`, `window_at(x, y, width, height)`, `shortcut`, `run_macro`, `applescript`, `shell` |
| In a macro | `run(action)`, `wait(ms)`, `if_app(bundle_id, action)` with the actions `open_app`, `open_url`, `open_file`, `press_keys`, `type_text`, `window`, `window_at`, `run_shortcut`, `mac` |

A layer has the name of its keys here, and a slider the name of what it controls. The rules for zones, names and actions are those of `layout.toml`.
If a button or shape does several things at once, a window half among them is always a half, as in a macro.

Your code runs in a program of its own, without access to your files or the network. It has 2 seconds to start and 250 milliseconds for each answer;
after that Bloodpad stops it. That protection comes from the compiler and not from macOS, and the memory it uses has no limit. So be as careful with a
`config.blood` from somebody else as with any other program.

## A pad as a file

**Add pad**, **Save this pad as a file…** writes one pad into a file of its own, to give to other people, and **Add pad**, **From a file…** reads one. It is a small `layout.toml`:

```toml
version = 1

[layer.reading]
hold = "right_option"

[layer.reading.zone.back]
kind = "button"
rect = [0.0, 0.0, 0.3, 1.0]
action = { macro = "go_back" }

[macro.go_back]
steps = [
    { keys = "cmd+left" },
    { wait_ms = 200 },
]
```

- It has exactly one layer, and only the macros that this layer runs. A file with `[app.…]`, a second layer, or a macro that nobody uses is refused.
- `hold` is only what the pad had before. You choose a free key when you add it.
- If a name is taken, the new pad or macro gets another one, such as `reading_2`. Nothing of yours is replaced.
- The drawings of recorded shapes aren't in the file. Record them under **Shapes**, with the same name.
- A file can have up to 256 kB, and a pad in it can do up to 1,000 things.
- Characters that can't be seen are written out in the preview, for example `<line break>` or `<U+202E>`.
- A pad with an action `{ mac = … }`, also in a macro, needs Bloodpad 0.3.0 or later. One with a slider for tabs or apps, or with a built-in letter
  such as `letter_w`, needs 0.4.0 or later. The file says so in a comment at the top.
- Actions that need `config.blood` can't be in a file.

Only add pads you trust. A pad can press keys and type text, and that can control any app, even Terminal. A pad that types, opens files or runs scripts
needs an extra confirmation: a switch that says you have read all of that. Adding a pad never turns on **Allow scripts**.
