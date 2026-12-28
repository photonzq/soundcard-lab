"""Replaces claim 5b's paragraph in plan Section 159.55 (framework_plan.md) with the analysis the user asked for, why a
wake lock and a Wi-Fi lock were not simply added, with the choices for the user, and adds its references [AD68] to
[AD70] after [AD67]. The paragraph and the [AD67] entry must each occur once, and [AD68] must not exist yet, else
nothing is written; the plan's line endings are kept. Run from the repository's root: python <this script>
"""
import re
import sys
import textwrap
from pathlib import Path

PLAN = Path("notes/framework/framework_plan.md")
OLD_START = "**Claim 5b: neither a wake lock nor a Wi-Fi lock is held.**"
OLD_END = "possible improvement, whose benefit is not shown. Outcome: no change.\n"


def para(text):
    return textwrap.fill(" ".join(text.split()), width=120, break_long_words=False, break_on_hyphens=False)


NEW = "\n\n".join([
    para("""**Claim 5b: neither a wake lock nor a Wi-Fi lock is held.** The review says that with the screen off the CPU may
    sleep, and that Wi-Fi's power saving may delay the pages' messages by 100 to 300 ms. The user asked why the two
    locks are not simply added, since they look like net gains. The two differ, and the answer for each follows."""),
    para("""*The processor.* A foreground service keeps the engine's process from being stopped, not the processor from
    sleeping; only a wake lock does that. While an audio stream is open, Android's audio server is expected to keep the
    processor awake for it with a wake lock of its own, as AOSP's audio server does while a stream plays or records;
    that was not checked on the test phone. The gap is the engine running with no stream open and the screen off:
    nothing then holds the processor awake, the phone may suspend, the gateway's messages to the pages stop, and a
    request from the laptop wakes the phone only for as long as the network's own wakeup lasts. A partial wake lock
    held from Start to Stop closes that gap. It costs battery only in that case, since an open stream keeps the
    processor awake anyway, and it needs the permission `WAKE_LOCK`, which Android grants without asking. In Doze,
    which a phone enters after its screen has been off and it has lain still for a while, Android's guide says that
    the system "Suspends network access." and "Ignores wake locks." [AD68]. AOSP's network policy lets a user id use
    the network while the device is idle where its process state is at or above that of a service bound by a
    foreground service (`isProcStateAllowedWhileIdleOrPowerSaveMode`, `FOREGROUND_THRESHOLD_STATE`) [AD69], which a
    foreground service such as the engine's ranks above; the order of the two states in `ActivityManager` was not
    read. Whether Android honours the wake lock of an app with a foreground service in Doze was not read from its power
    manager either. Verdict for the processor: not a bug, but a likely gain where the phone is left with its screen off
    and no stream open, at a small cost."""),
    para("""*Wi-Fi.* With the screen off, a phone's Wi-Fi saves power by sleeping between the access point's beacons, and
    the access point holds the frames for the phone until a beacon that announces them; the review's 100 to 300 ms
    matches beacons about 100 ms apart and an announcement at every first to third beacon, common settings that were
    not checked for the user's access point. Traffic that flows without pause, as the pages' live updates do, tends to
    keep the radio awake, so the delays would fall mostly on the first message after a quiet spell, such as a click.
    The lock that keeps Wi-Fi awake does not do so with the screen off on current Android. Android documents that a
    `WIFI_MODE_FULL_LOW_LATENCY` lock "is only active when the screen is on" and "only active when the acquiring app
    is running in the foreground", and that from API level 34 `WIFI_MODE_FULL_HIGH_PERF` "is automatically replaced
    with WIFI_MODE_FULL_LOW_LATENCY with all the restrictions documented on that lock"; before API 34 the
    high-performance lock "is active even when the device screen is off or the acquiring application is running in
    the background" [AD70]. Whether an app with a foreground service but no visible activity counts as running in the
    foreground is not stated. On Android 14 and later a Wi-Fi lock therefore helps only while the screen is on and the
    app in front, which the main screen's "Keep the screen on" allows; on Android 9 to 13 a high-performance lock would
    help with the screen off as well. The delays themselves were not measured. Verdict for Wi-Fi: not a bug; a gain on
    phones before Android 14, and on later ones only with the screen kept on and the app in front."""),
    para("""Outcome: no change yet; the choices are the user's. (1) No lock, as now. (2) A partial wake lock held by the
    engine's service from Start to Stop, released also when the engine ends by itself. (3) As 2, with a Wi-Fi lock of
    the type `WIFI_MODE_FULL_HIGH_PERF` held over the same time: it acts with the screen off up to Android 13, and from
    Android 14 Android turns it into the low-latency lock, which acts while the screen is on and the app in front; the
    type is deprecated from API 34, so its use needs the compiler's deprecation warning silenced where it is made. A
    trial that would show the gain: with the screen off and no stream open, the pages used from the laptop for several
    minutes, once without the locks and once with them, comparing how the pages answer and the gaps in the gateway's
    console."""),
]) + "\n"

REFS = """- [AD68] Android Developers: "Optimize for Doze and App Standby", section "Doze restrictions" ("Suspends network
  access."; "Ignores wake locks."; "Doesn't perform Wi-Fi scans.") and section "Support for other use cases" ("An app
  that is partially exempt can use the network and hold partial wake locks during Doze and App Standby."); read 27
  December 2026. https://developer.android.com/training/monitoring-device-state/doze-standby
- [AD69] Android Open Source Project, frameworks/base (branch main), `core/java/android/net/NetworkPolicyManager.java`:
  `isProcStateAllowedWhileIdleOrPowerSaveMode` ("return procState <= FOREGROUND_THRESHOLD_STATE", or the capability
  `PROCESS_CAPABILITY_POWER_RESTRICTED_NETWORK`), with `FOREGROUND_THRESHOLD_STATE` set to
  `ActivityManager.PROCESS_STATE_BOUND_FOREGROUND_SERVICE`, a state that "is considered foreground and as such will be
  allowed to access network when the device is idle or in battery saver mode."; read 27 December 2026.
  https://android.googlesource.com/platform/frameworks/base/+/refs/heads/main/core/java/android/net/NetworkPolicyManager.java
- [AD70] Android Open Source Project, packages/modules/Wifi (branch main),
  `framework/java/android/net/wifi/WifiManager.java`, and the `WifiManager` reference on Android Developers:
  `WIFI_MODE_FULL_LOW_LATENCY` (API 29; "The lock is only active
  when the screen is on."; "The lock is only active when the acquiring app is running in the foreground."),
  `WIFI_MODE_FULL_HIGH_PERF` ("The lock is active even when the device screen is off or the acquiring application is
  running in the background."; deprecated in API level 34, it "is automatically replaced with
  WIFI_MODE_FULL_LOW_LATENCY with all the restrictions documented on that lock."); read 27 December 2026.
  https://developer.android.com/reference/android/net/wifi/WifiManager
"""

data = PLAN.read_bytes().decode("utf-8")
nl = "\r\n" if "\r\n" in data else "\n"
flat = data.replace("\r\n", "\n")
if "[AD68]" in flat:
    sys.exit("[AD68] exists already: nothing written")
if flat.count(OLD_START) != 1:
    sys.exit("claim 5b's paragraph not found once: nothing written")
a = flat.index(OLD_START)
b = flat.index(OLD_END, a) + len(OLD_END)
flat = flat[:a] + NEW + flat[b:]
m = re.search(r"^- \[AD67\] .*?(?=^- \[|^\n)", flat, flags=re.S | re.M)
if m is None:
    sys.exit("[AD67]'s entry not found: nothing written")
flat = flat[:m.end()] + REFS + flat[m.end():]
PLAN.write_bytes(flat.replace("\n", nl).encode("utf-8"))
print("claim 5b replaced; [AD68] to [AD70] inserted")
