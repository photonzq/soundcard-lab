### 159.42 The pages' address in large type on the app's main screen, in white, with 127.0.0.1 never shown alone while another address is there

The user asked that the app, once the engine has started, show where the pages listen, the address and the port, in
large type, and that a long press copy it to the clipboard and say so. Of the choices put to the user, the block shows
"- Not running -" while the programs are stopped, and a long press copies the whole link. After trying it on the
phone, the user asked for two corrections: the address in white, and 127.0.0.1 never shown alone while the phone has
another address. This subsection records the block as built and the two corrections.

**The large block as built (98358d2a).** The block sits on the main screen under the row of Start and Stop and above
the line "Pages:", which stays as it was. It holds one line for each link of the pages that the gateway gives, the
address and the port without `http://` and without the closing slash. Each line is bold, centred and on one line, and
takes the largest size from 34 sp down to 14 sp at which its text fits the width (TextView's uniform autosizing, API
26), so that a long address, an IPv6 one say, still fits; each line has a fixed room of 52 dp, which autosizing needs
to fit the text into. A long press on a line copies its whole link (a plain-text `ClipData` labelled "Pages") and shows
the message "Address copied". While the gateway does not run the block shows "- Not running -" at 60 % opacity, so
that it keeps its place. The block is built again only when the list of links changes; it grows by a line for each
further address, and keeps its height while the list stays, so that nothing below it moves while the programs run.

**Why the block showed 127.0.0.1 alone.** With the network "every network" the app gives the gateway 0.0.0.0, and the
gateway writes three lines about the pages' address (`page_address_lines` in `gateway/src/net_addresses.cpp`): first
"open http://127.0.0.1:PORT/ on this computer", then "on the network: " followed by a link for each address of the
phone, two spaces apart, or "on the network: no address of this computer found; the page answers on every network
interface" where it finds none, and last a line that warns that every device on these networks can control the
instrument. The app read only lines of the form "open URL" (`PAGE_ADDRESS` in `MainActivity.java`), the form the
gateway writes when it is given one address, of an interface or of this phone only. With every network, the block and
the line "Pages:" therefore held 127.0.0.1 alone, an address that no other device can open, although the gateway
answered on the phone's network addresses as well.

**The corrections (910c7442).** The lines of the block are now drawn in white (`Color.WHITE` in `bigLine`), where they
took the theme's text colour before; "- Not running -" is white too, at 60 % opacity. The app now also reads the line
"on the network: ": every link on it joins the list of the pages' links, each link once, and the line itself tells the
app that the gateway listens on every network, whether or not it found an address. From that list a new method,
`pagesShown`, makes the links that both the block and the line "Pages:" show, by three rules taken in turn:

1. The gateway's links without the loopback ones (127.x.x.x, `[::1]` and `localhost`), wherever any other link is
   among them. With every network this leaves the phone's network addresses, and drops 127.0.0.1.
2. Where the gateway listens on every network but found no address of its own, the IPv4 addresses that the app's
   network list holds for the phone's interfaces (its entries "if:NAME"), each at the port of the gateway's link, since
   the gateway answers on every interface.
3. The gateway's links as they are, only where neither rule leaves a link. That is the case of "this phone only",
   whose link the app reads is 127.0.0.1 (where IPv6 is ticked the gateway adds `[::1]` on the same line, which the
   app does not take).

For the three choices of network, the block then shows these links:

- Every network: the phone's addresses on the network, from the gateway's line or, where it found none, from the app's
  network list; 127.0.0.1 is not shown.
- One interface: that interface's address, as before.
- This phone only: 127.0.0.1, as before, since nothing else is there.

The gateway writes its lines once, when it starts. Where the phone changes network while the programs run, the links
from the gateway's line stay as they were until the programs are started again, while the app's network list, from
which rule 2 takes its addresses, is filled again each time the screen comes back (`onResume`). The corrections leave
that as it was.

**The build.** Built on the Linux test computer from HEAD (55247f6b) with the change, `build_android.sh --checks` and
`build_apk.sh --debuggable` compiled without a compiler warning and without a warning or note from javac. The APK with
the corrections has not yet been tried on the phone; the trial is to start the programs with each of the three
networks and read the block, and to check the white text.

**A build folder keeps a setting that its preset no longer gives.** When `SCM_MDNS=OFF` was taken out of the gateway's
Android preset (d0527ad7), a build folder configured before kept `SCM_MDNS` OFF in its `CMakeCache.txt`, since CMake
keeps a cached setting that no longer comes from the command line. An incremental build in that folder compiled the
`SCM_NO_MDNS` branch of `announce_android.cpp`, which gave two unused-parameter warnings, while the same tree
configured afresh (`build_android.sh --fresh`) built with `SCM_MDNS` ON and without a warning. The Android preset now
sets `SCM_MDNS` ON explicitly and that branch marks its parameters unused (3b192ba4), and `GATEWAY_HDF5` follows the
same rule (Section 159.41). A setting taken out of a preset is therefore set to its new value in the preset instead,
or every build folder made before is configured afresh.
