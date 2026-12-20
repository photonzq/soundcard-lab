# REW (Room EQ Wizard): survey findings, read on 2026-12-07

## How to read the citations

Square-bracket tags point to section I, which gives each source's full URL, the version it describes, the date read and the local copy. Two prefixes are used for help pages:

- **BH:page** stands for `https://www.roomeqwizard.com/betahelp/help/html/<page>`, the help for the V5.40 beta as served today.
- **RH:page** stands for `https://www.roomeqwizard.com/help/help/html/<page>`, the online "release" help tree. It is mostly V5.31-era text, but it has been partly updated (its API page describes an option added in beta 123).

In the text, "release" means V5.31.3 and "beta" means V5.40 beta 155. All quotes are verbatim and short; "…" marks a cut. "Secondary" marks sources that are not the developer's own words. "(unverified background)" marks my own knowledge, and "(inference)" marks a conclusion I drew from evidence.

---

## A. Identity

1. **Name, developer and home page.** REW stands for Room EQ Wizard and is developed by John Mulcahy alone. The site imprint says "This website is owned and operated by John Mulcahy" and gives a UK address [S4, Imprint]. The home page is https://www.roomeqwizard.com/ [S1].

2. **Latest release.** The home page says "The current version is V5.31.3, 25th July 2024." [S1, Downloads; release].
   - The release line ran V5.30 (16 Dec 2023), V5.30.1 to V5.30.9 (up to 17 Feb 2024), V5.31 (23 Mar 2024), V5.31.1 (25 Apr 2024), V5.31.2 (13 Jul 2024) and V5.31.3 (25 Jul 2024) [S6, Revision History].

3. **Latest beta.** The beta page opens with "V5.40 beta 155 6th December 2026" [S7].
   - The series began with "V5.40 beta 1 31st December 2023 … Added: REW REST API" [S7].
   - Beta installers are linked from the developer's AV Nirvana thread, whose first post says "Here are the download links (updated 6th December 2026)" [S8]. I did not download any installer.

4. **Maintenance status.** Development is very active in the beta and has stalled in the release.
   - Betas 147 to 155 came out between 12 Nov and 6 Dec 2026 [S7].
   - On 4 Dec 2026 the developer wrote "Thanks for the data, fixed those for the next build" [S9].
   - The stable download has not changed for about 29 months. FSAF, STI, Java 17, distortion compensation, the 3D views and most API endpoints exist only in the beta.
   - On pace, the developer wrote "I retired from full time employment at the end of 2018, at which point … the pace of REW development increased" [S16, slide 26; Aug 2022].

5. **First release and early history.** The developer's slides say "First released 2004" [S16, slide 2], and the help says "Copyright © 2004-2026 John Mulcahy" [BH:welcome.html].
   - The oldest public history entry is "V3.11 beta 25th March 2005". V3.12 beta (27 Mar 2005) was the "First version packaged with installer" [S6].
   - The precursor, TMREQ Wizard, was a 2003 Java tool for TAG McLaren processors. REW began after TAG McLaren Audio was sold in April 2004 [S16, slide 25].
   - On the measurement method: "The first version of REW used stepped sine … with Goertzel filters to extract the fundamental". "In 2005 exponential sine sweep was added", and the spectrum analyser and RT60 graphs came in 2008 [S16, slide 26].

6. **Platforms.** The help says "REW can be used on Windows XP Pro x64/Vista/7/8/8.1/10/11, macOS 10.15 or later and Linux. 32-bit builds of Win XP are no longer supported." [BH:welcome.html §Requirements; same in RH:welcome.html].
   - The release download table offers Windows 64-bit and 32-bit installers.
   - For macOS 10.15 to 14 it offers a "Notarized universal binary for Intel and ARM Macs".
   - For Linux it offers an AMD64 installer and a "Linux installer (requires a Java 8 runtime)" [S1].
   - The beta's no-JRE Linux installer "(requires Java 17)" [S8].

7. **Distribution.** "REW's installers are built with the Install4J multi-platform installer builder" [BH:welcome.html §Acknowledgements].
   - Windows builds are code-signed: "Windows builds are signed with a new certificate" (beta 125) [S7]. "MacOS installers are notarized" (V5.20.1) [S6].
   - The help is online, as an HTML zip, and as a PDF snapshot (V5.20, Sep 2021), with French and Chinese translations [S1, Help Files].
   - On privacy: "Downloads are free and anonymous." and "The REW application and the REW website do not collect any information about users." [S4].

8. **Scale.** REW is "Written in Java, about 270 thousand lines of code (excluding libraries)" and has "Around 25,000 downloads a month" [S16, slides 2 and 23; 2022].

---

## B. Licence and price

1. **Free to use, including commercially.** The EULA licenses REW "to use Room EQ Wizard without charge for personal, educational and commercial purposes", and "the license granted to you is not a sale" [S3, §1; undated, current]. The features page opens its list with "Free!" [S5].

2. **Redistribution is forbidden.** "Distribution of copies of Room EQ Wizard is strictly forbidden without the prior written consent of John Mulcahy." [S3, §2]. Also, "You may not sell, rent or lease Room EQ Wizard." [S3, §3.1].

3. **Closed source.**
   - The EULA forbids reverse engineering: "You may not, and may not attempt to, modify, reverse engineer, disassemble or decompile Room EQ Wizard." [S3, §3.2].
   - It describes REW as containing "copyrighted material, trade secrets and other proprietary material" [S3, §3.2]. The name and logo may not be used for promotion without consent, and there is a warranty disclaimer [S3, §3.2 and §4].
   - I found no published source code. Stack traces posted by users show obfuscated class names such as "roomeqwizard.components.pC" (secondary) [S9].

4. **Donations.** The home page says "If you find REW useful you can make a donation" [S1, Donations].

5. **The Pro upgrade (the only paid part).**
   - **What it unlocks:** "The Pro Upgrade license unlocks multi-input capture and STI and will also unlock all future pro features and is a one-time fee." [S2].
   - **Who may use it:** "The Pro upgrade code is valid for a single user on any computer they use." [S2].
   - **Price:** the page's Stripe buy buttons read "Buy (US$100)", "Buy (£76)" and "Buy (€87)". The buttons are rendered by script, so the prices are not in the static HTML. I read them in the in-app browser on 2026-12-07 without clicking anything [S2].
   - **Currencies:** "Fixed prices are offered for USD, GBP and EUR to minimise transaction fees." [S2].
   - **Delivery:** "The license code is delivered by email" [S2].
   - **Refund:** "email proupgrades@roomeqwizard.com within 30 days of purchase for a full refund" [S2].
   - **Version requirements:** "Multi-input capture requires REW V5.20 or later, STI requires V5.40." [S2]. STI therefore exists only in the beta today.
   - **Bundled licence:** "The miniDSP UMIK-X multi-channel microphone system includes an REW Pro Upgrade license." [S2].
   - **Outputs are free:** "This upgrade is not required to access multi-channel outputs." [S2].

6. **Other features gated by Pro.**
   - API: "to control REW via the API to make automated sweep measurements requires a Pro upgrade license" [BH:api.html].
   - SPL meters: "REW can have up to four SPL meters with a Pro upgrade or one without." [BH:api.html §SPL meter].
   - RTA level calibration: "Pro upgrade: RTA input level calibrate button allows calibration of the full scale input voltage for any or all of the current input channels" (V5.20.12) [S6].
   - With exactly two inputs selected, distortion is shown per input and stepped sine runs on both inputs at once [S2]. The features page also lists the Pro features [S5, "Pro upgrade features"].

7. **History of the Pro upgrade.**
   - The Pro menu was enabled in "V5.20 RC1 15th October 2020" [S7].
   - It became formal in V5.20.1 (18 Sep 2021): "Added a chargeable Pro upgrade option" [S6].
   - The developer: "The 'Pro' upgrade was first offered in September 2021, an outcome of a collaboration with miniDSP" [S16, slide 26].
   - A 2020 AV Nirvana news item (secondary) said "The REW Pro Upgrade costs $100" [S14].

8. **No separate Pro agreement.** I found no licence agreement for Pro beyond the upgrades page and the general EULA. The website Terms of Use (updated 29 May 2026) cover the website and name Scotland for governing law [S4].

9. **Licences of the components REW credits** (useful for your own program):
   - JAsioHost is LGPL [S22].
   - csjsound-provider and csjsound-wasapi are GPL-2.0 with a "Class Path Exception" [S19, S20].
   - JTransforms has a BSD-style LICENSE [S25].
   - FlatLaf is Apache-2.0, and Hola and Java-WebSocket are MIT (GitHub metadata) [S27].

---

## C. Software stack

1. **Language.** "REW (Room EQ Wizard) is a Java application for measuring room responses and countering room modal resonances." [BH:welcome.html; same in RH:welcome.html].
   - The developer explains the choice: "I decided to try making a Java application, as I had never programmed in an object-oriented language and its cross-platform nature was appealing" [S16, slide 25].
   - The AES report (secondary) paraphrases him as choosing Java so REW could run on Windows, Mac and Linux "without having to modify the code for each" [S17].

2. **Bundled runtime in the release (V5.31.x): Java 8.**
   - The download list reads "V5.31.2 Windows 64-bit installer (51.2 MB, includes private 64-bit Java 8 runtime)" [S6, Previous Versions].
   - The vendor is Azul Zulu since V5.20.1: "Windows and Linux installers include a bundled JRE (Azul Zulu Java 8 without Java FX)", and "The macOS installer is now a universal binary with the Azul Zulu Java 8 runtime" [S6, V5.20.1].
   - A 2022 user log reads "REW V5.20.10 running Azul Systems, Inc. JRE 1.8.0_302 64-bit on Windows 10" (secondary) [S10].
   - The release help says the installers "include private Java runtimes for use by REW if a Java 8 runtime is not already installed" [RH:welcome.html].
   - The vendor and update number of the Java 8 runtime in V5.31.3 itself are not stated.

3. **Bundled runtime in the beta: Java 17.**
   - The runtime moved in steps: "Changed: Java runtime updated to Java 11" (beta 106, 19 Nov 2025). Then "Changed: The macOS build uses Java 11u29 to maintain compatibility with 10.15" (beta 121, 6 Apr 2026). Then "Changed: macOS build is bundled with a Java 17 runtime to fix font fallback bug…" (beta 130, 12 Jul 2026). Finally "Changed: Updated Windows and Linux bundled runtime to Java 17" (beta 131, 26 Jul 2026) [S7].
   - The What's new page says "The Java runtime has been updated to Java 17." [BH:newin5.40.html].
   - A user's crash log for beta 154 reads "REW V5.40 Beta 154 running Eclipse Adoptium JRE 17.0.17 64-bit on Windows 10" (secondary, 3 Dec 2026) [S9].
   - On runtime choice: "Do not install a headless version of the Java runtime, they lack audio I/O" [BH:welcome.html].
   - JVM options live in roomeqwizard.vmoptions (for example -Xmx) or are passed on the command line with a -J prefix [BH:welcome.html §Java Runtime Environment options].

4. **GUI toolkit: Swing with the FlatLaf look and feel.**
   - The help credits "the FormDev FlatLaf look and feel" [BH:welcome.html], and "V5.30 has moved to a new look and feel, FlatLaf" [RH:newin5.30.html].
   - FlatLaf describes itself as a "Look and Feel for Java Swing desktop applications" [S24].
   - User-posted stack traces contain "javax.swing.Timer.fireActionPerformed" and "java.awt.EventDispatchThread" (secondary) [S9, S10].
   - The help also says "Thanks to Gerrit Grunwald for ideas and elements from his Steel Series components" [BH:welcome.html].
   - The graphs are custom code: "Graphing libraries lacked support for log axes and did not properly manage data reduction for plotting" [S16, slide 27].
   - The installers offer options to "disable hardware graphics acceleration" (Windows) and to "enable OpenGL if waterfall generation produces an error" (Linux) [S6, V5.20.1]. This points to Java2D pipeline switches (inference).

5. **Libraries named by the developer** [BH:welcome.html §Acknowledgements]:
   - JTransforms, described as the "pure Java FFT library". The developer notes "an open-source FFT library did not appear until 2007 (JTransforms)" [S16, slide 27].
   - JAsioHost for ASIO.
   - csjsound-provider for WASAPI exclusive and ALSA PCM.
   - Hola multicast DNS. The beta notes mention "scanning for 8c" (Dutch & Dutch speakers), so Hola is probably used for that discovery (inference).
   - The Java WebSocket client.
   - FlatLaf and install4j.

6. **Other components seen in the release notes.**
   - "Fixed: sparkjava library compression settings changed" (beta 138) and "Fixed: API might fail to extract files for Swagger-ui" (beta 151) [S7]. The API server is therefore probably built on the Spark Java micro-framework and serves swagger-ui (inference; Spark Java is an HTTP micro-framework, unverified background).
   - "Fixed: JAXB implementation was missing" (beta 109) [S7].
   - For the RT60 model fit, "A Java port of UNCMIN (by Steve Verrill) is used to find the optimal model parameters" [BH:graph_rt60decay.html].
   - For FSAF: "The source code for the Java port is on Github", and the original MATLAB FSAF code is GPL v3+ [BH:fsafmeasurement.html].

7. **Compiler, IDE and build tools.** None of these is stated anywhere I found; only install4j is named.

8. **Internals.**
   - Sample path: "REW uses 32-bit float to distribute audio data internally which means the effective integer-equivalent dynamic range is 25 bits" [BH:soundcard.html].
   - The RTA has an optional "Use 64-bit FFT" [BH:spectrum.html].
   - Multithreading: "Use multiple cores … has been the default in REW since V5.30" [BH:analysis.html].

9. **Preferences and languages.**
   - Preferences use the Java preferences store at "HKEY_CURRENT_USER\Software\JavaSoft\Prefs\room eq wizard" on Windows, a plist on macOS and "~/.java/.userPrefs/room eq wizard/prefs.xml" on Linux. A file-based rewprefs.txt is optional [BH:welcome.html].
   - The interface text lives in translatable .properties bundles [BH:welcome.html §Language support].

---

## D. Audio I/O

### D.1 Back-ends per operating system

- **Two driver families on Windows.** "On Windows platforms there is a choice of Java or ASIO drivers for the audio interface." [BH:soundcard.html §Drivers]. "On other platforms only Java drivers are supported" [BH:calsoundcard.html].

- **Windows "Java" driver, two access paths.** "The Java drivers on Windows offer two types of access to the interface, WASAPI exclusive or JavaSound's built-in access." [BH:calsoundcard.html].

  - **(a) JavaSound built-in access.**
    - Its limits: "JavaSound's built-in access only supports sample rates up to 192 kHz and only 16-bit stereo data" [BH:calsoundcard.html; text dated Dec 2020, Java 8].
    - The developer says Java's audio support "remains poor on Windows (only supporting stereo at 16 bits) necessitating 3rd party solutions" [S16, slide 27].
    - In OpenJDK 17, Windows Java Sound opens streams with `DirectSoundCreate` and `DirectSoundCaptureCreate` [S23, PLATFORM_API_WinOS_DirectSound.cpp lines 577 and 580]. Its port and volume code uses the WinMM mixer API (`mixerOpen`, `mixerGetLineInfo`) [S23, PLATFORM_API_WinOS_Ports.c line 391]. So this path is DirectSound plus the MME mixer. On Vista and later, DirectSound itself runs over WASAPI shared mode (unverified background).
    - REW steers users away from the OS default entries ("Primary Sound Capture Driver", "Primary Sound Driver", "Java Sound Audio Engine") because "Java Sound Audio Engine is also prone to pops and clicks during playback which degrade measurements." [BH:calsoundcard.html].
    - Separate devices and volume: "Java drivers permit the input and output to be on different devices and allow volume control from REW." [BH:soundcard.html].

  - **(b) WASAPI exclusive.**
    - Device naming and capability: "Devices using WASAPI exclusive are prefixed by EXCL: in REW's device selectors." and "WASAPI exclusive access offers whatever channels and sample rates the interface supports at the highest sample resolution it provides." [BH:calsoundcard.html].
    - The device must have "Allow applications to take exclusive control of this device" ticked in Windows [BH:calsoundcard.html].
    - Credit: "WASAPI exclusive on Windows and ALSA PCM on Linux AMD64 are supported using Pavel Hofman's csjsound-provider" [BH:welcome.html].
    - It arrived in the V5.20.10 early access build (Jul/Aug 2022). The developer wrote: "The Windows-x64 build also has a new JavaSound provider, courtesy of Pavel Hofman, which allows direct access to WASAPI exclusive devices" [S10].
    - How it works, from the library's own documentation: it is an "SPI javax.sound.sampled.spi.MixerProvider for CleanSine javasound dynamic libraries", loaded as `csjsound_amd64.dll` [S19]. The WASAPI DLL is written in Rust (built with `cargo build`) [S20].
    - Format probing: "The native library sequentially tries combinations of rates/channels/sample formats/channel masks to find formats supported by the actual device", testing valid/stored bit pairs "(16, 16), (24, 24), (24, 32), (32, 32)" [S20].
    - REW exposes the probe: "WASAPI exclusive checks for common channel counts up to 16 channels and sample rates up to 1536 kHz." A vmoptions entry such as "-DcsjsoundChannels=1,2,4,32" overrides the channel counts [BH:calsoundcard.html].
    - Developer on reliability: "There isn't usually a problem using the WASAPI Exclusive Java drivers (device names starting with EXCL in REW)." [S12, 16 May 2024].

  - **(c) ASIO through JAsioHost (JNI).**
    - Credit: "ASIO interfaces are supported using Martin Roth's JAsioHost" [BH:welcome.html]. It was introduced in V5.10 (14 Feb 2015): "Added support for ASIO drivers on Windows" [S6].
    - The library: "JAsioHost (JAH) is a Java interface to Steinberg's Audio Stream Input/Output (ASIO) API". It ships as JAsioHost.jar plus jasiohost.dll, passes buffers through `bufferSwitch` callbacks as `ByteBuffer`s, and "you can only load one ASIO driver at time" [S22].
    - A user log shows "com.synthbot.jasiohost.AsioDriver <clinit> INFO: Loaded jasiohost64.dll" (secondary, V5.20.10) [S10].
    - REW's constraint: "ASIO drivers support one ASIO device which must be used for both input and output and REW has no control over levels." [BH:soundcard.html].
    - Rates and formats: "up to 1536 kHz and a variety of formats depending on the driver" [BH:soundcard.html].
    - REW adds a secondary ASIO output, driver reload buttons and "ASIO sample format display in the status bar … REW shows the detected bit depth for input data based on the data values received" [S6, V5.20.1]. It also shows "a warning if the ASIO driver sample rate is not the rate that was requested" [S6].
    - The driver is loaded on the Swing event thread: "Moved ASIO driver loading back into event despatch thread to fix issues with the Komplete Audio 6 driver" (V5.20 RC5) [S7].

  - **(d) ASIO wrappers.**
    - "Pseudo-ASIO drivers such as FlexASIO create an ASIO wrapper around the WDM drivers for devices, allowing input and output through different devices." [BH:soundcard.html].
    - REW has its own FlexASIO panel, but "REW's handling of the configuration file only supports the backend and bufferSizeSamples options" [BH:soundcard.html]. V5.20.10 added "check boxes in the FlexASIO control panel for exclusive mode when using WASAPI" [S6]. The panel reads FlexASIO's portaudiodevices.exe output [S7].
    - FlexASIO's own documentation lists the backends "MME, Windows DirectSound, Windows WASAPI and Windows WDM-KS" and says "The default behaviour is to use DirectSound." [S26].
    - So MME, WASAPI shared mode and WDM kernel streaming are reachable only indirectly, through FlexASIO (or ASIO4All, which REW also mentions and which is WDM-KS based; unverified background).
    - I found no native REW path for WASAPI shared mode, MME or WDM-KS.

- **macOS.**
  - Only the Java drivers are available [BH:calsoundcard.html]. OpenJDK 17 implements macOS Java Sound streams with Core Audio AudioUnits (`#include <AudioUnit/AudioUnit.h>`, `CreateOutputUnit(AudioDeviceID…)`) [S23].
  - Bit depth: "On macOS and Linux 32-bit or 24-bit data is used if the interface offers it." [BH:soundcard.html].
  - REW does not control volume on macOS: "These controls are not enabled on macOS" [BH:soundcard.html]. The rate and format must be set in Audio MIDI Setup.
  - The maximum sample rate is documented inconsistently. The help says "The Java drivers offer sample rates up to 192 kHz on MacOS" [BH:calsoundcard.html]. What's new in V5.30 says "Sample rates up to 1536 kHz may now be selected on macOS" [RH:newin5.30.html]. The developer adds "I have measured without issues at 768 kHz on an M1 mac mini" [S11, Oct 2022].

- **Linux.**
  - Only the Java drivers are available. The AMD64 build adds csjsound's ALSA PCM provider, which "allows direct access to ALSA PCM devices" (V5.20.10) [S10].
  - That library lists "PCM devices … (as opposite to the standard OpenJDK alsa provider which lists only hw cards)", meaning the devices shown by `aplay -L` [S21, S19]. OpenJDK's own Linux back-end calls ALSA `snd_pcm_*` [S23].
  - Rates: "Added support for sample rates from 352.8 kHz to 1536 kHz to the Linux build" (V5.20 beta 49, 2 May 2020) [S7]. V5.20.1 added "an option on Linux to force stereo access" [S6].
  - PulseAudio, PipeWire and JACK are never mentioned in REW's documents. Plugin devices such as "pipewire" or "pulse" usually appear in `aplay -L`, so they would probably be selectable in the AMD64 build (unverified inference).

### D.2 Sample rates, bit depths and channels

- **Java drivers, all systems:** 44.1, 48, 88.2, 96 and 192 kHz, "the default is 48kHz" [BH:soundcard.html §Sample Rate].
- **Windows, JavaSound built-in:** up to 192 kHz, 16-bit, stereo only [BH:calsoundcard.html].
- **Windows, EXCL:** rates depend on the device (probed up to 1536 kHz), channel counts are probed up to 16 by default, and the full device resolution is used [BH:calsoundcard.html]. The probed formats are 16-bit, 24-bit, 24-in-32 and 32-bit [S20].
- **ASIO:** up to 1536 kHz. V5.20.1 "Validated operation at 768 kHz with an RME ADI-2 Pro" [S6].
- **32-bit integer data:** a "Treat 32-bit data as 24-bit" option exists because "Treating them as 32-bit data generates low level harmonic artefacts (at around -160 dBFS)" [BH:soundcard.html].
- **Output channel mapping** is documented three ways:
  - "select up to 17 channels" [BH:soundcard.html];
  - "REW supports up to 16 java output channels" [BH:api.html];
  - "Changed: Java output channel mapping supports up to 24 channels" (beta 128, 13 Jun 2026) [S7].

  The 24-channel figure is the newest.
- **Inputs:** without Pro, REW records one measurement channel plus an optional loopback or reference channel [BH:soundcard.html]. With Pro, "REW captures a contiguous range of input channels" [BH:multichannelcapture.html]. The level meters show up to 32 inputs [S2], although the features page still says 16 [S5].

### D.3 Buffers and latency

- Java buffers are large by default: "The default settings are 32k (meaning the buffer sizes are 32,768 pairs of audio samples)", and "Using larger buffers will increase latency" [BH:soundcard.html].
- The developer: "REW's buffers are huge, the 16k min setting is fine." and "For ASIO use the largest buffer setting available." [S12, May 2024]. The help agrees: "Large buffer size (high latency) is recommended for ASIO" [BH:calsoundcard.html].
- The cost is speed. Stepped sine runs faster with ASIO because "the input and output buffers are smaller than when using Java drivers" [BH:spectrum.html].
- The RTA and scope process blocks of 8k samples [BH:spectrum.html; BH:scope.html].
- REW does not calibrate a fixed round-trip latency. Each sweep is aligned either to a timing reference or to features of the impulse response itself (D.4).

### D.4 Timing reference and delay compensation

- **Purpose.** "Using a timing reference allows REW to eliminate the variable propagation delays within the computer and interface so that separate measurements have the same absolute timing." [BH:makingmeasurements.html].
- **Without a reference,** t=0 is placed in one of three ways [BH:makingmeasurements.html]:
  - at the IR peak, interpolated from an oversampled IR;
  - at the IR start, the first point above 10% of the peak;
  - "from delay estimate", which cross-correlates the IR with a minimum-phase version of itself.
- **Loopback reference.** There are two modes [BH:makingmeasurements.html]:
  - "Use loopback as timing reference";
  - "Use loopback as cal and timing reference", which either merges the loopback response into the IR or makes calibration data from it, with 0 dB at 1 kHz and a 20 dB cap on the correction.

  The cal-and-timing mode was added in V5.20.12 [S6].
- **Acoustic reference.**
  - "The timing signal is a sweep from 5 kHz to 20 kHz lasting about 700 ms." [BH:makingmeasurements.html]. The developer adds "It is not configurable." [S13, 2022].
  - It is played on a reference speaker that has a tweeter, before the measurement sweep, with a "Ref level trim". Delays come out relative to the reference speaker's distance and can be negative.
  - "Note that multiple sweeps cannot be used when using an acoustic timing reference." [BH:makingmeasurements.html].
  - It is REW's workaround for USB microphones, which "do not support a loopback connection for a precise timing reference" [BH:gettingstarted.html].
- **File playback.** The sweep WAV must contain the acoustic timing reference, which REW uses "to synchronise input capture to playback". A "wired timing reference" option (V5.30) lets the timing signal arrive on a different input channel [BH:makingmeasurements.html; RH:newin5.30.html].
- **Timing offset and system delay.** A timing offset can be set by hand or from "Estimate IR Delay", and REW reports a "System Delay" [BH:makingmeasurements.html]. Whether that delay is taken from the IR peak or the estimated IR start is a preference [BH:analysis.html].

### D.5 Separate input and output devices, and clock drift

- **When separate devices are possible.** Input and output can be different devices with the Java drivers, or with ASIO wrappers; plain ASIO allows only one device [BH:soundcard.html].
- **Automatic clock correction with the acoustic reference.** "an additional timing reference signal is played at the end of the sweep and the time between the timing reference signals is used to calculate any clock adjustment" [BH:analysis.html].
- **Automatic clock correction with a loopback.** "To apply this correction the sweep must start below 1 kHz and end above 10 kHz." [BH:analysis.html].
- **When it was added.** V5.20.1 "Added Analysis options to automatically correct any difference between the input and output clock rates". The same release added "manual clock adjustment in the Impulse graph controls" and made soundcard calibration "check for and correct input/output clock rate mismatch" [S6].
- **Limits.** V5.30 set "The maximum clock adjustment is now 400 ppm, a warning is shown if the clock adjustment is more than 250 ppm as it is likely due to dropouts" [RH:newin5.30.html]. V5.30.9 (17 Feb 2024) raised it: "Allow clock corrections up to 1500 ppm to be applied, with a warning" [S6]. The API's measurement summary reports `clockAdjustmentPPM` [BH:api.html].
- **Why drift matters (my illustration).** A 256k sweep at 48 kHz lasts 5.46 s, so a 100 ppm mismatch slips 0.55 ms, about 26 samples, across the sweep. The help says "a significant difference in clock rates could cause severe distortions in the shape of the impulse response" [BH:makingmeasurements.html].
- **Averaging is restricted.** "Do not use multiple sweeps if the input and output are on different devices" [BH:makingmeasurements.html]. Synchronous pre-averaging needs one shared clock.
- **RTA side.** Periodic noise and multitone measurements with rectangular windows need a shared clock. "Monitor clock match" reports the mismatch in ppm [BH:spectrum.html]. V5.31 made "IMD and TD+N calculations tolerate clock rate differences up to 200 ppm" [S6].
- **FSAF side.** FSAF uses timing markers. "USB microphones which rely on the USB clock are not suitable for FSAF measurement as the USB clock is not stable." [BH:fsafmeasurement.html].
- **What the developer has said.**
  - A UMIK microphone "gets its clock from the USB host" [S12, 15 Feb 2024].
  - "High timing errors are not caused by delays. They are usually caused by dropouts on either replay or capture, due to buffers too small or sometimes very long USB leads." [S12, 16 May 2024].
  - On several USB microphones: "The sample clocks are internal to the mics, they will not be synchronised." [S14, 21 Oct 2020].

- **How the adjustment is found and applied, in the developer's words.**
  - With the acoustic reference: "There are two timing signals, both from the reference speaker", and "REW uses the time between the signals to work out the difference between the replay and record clock rates." [S29, post 86602, 21 Dec 2022]. Each signal is the 5 kHz to 20 kHz sweep of about 700 ms (D.4).
  - Only the ratio of the two clocks is found: "all that can be determined is how the clocks relate to each other" [S29, post 86619].
  - With a loopback: "the loopback signal is analysed to calculate any clock adjustment required". Also: "It may not be possible to calculate the adjustment if the input doesn't have good low frequency extension", and the acoustic reference can then be used instead [S28, 7 Jul 2019].
  - What the correction repairs: "That doesn't have much effect on the frequency response magnitude", but "it will affect the phase response and the appearance of the impulse response" [S29, post 86617].
  - The manual adjustment is a slider from −500 to +500 ppm with a live preview, applied again for more. The help warns that "clock adjustment is a computationally intensive task", and it is "enabled for log sweep measurements made with REW V5.20 beta 2 or later" [BH:graph_impulse.html].
  - When the second signal is missed: "If the second timing chirp is intermittent it is possible something in the replay path is truncating the output" [S30, post 83699, 7 Oct 2022]. The same code finds the signals in live and in imported sweeps [S30, post 91362, 6 May 2023].
  - On a loopback through two devices, the developer pointed to the measurement's Info panel, which "will show any clock adjustment (in ppm)", and wrote: "It is generally best to use the same device for input and output when making stepped sine measurements." [S31, 19 May 2021].
  - The limits moved. In the V5.20.14 early-access builds a warning above 200 ppm was added on 8 January, and on 25 January "The maximum clock adjustment has been reduced to 400 ppm, adjustments larger than 200 ppm are likely to be due to dropouts" [S11]. The year is 2023: the thread ran from October 2022 to November 2023. V5.30's 250 ppm warning and V5.30.9's 1500 ppm limit followed (above).
  - Not published: how the time between the two signals is measured, how the loopback is analysed and why its sweep must cover 1 kHz to 10 kHz, and whether the correction resamples the capture or corrects the phase.

**What a clock difference does to a log sweep (my analysis, not the developer's).** REW measures with an exponential (log) sweep. Write it as $x(t) = \sin\bigl(2\pi f_1 L\,(e^{t/L} - 1)\bigr)$ for $0 \le t \le T$, with $L = T/\ln(f_2/f_1)$, so that the frequency $f$ is played at

$$
\tau(f) = L \ln\frac{f}{f_1}. \tag{1}
$$

Let the capture's clock run $1 + \varepsilon$ times as fast as the replay's. On the program's nominal time axis the recording is then the played sweep stretched by $1 + \varepsilon$, $y(t) = x\bigl(t/(1 + \varepsilon)\bigr)$, after the path's delay. Its instantaneous frequency at $t$ is $f_1 e^{t/((1 + \varepsilon)L)}/(1 + \varepsilon)$, so the frequency $f$ arrives at $t_\mathrm{c}(f) = (1 + \varepsilon)\bigl(\tau(f) + L\ln(1 + \varepsilon)\bigr)$. Deconvolution with the nominal sweep places each frequency at the time it arrived less the time it was played (the stationary-phase picture of the sweep), so the impulse response gains, to first order in $\varepsilon$, the delay

$$
\Delta t(f) = t_\mathrm{c}(f) - \tau(f) \approx \varepsilon\,\bigl(\tau(f) + L\bigr). \tag{2}
$$

The term $\varepsilon L$ is a delay common to every frequency, which a timing reference or the impulse's peak takes up. The term $\varepsilon\,\tau(f)$ grows with the logarithm of the frequency, and it is what spreads the impulse response. Take a 256k sweep at 48 kHz from 20 Hz to 20 kHz: $T = 262\,144/48\,000 = 5.461$ s and $L = 5.461/\ln 1000 = 0.791$ s. At 100 ppm, Eq. (2) gives 388 µs at 1 kHz and 570 µs at 10 kHz, so 10 kHz arrives 182 µs, 8.7 samples, after 1 kHz. That is a phase of $2\pi \times 10^4 \times 182 \times 10^{-6} = 11.4$ rad at 10 kHz, and $\varepsilon T = 546$ µs across the whole sweep (Figure 1). The magnitude barely moves, since each frequency is only re-timed and its level changes by a fraction of order $\varepsilon$, under 0.001 dB at 100 ppm. That matches the developer's remark. Eq. (2) also shows why longer sweeps suffer more, since $\Delta t$ scales with $L$ and so with $T$.

![Figure 1](../figures/rew_clock_drift.png)

*Figure 1. The extra delay that Eq. (2) puts on each frequency of a log sweep, for clock differences of 20 and 100 ppm, with a 256k sweep at 48 kHz from 20 Hz to 20 kHz. The dots mark the two frequencies of REW's loopback rule. My illustration, from `scripts_archive/fig_rew_clock_drift.py`; REW's own method is not published.*

**How the two estimates can work (my analysis).** With two markers, REW plays the first and the second $N_\mathrm{p}$ replay samples apart, a number it knows because it writes the output. It finds them $N_\mathrm{c}$ capture samples apart by correlating the recording with the 5 to 20 kHz chirp. The path's delay is the same for both markers, so it cancels:

$$
1 + \varepsilon = \frac{N_\mathrm{c}}{N_\mathrm{p}}, \qquad
\sigma_\varepsilon = \frac{\sqrt{2}\,\sigma_t}{T_\mathrm{sep}}, \tag{3}
$$

with $\sigma_t$ each marker's timing scatter and $T_\mathrm{sep}$ the time between the markers. That time is about 7 s for a 256k sweep at 48 kHz, being the sweep's 5.46 s, the first marker's 0.7 s and the gaps (my estimate). A user's UMIK-2 read 19.1 to 19.2 ppm in every sweep once a USB problem was fixed [S12, another user, 17 May 2024]. A scatter of 0.1 ppm over 7 s needs each marker within $0.1 \times 10^{-6} \times 7/\sqrt{2} = 0.49$ µs, 0.024 samples at 48 kHz, which a correlation peak interpolated between samples can give. Eq. (3) also explains the dropout warnings. Frames lost between the markers add to $N_\mathrm{c} - N_\mathrm{p}$ as if the clock were off, by $B/(T_\mathrm{sep} f_s)$ for $B$ lost frames. One lost buffer of 512 frames therefore reads as $512/(7 \times 48\,000) = 1524$ ppm, and one of 256 as 762 ppm, while the clean readings in S12 were 19.2 and 28.8 ppm. That is why REW treats more than 200 to 250 ppm as a likely dropout and caps the correction.

A loopback is a pure delay, so by Eq. (2) any change of its delay with frequency comes from the clocks. Its delay measured at two frequencies $f_a < f_b$, divided by the time the sweep took between them, gives

$$
\varepsilon = \frac{\Delta t(f_b) - \Delta t(f_a)}{\tau(f_b) - \tau(f_a)}
= \frac{\Delta t(f_b) - \Delta t(f_a)}{L \ln(f_b/f_a)}. \tag{4}
$$

REW's rule that the sweep start below 1 kHz and end above 10 kHz reads as $f_a = 1$ kHz and $f_b = 10$ kHz, a decade that the example sweep crosses in $L \ln 10 = 1.82$ s, 182 µs per 100 ppm. It also explains the remark on low-frequency extension, because the loopback's own group delay at $f_a$ enters the numerator of Eq. (4). A first-order high-pass at $f_c$ delays the frequency $f$ by $f_c/\bigl(2\pi(f^2 + f_c^2)\bigr)$: 1.59 µs at 1 kHz for $f_c = 10$ Hz and 15.8 µs for $f_c = 100$ Hz. Those delays bias Eq. (4) by $-0.87$ and $-8.6$ ppm. This is my reading of the rule; REW's own analysis is not published.

**How the correction can be applied (my analysis).** Two ways fit what is published. Neither is confirmed.

- **Resampling the capture** by $1/(1 + \varepsilon)$, then deconvolving again. This undoes the stretch exactly, for every part of the response. On a capture of several seconds it is costly, which fits "computationally intensive".
- **Multiplying the transfer function** by $e^{\,\mathrm{i}2\pi f\,\varepsilon(\tau(f) + L)}$, the inverse of Eq. (2). This changes the phase alone, which fits the help's "magnitude is not affected". It needs the sweep's law, which fits the restriction to log sweeps.

The manual adjustment's limit to measurements made with V5.20 beta 2 or later suggests that from then on REW keeps something the correction needs, but which of the two it uses is not published.

### D.6 Other I/O details

- **Dither.** "Play dither before sweep" and "Fill silence with dither" keep DACs and HDMI chains from muting [BH:makingmeasurements.html]. Sweep files may carry "2 to 3 seconds of dither" at the start [BH:siggen.html].
- **Input conditioning.** Inputs can be inverted or given a 2 Hz high-pass. A "Virtual balanced" input adds or subtracts a second input and scales the result by 0.5 [BH:soundcard.html]. The beta adds an input polynomial for distortion compensation [BH:newin5.40.html].
- **USB mic SPL needs explicit device selection.** REW must read the OS input volume to show correct SPL, so "the input device and input for the mic must be selected (they must not be left as "Default Device")" [BH:soundcard.html].
- **Hot-plug is slow.** A newly connected USB interface "may take up to 1 minute for it to appear" [BH:calsoundcard.html]. Beta 136 automatically reselects devices that reconnect [S7].

---

## E. Measurement features and methods

1. **Sweep measurement.**
   - "REW uses a logarithmic sine sweep method" [BH:gettingstarted.html]. The sweep spans half the start frequency to twice the end frequency, limited by $f_s/2$.
   - "If the start frequency is below 20Hz the signal begins with a linear sweep from DC to 10Hz, followed by a logarithmic sweep" [BH:siggen.html].
   - Lengths run from 64k to 4M samples, with 256k as the default [BH:makingmeasurements.html]. The 64k option is "at sample rates of 48 kHz or lower" [RH:newin5.30.html]. The 2M and 4M options came in V5.20.1 [S6].
   - Deconvolution: the help says "A process called "Fast Fourier Transform" (FFT) is used to calculate the phase and amplitude of the frequency spectrum that made up the sweep", and REW compares that with the spectrum sent, then applies an inverse FFT [BH:gettingstarted.html].
   - When asked how the IR is derived, the developer pointed to Müller and Massarani's "Transfer function measurement using sweeps" [S18]. The exact algorithm (spectral division versus inverse filter, regularisation) is not documented.
   - Repetitions use "synchronous pre-averaging" [BH:makingmeasurements.html].
   - The IR is truncated to "A 1 second period … before the peak, and by default a 1.7 second period … after the peak" (at 48 kHz), with longer options [BH:analysis.html].

2. **Impulse-response windowing.**
   - Left and right windows are chosen from several shapes. By default the right window is 500 ms and the left 125 ms (when the sweep ends above 200 Hz) [BH:analysis.html].
   - An optional "frequency-dependent Gaussian window", with width given in cycles or octaves, can be added [BH:impulseresponse.html].
   - The beta adds a multi-time window whose widths are set at octave centres [BH:analysis.html].
   - The IR is oversampled for display with a windowed sinc, an FFT time shift or no oversampling [BH:analysis.html].

3. **Frequency, phase and group delay.**
   - Responses are converted to "96 data points in each octave" after "a 1/48th octave smoothing filter" [BH:analysis.html].
   - "The group delay for the measurement is calculated from the slope of the phase trace." [BH:graph_groupdelay.html].
   - A minimum phase is computed from the magnitude [BH:minimumphase.html]. The help does not name the algorithm (Hilbert or cepstral is my guess, unverified background). Excess phase and excess group delay follow from it, and phase can be wrapped or unwrapped [S5].

4. **Distortion from sweeps.**
   - "Impulse responses measured using logarithmic sweeps separate harmonic distortion from the linear part of the system response." [BH:graph_distortion.html]. Harmonics 2 to 9 and THD are shown.
   - The plots "use frequency-dependent windows to minimise noise, that produces a smoothing effect roughly equivalent to 1/48 octave" [BH:graph_distortion.html].
   - The lower limit is 10 Hz, the bottom of the logarithmic part of the sweep. An optional normalisation to the harmonic frequency follows Temme (AES 1993) [BH:graph_distortion.html].

5. **RTA and spectrum.**
   - "The Mode can be set to Spectrum … or to various RTA resolutions from 1 octave to 1/48 octave" [BH:spectrum.html].
   - FFT lengths run from 8k to 4M, with automatic overlap that can be limited.
   - Averaging can be N-block, exponential, or "Forever" with an optional stop count.
   - Windows include Rectangular, Hann, Flat Top, Blackman-Harris 4 and 7, Dolph-Chebyshev 150 and 200, and a 9-term cosine-sum with sidelobes at −235 dB [BH:spectrum.html].
   - "Coherent averaging averages the complex FFT data". Cross-correlation averaging is also available when one signal drives both the measurement and loopback inputs [BH:spectrum.html].
   - The 1/1-octave RTA shows PNC, NCB, NC and NR noise ratings, and WAV files can be processed offline [BH:spectrum.html].

6. **THD, THD+N and related figures in the RTA.**
   - REW reports THD (up to the 50th harmonic), N+D (A-weighted), N, THD+N, SNR, ENOB, HHD (harmonics 10 to 50) and harmonic phases [BH:spectrum.html].
   - Definition: "The THD+N figure is calculated from the ratio of the input power minus the fundamental power to the total input power", that is $(P_\mathrm{in}-P_\mathrm{fund})/P_\mathrm{in}$ [BH:spectrum.html].
   - The AES17 notch option takes "the power within a one octave span around the fundamental frequency" [BH:spectrum.html].

7. **IMD and multitone.**
   - Dual-tone presets are "SMPTE, DIN, CCIF, AES-17 MD, AES-17 DFD, TDFD options and Custom". Triple-tone presets are "Borberly, Cordell, Klingelnberg and Custom" [BH:siggen.html].
   - REW reports DFD2/DFD3, MD2/MD3, IMDpwr and TD+N. DIM30 and DIM100 arrived in beta 136 [BH:spectrum.html; S7].
   - Multitone TD+N and SNR need a rectangular window and a shared clock [BH:spectrum.html].

8. **Stepped sine.**
   - Frequency can be stepped "between 1 and 96 points per octave", and level "down to 0.1 dBFS" [BH:spectrum.html]. Tests cover THD against frequency and level, IMD against level, IMD and DFD against frequency (beta), and multitone TD+N.
   - "To avoid scalloping loss effects the test frequencies use the closest FFT bin frequency" [BH:spectrum.html].
   - Options include settling time, silence interval, stopping on clipping or a distortion limit, and noise-floor capture.

9. **SPL meter.**
   - "an integrating, logging sound level meter" giving SPL, Leq and SEL (all three at once in beta 127), with A, C or Z weighting, Fast or Slow time constants and LCpeak, plus a logger [BH:splmeter.html; S7].
   - The help claims "IEC class 0 performance when used with a calibrated microphone" [BH:splmeter.html]. This is the vendor's claim, not a certification.

10. **Scope.** "The Scope emulates a two channel oscilloscope with an additional math channel", with triggers, cursors and data export [BH:scope.html].

11. **Generator.**
    - Signals come in "four groups, Tones, Multitone, Noise and Sweeps" [BH:siggen.html]. They include sine with added harmonics, band-limited square and sawtooth, tone bursts, CEA-2010 bursts, a J-test signal, dual and triple tones, multitone (linear, log or NID spacing), random and periodic pink or white noise, and sweeps. Signals can be exported to WAV.
    - Pink noise follows "Paul Kellett circa 1999" [BH:siggen.html].
    - Periodic noise sequences match the FFT length, with a crest factor that "does not exceed 6 dB" when optimised [BH:siggen.html].
    - "Lock frequency to RTA FFT" allows a rectangular window [BH:siggen.html].

12. **Impedance.**
    - The method uses both input channels and a sense resistor: $Z = R_\mathrm{sense}\,V_\mathrm{right}/(V_\mathrm{left}-V_\mathrm{right})$ ("Rsense*Vright/(Vleft - Vright)") [BH:impedancemeasurement.html].
    - "Three measurements are needed to fully calibrate the rig" (open circuit, short circuit, reference resistor) [BH:impedancemeasurement.html].
    - An optional "bandpass filter … synchronised to the sweep frequency" reduces noise [BH:impedancemeasurement.html].
    - REW also plots EPDR and fits component models for inductors and capacitors [S5].

13. **Thiele-Small parameters.**
    - "Three methods are offered: sealed box, added mass and dual added mass" [BH:thielesmall.html]. Each uses a least-squares fit of an impedance model.
    - The electrical part follows Thorborg and Futtrup (JAES 2011), with a semi-inductance.
    - The mechanical part uses the LOG creep model (Knudsen and Jensen 1993) plus retardation spectra (Agerkvist and Ritter 2010).
    - A simplified model is also given for circuit simulators.

14. **Room acoustics.**
    - EDT, T20, T30, Topt and T60M are computed, along with C50, C80, D50 and Ts. "The RT60 values are estimated by calculating the slope of the Schroeder curve", with bands down to 50 Hz (1/3 octave) or 63 Hz (1/1 octave) "per ISO3382" [BH:graph_rt60.html].
    - The band filters are Butterworth, sixth order by default and up to 48th, and can run forward, time-reversed or zero-phase [BH:graph_rt60.html; S6].
    - The "RT60 Decay" graph fits "f(t) = level*exp(-6*log(10)*t/t60) + noise", that is $f(t)=L\,e^{-6\ln(10)\,t/t_{60}}+N$, to STFT slice decays. The model is in energy, so at $t=t_{60}$ the factor is $10^{-6}$. It is fitted with UNCMIN plus an adaptation of Lundeby's method [BH:graph_rt60decay.html].
    - The beta adds IACC and STI. STI is Pro-only: "the indirect method per IEC 60268-16:2020", with modulation-depth checks against the standard's test signals [BH:sti.html].

15. **Waterfalls, spectral decay and spectrograms.**
    - Spectral decay slides a Hann (left) and Tukey 0.25 (right) window along the IR [BH:graph_csd.html]. "A Fourier plot is classical waterfall, produced by sliding a window along the impulse response" [BH:graph_waterfall.html].
    - Burst-decay modes are available, and the beta adds 3D views.
    - Spectrograms can be Fourier, burst decay, wavelet, or Airy and Morlet continuous wavelet transforms. The latter use "the algorithm described in Arts, L., & van den Broek, E. (2022)" [RH:newin5.30.html].

16. **EQ filter generation.**
    - "REW assigns filters to match the Predicted response to the Target Response, beginning with the area within the Match Range where the measurement is furthest from the target" [BH:eqwindow.html]. Gains, Qs and frequencies are then optimised. Boost Q is limited so that a filter's decay stays near 500 ms, and shelf filters are optional.
    - Modal analysis is a "parametric analysis of a segment of the impulse response" [BH:eqwindow.html]. "Modal" filters target a chosen T60.
    - Many hardware and software equalisers are supported. REW can export biquad coefficients and can "Measure with these filters" [BH:eqwindow.html].

17. **Alignment tool.** It adjusts "gain, polarity and delay … to a pair of measurements with a live preview of the summed result" [BH:graph_allspl.html]. It works in phase mode or impulse mode; impulse mode uses "a 1/3 octave zero phase filter" and cross-correlation.

18. **Multi-input capture (Pro).** It produces an rms average with an underlay showing the spread of inputs, plus individual measurements. Inputs can be weighted, SPL-aligned and grouped, and the beta adds cross-correlation alignment and vector averaging [BH:multichannelcapture.html].

19. **Averaging and trace arithmetic.**
    - Averages can be RMS, dB, vector, RMS+phase or dB+phase, and there is a vector sum [BH:graph_allspl.html].
    - Arithmetic covers add, subtract, multiply and divide, 1/A with a maximum gain, merge, and A×B conjugate [S5; S6].

20. **Calibration.**
    - Soundcard calibration files come from a loopback measurement and "are specific to the sample rate being used" [BH:calfiles.html].
    - Microphone and meter calibration files are tied to the input device and channel. They may carry "Sens Factor =…dB" (USB microphones) or "Sensitivity -12.34 dBFS" (analog microphones) [BH:calfiles.html].
    - SPL can be calibrated against an external meter or a 94 dB calibrator, and input and output voltages via "FS sine Vrms" [BH:inputcal.html; BH:calfiles.html].
    - REW can compensate a C-weighted SPL meter used as the input [BH:calfiles.html].

21. **Offline and FSAF measurements.**
    - "Import sweep recordings" builds a measurement from a recorded response and the REW sweep file. "Using a timing reference signal is required for offline measurement." [BH:offlinemeasurements.html].
    - FSAF (beta) measures with noise or music and gives TD+N residuals [BH:fsafmeasurement.html].

22. **Distortion compensation (beta 136).** It is "referred to as a parallel Hammerstein model", with complex coefficients made through a Hilbert-transform filter. The data are oversampled four times at 44.1 and 48 kHz before processing [BH:distcomp.html].

23. **Other tools.**
    - A room simulator handles up to 8 subwoofers [S5].
    - A frequency meter "uses a form of reciprocal counting with interpolation and averaging on oversampled data" [S10].
    - There are level meters and a relative gain and phase panel [S16, slide 12].

---

## F. Automation (REW API) and data formats

1. **When the API arrived.** "V5.40 beta 1 31st December 2023 … Added: REW REST API" [S7]. The thread for it was opened on 3 Jan 2024 [S8].
   - The V5.31 release notes (23 Mar 2024) already include API items: "Added: API endpoints to access the IR window settings for each measurement" [S6]. So the API ships in the V5.31.x release too. How much of it is in V5.31.3 compared with the beta is unknown.

2. **Protocol and port.**
   - "REW has an API accessible over http at localhost (127.0.0.1), the default port is 4735." [BH:api.html]. The developer calls it "REST(ish) with webhooks" [S8]. Data models are JSON, set with PUT or POST, and long commands return 202 Accepted (beta 4) [S7].
   - The server starts from a button in the API preferences, from a "Start the API when REW starts" option (beta 123), or with `-api` [BH:api.html; S7].
   - `-port N` chooses the port (values below 1024 are ignored). Since beta 136, "up to 10 successive ports will be tried" if the port is busy [S7].
   - The help contradicts itself on remote access. It says "It cannot be accessed outside the machine REW is running on", yet offers `-host "0.0.0.0"` [BH:api.html].

3. **Documentation.**
   - "The API documentation is served by swagger-ui and can be accessed by browsing to localhost:4735." [BH:api.html].
   - "The OpenAPI specification for the API can be accessed at localhost:4735/doc.json or localhost:4735/doc.yaml" [BH:api.html].
   - The online help page is BH:api.html, with an older copy at RH:api.html. The developer: "The API is a work in progress" [S8].

4. **Endpoint families** (the help's index) [BH:api.html]:
   - Application: commands, graph control, errors and warnings, blocking, logging.
   - Audio: driver, sample rate, Java and ASIO settings, input and output calibration, distortion-compensation polynomials.
   - Input levels.
   - Measurements: summaries; frequency response, group delay and IR data; IR windows; distortion; waterfall, spectrogram, minimum-phase and RT60 generation; smoothing; t=0 offset; Align SPL; arithmetic.
   - EQ and filters, groups and the alignment tool.
   - Measure: SPL, impedance and calibration sweeps.
   - Generator, SPL meter and SPL logger.
   - RTA, including distortion compensation, and stepped measurement.
   - Import: FR or IR files and data, RTA files, sweep recordings.
   - Room simulator.

5. **How it works in practice.**
   - Blocking mode (`/application/blocking`) makes a call wait for completion: "If REW has not responded within 10 seconds an internal error response will be issued." [BH:api.html].
   - Long commands can call back to a `resultUrl`, and webhook subscriptions push updates: "If REW does not get an OK response to an update the subscription will be cancelled." [BH:api.html].
   - "Arrays are transferred as Base64-encoded strings generated from the raw bytes of the 32-bit float sample values", and the help warns "byte order is big-endian" [BH:api.html].
   - Measurements should be addressed by UUID: "Using index numbers for measurements is NOT recommended." [BH:api.html].
   - Measurement summaries include `clockAdjustmentPPM`, `timeOfIRStartSeconds`, cal-file paths and more [BH:api.html].

6. **What Pro gates in the API.** "All API GET methods are available whenever the API is running … to control REW via the API to make automated sweep measurements requires a Pro upgrade license." [BH:api.html].

7. **Examples.** The help links two third-party repositories: QC pass/fail evaluation at github.com/audiomacgyver/rew-iqc and RTA scripting at github.com/marionette609/rew-scripts [BH:api.html; S8]. I did not open them.

8. **Command line and launch options.**
   - `-api`, `-port`, `-host`, and `-nogui` ("you must use the application shutdown command to close REW") [BH:api.html].
   - `-noaudio` [BH:api.html §Audio].
   - `-prefs <file>` and `-initialprefs <file>`, and `-J<JVM option>` [BH:welcome.html].
   - vmoptions entries `-Drew.preferences.file`, `-Drew.initialpreferences.file` [BH:welcome.html] and `-DcsjsoundChannels` [BH:calsoundcard.html].

9. **File formats** [BH:file.html; BH:dataimport.html]:
   - `.mdat`: "Save the current measurement in a binary format with the extension ".mdat"". No specification is published, and a sample file is offered on the home page [S1]. `.req` holds binary EQ filter sets.
   - Text export of a measurement: "The format is compatible with the .FRD format." There is also "Export measurement as MLSSA .frq".
   - IR WAV export: "16, 24 or 32-bit signed PCM or 32-bit Float". The peak sits at 1 s unless windowed or a t=0 sample index is set (default 256 since V5.30), and the export can be resampled to several rates with a windowed sinc.
   - Filter IR WAV export (128k samples) and IR text export (header plus one value per line).
   - Distortion, RT60, spectrum, SPL-log and scope text exports.
   - Equaliser formats: CamillaDSP YAML, Grace m908 CSV, and miniDSP, SigmaStudio and Q-SYS coefficient files [RH:newin5.30.html; BH:newin5.40.html].
   - Imports of frequency response or impedance accept ".txt, .frd, .dat or .zma".
   - Impulse responses are imported "from a WAV, AIFF, Flac, MP3, TXT, ARTA .pir or a .pcm file (raw data)", plus COMSOL and lspCAD text, up to about 60 s.
   - Audio data and sweep recordings can be imported, and calibration files are `.cal` or text.

---

## G. Distinctive design choices worth copying or avoiding

**Worth copying**

1. **Pluggable audio back-ends behind one API.** REW keeps a portable default path and adds per-OS paths for serious work: WASAPI exclusive, ALSA PCM and ASIO. The csjsound provider shows that a `javax.sound` MixerProvider can add WASAPI exclusive without touching application code [S19, S10]. The motive is the developer's complaint about Windows Java Sound's "stereo at 16 bits" [S16, slide 27].

2. **Reference the timing to a measured signal.** REW does not trust driver latency; it uses a loopback or an acoustic high-frequency sweep, which also synchronises file playback. A second marker at the end of the sweep estimates clock drift. Correction limits and warnings (250/400/1500 ppm) treat implausibly large values as dropouts [BH:makingmeasurements.html; BH:analysis.html; RH:newin5.30.html; S6; S12].

3. **Three complementary distortion methods.**
   - Log sweeps give fast harmonic separation.
   - Stepped sine gives the lowest-noise THD+N for electronics, at FFT-bin-locked frequencies.
   - Multitone with coherent averaging is quick, but only with a shared clock.
   - The help is explicit about when each should be used [BH:graph_distortion.html; BH:spectrum.html].

4. **Generators matched to the analyser.** Periodic noise sequences match the FFT length, and the generator can lock its frequency to an FFT bin. Rectangular windows then work whenever the clocks are shared [BH:siggen.html].

5. **A tidy calibration structure.** Microphone files are keyed to the input device and channel, and soundcard files to the output device and sample rate. Sensitivity lines live inside the calibration file, and a separate "FS sine Vrms" field handles volts [BH:calfiles.html; S6, V5.20.1].

6. **Careful numerics.** Audio is carried as float32 internally, 24-in-32 data is handled explicitly, dither is optional at 16 to 25 bits, and a 64-bit FFT is available for purely digital paths [BH:soundcard.html; BH:spectrum.html].

7. **Algorithms that are written down.** The RT60 model, optimiser and noise-floor handling are documented in the help, and the STI implementation is validated against the standard's test signals [BH:graph_rt60decay.html; BH:sti.html].

8. **API conventions.** OpenAPI with swagger-ui, a blocking mode for simple scripts, webhooks, UUIDs, a no-GUI mode and a localhost default [BH:api.html].

9. **Crash safety.** REW keeps a temporary copy of each measurement for 7 days and offers recovery after a crash [BH:welcome.html].

10. **The developer's critique of standards.** "No standard for the smoothing kernel, the implementation or even how to validate an implementation". He calls the AES17 notch loosely defined and warns that "proprietary implementations of dominant providers become the de-facto standard" [S16, slide 28]. The lesson for your program is to document your kernels and ship validation data.

**Worth avoiding**

1. **Exposing weak OS paths by default.** The DirectSound-based JavaSound entries (16-bit, stereo, "prone to pops and clicks") appear in REW's device lists [BH:calsoundcard.html].

2. **One ASIO device for input and output.** This is inherited from JAsioHost's one-driver limit and forces users onto wrappers [BH:soundcard.html; S22].

3. **Very large default buffers.** They make stepped measurements slow [BH:spectrum.html].

4. **Documentation drift.** I found these contradictions:
   - the macOS maximum rate (192 kHz versus 1536 kHz);
   - the output channel limit (16, 17 or 24);
   - the number of level-meter inputs (16 or 32);
   - the API's "cannot be accessed outside the machine" against the `-host 0.0.0.0` option.

   [BH:calsoundcard.html; RH:newin5.30.html; BH:soundcard.html; BH:api.html; S7; S5; S2].

5. **An undocumented binary `.mdat` format,** and API index numbers that the help itself calls unsafe [BH:file.html; BH:api.html].

6. **A long freeze of the stable release.** It has not changed since July 2024, while a runtime jump from Java 8 to Java 17 has happened only in the beta [S1, S7]. The developer also notes that "the steady accumulation of features has led to greater complexity" [S16, slide 29].

---

## H. Unknowns

1. **The exact sweep deconvolution.** Whether REW uses spectral division or a Farina-style inverse filter, how it regularises, and how it handles the linear low-frequency segment are not documented. The developer only cites Müller and Massarani [S18].
2. **The Java 8 vendor and update in V5.31.3.** V5.20 notes and a 2022 log say Azul Zulu, but V5.31.3 is not stated.
3. **WASAPI exclusive in the 32-bit Windows build.** The 2022 announcement mentions only the "Windows-x64 build" [S10].
4. **csjsound in the non-AMD64 Linux build,** and whether PipeWire, PulseAudio or JACK work. REW never mentions them; my `aplay -L` reasoning is inference only.
5. **The macOS rate limit** (192 kHz or 1536 kHz), and whether the Java 17 beta builds still run on macOS 10.15. The help says 10.15 or later, but a forum user needed beta 121 for Catalina [S9].
6. **WASAPI shared, MME or WDM-KS selection inside REW.** None is documented; they are reachable only through FlexASIO or ASIO4All.
7. **How Java-driver input and output streams are started and kept aligned inside REW.** This is not documented; REW relies on timing references and on IR features.
8. **The `.mdat` layout.** No public specification exists, and the EULA forbids reverse engineering.
9. **The API in V5.31.3 compared with the beta.** The online release-tree API page has been updated past V5.31.3.
10. **The build toolchain and IDE,** beyond install4j.
11. **The tax treatment, invoices and price history** of the Pro upgrade, and any written terms beyond the upgrades page.
12. **The purpose of the WebSocket client and Hola.** Dutch & Dutch 8c communication is likely (inference).
13. **What is behind the SPL meter's "IEC class 0" claim.** No conformance test is cited.
14. **The clock adjustment's estimator and how it is applied.** Section D.5 gives the developer's statements and my reading of them (Eqs. 1 to 4); the method itself is not published.

---

## I. Sources

All were read on 2026-12-07. Local copies are under `sources/rew/`, and the full path of each file is given below. A plain-text conversion with the same name and the extension .txt sits beside most HTML files.

- **S1** REW home page, https://www.roomeqwizard.com/ — describes release V5.31.3 — `sources/rew/rew_home.html`
- **S2** REW Pro upgrade page, https://www.roomeqwizard.com/upgrades.html — current (mentions V5.40); prices read from the rendered Stripe buttons in the in-app browser — `sources/rew/rew_upgrades.html`
- **S3** EULA, https://www.roomeqwizard.com/eula.html — undated, current — `sources/rew/rew_eula.html`
- **S4** About, Imprint, Privacy and Terms, https://www.roomeqwizard.com/about.html — Terms updated 29 May 2026 — `sources/rew/rew_about.html`
- **S5** Features, https://www.roomeqwizard.com/features.html — current — `sources/rew/rew_features.html`
- **S6** Revision history (release notes), https://www.roomeqwizard.com/changehistory.html — V3.11 beta (2005) to V5.31.3 (2024) — `sources/rew/rew_changehistory.html`
- **S7** Beta release notes, https://www.roomeqwizard.com/beta.html — V5.17 betas (2016) to V5.40 beta 155 (6 Dec 2026) — `sources/rew/rew_beta.html`
- **BH** Beta help (V5.40 beta), index https://www.roomeqwizard.com/betahelp.html (`sources/rew/rew_betahelp_index.html`). Pages cited, all under https://www.roomeqwizard.com/betahelp/help/html/:
  - welcome.html — `sources/rew/betahelp/welcome.html`
  - soundcard.html — `sources/rew/betahelp/soundcard.html`
  - calsoundcard.html — `sources/rew/betahelp/calsoundcard.html`
  - makingmeasurements.html — `sources/rew/betahelp/makingmeasurements.html`
  - analysis.html — `sources/rew/betahelp/analysis.html`
  - api.html — `sources/rew/betahelp/api.html`
  - spectrum.html — `sources/rew/betahelp/spectrum.html`
  - graph_distortion.html — `sources/rew/betahelp/graph_distortion.html`
  - siggen.html — `sources/rew/betahelp/siggen.html`
  - impedancemeasurement.html — `sources/rew/betahelp/impedancemeasurement.html`
  - thielesmall.html — `sources/rew/betahelp/thielesmall.html`
  - graph_rt60.html — `sources/rew/betahelp/graph_rt60.html`
  - graph_rt60decay.html — `sources/rew/betahelp/graph_rt60decay.html`
  - graph_clarity.html — `sources/rew/betahelp/graph_clarity.html`
  - sti.html — `sources/rew/betahelp/sti.html`
  - file.html — `sources/rew/betahelp/file.html`
  - dataimport.html — `sources/rew/betahelp/dataimport.html`
  - offlinemeasurements.html — `sources/rew/betahelp/offlinemeasurements.html`
  - gettingstarted.html — `sources/rew/betahelp/gettingstarted.html`
  - impulseresponse.html — `sources/rew/betahelp/impulseresponse.html`
  - minimumphase.html — `sources/rew/betahelp/minimumphase.html`
  - graph_groupdelay.html — `sources/rew/betahelp/graph_groupdelay.html`
  - graph_allspl.html — `sources/rew/betahelp/graph_allspl.html`
  - eqwindow.html — `sources/rew/betahelp/eqwindow.html`
  - multichannelcapture.html — `sources/rew/betahelp/multichannelcapture.html`
  - calfiles.html — `sources/rew/betahelp/calfiles.html`
  - inputcal.html — `sources/rew/betahelp/inputcal.html`
  - splmeter.html — `sources/rew/betahelp/splmeter.html`
  - scope.html — `sources/rew/betahelp/scope.html`
  - graph_waterfall.html — `sources/rew/betahelp/graph_waterfall.html`
  - graph_csd.html — `sources/rew/betahelp/graph_csd.html`
  - fsafmeasurement.html — `sources/rew/betahelp/fsafmeasurement.html`
  - distcomp.html — `sources/rew/betahelp/distcomp.html`
  - newin5.40.html — `sources/rew/betahelp/newin5.40.html`
  - proupgrades.html — `sources/rew/betahelp/proupgrades.html`
- **RH** Release-tree help, under https://www.roomeqwizard.com/help/help/html/ (mostly V5.31 text, partly updated). Pages cited:
  - welcome.html — `sources/rew/relhelp/welcome.html`
  - newin5.30.html — `sources/rew/relhelp/newin5.30.html`
  - soundcard.html — `sources/rew/relhelp/soundcard.html`
  - api.html — `sources/rew/relhelp/api.html`
- **S8** AV Nirvana, "REW API beta releases", page 1 (first post by J. Mulcahy, created 3 Jan 2024, links updated 6 Dec 2026), https://www.avnirvana.com/threads/rew-api-beta-releases.12981/ — `sources/rew/avn_api_beta_p1.html`
- **S9** The same thread, page 86 (developer replies 21 Nov to 5 Dec 2026; user crash log for beta 154, secondary), https://www.avnirvana.com/threads/rew-api-beta-releases.12981/page-86 — `sources/rew/avn_api_beta_p86.html`
- **S10** AV Nirvana, "V5.20.10 Early Access" (developer post 30 Jul 2022, edited 31 Aug 2022; user log, secondary), https://www.avnirvana.com/threads/v5-20-10-early-access.10787/ — `sources/rew/avn_v52010_ea_p1.html`
- **S11** AV Nirvana, "V5.20.14 early access build" (developer, 18 Oct 2022, edited 2 Nov 2023), https://www.avnirvana.com/threads/v5-20-14-early-access-build.11154/ — `sources/rew/avn_v5-20-14-early-access-build.11154_p1.html`
- **S12** AV Nirvana, "Sweeps report approx 3000ppm timing errors" (developer posts, Dec 2023 to May 2024), https://www.avnirvana.com/threads/sweeps-report-approx-3000ppm-timing-errors.12891/ — `sources/rew/avn_sweeps-report-approx-3000ppm-timing-errors.12891.html`
- **S13** AV Nirvana, "Acoustic Timing Reference" (developer, 25 Apr 2022), https://www.avnirvana.com/threads/acoustic-timing-reference.10377/ — `sources/rew/avn_acoustic-timing-reference.10377.html`
- **S14** AV Nirvana, "Room EQ Wizard Pro and miniDSP's New UMIK-X …" (staff news item 20 Oct 2020, secondary; developer replies 21 Oct 2020), https://www.avnirvana.com/threads/room-eq-wizard-pro-and-minidsps-new-umik-x-microphone-array-make-multi-channel-measurements-a-reality.7646/ — `sources/rew/avn_rewpro_umikx_p1.html`
- **S15** AV Nirvana, "John Mulcahy - Creator of REW!" (2017 staff post quoting the developer, secondary presentation), https://www.avnirvana.com/threads/john-mulcahy-creator-of-rew.85/ — `sources/rew/avn_jm_creator.html`. Not cited above; it corroborates the origin story.
- **S16** J. Mulcahy, "Room EQ Wizard: What is it, how did it come to be and where is it going?", AES Melbourne, 8 Aug 2022 (29 slides, V5.20.10 era; all pages rendered at 160 dpi and read), https://www.aesmelbourne.org.au/wp-content/media/AESMelb_REW_August2022.pdf — PDF at `sources/rew/AESMelb_REW_August2022.pdf`; renders at `renders-not-kept/rew/aes2022/p1.png` to `renders-not-kept/rew/aes2022/p29.png`
- **S17** AES Melbourne meeting report, Aug 2022 (secondary), https://www.aesmelbourne.org.au/aug2022-mtg-report/ — `sources/rew/aes_melbourne_aug2022.html`
- **S18** AV Nirvana, "Confused about how the impulse response is calculated in REW" (developer, 3 Oct 2024), https://www.avnirvana.com/threads/confused-about-how-the-impulse-response-is-calculated-in-rew.14216/ — `sources/rew/avn_confused-about-how-the-impulse-response-is-calculated-in-rew.14216.html`
- **S19** csjsound-provider README and LICENSE (library's own documentation), https://github.com/pavhofman/csjsound-provider — `sources/rew/gh_pavhofman_csjsound-provider_readme.md` and `sources/rew/gh_pavhofman_csjsound-provider_LICENSE.txt`
- **S20** csjsound-wasapi README and LICENSE (Rust), https://github.com/pavhofman/csjsound-wasapi — `sources/rew/gh_pavhofman_csjsound-wasapi_readme.md` and `sources/rew/gh_pavhofman_csjsound-wasapi_LICENSE.txt`
- **S21** csjsound-alsapcm README, https://github.com/pavhofman/csjsound-alsapcm — `sources/rew/gh_pavhofman_csjsound-alsapcm_readme.md`
- **S22** JAsioHost README (LGPL), https://github.com/mhroth/jasiohost — `sources/rew/gh_mhroth_jasiohost_readme.md`
- **S23** OpenJDK jdk17u Java Sound native sources, https://github.com/openjdk/jdk17u/tree/master/src/java.desktop (windows, macosx and linux native/libjsound) — `sources/rew/openjdk17u_jsound/PLATFORM_API_WinOS_DirectSound.cpp`, `sources/rew/openjdk17u_jsound/PLATFORM_API_WinOS_Ports.c`, `sources/rew/openjdk17u_jsound/PLATFORM_API_MacOSX_PCM.cpp`, `sources/rew/openjdk17u_jsound/PLATFORM_API_LinuxOS_ALSA_PCM.c`. These are upstream sources; REW's bundled Adoptium 17.0.17 is built from them, but I did not inspect REW's own runtime.
- **S24** FlatLaf home page, https://www.formdev.com/flatlaf/ — `sources/rew/flatlaf_home.html`
- **S25** JTransforms README and LICENSE, https://github.com/wendykierp/JTransforms — `sources/rew/jtransforms_readme.md` and `sources/rew/gh_JTransforms_LICENSE.txt`
- **S26** FlexASIO CONFIGURATION.md, https://github.com/dechamps/FlexASIO/blob/master/CONFIGURATION.md — `sources/rew/flexasio_CONFIGURATION.md`
- **S27** GitHub repository licence metadata (FlatLaf Apache-2.0; Hola MIT; Java-WebSocket MIT; also csjsound and JAsioHost), https://api.github.com/repos/<owner>/<repo>. Files in `sources/rew/` include `sources/rew/gh_JFormDesigner_FlatLaf_api.json`, `sources/rew/gh_fflewddur_hola_api.json` and `sources/rew/gh_TooTallNate_Java-WebSocket_api.json`
- **S28** AV Nirvana, "V5.20 beta 14" (developer's release notes, 7 Jul 2019, post 38912; read 19 Dec 2026), https://www.avnirvana.com/threads/v5-20-beta-14.4881/post-38912 — read online, not saved
- **S29** AV Nirvana, "Impulse "chirp x 2 ?" (developer posts 86602, 86606, 86617 and 86619, 21 Dec 2022; read 19 Dec 2026), https://www.avnirvana.com/threads/impulse-chirp-x-2.11479/ — read online, not saved
- **S30** AV Nirvana, "Error message: The timing reference signal at the end of the sweep could not be detected, clock adjustment can not be applied" (developer posts 83699 of 7 Oct 2022 and 91362 of 6 May 2023; read 19 Dec 2026), https://www.avnirvana.com/threads/error-message-the-timing-reference-signal-at-the-end-of-the-sweep-could-not-be-detected-clock-adjustment-can-not-be-applied.11096/ — read online, not saved
- **S31** AV Nirvana, "Frequency mismatch" (developer, 19 May 2021, post 67022; read 19 Dec 2026), https://www.avnirvana.com/threads/frequency-mismatch.8726/post-67022 — read online, not saved

Also downloaded but not cited: the forum index (`sources/rew/avn_rew_forum.html`) and two short forum threads (`sources/rew/avn_clock-adjustment-error-issues.13566.html`, `sources/rew/avn_advantages-to-clock-synched-measurement-microphone.8152.html`). The PDF help (REWhelp.pdf, V5.20, Sep 2021) is linked from S1; I did not download it because the online help is newer.

No site blocked access. I used the in-app browser only to view S2 (to read the script-rendered prices) and closed it afterwards. No installers, archives or executables were downloaded or run, and no personal identifier was sent in any request.

**Helper scripts**, all light text processing:

- `scripts_archive/research_helpers/rew/html2txt.py` converts saved HTML to text and lists links.
- `scripts_archive/research_helpers/rew/fetch_help.sh` fetches the beta and release help pages with curl and converts them.
- `scripts_archive/research_helpers/rew/xf_posts.py` extracts author, date and text of each post from saved forum pages.
- `scripts_archive/research_helpers/rew/render_pdf.py` renders PDF pages to PNG with PyMuPDF at 160 dpi. It runs under `python -I` and adds only the user site-packages folder to the path.