<p align="center">
  <img src="assets/logo/header.svg" width="760" alt="Bloodpad">
</p>

<p align="center">
  <b>Hold a key, and your Mac's trackpad becomes sliders, buttons and a place to draw.<br>
  Let go, and it is a normal trackpad again.</b>
</p>

<p align="center">
  <a href="https://github.com/erdieee/bloodpad/actions/workflows/test.yml"><img src="https://github.com/erdieee/bloodpad/actions/workflows/test.yml/badge.svg?branch=main" alt="Tests"></a>
</p>

<p align="center">
  <img src="docs/images/demo.webp" width="760" alt="Animation: hold the left Option key and the trackpad becomes sliders, buttons and a place to draw. A slide turns the volume up, a tap pauses the music and plays it again, and a circle opens a whole setup: editor, terminal and music. A slide along the bottom row switches apps. The same button, tapped three times, makes a window one half, two thirds and one third of the screen. The letters S, N and W each open an app. Then: undo and redo with a slide, a pad of its own for every app, and your own shapes. Let go, and it is a normal trackpad again.">
  <br>
  <sub>An animation, made in Blood with <a href="https://github.com/anomalyco/bloodshot">Bloodshot</a>, not a screen recording. Your trackpad doesn't light up; Bloodpad shows the zones on the screen. The sliders for volume and apps and the music buttons work from the start; the rest is yours to set up.</sub>
</p>

## What you can do with it

- **Slide** along an edge to change the volume or the brightness, to scroll or zoom, to switch apps or tabs, or to undo and redo, with a small tap at every step
- **Tap, double tap, or press and hold** a button: three things in one place
- **Draw** a circle, a check mark, a letter or your own shape to open an app, a website or a file
- **Arrange windows**: 47 places and moves, or a place of your own
- **Control the Mac itself**: lock the screen, turn the display off, dark mode, keep it awake, screenshots, desktops, microphone, sound output
- **Press keyboard shortcuts**, type text, run Apple Shortcuts
- **Choose from one list with search** what a tap, a double tap, press and hold or a shape does
- **Do several things with one tap**, one after the other, with [macros](#macros-several-steps-with-one-tap)
- **Give each app its own controls**
- **Start with a ready-made pad** for music, windows, the browser, video editing, video calls, coding or drawing
- **Swap pads with others**: save one as a small file, or add one from a file after you have seen all that it does

It lives in the menu bar, and you change everything in its settings window.

**Small and quiet:** the app is about 5 MB, uses about 45 MB of memory in the background and about 150 MB while its settings are open, and never
uses the network. It is written in [Blood](#made-with-blood).

## Install

You need a Mac with Apple silicon (M1 or later) and macOS 15 or later.

> **Please read this first.** Apple has not checked Bloodpad. That takes a paid developer account, which this project doesn't have. So trust it as much
> as you trust this page and its source code.

### With one command

Open **Terminal**, paste this line and press Return:

```sh
curl -fsSL https://raw.githubusercontent.com/erdieee/bloodpad/main/scripts/install.sh | sh
```

It downloads the latest release, checks that the download is undamaged and puts Bloodpad into your Applications folder. It never asks for your password.
You can [read the script](scripts/install.sh) first. To update, run the same line again. To hear about new versions, click **Watch**, **Custom**, **Releases** on
this page: GitHub then sends you a message. Bloodpad never looks for updates by itself; **Check for Updates…** in its menu
opens the release page.

### With your AI agent

Paste this into Claude Code, OpenCode, Codex or another agent that can run commands on your Mac:

```text
Install Bloodpad on this Mac. First read https://raw.githubusercontent.com/erdieee/bloodpad/main/scripts/install.sh and tell me in short what it does. If I agree, run it with --open. Then help me with "First start" in https://github.com/erdieee/bloodpad#first-start. I turn on the permissions myself.
```

### With the browser

1. Download `Bloodpad-…-macos-arm64.zip` from [Releases](../../releases/latest) and double-click it.
2. Move **Bloodpad** into your **Applications** folder and open it.
3. macOS says that it can't check the app. Click **Done**, not **Move to Trash**.
4. Open **System Settings > Privacy & Security**, scroll down to **Security** and click **Open Anyway** next to the line about Bloodpad.
5. Confirm with **Open Anyway** and your password or Touch ID. You only do this once for each version.

## First start

Look for the drop in the menu bar. A welcome window asks for two permissions, and says why:

| Permission | What Bloodpad does with it | Without it |
|---|---|---|
| **Input Monitoring** | Notices when you hold the key | Nothing works |
| **Control of the Mac**, whose name depends on your macOS, see below | Presses keys, types, scrolls, changes the brightness, moves windows | Volume and opening apps, files and websites still work |

Apple has renamed the second one twice. The welcome window shows the name that your Mac uses:

| macOS | Name in System Settings | How to allow it |
|---|---|---|
| 15 and 26 | **Accessibility** | Turn Bloodpad on in the list |
| 27.0 to 27.2 | **Device Control and Data Access** | Turn Bloodpad on in the list |
| 27.3 and later | **System & App Protection Override** | Add Bloodpad with **+**, see below |

Click **Allow…** for each and turn Bloodpad on in the list that opens.

On macOS 27.3 and later you add Bloodpad to the second list yourself. Click **+** under it and choose Bloodpad in your Applications folder. Then click the button that
ends in "System Protections", not **Choose Apps**, confirm each point and enter your password. Bloodpad has not been tried on macOS 27.3 yet; these steps
come from [Apple's support page](https://support.apple.com/en-us/149699) and from reports.

If nothing changes, click **Reopen Bloodpad** in the welcome window. Closing the window doesn't quit Bloodpad; **Permissions…** in the menu brings it back.

## How to use it

Hold the **left ⌥ (Option) key**. The pointer stands still, and the trackpad does this:

<p align="center">
  <img src="docs/images/layout.png" width="760" alt="The default layout. Left edge: brightness. Right edge: volume. Top row, up to both corners: previous, play or pause, next. Bottom row: a screenshot, and a screenshot of the window in front; a slide there switches apps. In the middle you draw: a circle opens Safari, a check mark makes a new note, a square puts Safari and Notes side by side, a triangle copies the selected text to a new note.">
</p>

**To switch apps**, slide along the bottom row. A row of icons shows your open apps, the one you used last next to the one in front. Lift the finger, and
the chosen app comes to the front. If you don't want to switch after all, slide back to where you began, or press any other key. A tap in the same place
still takes a screenshot. If you had Bloodpad before, your pad stays as it is: add a slider, and choose **Switch apps** for it.
**Tabs** in the same list goes through the tabs of the app in front.

<p align="center">
  <img src="docs/images/switch.png" width="236" alt="The row of open apps: five icons, with a frame around the second one, and its name below, App Store.">
</p>

Hold the key for a moment without touching anything, and a small map shows the zones on your screen. If you don't want to see that, turn off **Popups** in
the menu. Only the row of apps still comes, because you can't switch without it.

Option still types characters such as €, or @ and [ on some keyboards: press any other key, and Bloodpad lets go at once. While Safari is in front, the
middle button reopens the last closed tab and **Next** is off, as an example of controls for one app.

## Make it yours

Choose **Settings…** in the menu. All zones for one key together are a **pad**. You can move, add and remove zones, pick another key, add more pads with
other keys, and choose what everything does.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/images/settings-dark.png">
    <img src="docs/images/settings-light.png" width="760" alt="The settings window, with a picture of the trackpad and its zones.">
  </picture>
</p>

A button can do three things: one for a tap, one for a double tap, and one for press and hold. You choose each from the same list. Shapes
and the steps of a macro use it too. Type what it should do, such as mute, and press Return.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/images/button-dark.png">
    <img src="docs/images/button-light.png" width="760" alt="The settings of a button. Tap: previous track. Double tap: mute. Press and hold: open Music.">
  </picture>
</p>

For **Open an app**, a second list has your apps. Type the first letters of the name.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/images/apps-dark.png">
    <img src="docs/images/apps-light.png" width="760" alt="Choosing an app from a list with names and icons.">
  </picture>
</p>

### Windows

A tap or a shape can put the window in front where you want it: halves, thirds, quarters and more, larger or smaller, to the next display, or back to
where it was. The list shows a small picture of each place. **Own place…** takes four numbers, in percent of the screen.

Use a half again, and the window gets two thirds of the screen, then one third, then half again. If you don't want that, turn off
**Tap again for the next size** under **General**.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/images/places-dark.png">
    <img src="docs/images/places-light.png" width="760" alt="The list of window places, with a small picture of each: halves, quarters, thirds and more.">
  </picture>
</p>

### The Mac itself

A tap or a shape can also lock the screen, turn the display off, switch dark mode on or off, keep the Mac awake, take a screenshot, go to the next or
previous desktop, turn the microphone off or on, and switch to the next speaker or headphones.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/images/actions-dark.png">
    <img src="docs/images/actions-light.png" width="760" alt="The list of actions with its search field. Under Mac: lock the screen, turn the display off, dark mode, keep the Mac awake, Mission Control, desktops and more.">
  </picture>
</p>

- **Lock, display off and screenshots** close the pad first, so that the pointer is free and the pad isn't in the picture. If that fails, nothing is done.
- **Turn the display off** waits until you let go of the key and lift your fingers, because that would turn it on again. After 5 seconds it stops waiting.
- **Keep the Mac awake** shows in the menu while it is on. Do the same action again to end it, or click that line. It also ends when you turn Bloodpad off or quit it.
- **Microphone on/off** is for the microphone chosen in **System Settings > Sound**. If that one can't be muted, Bloodpad says so and does nothing. An app
  that uses another microphone goes on recording.
- **Screenshots and desktops** press the Mac's own shortcuts, also if you changed them. This needs the second permission.
- **Screenshot of the window** uses the Mac's own window screenshot: the pointer jumps to the window in front for a moment and comes back. It needs no
  further permission.

### Ready-made pads

**Add pad** offers pads that are finished: media, windows, browser, video editing, window thirds, video calls, coding and drawing. Choose the key that opens
it, and change it as you like.

The pads for video calls and coding change with the app in front:

- **Video calls:** Zoom and Teams get their own buttons for the microphone, the camera and leaving the call. Leaving needs a firm press. Safari and Chrome
  get a camera button for Google Meet.
- **Coding:** VS Code and Xcode also get **Run** and **Open file**.

If you already have settings for one of these apps, they are kept. Under **Apps** you can also change or delete the buttons that only one app has.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/images/ready-dark.png">
    <img src="docs/images/ready-light.png" width="760" alt="The eight ready-made pads: Media, Windows, Browser, Video editing, Window thirds, Video calls, Coding and Drawing.">
  </picture>
</p>

### Swap pads with others

- **To give a pad away**, choose **Add pad**, then **Save this pad as a file…**. The same button is on its page, under **More**. Bloodpad first shows all that will be in the file, and then asks where to put it.
- **To use a pad from somebody else**, choose **Add pad**, then **From a file…**. Bloodpad first shows all that the pad can do. If it types, opens files or runs scripts, you confirm that you have read that. Nothing is added before you click **Add pad**, and one undo takes it away again.

The file has the zones, the shapes and the macros of that one pad. Your settings, your changes for single apps and the drawings of your own shapes stay with you.
A pad with actions for [the Mac itself](#the-mac-itself) needs Bloodpad 0.3.0 or later. One with [letters](#letters-and-your-own-shapes), or with a slider for apps or tabs, needs 0.4.0 or later.

### Macros: several steps with one tap

A macro is a list of steps that Bloodpad does for you, one after the other. You start it with one tap or one shape. Two show what that means:

- **Side by side**: draw a square. Bloodpad opens Safari, waits a moment, puts it on the left half of the screen, opens Notes, waits again, and puts it on
  the right half.
- **Copy to note**: select some text in any app and draw a triangle. Bloodpad copies the text, opens Notes, makes a new note and pastes the text there. It
  replaces what was on your clipboard. If nothing is selected, the note gets what was on your clipboard before.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/images/macro-dark.png">
    <img src="docs/images/macro-light.png" width="760" alt="The macro Side by side in the settings. Open Safari, wait, only in Safari: left half. Open Notes, wait, only in Notes: right half.">
  </picture>
</p>

**Wait** gives an app time to open. **Only in** makes sure that a step happens in the right app: if Safari or Notes is still not in front after the wait,
Bloodpad leaves the step out and tells you, and nothing happens in another app. Then draw the shape again, or make the wait longer. A window in full
screen can't be moved, and the macro stops there. To make your own, click **New macro** and add the steps.

### Letters and your own shapes

The letters C, L, M, N, S, U, V, W and Z work at once, like the circle and the check mark. Write a capital letter in one stroke, without lifting your
finger. To use one, open **Shapes**, click **Use a shape** and choose **Letter C**, **Letter L** and so on.
Begin inside the drawing area: in the bottom row of the default pad, the same movement switches apps.

V looks a lot like a check mark. If a pad uses both, Bloodpad may take one for the other, or do nothing. The settings window warns you about that.

Under **Shapes** you also teach Bloodpad a shape by drawing it three times. **Live Viewer…** in the menu shows what Bloodpad sees while you try things.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/images/learn-dark.png">
    <img src="docs/images/learn-light.png" width="455" alt="Learning a new shape from three drawings.">
  </picture>
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/images/viewer-dark.png">
    <img src="docs/images/viewer-light.png" width="254" alt="The live viewer, with the zones, two fingers and the last drawing.">
  </picture>
</p>

### Prefer a text file?

The settings window writes to `~/.config/bloodpad/layout.toml`, and you can edit that file yourself. Bloodpad uses it as soon as you save.

```toml
version = 1

[layer.media]
hold = "left_option"

[layer.media.zone.volume]
kind = "slider"
rect = [0.9, 0.0, 0.1, 1.0]    # left, top, width, height
controls = "volume"

[layer.media.zone.draw_here]
kind = "draw"
rect = [0.2, 0.2, 0.6, 0.8]

[layer.media.shapes]
circle = { open_app = "Safari" }
```

[Everything these files can do](docs/config.md)

If you like to write code, a layout can also be a small program in Blood, which decides what to do at the moment you draw:

```blood
namespace config

fn layout(mut pad: Pad) {
    pad.layer("left_option") { media =>
        media.draw_area(rect(0.0, 0.0, 1.0, 1.0))
        media.shape("circle") { ctx =>
            if ctx.front_app() == "com.apple.Safari" {
                ctx.open_app("Notes")
            } else {
                ctx.open_app("Safari")
            }
        }
    }
}
```

This is optional and needs the Blood compiler. [How it works](docs/config.md#configblood)

## Getting the pointer back

Bloodpad holds the pointer still only while you hold the key. It lets go:

- when you release the key, or press another one
- after 10 seconds without a finger on the trackpad, and after 60 seconds in any case. You can make both shorter, but not longer
- when a part of Bloodpad stops responding: a separate watchdog looks 50 times a second
- when Bloodpad quits or crashes. Then macOS frees the pointer by itself

**Emergency stop: press Ctrl + Opt + Cmd + Esc.** It frees the pointer and turns Bloodpad off until you turn it on again in the menu.

## Privacy

- No network. No account, no statistics, no automatic check for updates: **Check for Updates…** in the menu only opens the release page in your browser.
  Websites you open with it open in your browser, too.
- It doesn't see what you type. It is told about the modifier keys, such as ⌘ and Shift. It also reads whether Esc is down while you hold Ctrl, Opt and
  Cmd, and *how many* keys were pressed, not which.
- What it stores is in `~/.config/bloodpad`: your layout, your settings and the shapes you taught it. `~/Library/Caches/bloodpad` holds only a small
  file that says Bloodpad is running and, if you use `config.blood`, its build files. Blood itself then keeps a few more in
  `~/.cache/blood`.
- To let you choose an app, it reads the names and icons in your Applications folders. To switch apps, it knows which apps are open and which you used
  last. To put a window back, it remembers where the last ones were. All of this stays in memory, and is gone when Bloodpad quits.

## Only use layouts you trust

A layout can press keys and type text, and that can control any app, even Terminal. So look through a layout from somebody else before you use it. Shell
commands and AppleScript are off until you turn on **Allow scripts**, and a layout can't turn that on by itself. The same goes for a pad from a file. Bloodpad
shows you all of it first, but it can't know what is good for you.

## Good to know

- Bloodpad is new and has been tried on one Mac only: a MacBook with M5 and macOS 27.2.1. It is built for macOS 15 or later, but nobody has tried it on an
  older version or on 27.3 yet. It is made for the built-in trackpad of MacBooks. A Magic Trackpad and several displays are not tested.
- Reading the trackpad, locking the screen and changing dark mode take private parts of macOS, which Apple doesn't document. An update of macOS may break
  Bloodpad.
- While you hold the key, the pointer stands still, but clicks and two-finger scrolling can still reach the window under it. Blocking them is an
  experimental switch under **General**, **Advanced**, off by default.
- Not everything has been tried by hand yet, for example learning a new shape, and the ready-made pads for the browser and for video editing. Those two pads
  follow the shortcuts that the apps document. The pads for video calls, coding and drawing are new: they have been tried by hand in Zoom and VS Code, but not
  yet in Teams, Google Meet, Xcode and drawing apps. If something doesn't work for you, please [open an issue](../../issues).
- The update to 0.3.0 asks for the two permissions once more. Later updates should keep them: since 0.3.0 every release is signed with the same certificate,
  and macOS ties the permissions to that. The install script removes old entries that no longer count. If you updated by hand, and Bloodpad is in the list
  but doesn't work, remove it there with the minus button and add it again with the plus button. Then click **Reopen Bloodpad** in the welcome window.
- Volume needs an output that macOS can control. Many external displays only have their own buttons. Brightness is that of the built-in display.

## Remove it

```sh
curl -fsSL https://raw.githubusercontent.com/erdieee/bloodpad/main/scripts/uninstall.sh | sh
```

It asks before it removes the app, and again before it deletes your layout and settings.

By hand: turn off **Start at Login** in the menu, quit Bloodpad and move it to the Trash. Your settings are in `~/.config/bloodpad`.

Either way, macOS keeps the two permissions until you remove Bloodpad from both lists in **System Settings > Privacy & Security**.

## Build it from source

This needs Apple's command line tools (`xcode-select --install`). Run it in a Git clone of this repository:

```sh
sh scripts/setup-dev.sh                              # gets the Blood compiler, 128 MB
. ./env.sh
"$BLOOD_BIN" pkg fetch                               # once
"$BLOOD_BIN" build app --release -o build/Bloodpad
sh scripts/bundle.sh                                 # makes build/Bloodpad.app
```

An app that you build yourself is not signed with the certificate of the releases, so macOS asks for the two permissions again after each new build.

`"$BLOOD_BIN" test` runs the tests, and `build/Bloodpad --demo` shows the app with a pretend trackpad that does nothing to your Mac.
[How Bloodpad is built](docs/architecture.md) explains the parts, and [Decisions](DECISIONS.md) says why it works
that way. `scripts/pictures.sh` makes the pictures on this page again.

Blood keeps what it builds in `~/.cache/blood`, for all Blood projects together. That stays when you delete the clone. You can delete it at
any time; the next build then needs `pkg fetch` again.

## Made with Blood

Bloodpad is written in [Blood](https://github.com/anomalyco/blood), a young programming language. We wanted to see whether it can carry a real Mac app,
and one thing suits this one well: every package has to say what it may use, and the compiler holds it to that. The part that decides about your fingers
can't call macOS at all, and no part of the app may open a connection.

## Licence

Bloodpad has the [MIT licence](LICENSE). It contains parts of Blood, which has the MIT licence too. The licences of Blood and of the
parts in it are inside the app, in `Contents/Resources/Licenses`. The app icons in the pictures belong to Apple.
