# How Bloodpad is built

Why things are the way they are is in [DECISIONS.md](../DECISIONS.md). What the settings files can do is in [config.md](config.md).

## Packages

Every package says in its `package.blood` what it may use, and the compiler holds it to that.

| Package | Does | Doesn't |
|---|---|---|
| `core` | Layers, zones, sliders, pressure, shapes, recordings, and the pointer lease. Fingers, held keys and time go in, events come out | Call macOS: it has no capabilities and no C symbols |
| `platform` | Trackpad, hold keys, pointer, haptics, click blocking, and the watchdog. Has the only C code, `shim.c` | Know about zones or gestures |
| `session` | Connects `core` and `platform`, publishes what happens now, and hands out actions | Wait for actions, files or windows |
| `config` | Reads, checks, edits and watches the settings files. Builds and runs `config.blood` | Touch the pointer |
| `pad` | The library that a `config.blood` is written with, and the small program around it | Read files or start programs |
| `actions` | Runs actions, macros and sliders on tasks of their own, with time limits. Decides what a layout may open | Call macOS: that is behind a service |
| `system` | The macOS side of `actions`: keys, text, windows, volume, brightness, programs | Decide what is allowed |
| `app` | Menu bar, overlay, settings window, live viewer, first-run screen, and the wiring of everything above | Hold the pointer by itself |
| `check` | `bloodpad-check`, a command line tool for tests on real hardware | Perform actions |

`system` is also a command line tool, `system-check`, which runs single actions by hand.

Every folder with a `package.blood` is a package. The others:

- `docs/` has the guides, `docs/samples/` the default files and ready-made pads (also a small package, so that the compiler checks `config.blood`), and
  `docs/images/src/` the programs that draw the pictures.
- `scripts/` installs, builds and packs a release. `assets/logo/` has the logo.

## From a finger to an action

```
trackpad --> shim.c --> touch task --> core --> pointer lease --> pump task holds or frees the pointer
                            ^            |---> haptic ticks
hold keys --> pump task ----'            |---> queue of actions --> actions --> system
                                         '---> what happens now --> overlay and viewer (main thread)

watchdog task: looks at the lease every 20 ms and needs none of the others
```

- The touch task never waits for actions, files or windows. When the queue is full, the new action is dropped and counted, and touches go on.
- A new layout is taken over as a whole, and only while no hold key is down.
- A touch belongs to the zones in which it started. Where a button lies over a slider or drawing area, a tap or a firm press is for the button and a
  movement of more than 3 mm, or of more than 1.5 mm once 200 ms have passed, for the other one, never both. Of two zones of
  the same kind the one written last wins, and the settings window gives a hint.
- A slider starts only when the finger has gone at least as far along it as across it, counted from where it landed. Until then the finger waits, and
  nothing else happens. The way up to the start is never a step.
- A button with a double tap keeps a single tap back until no second one can come. A slider that presses keys gives out steps, and `actions` presses the
  keys one after the other: only a few are ever waiting, and none is left when the layer closes.
- Each slide that began ends with exactly one event. It says that the user chose where to stop when the finger lifts or the hold key goes up, and that
  they did not when anything else ends the slide.
- A slider for apps only gives out steps too. The main thread keeps the list of open apps, because only it may ask AppKit. The task that takes the orders
  works on a copy of it for each slide, and the main thread shows where that slide is. The app comes to the front only after an end that the user chose.
  If the order with the end is lost, nothing is switched (`app/switching.blood`).
- `open` is done before the new app is in front. Keys, text and window actions that come right after a switch wait on their worker until the chosen app is
  in front, at most 1 s. Any other app that comes up doesn't count. If the chosen one doesn't come, they are left out, with a reason. Sliders that press
  keys drop their steps in that time (`actions/switching.blood`).
- Pressing any other key closes the layer until the hold key is up, so left Option still works for shortcuts and for characters such as @ or [. No key
  press is held back. Only macOS's count of key presses is read, never which key it was.
- The callbacks in `shim.c` only copy a touch frame or a key event into a ring and wake the task that waits for it. All decisions are in Blood.

## Pointer safety

The pointer is held by putting it back about ten times a second. When that stops, macOS frees it after about 0.25 s, even if Bloodpad is gone.

A freeze is a *lease* (`core/lease.blood`): only a new key press can start one, and it has to be renewed. It ends when

- the key goes up, another key is pressed, or the layer closes
- no finger touched the trackpad for 10 s, or 60 s have passed. Users can shorten both, never lengthen them
- the pump or the touch task shows no sign of life for 500 ms. The watchdog checks that, and the pump checks the watchdog
- macOS turns off the event tap and it can't be turned on again, the trackpad stops, or the Mac slept
- somebody presses Ctrl+Opt+Cmd+Esc. That also turns Bloodpad off until it is turned on again in the menu
- Bloodpad quits. The pointer is freed before anything else is closed

If Bloodpad crashes, is killed or is stopped, nothing has to run: no more warps come, and macOS does the rest.

Blocking clicks and scrolling while a key is held is optional and off by default. It hangs on the same lease: whatever frees the pointer ends the blocking
first. Its event tap sees mouse and gesture events, never keys.

## Settings

Everything is in `~/.config/bloodpad/`:

| File | What is in it |
|---|---|
| `layout.toml` | Layers (called pads in the windows), zones, shapes, apps and macros. Can be shared |
| `settings.toml` | What belongs to this Mac: where the layout comes from, whether scripts may run, time limits, haptics, times for double tap and press and hold, the next size of a half, popups, Dock icon, click blocking, palm and pressure numbers |
| `shapes.toml` | The shapes the user taught Bloodpad |
| `config.blood` | Optional: the layout as a program, instead of `layout.toml` |
| `first-run-done` | An empty file: the first-run screen was closed |

- The settings window edits these files and leaves comments alone. After each edit the new text is read again and compared with what was meant. If it
  differs, nothing is saved.
- Files are saved by replacing them in one step, and never over somebody else's change.
- A mistake keeps the last layout that worked, and is shown with file, line and reason.
- `scripts`, the switch for shell commands and AppleScript, is in `settings.toml`, so a shared layout can't turn it on. If `settings.toml` can't be read,
  scripts are off.
- The build files of `config.blood` are in `~/Library/Caches/bloodpad`.

## Processes

1. **`Bloodpad.app`**, with everything above.
2. **The `config.blood` helper**, only if the user chose that. It has 2 s to start and 250 ms for each answer, or it is stopped. It ends by itself when
   Bloodpad is gone, even while the user's code loops. The compiler lets it use nothing but its input and output.

Actions may also start programs of macOS, such as `open`. They are stopped when they take too long.

## Tasks in the app

- The main thread belongs to the windows. An open menu blocks it, so nothing about pointer safety runs there.
- The panels that save or open a file block it too, maybe for minutes. Until the panel is gone, Bloodpad is paused: an open pad closes, and no key opens
  one (`while_paused` in `app/share.blood`). Quitting closes the panel first.
- The pump, the touch task and the watchdog get a thread each. The app refuses to hold the pointer if they don't. While they wait, other tasks run in their place, and
  they go on at once afterwards, so a Mac with few cores is enough (`platform/waits.blood`).
- Actions run on workers, and each kind of slider on a task of its own, so a stuck action holds up only its own kind.
- Bloodpad's own windows are the exception: macOS ends the process when a worker moves one. So the main thread makes each of those short calls,
  and the worker waits for it at most 0.7 s (`system/own_windows.blood`).
- If something hangs while Bloodpad quits, the process ends itself after a few seconds.

## Windows

- Built with Blood's `ui` package, which draws with Metal. The menu bar item, the menu and start at login are our own bindings to AppKit, in Blood.
- The overlay takes no clicks. While a menu is open it doesn't update, but the pointer is still held and freed.
- Every list floats above its page, and there is one component for all of them (`app/list.blood`).
- A pad from a file is shown in full before anything of it is used. Its text goes through `visible` once, when the file is read (`app/share.blood`).
- The app chooser reads the names and icons of the apps on this Mac when a list of apps opens, on a task of its own. It keeps them in memory only.
- The Dock icon is there while a window is open, and always with `dock = true`.
- `ui` doesn't notice when macOS changes between light and dark, so Bloodpad looks that up itself.

## Dependencies

All of them come from the Blood repository at tag v0.0.23 (MIT licence). They are pinned in `package.lock` and compiled in, so users install nothing.

- `ui` and its parts: windows, overlay, controls
- `toml`: reads the settings files and changes single values
- `watch` and `walk`: notice when a file was saved

The compiler comes without these packages, so building needs a copy of the repository. `scripts/setup-dev.sh` gets both.

## Tests

`blood test` runs everything with a pretend keyboard, trackpad, pointer and Mac. No test holds the pointer, posts an event, or changes
anything on the Mac but files in temporary folders. What needs hands on a real trackpad is done with `bloodpad-check` and `system-check`.
`bloodpad-check faults` and `clicks` run the real session in a second process, break or kill that one, and measure from the first.
