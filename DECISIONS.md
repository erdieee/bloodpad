# Decisions

Why Bloodpad works the way it does, and what is known about the parts of macOS that Apple doesn't document.
[How Bloodpad is built](docs/architecture.md) explains the parts.

The numbers come from one Mac: Apple M5, built-in trackpad, macOS 27.2.1.

- [Decisions](#decisions)
- [How macOS behaves](#how-macos-behaves)
- [Known limits](#known-limits)
- [Blood 0.0.23](#blood-0023)

## Decisions

| Decision | Why |
|---|---|
| Written in [Blood](https://github.com/anomalyco/blood) | To see whether this young language can carry a real Mac app. `core` makes no macOS calls, so a move to another language stays possible |
| Blood pinned to v0.0.23 | Version 0.0.x changes quickly. An update is a step of its own, with all tests run again. The archive's checksum is in `scripts/setup-dev.sh`; Blood's releases are not signed |
| macOS 15 or later, Apple silicon | The oldest macOS that Blood supports, and the only kind of Mac this was built for |
| The pointer is held by warping it back (`CGWarpMouseCursorPosition`) about every 0.1 s | It works from a background app, and it wears off by itself when Bloodpad dies. `CGAssociateMouseAndMouseCursorPosition` reports success from the background but does nothing |
| The hold key is left Option by default | It can be changed. Option also types characters and moves by words, so any other key closes the layer until Option is up |
| A freeze is a lease, checked by a separate watchdog | Whatever hangs, somebody else lets go |
| A freeze ends after 10 s without a finger, and after 60 s in any case | Users can shorten both limits, never lengthen them |
| Any doubt about a key means "not held" | A wrong "held" would keep the pointer frozen |
| Where a button lies over a slider or a drawing area, a finger only slides or draws after 3 mm, or after 1.5 mm if it was down for 0.2 s. Less is a tap | Asked to tap left, middle and right in the top row, a finger landed in the outer corners, which belonged to the sliders then. So the buttons reach into the corners now |
| Settings are plain TOML files, and the settings window edits the same files | Nobody needs a compiler to change something. `config.blood` is an extra for people who write code |
| Shell and AppleScript are off, and only `settings.toml` can turn them on | A layout may come from a stranger |
| Volume and brightness sliders press the Mac's own keys | So macOS shows its own bar. Without Accessibility access they set the level directly, and Bloodpad shows its own card. |
| Blocking clicks and scrolling is off by default, and called experimental | An error there would be felt in every app, and one case is still open (see [Known limits](#known-limits)) |
| The Dock icon is only there while a window is open | Bloodpad works in the background, but an open window has to be easy to find again. A switch keeps the icon there |
| No Developer ID and no notarization | There is no paid developer account. The README says what that means |
| Releases from 0.3.0 on are signed with one self-made certificate | macOS then ties the permissions to the name and the certificate, not to one build, so they should outlive an update. It is not Apple's check: macOS still blocks a download from a browser at first. If the key is lost, the next release needs a new certificate, and everybody has to allow both permissions again. If it is stolen, somebody else can sign an app that macOS takes for Bloodpad, with its permissions, and nobody can revoke the certificate. So the key is not in the repository, and `scripts/release.sh` packs no release without it |
| A pad file is a small `layout.toml` with one pad | Everybody can read it before using it, and Bloodpad needs no second format |
| A pad from a file that types, presses Return, opens files or runs scripts needs one more confirmation | A list of dangerous keys always has a gap: in a terminal, even the up arrow and Return run a command |
| Bloodpad pauses while a file dialog is open | The dialog stops the main loop, and no pad should open in that time |
| One list with search for all actions, instead of a menu for the kind and one for the rest | Nobody has to know that "Mute" is a media key before finding it |
| Mission Control, App Exposé and Show Desktop stay window places in the files, though the list has them under Mac | Layouts from before 0.3.0 go on working, and there is one way to write each |
| Screenshots and desktops press the user's own shortcuts from System Settings | `screencapture` would need the permission to record the screen. A shortcut that is turned off there is refused, with the reason |
| A picture of one window is the shortcut for an area, Space, and a click on the window. Space and the click only come once the screenshot tool of macOS has a window on the screen | It is the only way without the permission to record the screen. Without the tool, the app in front would get the space and the click. For the same reason, Esc after an error only comes while the tool is there |
| While a window is photographed, a hold key opens no pad, for at most 9 s | The pad would hold the pointer or pull it away before the click |
| That picture is refused when other windows cover every place where Bloodpad would click | macOS photographs the window under the pointer, and that would be another one |
| The microphone is only turned off with a real mute, and refused if it has none | Level 0 is not silence: on the built-in microphone it is only -12 dB, and somebody may rely on "off" |
| Actions for the Mac need no switch such as **Allow scripts**, and no further confirmation in a pad from a file | They run no code and type no text. The page before adding a pad names each of them |
| Before a lock, display off or a screenshot the pad closes, and if that can't be confirmed, nothing is done | The pointer must not be held on a locked Mac, and Bloodpad's popups don't belong in a picture |
| Locking and dark mode use private calls | The public ways are a keyboard shortcut, which depends on the keyboard layout, and an AppleScript, which needs the permission to control System Events |
| Bloodpad switches apps itself, instead of pressing the Mac's Cmd+Tab | Cmd would have to stay down for the whole slide. After a crash in that time it could stay down for good |
| The row of apps comes even with **Popups** off | Without it, nobody can see which app is chosen |
| Nine letters work without training, and their names are `letter_c`, `letter_w` and so on | Measurements chose them. D, G, J and P are left out because circles, squares and curves were taken for them. With the longer names, a user's own shape called "w" stays what it is |
| A built-in letter that a pad doesn't use holds back only other letters, and any other built-in shape only those that are no letters | An unused shape that fits better stops a wrong guess. But an unused zigzag would hold back M, N, W and Z in every pad |
| A window half goes on to the next size only when a tap or a shape starts it directly, never in a macro | The steps of a macro have to give the same result each time |
| A slider starts only when the finger has gone at least as far along it as across it | A movement across a slider is no slide |
| Right after switching apps with the slider, a button waits up to 1 s for the chosen app | `open` is done before the app is in front, so keys, text and window actions would still go to the old one |
| In the video call pad, **Leave** needs a firm press | A light tap should never end a call |
| For Google Meet in a browser, the microphone button stays the one of the Mac | Meet's key for the microphone is Cmd+D, which makes a bookmark on every other page |

## How macOS behaves

### The pointer

- After each `CGWarpMouseCursorPosition`, macOS ignores the trackpad for about 0.25 s. So a freeze has to be renewed, and letting go means not warping any
  more. It takes no call that could fail.
- That also holds when the process can't do anything: after Ctrl-C, SIGTERM, `kill -9`, a crash or SIGSTOP the pointer moved again within 0.32 s.
- If only the touch task hangs, the watchdog lets go after 500 ms, and the pointer moves after about 0.7 s.

### Keys

- `CGEventSourceKeyState` is wrong for the Cmd keys: never true for right Cmd, true for left Cmd when either is down. `CGEventSourceFlagsState` is right, so
  that is what Bloodpad reads. For Esc the first one is right.
- Every hold key is recognised on both sides. A MacBook has no right Ctrl; its numbers come from Apple's headers.
- Key events carry the uptime in nanoseconds.
- Bloodpad only asks for key presses of the real keyboard. The keys it presses itself are not among them, so a slider that presses keys doesn't close the layer.
- Turning an event tap off and on again makes macOS send one "disabled by user input" notice. It doesn't mean that events were lost.

### The trackpad

- A finger is a record of 96 bytes, and a frame comes about every 8 ms, also while a finger rests.
- x grows to the right. y grows towards the keyboard; Bloodpad turns it around, so that 0 is at the top.
- The number at offset 16 stays the same while a finger is down, so it tells the fingers apart. The one at offset 24 can change.
- The number at offset 52 tells light presses (70 to 108) from firm ones (166 to 311) best, and Bloodpad uses it as the pressure. In which unit it is, is not
  known. A press is firm from 157 and stops being firm below 128.
- A contact is a palm from size 5.2 and 21 mm width.
- After sleep the trackpad has to be started again.

### Haptic ticks, volume and brightness

- Ticks 3, 4 and 6 feel light, medium and strong. 15 can't be felt.
- One press of the volume key is 1/16. With Shift and Option it is 1/64, for brightness too. Option alone with these keys opens System Settings, so the
  sliders only use the small steps.
- The flags `0xa00` on a posted media key stand for no modifier key.

### Windows

- For a window of Bloodpad itself, `AXUIElementSetAttributeValue` runs AppKit on the calling thread, and AppKit stops the app when that isn't the main
  thread. So the main thread makes every Accessibility call on an own window (`system/own_windows.blood`).
- An overlay that is kept hidden shows about 1 ms after a request, and after 10 ms if it is opened each time.

### Screenshots

- The shortcut for an area starts the program `screencapture`, which lets the user choose and ends after the picture. The app `screencaptureui` then shows
  the small picture in the corner for about 5 s. That is from the log of macOS 27.2.1. Bloodpad knows the tool by these names
  or their paths, because macOS translates the name of the app (`system/window_picture.blood`).
- `CGWindowListCopyWindowInfo` gives the owner, layer and place of each window without a permission. Only the titles need one, and Bloodpad never reads them.
- The Dock has a window on layer 20 that is as large as the display and can't be seen.

### Permissions

- A running app doesn't notice that it got Input Monitoring. It has to be started again, so the welcome window has a Reopen button.
- macOS ties the permissions to the designated requirement in the app's signature. Signed ad hoc, as up to 0.2.0 and in builds from source, that is the
  hash of one build. After an update they look on but don't count, so the install script removes the old entries with `tccutil reset`.
- Signed with a certificate, the requirement names `dev.bloodpad.bloodpad` and the certificate, the same in every release. If the new app fulfils the one
  of the old app, the install script leaves the permissions alone. On macOS 27.2.1 both permissions stayed through an update from one signed
  build to another.
- The permission that `AXIsProcessTrusted` checks has three names in System Settings: Accessibility up to macOS 26, Device Control and Data Access in 27.0 to
  27.2, and System & App Protection Override from 27.3 on, where apps are added with +. This page calls it Accessibility. Sources:
  [Apple Support 149699](https://support.apple.com/en-us/149699) and the strings of macOS 27.2.1. The names are in `platform/access.blood`, and in both scripts,
  which are downloaded alone.
- Bloodpad has not been tried on 27.3. Not verified: that the list has no switches there, that macOS's own question doesn't open that page there, that
  `com.apple.settings.PrivacySecurity.extension?Privacy_Accessibility` does, and that `tccutil` still calls it Accessibility. Apple calls the button "Bypass
  System Protections", other reports "Override System Protections", so Bloodpad only says how the name ends.

## Known limits

- **Private macOS calls.** The trackpad and the haptic engine have no public interface. The layouts and types come from tests and from disassembling macOS
  27.2.1. Bloodpad compares the layout with what macOS says in every frame. It copies 96 bytes for each finger before that check, so a macOS with smaller
  records could make it read too far. Locking the screen (`SACLockScreenImmediate` in `login.framework`) and dark mode (`SLSGetAppearanceThemeLegacy` and
  `SLSSetAppearanceThemeLegacy` in `SkyLight.framework`) are private too. If one of them is gone, the action fails and says so.
- **WindowServer.** If it hangs, no program can move or free the pointer.
- **A crash skips all cleanup.** A Blood trap ends the process at once, like `kill -9`. The freeze is built so that this is safe.
- **A busy Mac.** With pretend hardware and a load of about 20, warps came up to 230 ms apart, and in some runs the pretend pointer moved during a freeze.
  Whether that happens on a real Mac is open.
- **Stopping the trackpad** (`MTDeviceStop`) may wait without a limit. So the pointer is freed first, and the watchdog ends a process that takes too long.
- **Layouts can type.** Even with scripts off, a layout can press keys in Terminal or run one of your own Shortcuts. Only use layouts you trust.
- **`config.blood`** can't reach files, programs or C functions, but the compiler ensures that, not macOS, and its memory has no limit.
- **Brightness without Accessibility access** is set directly, which was only tested with a pretend Mac.
- **Saving.** A new file replaces the old one in one step. A crash in the middle of a save and a full disk were not tried for real.
- **Blocking clicks.** A press that begins while the key is held and ends after it: the late button-up is not always seen by the event tap that should
  swallow it.

## Blood 0.0.23

- 0.0.21 and 0.0.22 compile some loops over pairs (`for i in 0..n { for j in i + 1..n`) wrongly. 0.0.23 fixes that.
- Blood keeps its cache outside the project and refuses one inside it, unless `--db` names the folder. Bloodpad builds `config.blood` with `--db`, so
  nearly all of those files stay in its own cache folder; about 3 MB still go to `~/.cache/blood`.
  `BLOOD_CACHE_DIR` would fail for people whose home folder is a Git repository.
- In a window of `ui`, a text field that has the keyboard gets Up, Down and Cmd+Z before the shortcuts of the window. Where Bloodpad needs these keys,
  it sets them on the field itself with `on_key`.
- Builds repeat byte for byte with the same tools. Without `BLOOD_CC`, Blood silently uses another LLVM if it finds one, so always source `env.sh` first.
- Blood's `pkg/objc` can't be used from outside its own repository. Bloodpad binds the few calls it needs itself.
- `blood pkg fetch` from a shallow or partial clone of Blood's repository makes git start itself without end. `scripts/setup-dev.sh` makes a full clone,
  and `env.sh` refuses any other.
