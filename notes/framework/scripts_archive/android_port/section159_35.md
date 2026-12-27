### 159.35 The mDNS announcement on Android: only through Android's own responder, NsdManager in the app's Java, since the NDK offers none, and under a host name that Android draws at random

The user asked whether the gateway's announcement by mDNS (Section 112) makes sense on Android, and whether a usable
library exists. `build_android.sh` leaves it out ("and so does the mDNS announcement"): the gateway for Android is built
without Avahi's headers, so at its start it writes "mDNS: not announced: this gateway was built without Avahi's headers
(libavahi-client-dev), so it cannot announce itself" (`announce_linux.cpp`), a line written for Linux that names a
package Android does not have. This subsection sets out what Android offers, what an announcement would give on the
phone, what it would take, what a responder of the program's own would cost there, the permission that Android 17
brings, and the choices for the user. It rests on the program's code, the NDK on the Linux test computer, Android's
documentation and the source of Android's responder; nothing was built or run for it.

**The NDK offers no mDNS interface.** The sysroot of NDK r30 holds no `dns_sd.h` and no mDNS library among the
libraries an app may link for API 28; its one network header, `android/multinetwork.h`, serves ordinary DNS. Android's
responder is reached from Java only, through `NsdManager` (API 16): the app registers a service with an
`NsdServiceInfo` that carries the instance name, the type `_http._tcp`, the port and the TXT entries (`setAttribute`),
the registration's listener reports the name registered, which Android changes when another device holds it, and
`unregisterService` withdraws it (<https://developer.android.com/reference/android/net/nsd/NsdManager>,
<https://developer.android.com/reference/android/net/nsd/NsdServiceInfo>). Since Android 13 the responder behind it is
the advertiser of Android's connectivity module (`MdnsAdvertiser`). Section 112.4 recommends registering with the
system's own responder over running one of the program's own; on Android that responder is `NsdManager`.

**The phone's host name is Android's, drawn at random.** Android's advertiser names the device's host `Android_`
followed by eight characters from `0-9A-Z` (or by a UUID in its long form), a different name on each interface, which
"will change every time the interface is reconnected", in place of the former "Android.local" that many devices shared
(`generateHostname` in
<https://android.googlesource.com/platform/packages/modules/Connectivity/+/refs/heads/main/service-t/src/com/android/server/connectivity/mdns/MdnsAdvertiser.java>).
The public `NsdServiceInfo` has `getHostname` but no setter for a host name of the app's own (its `setHostAddresses`,
API 34, sets addresses only). So where a computer's page opens at `http://HOST.local:PORT/` (Section 112.7), the phone
has no name that a person can type or keep: an announcement serves the programs that browse DNS-SD services
(avahi-browse on Linux, Bonjour browsers on macOS, tools that list `_http._tcp`), which then resolve the random name for
them. The VISA tools look for other service types (Section 112.2). A person with a plain browser still needs the address that the
gateway's console gives in the app.

**What an announcement would take.** No library and no new permission at the APK's target SDK 36:

- The app's gateway service would register the service once the gateway listens and withdraw it before the gateway
  stops, in Java, writing the outcome as console lines beginning "mDNS:", as the computers' gateways do.
- It needs the port that the gateway took, which can lie above the one asked for when that one is taken
  (`--port-tries`); `libgateway.so` would export it, as `libengine.so` exports the output's device id (Section 159.28), or the gateway
  would hand its request to the app through a function that the bridge registers.
- The instance name by default is "soundcardlab on HOST" with HOST from `gethostname` (`announce_default_name`,
  `announce_host_label`), which on Android does not give the name the user gave the phone (what it gives on the test
  phone was not checked); the app could take the device's name from Android's settings, which would then be announced on
  every network the phone joins, or announce "soundcardlab" alone and let Android number it on a conflict.
- The gateway's line on Android would say that the app announces it, or that this build does not, instead of naming
  Avahi.

**A responder of the program's own costs more on the phone than on a computer.** Libraries exist that would build for
Android: `mdns.h` (mjansson, public domain, building blocks without probing [RC35]), JmDNS in Java
(<https://github.com/jmdns/jmdns>, Apache-2.0), and Apple's mDNSResponder (Apache-2.0), heavy to embed. Each would
share UDP port 5353 with Android's own advertiser, two answerers for one device, as Section 112.4 sets out for a
computer; and on Wi-Fi the app would have to hold a `WifiManager.MulticastLock` (permission
`CHANGE_WIFI_MULTICAST_STATE`), since Android's Wi-Fi stack otherwise filters out multicast packets not addressed to the
device, and receiving them costs battery
(<https://developer.android.com/reference/android/net/wifi/WifiManager.MulticastLock>). `NsdManager` needs none of
this, Android's advertiser doing the listening. The usable "library" on Android is therefore Android's own.

**Android 17 gates the gateway itself, not only the announcement.** For apps that target Android 17 (API 37), Android
blocks traffic to and from local network addresses unless the user grants the runtime permission
`ACCESS_LOCAL_NETWORK`: outgoing and accepted incoming TCP connections, UDP unicast, multicast and broadcast both ways,
and `NsdManager`; an app that targets API 36 or lower has it through `INTERNET` and must not declare it
(<https://developer.android.com/privacy-and-security/local-network-permission>). The APK targets API 36
(`build_apk.sh`); when it moves to 37, the app must ask for the permission, or the pages stop opening from other devices
on the network, with or without an announcement.

**What the announcement adds to the gateway's exposure.** The gateway listens on every interface and asks no password
(its usage text), on the phone as on a computer, unless the app passes another `--host`; an announcement makes it
findable by name on every network the phone joins, public Wi-Fi included, which a phone joins more often than a
measuring computer does.

**The choices for the user.**

1. The announcement on Android: (a) through `NsdManager` in the app, on by default as on the computers; (b) through
   `NsdManager`, off by default, with a switch in the app; or (c) none, the gateway's line on Android saying so.
2. With an announcement, the instance name: (a) "soundcardlab on" the device's name from Android's settings; or (b)
   "soundcardlab" alone, numbered by Android on a conflict.
3. In any case, the gateway's line on Android names Avahi and `libavahi-client-dev`; it would name Android's case
   instead, a change of one message.
