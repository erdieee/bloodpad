// Framework calls, two callbacks and their fixed SPSC rings. No decoding, no policy: see contacts.blood, hold_keys.blood and block.blood.
#include <ApplicationServices/ApplicationServices.h>
#include <dlfcn.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stdint.h>
#include <string.h>
#include <sys/event.h>
#include <sys/sysctl.h>
#include <time.h>
#include <unistd.h>

#define SLOTS 256u        // about 2 s of frames at 125 Hz
#define MAX_FINGERS 16
#define RECORD_BYTES 96u  // not documented; Blood checks it in every frame

// Blood reads this by offset (SLOT_* in contacts.blood) and passes its own size to bp_touch_next.
typedef struct {
    uint64_t arrival_ns;
    double timestamp;
    int32_t frame, count;
    uint32_t copied, pad;
    uint8_t raw[MAX_FINGERS * RECORD_BYTES];
} Slot;
typedef int (*ContactFn)(void *device, const void *touches, int count, double timestamp, int frame);
typedef void (*HookFn)(void *device, ContactFn callback);
typedef void (*DeviceFn)(void *device);
static Slot ring[SLOTS];
static _Atomic uint64_t head, tail, dropped;  // only the consumer writes head, only the callback the rest
static _Atomic uint64_t bell;  // counts the reasons to wake the consumer
static void *device, *symbols[7];
enum { CREATE, REGISTER, UNREGISTER, START, STOP, RELEASE, RUNNING };
static const char *const names[7] = {"MTDeviceCreateDefault", "MTRegisterContactFrameCallback",
    "MTUnregisterContactFrameCallback", "MTDeviceStart", "MTDeviceStop", "MTDeviceRelease", "MTDeviceIsRunning"};

// The clock for both arrival and consumption.
uint64_t bp_now_ns(void) { return clock_gettime_nsec_np(CLOCK_UPTIME_RAW); }

// Both waits of this file, for the bell and for the taps, are for a kqueue: a task of Blood can wait for one with std.sys.Poll, which gives
// its place to other tasks (waits.blood). A kqueue stays readable until it was asked again after the reason is gone.
static int ask_queue(int queue, uint64_t timeout_ns) {
    struct kevent64_s found[2];
    struct timespec most = {(time_t)(timeout_ns / 1000000000), (long)(timeout_ns % 1000000000)};
    return kevent64(queue, NULL, 0, found, 2, 0, &most);
}

// The bell's queue, or -1. It stays open: a callback may still be in flight after a stop.
static int bell_queue = -1;
static void open_bell(void) {
    int queue = kqueue();
    struct kevent64_s add;
    EV_SET64(&add, 0, EVFILT_USER, EV_ADD | EV_CLEAR, 0, 0, 0, 0, 0);
    if (queue >= 0 && kevent64(queue, &add, 1, NULL, 0, 0, NULL) == 0) bell_queue = queue;
    else if (queue >= 0) close(queue);
}
int32_t bp_touch_queue(void) {
    static pthread_once_t once = PTHREAD_ONCE_INIT;
    pthread_once(&once, open_bell);
    return bell_queue;
}

// Any thread: wakes the consumer. A ring between bp_touch_bell and bp_touch_wait is not lost.
void bp_touch_ring(void) {
    bell++;
    struct kevent64_s ring;
    EV_SET64(&ring, 0, EVFILT_USER, 0, NOTE_TRIGGER, 0, 0, 0, 0);
    kevent64(bp_touch_queue(), &ring, 1, NULL, 0, 0, NULL);
}
uint64_t bp_touch_bell(void) { return bell; }

// Runs on a framework thread: no Blood, no allocation, no lock, no output.
static int on_contacts(void *, const void *touches, int count, double timestamp, int frame) {
    uint64_t now = bp_now_ns(), at = tail;
    if (at - head >= SLOTS) return dropped++, 0;
    Slot *slot = &ring[at % SLOTS];
    int kept = !touches || count < 0 ? 0 : count > MAX_FINGERS ? MAX_FINGERS : count;
    *slot = (Slot){.arrival_ns = now, .timestamp = timestamp, .frame = frame, .count = count,
                   .copied = (uint32_t)kept * RECORD_BYTES};
    if (kept) memcpy(slot->raw, touches, slot->copied);
    tail = at + 1;
    bp_touch_ring();
    return 0;
}

// 0 ok, 1 already started, 2 no framework, 3 no device, 4 start refused, 5 no queue for the bell, 10 + n symbol n missing.
int32_t bp_touch_start(void) {
    if (device) return 1;
    if (bp_touch_queue() < 0) return 5;
    void *lib = dlopen("/System/Library/PrivateFrameworks/MultitouchSupport.framework/MultitouchSupport", RTLD_NOW);
    if (!lib) return 2;
    for (int i = 0; i < 7; i++)
        if (!(symbols[i] = dlsym(lib, names[i]))) return 10 + i;
    if (!(device = ((void *(*)(void))symbols[CREATE])())) return 3;
    ((HookFn)symbols[REGISTER])(device, on_contacts);
    if (((int (*)(void *, int))symbols[START])(device, 0) == 0) return 0;
    ((HookFn)symbols[UNREGISTER])(device, on_contacts);
    ((DeviceFn)symbols[RELEASE])(device);
    device = NULL;
    return 4;
}

// The ring is static, so a callback still in flight here stays harmless.
void bp_touch_stop(void) {
    if (!device) return;
    ((HookFn)symbols[UNREGISTER])(device, on_contacts);
    ((DeviceFn)symbols[STOP])(device);
    ((DeviceFn)symbols[RELEASE])(device);
    device = NULL;
}

// What the framework says about the device, false once stopped.
bool bp_touch_running(void) { return device && ((bool (*)(void *))symbols[RUNNING])(device); }

// Blocks until the bell has moved on from `seen` or `timeout_ns` passes; may return early. With 0 it only makes the queue quiet again.
void bp_touch_wait(uint64_t seen, uint64_t timeout_ns) { ask_queue(bp_touch_queue(), bell == seen ? timeout_ns : 0); }

// 1 copied a frame, 0 empty, -1 `size` is not the slot size.
int32_t bp_touch_next(uint8_t *out, size_t size) {
    uint64_t at = head;
    if (size != sizeof(Slot)) return -1;
    if (at == tail) return 0;
    memcpy(out, &ring[at % SLOTS], sizeof(Slot));
    head = at + 1;
    return 1;
}

uint64_t bp_touch_dropped(void) { return dropped; }

#define KEY_SLOTS 64u  // the pump returns after every event, so this is ample
#define KEY_MODE CFSTR("bloodpad.keys")  // private, so pumping runs no other source of this thread

// Blood reads this by offset (KeyEvent.decode in hold_keys.blood) and passes its own size to bp_keys_next.
typedef struct {
    uint64_t timestamp, flags;
    uint32_t type, keycode;
} KeySlot;
static KeySlot keys[KEY_SLOTS];
static _Atomic uint64_t key_head, key_tail, key_dropped;  // written like head, tail and dropped

// Same rules as on_contacts. The tap-disabled notices also arrive here, without a usable event.
static CGEventRef on_key(CGEventTapProxy, CGEventType type, CGEventRef event, void *) {
    uint64_t at = key_tail;
    if (at - key_head >= KEY_SLOTS) return key_dropped++, event;
    KeySlot *slot = &keys[at % KEY_SLOTS];
    *slot = (KeySlot){.type = type};
    if (type == kCGEventFlagsChanged) {
        slot->timestamp = CGEventGetTimestamp(event);
        slot->flags = CGEventGetFlags(event);
        slot->keycode = (uint32_t)CGEventGetIntegerValueField(event, kCGKeyboardEventKeycode);
    }
    key_tail = at + 1;
    return event;
}

// This thread's queue for the messages of its taps, or -1.
static _Thread_local int tap_queue = -1;
int32_t bp_keys_queue(void) { return tap_queue; }
// The thread that made the taps, after it closed them.
void bp_keys_done(void) {
    if (tap_queue >= 0) close(tap_queue);
    tap_queue = -1;
}

// Has this thread's run loop and its queue notice the tap. A tap without both is none: NULL.
CFMachPortRef bp_keys_serve(CFMachPortRef tap) {
    struct kevent64_s add;
    EV_SET64(&add, CFMachPortGetPort(tap), EVFILT_MACHPORT, EV_ADD, 0, 0, 0, 0, 0);
    if (tap_queue < 0) tap_queue = kqueue();
    CFRunLoopSourceRef source = CFMachPortCreateRunLoopSource(NULL, tap, 0);
    if (!source || tap_queue < 0 || kevent64(tap_queue, &add, 1, NULL, 0, 0, NULL) != 0) {
        if (source) CFRelease(source);
        return CFMachPortInvalidate(tap), CFRelease(tap), NULL;
    }
    CFRunLoopAddSource(CFRunLoopGetCurrent(), source, KEY_MODE);
    CFRelease(source);
    return tap;
}

// The listen-only tap, or NULL if macOS refused it. Only the calling thread can pump it.
CFMachPortRef bp_keys_start(void) {
    CFMachPortRef tap = CGEventTapCreate(kCGSessionEventTap, kCGHeadInsertEventTap, kCGEventTapOptionListenOnly,
                                         CGEventMaskBit(kCGEventFlagsChanged), on_key, NULL);
    return tap ? bp_keys_serve(tap) : NULL;
}

// Runs on_key for one event, or returns after `timeout_ns`. The result is CFRunLoopRunInMode's.
int32_t bp_keys_pump(uint64_t timeout_ns) {
    int32_t result = CFRunLoopRunInMode(KEY_MODE, timeout_ns / 1e9, true);
    // After the event was taken. If more are waiting, the queue stays readable.
    if (tap_queue >= 0) ask_queue(tap_queue, 0);
    return result;
}

// 1 copied an event, 0 empty, -1 `size` is not the slot size.
int32_t bp_keys_next(uint8_t *out, size_t size) {
    uint64_t at = key_head;
    if (size != sizeof(KeySlot)) return -1;
    if (at == key_tail) return 0;
    memcpy(out, &keys[at % KEY_SLOTS], sizeof(KeySlot));
    key_head = at + 1;
    return 1;
}

uint64_t bp_keys_dropped(void) { return key_dropped; }

// What the callback in block.blood shares with the other threads. The words are listed there.
#define BLOCK_WORDS 32u
static _Atomic uint64_t block_words[BLOCK_WORDS];
uint64_t bp_block_get(uint32_t word) { return word < BLOCK_WORDS ? block_words[word] : 0; }
void bp_block_set(uint32_t word, uint64_t value) { if (word < BLOCK_WORDS) block_words[word] = value; }
void bp_block_add(uint32_t word, uint64_t value) { if (word < BLOCK_WORDS) block_words[word] += value; }
// One more, and the new value: no two threads get the same.
uint64_t bp_block_next(uint32_t word) { return word < BLOCK_WORDS ? ++block_words[word] : 0; }

// A tap, or NULL if macOS refused it or `mask` has key events. Only the calling thread can pump it, with bp_keys_pump.
// A new tap is on. Turning it off and on again makes macOS send a kCGEventTapDisabledByUserInput.
static CFMachPortRef start_tap(CGEventTapLocation where, CGEventTapOptions how, bool on, uint64_t mask, CGEventTapCallBack answer, void *role) {
    if (mask & (CGEventMaskBit(kCGEventKeyDown) | CGEventMaskBit(kCGEventKeyUp) | CGEventMaskBit(kCGEventFlagsChanged))) return NULL;
    CFMachPortRef tap = CGEventTapCreate(where, kCGHeadInsertEventTap, how, mask, answer, role);
    if (!tap) return NULL;
    if (!on) CGEventTapEnable(tap, false);
    return bp_keys_serve(tap);
}
// Active, and off: what `answer` swallows gets no further.
CFMachPortRef bp_block_start(uint64_t mask, CGEventTapCallBack answer, void *role) {
    return start_tap(kCGSessionEventTap, kCGEventTapOptionDefault, false, mask, answer, role);
}
// Listen-only, on, and behind every tap above: it sees what goes on to the apps.
CFMachPortRef bp_count_start(uint64_t mask, CGEventTapCallBack answer, void *role) {
    return start_tap(kCGAnnotatedSessionEventTap, kCGEventTapOptionListenOnly, true, mask, answer, role);
}

// Shows the system's dialog if the permission behind AXIsProcessTrusted is missing. Returns whether it is granted.
bool bp_ask_accessibility(void) {
    CFDictionaryRef ask = CFDictionaryCreate(NULL, (const void *[]){kAXTrustedCheckOptionPrompt}, (const void *[]){kCFBooleanTrue}, 1,
                                             &kCFTypeDictionaryKeyCallBacks, &kCFTypeDictionaryValueCallBacks);
    bool granted = AXIsProcessTrustedWithOptions(ask);
    CFRelease(ask);
    return granted;
}

// The version of macOS, such as 27.2.1. Returns its length, or -1.
int32_t bp_macos_version(uint8_t *out, size_t size) {
    size_t used = size;
    if (sysctlbyname("kern.osproductversion", out, &used, NULL, 0) != 0 || used == 0) return -1;
    return (int32_t)used - 1;  // without the 0 at the end
}
