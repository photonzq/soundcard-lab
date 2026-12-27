### 159.37 What the app can show of an announcement, and IPv6 in the Android port: the service name shown, the IPv6 addresses taken from netlink since apps may not read /proc/net/if_inet6, and both built as the user chose

The user asked, after Section 159.35, whether the app could take the name under which Android's responder announces
the gateway and show it, and whether that would still be useful; and whether the Android port lacks IPv6. This
subsection answers both from Android's sources and documentation and the program's code; nothing was built or run.

**What the registration reports to the app.** When `NsdManager` has registered a service, Android's service passes the
app's listener (`onServiceRegistered`) an `NsdServiceInfo` that holds "only ... the service name and hostname"
(`onRegisterServiceSucceeded` in
<https://android.googlesource.com/platform/packages/modules/Connectivity/+/refs/heads/main/service-t/src/com/android/server/NsdService.java>).
The service name is the one announced, Android's own when the one asked for was taken, on every Android version that
the app supports. The host name reaches the app only on newer systems: `getHostname` (API 36, or Tiramisu SDK extension
17) returns the host name used for advertising, without `.local`, when the info comes from `onServiceRegistered` from
Tiramisu SDK extension 22 on, and null otherwise
(<https://developer.android.com/reference/android/net/nsd/NsdServiceInfo>). Which extension the test phone has was not
checked; the app would test it with `SdkExtensions.getExtensionVersion`.

**What showing them would give.**

- The service name is worth showing: it is what a DNS-SD browser lists, it tells the user that the announcement
  succeeded, and it shows Android's change of name after a conflict (Section 112.5). Unlike the host name and the
  address, it is the app's own choice and stays the same when the phone reconnects or gets another address, and a
  browser that opens it resolves the host and the address current at that moment; it is the one name that a person can
  keep for the phone. Its use rests on a DNS-SD browser on the other computer (avahi-browse, a Bonjour browser, a tool
  that lists `_http._tcp`), since ordinary web browsers and Windows Explorer do not list such services. The console's
  "mDNS:" line would carry it as on the computers, and the app's status line beside the pages' addresses could repeat
  it.
- The host name is of little use to show. An address `http://Android_XXXXXXXX.local:PORT/` opens the pages from a
  computer that resolves `.local` names, but Android draws the name anew each time the interface reconnects (Section
  159.35), and the registration reports it once, so a shown name can be stale without the app knowing; an IPv4 address
  from the network's DHCP server, which the app shows already, often lasts longer. Showing the host name would need its
  validity followed (for instance by `registerServiceInfoCallback`, API 34, on the app's own service), which is more
  than its use asks.

**IPv6 in the Android port: none in the app.** Two things keep it out, one in the app and one in Android's policy.

- The app offers IPv4 alone. Its network list (`MainActivity.networks()`) takes from each interface that is up its
  first `Inet4Address`, then "every network 0.0.0.0" and "this phone only 127.0.0.1", and it passes the choice as
  `--host`; it never passes `--ipv6`, so the gateway listens on IPv4 alone, as the gateways on the computers do unless
  asked (`--ipv6`, interfaces.md, Section 8.9). The code for IPv6 in the gateway is the same on Android, and a gateway
  started from adb's shell takes `--ipv6`.
- Apps may not read the file from which the gateway lists its IPv6 addresses. On Linux and Android `lan_ipv6_addresses`
  reads `/proc/net/if_inet6`, since `getifaddrs` gives no address flags and the gateway leaves out temporary,
  deprecated, tentative and duplicate addresses (`net_addresses.cpp`). Android's SELinux policy grants `/proc/net` to
  the app domains except a list that includes `untrusted_app_all`, whose access "is granted (or not) in their
  individual .te files" (`private/app.te` in
  <https://android.googlesource.com/platform/system/sepolicy/+/refs/heads/main/>), and `untrusted_app_all.te` grants none, so an installed app such as ours cannot read the file. A gateway in the app asked
  for `--ipv6` would listen on IPv6 but list no IPv6 address on its console, and the app, which takes the pages'
  addresses from those console lines, would show none. From adb's shell, whose domain keeps the grant, the list works.
  Neither was tried on the test phone.

**With an announcement, IPv4 alone has one more effect.** Android's advertiser answers for the phone's host name with
its IPv4 and IPv6 addresses, while the gateway listens on IPv4 alone; a browser that resolves the name and tries an
IPv6 address first falls back to IPv4 after the refused attempt, so the pages open, but a DNS-SD tool that takes the
first address it is given may fail. Listening on IPv6 as well, or announcing only where the gateway listens, would
avoid it; how Android's advertiser chooses the addresses it answers with was not read.

**The user's choices.** The user asked for the announcement and an IPv6 tickbox, and chose, of Section 159.35's
cases, the announcement always on wherever the gateway listens on the network (case 1, without a switch), the instance
name "soundcardlab on" the name the user gave the phone (case 2 a), and the tickbox off by default, as `--ipv6` is on
the computers. The announced service name is shown; the host name is left out, for the reasons above.

**What was built.**

- The gateway on Android hands its request to the app (`announce_android.cpp`, which takes the place of
  `announce_linux.cpp` there): `announce_start` keeps the instance name and the port taken and writes the start line,
  'mDNS: announcing "NAME" (_http._tcp, port PORT) through Android's responder (NsdManager), by the app', without a
  `HOST.local` address; `announce_stop` withdraws the request. `libgateway.so` exports
  `scm_gateway_announce_request` and `scm_gateway_announce_outcome` (interfaces.md, Section 27.8), and the outcome is
  written as the line the computers write, "is announced on the network", or "is taken on the network; announced as"
  with Android's new name, or "not announced:" with Android's error. An outcome after the withdrawal is dropped, and the
  outcome's line is written under the lock that `announce_stop` takes, so that the gateway's console is not written
  while it shuts down. A gateway started from adb's shell, which lacks `SCM_APP_ANNOUNCES=1`, says that only the app
  can announce it. `announce_host_label` on Android is `SCM_DEVICE_NAME`, so that `announce_default_name` gives
  "soundcardlab on" the phone's name, cut to 63 bytes as on the computers.
- The gateway's service in the app (`GatewayService.java`) gives the gateway `SCM_APP_ANNOUNCES=1` and
  `SCM_DEVICE_NAME` (Android's setting `Settings.Global.DEVICE_NAME`, else the model's name), looks for the request
  every 500 ms while the gateway runs, registers it once with `NsdManager` (`_http._tcp`, TXT `txtvers=1` and `path=/`),
  reports the outcome to the gateway through the bridge's two new calls (`scm_bridge.cpp`, `Bridge.java`), withdraws
  the registration when the request goes or the service is let go, and writes the withdrawal on the console itself.
  Names cross JNI as standard UTF-8 bytes, as the device lists do (Section 159.34).
- The activity (`MainActivity.java`) has the tickbox "IPv6 as well", saved like the port, enabled for "every network"
  and "this phone only", which the gateway's `--ipv6` takes, and greyed for one interface's IPv4 address, which the
  gateway refuses with `--ipv6` (`listen_address.h`); the engine's service passes the choice on (`EXTRA_IPV6`), and the
  gateway's service adds `--ipv6`. The line of the pages' addresses adds 'Announced as "NAME"', read from the gateway's
  mDNS line, and before Start it names IPv6 where the tickbox counts.
- Where `/proc/net/if_inet6` cannot be opened, the gateway on Android lists its IPv6 addresses from a netlink dump of
  `RTM_GETADDR` (`net_addresses.cpp`), with the flags the file shows: addresses of universe scope that are global or
  unique-local and not temporary, tentative, deprecated or duplicate. The socket is not bound, since Android refuses
  `bind` on a `NETLINK_ROUTE` socket to apps that target API 30 or later, and bionic's `getifaddrs` does not bind
  either; unlike the file's reading, the interfaces' up state is not checked.
- The Android preset no longer switches `SCM_MDNS` off; `gateway/CMakeLists.txt` looks for Avahi's headers off Android
  only and says "mDNS: through the app (NsdManager)" on Android; `build_android.sh`'s comment says so.

Android's responder announces on every network the phone is on, where the computers' gateways announce on the one
interface whose address `--host` names (`AnnouncePlan.address`); the app does not pass that address to `NsdManager`.

**The checks.** On the Linux test computer, HEAD with only these files taken from the worktree (another session had
uncommitted work in it), built in a HOME of its own while another session built in the usual folders:

- the Android build afresh, with no compiler warning, the gateway's configuration saying "mDNS: through the app
  (NsdManager)", and `libgateway.so` exporting `scm_gateway_announce_request` and `scm_gateway_announce_outcome`
  (`llvm-nm -D`);
- the APK built and signed (`build_apk.sh --debuggable`), javac with no note;
- `seccomp_scan.py` (Section 159.27) over the APK's four libraries: no imported function makes a forbidden call;
- the gateway for Linux, built without a warning: `announce_check` 43 of 43 and `net_addresses_check` 61 of 61 passed,
  and a gateway started for 4 s announced itself through Avahi as before and withdrew at its end.

Nothing of it has run on the phone: the registration, the name Android reports, the netlink list in the app, and the
tickbox are for the next trial there.
