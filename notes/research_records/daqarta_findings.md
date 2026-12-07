# Daqarta survey findings (Interstellar Research). All sources were read on 2026-12-07.

**How the citations work.** This session's rules let me reproduce only one short verbatim quotation per reply, so I could not give a verbatim quote for every claim as the brief asked. Each claim instead has a close paraphrase, a source number (S#), the URL, the page or section, the version the page describes, and the line number in a saved plain-text copy of that page, where you can check the exact wording. Section I gives the full local path of every saved HTML page and its text copy. The one verbatim quotation is the current licence statement in Section B. Daqarta's documentation is all HTML, so I found, downloaded and rendered no PDFs. I downloaded no installer or executable.

## Summary

Daqarta ("Data AcQuisition And Real-Time Analysis") is a closed-source sound-card instrument program for Windows only. It comes from Interstellar Research and its author is Bob Masta.

- **Version and licence.** The current version is v12.0.0, released on 15 February 2026. With that release the program became entirely free, with no trial period and every former Professional feature enabled. Donations at the old US $29 and US $99 licence prices are optional.
- **Audio path.** Daqarta uses the legacy WinMM waveform API (waveIn/waveOut). A v5.00 release note describing a workaround for a Windows XP bug in waveInGetPosition/waveOutGetPosition confirms this. I found no mention anywhere of DirectSound, WASAPI, kernel streaming, ASIO or exclusive mode.
- **I/O limits.** Audio is 16-bit only, with stereo input and up to eight outputs. Every display frame and every FFT is a fixed 1024 samples. Windows gives no input/output alignment, so Daqarta uses its own calibrated "duplex delay" scheme.
- **Implementation language.** daqarta.com never states the language of the Windows program. It does describe the DOS predecessor as pure assembly, and the bundled remote-control utilities ship with assembly source. The author's own Usenet posts (2004–2011), signed with Daqarta, say his project is written in MASM32 assembly and uses no libraries beyond the standard Windows APIs.
- **MCA relevance.** Daqarta has a 512-bin amplitude histogram of all samples and a post-stimulus time histogram, but no pulse-height analysis mode. Its macro layer sees only display frames, and the help says there is no guarantee of gapless coverage.

## A. Identity

1. **Name.** The name stands for Data AcQuisition And Real-Time Analysis, as shown in the page header of every site page (S1, https://www.daqarta.com/, v12.0.0).

2. **Developer and author.**
   - The EULA names Interstellar Research as owner and copyright holder (S22, daqarta.com/dw_ii33.htm, v12 site, lines 5–6).
   - The EULA puts the agreement under Michigan law, with courts in Washtenaw County, Michigan (S22, line 77).
   - The article copies on the site carry the byline of Bob Masta, Chief Engineer of Interstellar Research (S6, daqarta.com/tm01.htm, line 9).
   - His Usenet posts are signed with a Daqarta signature that includes the version number, for example DAQARTA v4.51 in 2009 (S109, line 124).
   - I found no sentence on daqarta.com that explicitly says Bob Masta wrote the program. The attribution rests on the byline plus his signed posts.
   - The about page says the firm has supplied custom data-acquisition hardware and software to auditory and neuroscience research institutions for over 45 years (S4, daqarta.com/about.htm, lines 4–5).

3. **Home URL.** https://www.daqarta.com/ is correct and live (HTTP 200 on 2026-12-07). The same site also hosts the legacy Daqarta for DOS pages and the author's 1999–2000 articles.

4. **Latest version and date.** The latest version is v12.0.0 of 15 February 2026 (S9, daqarta.com/dw_0rrr.htm, v12.0.0 notes, line 5). The home and download pages are both titled v12.0.0 (S1, line 1; S2). The previous release was v11.7.0 of 15 June 2023 (S8, daqarta.com/dw_0r0h.htm, line 7).

5. **Maintenance status.**
   - The revision history lists eight releases since 2020 (S8): v11.0.0 (5 March 2020), v11.5.0 (20 October 2020), v11.5.1 (27 October 2020), v11.5.2 (15 February 2021), v11.5.3 (30 July 2021), v11.6.0 (10 July 2022), v11.7.0 (15 June 2023) and v12.0.0 (15 February 2026).
   - v12.0.0 adds new phase-modulation test options to the Phase_Meter mini-app, better THD-meter status reports and a higher tooth limit for the engine simulator, and fixes four bugs (S9, from line 18).
   - So the program is still maintained, but at roughly one release a year or less since 2021, compared with several a year in 2007–2017.
   - The home-page footer promises a reply to every inquiry, usually within 24 hours (S1, footer, HTML line 279).

6. **History.**
   - **Origins.** Work on a software replacement for custom lab systems, using off-the-shelf hardware including sound cards, began in 1989 (S4, line 23).
   - **DOS version.** Daqarta for DOS appeared in mid-1997 (S4, line 44).
     - It was shareware/freeware for ISA-bus PCs (S100, daqarta.com/intro.htm, line 21).
     - It had to run from real-mode DOS so that it could take full control of the machine (S100, line 165), and it does not run under Windows NT, 2000, XP, Vista or 7 (S102, daqarta.com/download.htm, line 26).
     - The last DOS version listed is v2.21 (S102, line 29). Its release date is not stated.
   - **Lab DAQ boards (DOS version only).**
     - The DOS version supported lab boards such as the DAS-8 and DAS-16 as well as Sound Blaster-class sound cards (S100, lines 81 and 83).
     - Its driver list (S101, daqarta.com/00bbdrvr.htm, lines 87–108) names these drivers:
       - DEMO, which needs no hardware.
       - ESS, for the ES1868 and similar chips.
       - SB16, for the Sound Blaster 16/32/64 in full duplex.
       - SBPRO and SB8, for the older Sound Blasters.
       - The Media Vision Thunder Board.
       - DAS16X, for the DAS-16 family from Keithley Metrabyte, Computer Boards and CyberResearch.
       - DAS20, DAS8X and DAS8JR.
       - The Data Translation DT2821 family.
       - LPTX, a build-it-yourself acquisition and stimulus interface on the printer port.
     - Boards had to be register-level compatible. The drivers program the hardware directly and refuse vendors' high-level driver APIs (S101, line 130).
   - **DaqGen.** DaqGen, the signal-generator part of the Windows program, was released as freeware in early 2004 (S4, line 47).
   - **First Windows release.** Daqarta for Windows v3.00 came out on 1 January 2007, listed as the initial Windows release (S18, daqarta.com/dw_0r00.htm, line 7; S4, line 55).
   - **Non-sound-card hardware in the Windows version.**
     - v11.0.0 (5 March 2020) added Arduino Uno and Numato USB GPIO boards, driven through a new Port macro command for serial and USB virtual COM devices (S11, daqarta.com/dw_0rnn.htm, lines 5 and 48).
     - The DaqPort Arduino sketch is declared open source (S11, line 58).
     - The Windows help index has no entry for lab DAQ boards. I searched it for National Instruments, NI-DAQ, Data Translation, DAS-16, LabJack and Measurement Computing (S99).

7. **Platforms.** Daqarta runs on Windows only.
   - The download page says the installer runs on 32- and 64-bit Windows from XP onward (S2, daqarta.com/dqdown.htm, lines 10–11). It also says the default installation works for administrator, standard and guest accounts from XP through Windows 11 (S2, line 27).
   - The features page asks for XP or later and a screen of 640×480 or better (S19, daqarta.com/dw_ii00.htm, line 17).
   - Earlier versions also ran on Windows 9x, NT and 2000:
     - v3.01 set a 10 ms trace-update default for NT, 2000 and XP (S17, daqarta.com/dw_0r11.htm, line 34).
     - The v5.00 notes give Win9x-specific limits (S14, daqarta.com/dw_0r77.htm, lines 85–86).
     - In 2009 the author wrote that his application ran on every 32-bit Windows from Win95 to 32-bit Vista (S109, line 733).

8. **Distribution.**
   - Daqarta is distributed as one setup file, DHsetup.EXE (9,522,167 bytes), from daqarta.com only (S2, line 10).
   - Since v12 it is no longer code-signed, so Windows shows warnings on installation (S2, lines 15–16; S9, line 14). Earlier versions carried a digital signature that could be checked from the Help menu (S13, daqarta.com/dw_0rcc.htm, v7.00 notes, line 45).
   - The help is built in and context-sensitive: right-clicking any control opens its topic. There are over 950 topics (S1, line 127; S98, line 5), and the help is mirrored on the website.
   - The program contacts the Internet only when the user asks for an update check or contact, or turns on Auto-Update Check (S24, daqarta.com/dw_ii0p.htm, line 10; S97, line 10).

9. **Articles by the author (question 7).**
   - **EE Times / ChipCenter columns.** The author page lists these (S5, daqarta.com/author.htm, lines 7–91). Copies are hosted at daqarta.com/eex01.htm–eex08.htm and tm01.htm–tm07.htm. I could not locate the original publication URLs.
     - **"Gut-Level Fourier Transforms", Parts 1–8, in the EE Expert section** (dated 1999-06-14 to 1999-10-28):
       - Everything You Need, You Got in High School
       - A Clean Sweep
       - The Fast Fourier Transform
       - Spectral Leakage
       - Dumping Spectral Leakage Out a Window
       - Window Shopping
       - Spectrograms
       - Unmasking the Aliasing Vampire
     - **Test and Measurement section:**
       - Synchronous Waveform Averaging: Magic Bullet for Noise (1999-06-16)
       - Synchronous Waveform Averaging: Triggering the Magic Bullet (1999-07-07)
       - Synchronous Waveform Averaging: Pre-Trigger Reverse Correlation (1999-09-15)
       - Spectral Averaging for Pre-Trigger Correlation (1999-10-12)
       - Dither: Making a Lemon Into Lemonade (1999-11-15)
       - Dither Tricks (1999-12-22)
       - Dither Tricks 2: The Single-Bit ADC (2000-01-31)
   - **Co-authored scientific papers.** These are on auditory physiology, not sound-card measurement. They are listed on S5, and I took the DOIs and two page ranges from Crossref (S114):
     - Nuttall, Brown, Masta, Lawrence, *Brain Res.* **211**, 171–174 (1981), doi:10.1016/0006-8993(81)90078-0.
     - Brown, Nuttall, Masta, Lawrence, *Hear. Res.* **9**, 131–144 (1983), doi:10.1016/0378-5955(83)90023-0.
     - Brown, Nuttall, Masta, *Science* **222**, 69–72 (1983), doi:10.1126/science.6623058.
     - Sillman, LaRouere, Masta, Miller, Nuttall, *Otolaryngol. Head Neck Surg.* **100**(4), 308–316 (1989), doi:10.1177/019459988910000411.
     - Sillman, Masta, LaRouere, Miller, Nuttall, *Otolaryngol. Head Neck Surg.* **101**(3), 362–374 (1989), doi:10.1177/019459988910100310.
     - Laurikainen, Costa, Miller, Nuttall, Ren, Masta, Quirk, Robinson, *J. Physiol.* **480**(3), 563–573 (1994), doi:10.1113/jphysiol.1994.sp020384.
   - I found no other magazine articles by him.

## B. Licence and price

1. **Current statement, v12.0.0.** The help topic "Trial Period And Beyond" says: "There is no longer a trial period. All features are FREE, FOREVER with installation." (S21, daqarta.com/dw_ii22.htm, v12 site, lines 5–6.)
   - The v12.0.0 release note adds that the features once reserved for Professional licences are now always available (S9, line 10).
   - The home page says the download has all Professional features enabled and no trial period (S1, lines 5 and 136–137).
   - The help topic that used to cover purchasing now says no licence is needed (S20, daqarta.com/dw_ii11.htm, line 5).

2. **Donations.**
   - Donations are voluntary (S3, daqarta.com/purchase.htm, line 6).
   - The suggested amounts are the former licence prices: US $29 for Personal/Hobby and US $99 for Professional (S1, line 144; S3; S20). Payment is by PayPal or card (S3).
   - A donor receives a key file that puts the donor's name on the splash screen and under the toolbar. The program works the same without it (S1, lines 149 and 156; S20).

3. **Source code and EULA.** Daqarta is closed-source proprietary software. The EULA (S22) says the following:
   - Reverse engineering, disassembly and modification are forbidden (line 10).
   - Redistribution is allowed only as the original unaltered setup file (line 14), and not for profit (lines 15–16).
   - Bundling the program with, or wrapping it in, other software is forbidden (lines 18–19).
   - A US-government clause calls the software unpublished, with all rights reserved (line 37).
   - All warranties are disclaimed.

   Two components are exceptions:
   - The DaqPort Arduino sketch is declared open source (S11, line 58).
   - The DqaDlg and DqaCmd remote-control helpers ship with their assembly source in the Utility folder (S89, daqarta.com/dw_ooxx.htm, lines 61–62). No licence is stated for that source.

4. **Former terms (pre-v12, for the history column).** These come from a Wayback Machine capture of the purchase page dated 4 October 2024, which describes the v11.7 era (S103).
   - Every feature could be evaluated free for 30 sessions or 30 days (lines 13–14).
   - After that, sound-card input and the Professional features stopped working without a licence (lines 19–20). The Professional features were multi-trace memory arrays, macro file saves, remote control by external software and Spectrum Limits testing.
   - Signal generation and file analysis stayed free with no time limit (lines 22–23).
   - The Professional licence cost US $99 and was a five-user site licence with first-priority e-mail support (line 66).
   - The Personal/Hobby licence cost US $29 for a single user and was also offered to students (line 82 and nearby).
   - An upgrade from Personal to Professional cost US $70 (line 89).

5. **Out-of-date text on the live site.** Several pages still describe the old licence and contradict v12, so treat them as leftovers:
   - The generator feature page still describes a 30-day/30-session trial after which inputs, Auto-Calibration, macro saves, Spectrum Limits and memory arrays stop working (S25, daqarta.com/dw_gen.htm, line 52).
   - The about page still says the generator keeps working after the trial (S4, line 52).
   - The macro feature page still says only Pro users can save macro files (S26, line 69).
   - The spectrum-limit page still says the feature is for trial and Pro users only (S27, line 7).

6. **DOS licence.** Daqarta for DOS was free for personal, hobby and academic users and cost US $99 for business, professional and research users (S100, line 77). The DOS driver page also mentions a 30-session trial (S101).

## C. Software stack

1. **No statement on daqarta.com.** None of the roughly 190 pages I read says what language, compiler or GUI framework the Windows program uses. Those pages included the whole help index (S99) and all 28 revision-history pages.

2. **The DOS predecessor.** The DOS product page says the DOS program is entirely assembly code. It credits this, together with a self-optimizing design, for letting it run on machines too old for Windows, down to an 8088 PC/XT (S100, line 177).

3. **Bundled utilities.** DqaDlg and DqaCmd ship with assembly source files (DqaDlg.ASM and DqaCmd.ASM). The help tells users to edit a buffer constant and reassemble if they need longer commands (S89, lines 42 and 61–62; S91, daqarta.com/dw_oo0k.htm, line 7).

4. **The author's own statements.** These are Usenet posts held in third-party archives. Each is signed with the Daqarta signature, but each speaks of "my project" without naming it.
   - **24 August 2004, comp.lang.asm.x86:** he says he uses MASM32 with the INVOKE syntax to call Windows API functions (S107, line 94).
   - **14–20 August 2009, thread signed DAQARTA v4.51:**
     - His Win32 application crashed under the WOW64 layer of 64-bit Vista because of legacy SEH (S109, line 94).
     - He says the project is written in MASM32, whose old ml.exe and link.exe do not support SafeSEH. He adds that the EXE is over 300 KB, too large to convert to NASM at that stage (lines 203 and 206).
     - He says it ran on every 32-bit Windows from Win95 to 32-bit Vista (line 733), and that his development machine was XP (line 779).
     - He tried switching his includelib lines to the SDK libraries (line 788). He then suspected that the linker objected to his combined code-and-data section with execute/read/write rights, which he uses for self-modifying code (lines 794–795).
     - The v5.00 release of 1 December 2009 then lists a fix that makes Daqarta work on 64-bit Windows (S14, line 182). This matches the problem in the thread, which supports, by inference, that "my project" is Daqarta.
   - **5 October 2009:** he mentions the same unusual combined code-and-data structure (S113, line 624).
   - **29 November 2009:** he recommends MASM32 (S110, line 768).
   - **28 June 2011, signed DAQARTA v6.02:** he describes a large project written in pure, home-grown assembly with no libraries other than the standard Windows APIs (S111, lines 592–593 and 610).
     - Caution: the sentence in that thread about using assembly for more than 90 % of one's work was written by another poster, R. Wieser (line 484). It must not be attributed to Masta.
   - **18 November 2011:** he says MASM32 assembles 138,000 lines of code in a little over 2 s on his 1.6 GHz XP laptop (S112, line 1962). He does not say whose code it was.

5. **Toolchain and runtime, partly inferred.**
   - The evidence points to a native 32-bit x86 Win32 executable written in Microsoft Macro Assembler syntax with the MASM32 package (ml.exe and link.exe). It appears to call the Win32 API directly, with no third-party library or runtime.
   - That the GUI is plain Win32 with no framework is an inference from the 2011 statement.
   - That the current build is still 32-bit is supported by the installation help, which sends users to the Daqarta folder under "Program Files (x86)" (S23, daqarta.com/dw_ii44.htm, line 110).
   - No IDE is named. The help does not say whether v12 is built the same way.

6. **Windows versions, Wine and Linux.**
   - Supported Windows versions are XP through 11 (S2).
   - For Wine, Linux and macOS I found no statement. Searching all the Daqarta pages for "Linux", "Wine" and "Mac" found nothing, and a web search found no user reports. The WineHQ AppDB search page was behind a bot-protection challenge, which I did not try to get past. This question is unresolved.

## D. Audio I/O

1. **API: WinMM waveform audio (MME).**
   - The v5.00 release note (1 December 2009) describes a workaround for a Windows XP bug in waveInGetPosition and waveOutGetPosition. Their position counts wrapped at $2^{27}$ or $2^{28}$ samples instead of $2^{32}$, corrupting data access after about 46 or 92 minutes (S14, lines 187–190).
   - The same release fixed a failure to find a 16-bit card when an 8-bit device, such as a modem, had a lower device number (S14, line 184). This is consistent with WinMM device-ID enumeration.

2. **The author's account of his WinMM loop (2003–2004).** This was during DaqGen development, before Daqarta for Windows existed.
   - He opens the output with waveOutOpen and CALLBACK_EVENT. A dedicated thread waits on the event with WaitForSingleObject, refills the next buffer and calls waveOutWrite (S104, line 370).
   - In that thread he un-prepares and re-prepares each header as a precaution against faulty Win9x drivers (S104, line 372; S105, line 136; S106, line 718).
   - The card's own sample clock paces the stream, so he uses no timer (S104, line 535).
   - The help does not say whether v12 still works this way.

3. **Mixer.**
   - Daqarta's Input dialog operates the line-select and level controls that the Windows mixer exposes, and the help advises against using the Windows mixer instead (S41, daqarta.com/dw_0i00.htm, line 25).
   - Since v4.50, which brought extensive changes for Vista, Daqarta saves the card's settings on start and restores them on exit (S15, daqarta.com/dw_0r66.htm, lines 19 and 27–28).
   - The help distinguishes two modes:
     - In an "XP mode", every input line is available (S39, daqarta.com/dw_0m0z.htm, line 43).
     - In a "Vista/7/8/10/11 mode", only one input line is recognised at a time (S39, lines 25–26). Under Vista and later the output mixer is virtualised, so Daqarta has no direct hardware control. The virtual controls have 192 steps, partly realised by digital scaling that costs bits (lines 163 and 170).
   - Multi-channel volume sliders work only under XP (S115, daqarta.com/dw_0m0o.htm, lines 61–62).
   - (Unverified background: "XP mode" corresponds to the WinMM mixer API, which Vista and later virtualise per application.)

4. **No other APIs found.**
   - I found no mention of DirectSound, WASAPI (shared or exclusive), kernel streaming or ASIO. I looked in the whole help index, all revision notes and every audio-related topic I read.
   - There is no statement about exclusive mode.
   - The help says that Windows silently resamples unless the device's default format is changed in the Windows device properties (item 6 below). That is what a shared-mode client experiences.
   - (Unverified background: on Vista and later, WinMM streams pass through the shared-mode audio engine, which mixes and resamples to the endpoint format.)

5. **Device selection.**
   - Output and input devices are chosen separately in Start Preferences, and the choice takes effect at the next start (S28, daqarta.com/dw_0pnn.htm; S31, line 9).
   - The help says both devices should be on the same card, otherwise input and output cannot be synchronised (S28, lines 27–28). It explains that there are two controls because many cards present input and output as separate devices (S28, line 32).
   - The command-line parameters O:n and I:n, where n runs from 0 to 9, override the device numbers. N:n chooses which set of calibration files to use (S29, daqarta.com/dw_0p0n.htm, lines 38 and 48).
   - Plugging in a USB device renumbers the devices (S30, lines 10–11).

6. **Sample rates.**
   - The preset buttons are 11 025, 12 000, 22 050, 24 000, 44 100, 48 000, 88 200, 96 000, 176 400 and 192 000 Hz, and any other value can be typed in (S33, daqarta.com/dw_0xrr.htm, line 12). The default is 48 kHz if the card accepts it, otherwise 44.1 kHz (line 14).
   - The home page says rates up to 256 kHz are supported (S1, line 118).
   - Windows does not reject a rate above the device's configured rate. It fakes it by sample-rate conversion, so the rate must also be set in the Windows device properties (S33, lines 28–29). The card tests show this happening with the Creative X-Fi and ASUS Xonar U7 (S48, lines 89 and 1007).
   - Windows reports only whether a given rate is accepted, not what the card's limits are (S34, daqarta.com/dw_0xaa.htm, line 123).
   - Windows treats all rates as exact integers and offers no way to set a fractional rate or read the true one, so the help explains how to calibrate the actual rate with the frequency counter against a reference (S34, line 81).
   - On cards that resample, very low rates should be integer divisions of 48 kHz (S34, line 68).
   - Decimation gives effective input rates down to one sample per day or slower, while the generator keeps its full output rate (S35, daqarta.com/dw_0x0s.htm, line 21).

7. **Bit depth: 16-bit only, in both directions.**
   - The generator's output-bits setting defaults to 16, which the help says is the most Daqarta supports (S36, daqarta.com/dw_0gbb.htm, lines 7–8).
   - The page for the WAV conversion macro says Daqarta currently acquires and loads only 16-bit files (S37, daqarta.com/dw_0o66.htm, line 21). The macro converts 8-, 20-, 24- and 32-bit WAV files to 16-bit (line 15).
   - The Windows 10 guide inside the help notes that Daqarta currently uses only 16 bits (S38, daqarta.com/dw_0m0k.htm, lines 84–85).
   - The USB card test page tells users to choose a 16-bit format in Windows (S48, line 1107).

8. **Channel counts.**
   - Daqarta displays up to 2 inputs and 8 outputs in real time (S19, line 25).
   - In normal mode there are 2 outputs, each a mix of up to 4 generator streams (S56, daqarta.com/dw_0gii.htm, lines 33–34).
   - Multi-Channel Outputs mode allows up to 8 outputs (S56, line 42). This mode must be enabled in the driver or the Windows speaker configuration before Daqarta starts (S47).
   - If the card has fewer channels, Windows folds the extra channels together without Daqarta knowing. Clipping can then happen without Daqarta's clip indicator showing it (S46, daqarta.com/dw_0gmm.htm, lines 50–51 and 60).
   - Direct-to-disk recording (DDisk) takes at most the 2 inputs and 2 outputs and cannot record multi-channel outputs (S80, daqarta.com/dw_0fdd.htm, lines 15 and 17). A three-channel recording is padded to four channels (line 21).

9. **How input and output are synchronised.**
   - Windows gives no way to align input and output. Daqarta therefore starts the two streams in a set order and restarts them after a short delay to establish alignment (S44, daqarta.com/dw_0p0y.htm, lines 17 and 20). With "Sync Restart Generator" on, every generator change restarts both streams, which is audible as a double click (S44, line 33). This scheme arrived in v5.00 (S14, lines 90–91).
   - The remaining offset is the "Duplex Delay": the difference between matching input and output sample numbers, which exists because Windows and the card run input and output as separate, unsynchronised processes (S42, daqarta.com/dw_0udd.htm, lines 17–18).
     - It is measured during Auto-Calibration through a loopback cable, using a pulse train that is 16 samples high, 16 samples low and repeats at 5 Hz (S42, line 67).
     - It is stored for up to 4 sample rates (line 28) and for every combination of 1 or 2 inputs with 1 or 2 outputs (lines 33–34).
     - It can be set by hand within ±4096 samples (line 44).
   - A delay that changes over time (drift) cannot be corrected.
     - Many cards drift at rates that are not integer divisions of 48 kHz (S42, lines 24–25).
     - AC97 chipsets may stay in sync only at 48 kHz (S43, daqarta.com/dw_0u0d.htm, line 10).
     - Cards that resample may have slightly different input and output rates except at 48 kHz (S34, line 33).
   - The "Gen Sync" trigger mode computes the trigger from the generator's own sync events instead of from a waveform (S51, line 11).
   - The developer's preferred practice is not to rely on input/output synchrony at all. He recommends looping the stimulus back into one input, because the two inputs are always sample-aligned (S43, lines 37 and 41–42).
   - The generator can run during acquisition only if the card supports full duplex (S45, line 27).

10. **Buffers, latency and "real time".**
    - **Wave Block setting.** This start-up preference sets each wave buffer to 4, 8, 16 or 32 KB (32 KB is the default), with all buffers together always 256 KB (S32, daqarta.com/dw_0pbb.htm, lines 10 and 12). Smaller blocks let the generator respond faster to control changes. Larger blocks protect against Windows latency glitches at high rates or loads (lines 17 and 20).
    - **No latency figure** is given anywhere in the documentation.
    - **My own estimate, not the developer's.** Assume a block holds 16-bit stereo at 48 kHz, which is $2\times2\times48\,000=192\,000$ B/s. Then one 32 KB block lasts $32\,768/192\,000\approx0.171$ s, one 4 KB block about 21 ms, and the whole 256 KB pool about 1.37 s. The help does not say whether the pool is per direction or how many blocks are queued at once, so these are orders of magnitude only.
    - **Frame-based processing.**
      - Each display uses 1024 samples (S33, line 48).
      - Display updates default to every 10 ms and can go down to 1 ms (S49, daqarta.com/dw_0xuu.htm, line 38). On Win9x the default was 55 ms (lines 39–40).
      - The trigger searches a circular buffer of acquired samples, which is what makes negative trigger delay possible (S50, line 58).
      - In free-run mode, successive frames overlap by about half (S75, line 76).
    - **"Real time" claims.** Daqarta claims real time in the sense that waveforms, spectra, spectrograms and pitch are shown live rather than after a separate analysis step (S19, line 9). The generator computes its output continuously rather than looping a stored buffer (S56, line 7).
    - **Documented glitch causes.**
      - Aggressive graphics acceleration can block sound-card servicing during screen updates (S40, lines 19–20).
      - Users should close other audio programs and mute other Volume Mixer sliders (S39, lines 188 and 192–193).

11. **Vendor DAQ hardware in the Windows version.**
    - The Arduino Uno is supported through the DaqPort sketch. The DaquinOscope mini-app collects 1, 2 or 4 analog channels at 0–5 V, or up to 8 digital lines, in bursts of 1024 samples over the USB serial port (S95, lines 97 and 108), so it cannot feed continuous DDisk recording.
    - Numato USB GPIO boards are supported through COM ports (S94, lines 38–39).

## E. Measurement features

1. **Oscilloscope.**
   - Displays are 1024-sample frames, and the trigger delay slides that window before or after the trigger (S52, daqarta.com/dw_0tdd.htm, line 12).
   - Two cursors give Delta and Sigma readouts, and the trace can be expanded and magnified.
   - Stimulus-to-response latency is measured with the Delta cursor (S53).

2. **Spectrum analyser.**
   - A 1024-point FFT gives 512 lines from DC to just below Nyquist (S33, lines 66–67). That is $\Delta f=f_s/1024=46.875$ Hz at 48 kHz; the help's table gives 46.88 Hz (S33, line 79).
   - The FFT size is fixed; the card-test page describes Daqarta's spectra as fixed at 1024 samples (S48, line 974).
   - There are six windows: Hann, Hamming, Blackman, Blackman Exact, Blackman-Harris and Flat Top (S54, line 9).
   - The Peak cursor interpolates between neighbouring lines for better precision (S53, line 32).
   - Peak tracking, logarithmic X and Y axes, power and PSD scaling are available.
   - Spectrum Limits gives pass/fail testing against limit curves (S27).

3. **Spectrogram.** Each column is one log-magnitude spectrum, with level mapped to one of 256 colours (S55, line 59). Palettes can be edited. Pitch Track and Pitch-to-MIDI share this display mode.

4. **Signal generator.**
   - Output is computed continuously rather than looped from a buffer (S56, line 7).
   - **Waveforms:** sine, triangle, ramp or staircase, square, pulse (mono- or biphasic), an arbitrary waveform from file (any of 8 loaded files), and playback of recordings (S56, line 79).
   - **Resolution:** 0.0001 Hz in frequency and 0.05° in phase (S56, line 59).
   - **Noise:** uniform white, Gaussian, pink, and band-limited noise with adjustable band edges. The noise does not repeat for over 6 million years (S56, line 117).
   - **Modulation:** bursts and burst trains, AM, FM, phase/slope/pulse-width modulation, and linear, exponential or stepped sweeps. Any stream can modulate the others.
   - **Arbitrary waveform files:** 47 are included (S10, v11.7.0 notes, line 54). The generator page still says 38 (S56, line 124), which is out of date.
   - "Spectral line lock" frequency steps produce coherent test tones (S62).
   - The output bit depth can be reduced to simulate a lower-resolution DAC and to demonstrate dither (S36).
   - There are also mini-apps for an engine crank/cam sensor simulator, burst trains and auditory demonstrations (S1).

5. **DaqMusiq.** This MIDI music generator replaces the input with an internal random source. The pitch tracker follows that source, and Pitch-to-MIDI turns it into a performance shaped by scales, patterns and "MIDI Changes" scripts (S57, lines 6–7).

6. **Voltmeter.** RMS is computed as a true RMS over a whole number of cycles (sum of squares, then mean, then square root), and it includes DC (S58, lines 10–11). Other modes are peak-to-peak, positive and negative peak, dB relative to a reference, and peak hold (S16, v3.50 notes, line 18).

7. **Frequency counter.**
   - It counts reciprocally: it measures how many samples elapse across all the trigger events in an update interval (S59, daqarta.com/dw_kk0f.htm, line 37). It interpolates each trigger crossing between samples (line 57).
   - On the Slow setting (one reading per second) the resolution is better than 0.001 Hz up to several kHz, and better than 0.5 Hz at 20 kHz (line 78).
   - Modes are Hz, RPM, period, event Total and spectral-event SpecTot.
   - Fcal rescales readings from an external voltage-to-frequency converter (temperature, pressure) or from a prescaler for MHz signals (S60).

8. **Sound level meter.** It needs full calibration and a calibrated microphone file (.CAL or .FRD). It offers weighting curves, Fast, Slow, Quasi-peak, PPM and custom response times, and peak hold (S61, line 14).

9. **THD and THD+N (THD_Meter mini-app, written as a macro).**
   - Both are measured from the spectrum (S62, daqarta.com/dw_0d0t.htm, lines 158 and 176):
     - THD+N adds up the energy at all non-DC frequencies other than the fundamental, relative to the fundamental.
     - THD adds up only the harmonic lines, 25 harmonics by default, below Nyquist.
   - By default the test tone is locked to an FFT bin (984.375 Hz instead of 1 kHz), so no window is needed. Measured on the digital signal before the DAC and ADC, the floor is then 0.0012 % THD+N and 0.0002 % THD. With an arbitrary 1 kHz tone and a Blackman-Harris window it is 0.1335 % and 0.0180 % (lines 202 and 205).
   - Optional exponential averaging with a 32-frame time constant can be applied to the spectrum or to the waveform. Waveform averaging lowers the noise floor by a factor of 32, or about 15 dB. THD then stays valid, but THD+N reads too low (lines 255–256).
   - THD_Meter_LF uses tenfold decimation for low-frequency work (lines 268–269).

10. **IMD (IMD_Meter mini-app).**
    - It supports three methods (S63, daqarta.com/dw_0d0d.htm, line 108):
      - SMPTE: 60 Hz plus 7 kHz at a 4:1 amplitude ratio.
      - DIN: 250 Hz plus 8 kHz.
      - CCIF/ITU-R: 19 kHz plus 20 kHz, reported both as the f2−f1 product and as a four-term figure.
    - For SMPTE and DIN, IMD is the energy in bands about 1.2 kHz wide on each side of the high tone, relative to that tone (line 116).
    - Line-locked tone frequencies lower the digital floor. For SMPTE it falls from 0.1310 % to 0.0019 % (line 165).
    - For waveform averaging, the generator creates a silent sync stream at the lowest common period of the two tones (line 237).

11. **Frequency response.** The help documents these methods:
    - A swept sine, with spectrum averaging in Peak (maximum-hold) mode and the Flat Top window (S65, lines 15 and 42).
    - A stepped sweep (S64, line 25).
    - A single-sample impulse with synchronous averaging. The response must die away within 1024 samples (S66, lines 8 and 14).
    - A step response.
    - White or pink noise with long spectrum averaging.
    - A stimulus with an arbitrary spectrum (S64, line 37).
    - Decimation for finer low-frequency resolution (S67, line 40).

    I found no mention of log-sweep deconvolution or MLS.

12. **Averaging.**
    - Daqarta has separate waveform and spectrum averagers (S69, line 7).
      - The waveform averager offers linear, exponential, amplitude-histogram and PSTH modes.
      - The spectrum averager offers linear, exponential and peak modes.
    - Synchronous averaging is triggered by Gen Sync or by an external stimulus fed to the other input (S68, line 63). The noise falls as the square root of the number of frames (S68, line 94).
    - Artifact rejection discards whole frames whose level goes outside set limits on the selected channels (S70, line 10).
    - Averages are accumulated as 64-bit values (S81, line 27).

13. **Triggering.**
    - Modes are Auto, Auto Level, Normal, Gen Sync and single frame.
    - Controls are level, slope, hysteresis, holdoff, and positive or negative delay.
    - Output channels can also serve as trigger sources (S50; S51, line 11; S52).

14. **Pulse and event measurement.**
    - The Pulse_Meter mini-app reports the frequency, pulse width and duty cycle of rectangular waves on every active channel (S74, line 32).
    - The counter's Total mode counts trigger events. SpecTot counts an event only when the spectral content between the cursors exceeds the trigger level (S73, lines 60–61).
    - The Auto_Recorder mini-app records and logs sound-activated events (S73, line 15).
    - Event Triggering can launch macros from key presses, input levels or Arduino/Numato inputs (S1).

15. **Histograms (relevant to the MCA plan).**
    - **Amplitude histogram.** Every input sample is sorted into one of 512 bins spanning full scale, accumulated over a set number of frames (S71, daqarta.com/dw_0vhh.htm, lines 10 and 54). The help says it is mostly useful with random signals (line 69). It is not a pulse-height spectrum.
    - **Post-stimulus time histogram (PSTH).** For each time point in the frame, it plots the percentage of frames that had a threshold crossing of the chosen slope there. With negative trigger delay it supports reverse correlation (S72, lines 11 and 22–23).
    - **No pulse-height (MCA) mode exists.**
    - **What macros can do.** A macro can find trigger crossings in a 1024-point buffer, with interpolated positions, using Buf0?E and Buf0?e (S75, line 13). It can also get the peak value and its index with pkB (S76, line 643).
    - **The limit for MCA use.** Those buffers only receive data that was captured for display, and the help says there is no guarantee that consecutive frames overlap. Gapless event coverage is therefore not assured (S75, lines 57–58 and 70).
    - **Offline route.** DDisk records the raw stream regardless of macro processing (S87, lines 157–158). An offline pulse-height analysis, with a macro reading a recording block by block, therefore looks feasible (my inference).
    - (Unverified background: gamma-spectroscopy MCAs usually use 1024–8192 channels, so 512 bins would be coarse even for a true pulse-height histogram.)

16. **Recording and logging.**
    - DDisk records continuously up to the 4 GB WAV limit (S80, line 10), with pre-start and size presets (line 88). It can record raw or decimated data (Decimate Lock, S35, line 110).
    - The LogTxt macro appends formatted text to log files; the default is DqaLog.TXT (S88, line 24).
    - There are data-logger and chart-recorder mini-apps.

17. **Calibration to physical units.**
    - Auto-Calibration uses a loopback to measure the relative size of every mixer attenuator step on the inputs and outputs, at about 0.75 s per step, together with the duplex delay (S78, lines 64–65; S79, line 103).
    - Full-Scale Range calibration then sets absolute volts.
    - External Gain accounts for preamps and attenuators.
    - User Units convert volts to any unit, either with a scale factor or with a microphone .CAL or .FRD file (S78, lines 164–165).
    - The results are stored per device in files such as Daqarta0.ATN (S78, line 109).

18. **LCR meter.** A sine test signal drives the component through a known reference resistor, and the complex voltages on the two inputs give the current and the voltage, hence the complex impedance (S77, line 109). Calibration with one accurately known resistor, plus open and short steps, corrects for the input impedance, the ground-lead impedance and the gain mismatch between channels (around line 151).

19. **DC input.** DC signals need either a modified card or an external chopper. Daqarta's Decimate "Demodulate" and "Signed" modes recover the chopped signal (S35, lines 80–81).

## F. Automation and data formats

1. **The macro language.**
   - **Control access.** Every control has a mnemonic macro name, given in its help topic, so a script can set any control. For example, `SmplRate=48000` sets the sample rate (S86, daqarta.com/dw_oooo.htm, line 19; S34).
   - **Syntax.**
     - A prefix selects the channel and stream; for example `L.0.` addresses left stream 0.
     - `=>` steps a control up or down, and `x` toggles it.
     - `#` sets and `?` queries extended properties.
   - **Control flow.**
     - IF/ENDIF and WHILE/WEND can be nested up to 16 levels deep (S26, lines 61–62).
     - Subroutine macros are called with `@`, can take repeat counts, and can recurse up to 16 levels (S86, lines 158–159).
   - **Data.**
     - There are global integer, fixed-point and floating-point variables, some of which persist between sessions.
     - There are eight 1024-point arrays (Buf0–Buf7) and string arrays.
     - Functions cover FFT operations, spectral and RMS sums, peak finding and edge detection (S76; S75).
   - **User interface elements.** Macros can create custom meters, custom control dialogs, message boxes and prompts.
   - **Timing.** There are timed waits, a high-resolution timer, UTC time, and waits for events such as an average finishing.
   - **Multitasking.**
     - Up to 16 macros can run as tasks on every display update (S87, daqarta.com/dw_oo0q.htm, lines 52 and 58–59).
     - A "pre-process" task can modify the raw frame before analysis (line 129).
   - **Ports and files.** Macros can use COM ports (S94), read and write files for arrays, and write log text.
   - **Startup automation.**
     - A macro with the `!` ID runs automatically at start.
     - The `A:` command-line parameter names a startup macro (S93, line 37), and that macro can run a test and then exit Daqarta (line 61).
   - **Instant macros.** Pressing F8 then Space opens an instant macro that accepts text pasted from an external editor (S96, line 34).
   - **Mini-apps as reference code.** Most mini-apps, including the THD, IMD, LCR, phase-meter, data-logger and DaquinOscope tools, are themselves macros whose full listings appear in the help. In effect they are reference implementations of each measurement.

2. **Control from other programs.**
   - **Windows messages.**
     - A client finds Daqarta's window and sends a WM_COPYDATA message whose COPYDATASTRUCT carries a Daqarta ID code and the macro text (S91, line 14).
     - It then gets a WM_USER acknowledgement, followed by a WM_USER completion or error code (line 19).
     - It can receive variable values and the frame count of a finished average as WM_USER messages.
     - It cancels a running macro by posting a message (lines 51–52).
     - Each command is limited to 16,384 characters (line 54).
     - Remote commands run as an Instant Macro with the name "~~~~" (S89, line 22).
   - **DqaCmd.** This command-line tool sends one macro string and does not return until the macro has finished. It reports an errorlevel code for batch files (S90, lines 33 and 36), and `DqaCmd #` cancels a running macro (line 75).
   - **DqaDlg.** This is a small GUI test client (S92).
   - **Start parameters.** The command-line parameters are O:, I:, N: and A: (S29; S93).
   - **Clipboard.** Readouts of the voltmeter, sound level meter, frequency counter and custom meters, macro definitions and screen images can all be copied, according to the "Clipboard" entries in the help index (S99).
   - **No DDE.** No DDE interface appears in the help index.

3. **File formats.**
   - **.DQA** is Daqarta's own extension of RIFF WAV. It adds calibration, averaging parameters and notes, and RIFF-compliant WAV software can read it. It is normally 16-bit, stores averages as 64-bit values, and holds up to 4 channels (S81, daqarta.com/dw_0fqq.htm, lines 15, 27 and 30). The pages I read do not document the layout of its extra chunk.
   - **.WAV** files are standard signed 16-bit, up to 4 channels, one screen (1024 samples per channel) at a time. This format is unavailable for averages, and for decimated data because the header cannot hold a fractional rate (S82, lines 14–15 and 44–45).
   - **.DAT** files are headerless raw binary in a format the user specifies (S85, line 59):
     - 8, 12-low, 12-high or 16 bits, signed or unsigned.
     - 1, 2, 4 or 8 channels.
     - A sample rate, and a number of header bytes to skip.
   - **.TXT export** uses whitespace-separated columns (not CSV) after a header of variable length. It writes 1024 rows for a waveform or 512 for a spectrum (S83, lines 27–28 and 51).
   - **Import.**
     - Binary files with 1, 2, 4 or 8 channels can be opened, with 4 shown at a time (S84, lines 58–59).
     - Single-column text or CSV files of up to 1024 values can be opened (line 116).
     - A file longer than 1024 samples opens as a scrollable DDisk file (line 67).
   - **Long DDisk recordings** (.DQA, .WAV or .DAT) are limited to 4 GB by RIFF (S80, line 10; S35, lines 105–106).
   - **Other files:**
     - .GEN generator setups, .MAC macro files and .DQM MIDI setups.
     - .CAL, .FRD, .CRV and .LIM curves.
     - .ATN, .EGN, .USR and .MIX calibration and mixer files.
     - .RGB colour and line-style files and .PAL palettes.
   - **Spectrograms** cannot be saved as data. The user records raw data with DDisk and displays it again (S81).

## G. Design choices worth copying or avoiding

These are taken from the developer's own documentation.

**Worth copying.**
1. **Continuous synthesis.** The generator computes its output continuously with very fine frequency and phase resolution, and its streams can modulate one another, rather than looping a stored buffer (S56, lines 7 and 59). This allows hours-long sweeps and bursts and stable phase relations across channels.
2. **Bin-locked test tones for distortion.** For THD and IMD the test tones sit exactly on FFT bins. In the developer's own digital-loopback numbers this lowers the THD+N floor from 0.1335 % to 0.0012 % (S62, lines 202 and 205; S63, line 165).
3. **Generator-aware triggering.** Gen Sync, including a silent sync stream at the lowest common period of a two-tone test (S51, line 11; S63, line 237), lets synchronous averaging work on modulated or non-periodic stimuli.
4. **Explicit duplex calibration.** Daqarta calibrates the duplex delay and drift for each sample rate and channel configuration with a loopback pulse train. When that fails, the developer falls back on a loopback reference channel (S42; S43).
5. **Reciprocal frequency counting** with interpolated crossings (S59, lines 37 and 57).
6. **A layered calibration chain:** relative gain steps, then absolute full scale, then external gain, then user units with transducer response files, all stored per device (S78).
7. **High-precision averages in a compatible container.** Averages are accumulated at 64 bits and saved in a WAV-compatible file with metadata (S81).
8. **Evoked-potential tools:** artifact rejection, the PSTH and reverse correlation (S70; S72).
9. **Discoverable automation.**
   - Every control is scriptable, and its script name is printed in its right-click help topic (S86; S98).
   - A blocking command-line client returns exit codes for batch automation (S90).
10. **A pre-processing hook that leaves recordings untouched.** Raw frames can be modified before analysis, while recordings always keep the raw data (S87, lines 129 and 157–158).
11. **Honesty about sample rates.** The help warns that Windows resamples silently and gives a procedure for checking the true sample rate against a reference (S33; S34, line 81).
12. **No network access** unless the user asks for it (S24).

**Worth avoiding or improving on.**
1. **16-bit-only I/O** (S36; S37). Modern interfaces deliver 24 bits, and ADC resolution matters directly for an MCA.
2. **Fixed 1024-sample frames and FFT** (S33, line 48). This caps resolution at 46.9 Hz at 48 kHz, forces decimation workarounds, and means impulse responses must fit within 1024 samples (S66, line 14).
3. **Dependence on WinMM and the shared Windows mixer.** This brings silent resampling, a virtualised mixer with digital attenuation on Vista and later, silent folding of multi-channel output, and fragile mixer-step calibration (S33; S39; S46). (Unverified background: WASAPI exclusive mode or ASIO bypass the mixer and resampler and provide stream positions.)
4. **Aligning input and output by restarting streams in order.** It causes audible clicks and breaks down when the card drifts (S44; S42). A shared clock or a loopback reference channel is more robust.
5. **Device selection by numeric index.** The index (0–9) changes when USB devices are plugged in, is set through command-line parameters, and takes effect only after a restart (S29; S30; S31).
6. **Event processing tied to display frames,** with no guarantee of gapless sample coverage (S75, lines 57–58 and 70; S87, lines 58–59). For an MCA, pulse detection should run on every acquired block in the acquisition path.
7. **A 512-bin histogram of all samples** instead of a pulse-height histogram (S71).
8. **The 4 GB RIFF limit,** and padding a three-channel recording to four channels (S80; S35).
9. **Remote control only through Windows messages** (WM_COPYDATA), which ties automation to Windows (S91).
10. **Unsigned installer and stale documentation.** The installer has been unsigned since v12 (S2), and some help pages contradict the current licence (S25; S4; S26; S27).
11. **A single-developer, assembly-language codebase.** It is lean and fast but hard to port, as the 2009 WOW64/SafeSEH episode shows (S109).

## H. Unknowns

- **Implementation language.** daqarta.com never states what the current Windows program is written in. The MASM32-assembly evidence comes from the author's 2004–2011 posts, which do not name Daqarta. I could not determine whether any C or C++ components exist, which assembler and linker versions build v12, or whether v12 is still 32-bit; 32-bit is only inferred from the Program Files (x86) instruction.
- **Wine, Linux and macOS.** There is no statement. The WineHQ AppDB check was blocked by bot protection, and I did not bypass it.
- **Audio threading and latency in v12.** The audio threading, the number of buffers queued at once, how input buffers are handled, and the actual latency are not stated.
- **Other audio APIs.** Whether DirectSound, WASAPI, kernel streaming or ASIO are used anywhere is not stated. None is mentioned, but documentation alone cannot prove they are absent.
- **256 kHz claim.** The home page's 256 kHz figure is not explained. The preset buttons stop at 192 kHz; presumably the higher rate is typed in if the driver accepts it.
- **.DQA format.** The layout of the private chunk in .DQA files is not documented in the pages I read.
- **DOS dates.** The release date of DOS v2.21, and when DOS development ended, are not stated.
- **Price history.** When the US $29 and US $99 prices were introduced is not determined.
- **Original article URLs.** The original EE Times/ChipCenter URLs for the 1999–2000 columns were not located.
- **Company location.** Interstellar Research's location beyond the Michigan/Washtenaw County venue in the EULA is not stated.
- **daqmusiq.com.** A search result showed a Daqarta help page served from daqmusiq.com. I did not check whether that is an official mirror.

## I. Sources

All sources were read on 2026-12-07. The help and site pages are undated and describe the current v12.0.0 site unless stated otherwise. For each source I give the HTML copy and then the text copy that the line numbers refer to.

**Current site.**
- S1. Home page, "Daqarta v12.0.0", https://www.daqarta.com/ (v12.0.0). HTML sources/daqarta/daqarta_home.html; text sources/daqarta/text/daqarta_home.txt (main content only; the footer is in the HTML, line 279).
- S2. "Daqarta - v12.0.0 Download", https://www.daqarta.com/dqdown.htm. sources/daqarta/dqdown.htm; sources/daqarta/text/dqdown.txt
- S3. "Donate to Daqarta", https://www.daqarta.com/purchase.htm. sources/daqarta/purchase.htm; sources/daqarta/text/purchase.txt
- S4. "Daqarta - About Interstellar Research", https://www.daqarta.com/about.htm. sources/daqarta/about.htm; sources/daqarta/text/about.txt
- S5. "Daqarta - Articles by Bob Masta", https://www.daqarta.com/author.htm. sources/daqarta/author.htm; sources/daqarta/text/author.txt
- S6. Article copy "Synchronous Waveform Averaging: Magic Bullet for Noise", https://www.daqarta.com/tm01.htm (originally 1999). sources/daqarta/art_tm01.htm; sources/daqarta/text/art_tm01.txt
- S7. Article copy "Gut-Level Fourier Transforms - Part 1", https://www.daqarta.com/eex01.htm. sources/daqarta/art_eex01.htm; sources/daqarta/text/art_eex01.txt

**Revision history** (each page describes the version in its title).
- S8. "Daqarta Revision History", https://www.daqarta.com/dw_0r0h.htm. sources/daqarta/dw_0r0h.htm; sources/daqarta/text/dw_0r0h.txt
- S9. "Revision History - v12.0.0", https://www.daqarta.com/dw_0rrr.htm. sources/daqarta/dw_0rrr.htm; sources/daqarta/text/dw_0rrr.txt
- S10. "Revision History - v11.7.0", https://www.daqarta.com/dw_0rqq.htm. sources/daqarta/dw_0rqq.htm; sources/daqarta/text/dw_0rqq.txt
- S11. "Revision History - v11.0.0", https://www.daqarta.com/dw_0rnn.htm. sources/daqarta/dw_0rnn.htm; sources/daqarta/text/dw_0rnn.txt
- S12. "Revision History - v9.00", https://www.daqarta.com/dw_0rkk.htm. sources/daqarta/dw_0rkk.htm; sources/daqarta/text/dw_0rkk.txt
- S13. "Revision History - v7.00", https://www.daqarta.com/dw_0rcc.htm. sources/daqarta/dw_0rcc.htm; sources/daqarta/text/dw_0rcc.txt
- S14. "Revision History - v5.00", https://www.daqarta.com/dw_0r77.htm. sources/daqarta/dw_0r77.htm; sources/daqarta/text/dw_0r77.txt
- S15. "Revision History - v4.5x", https://www.daqarta.com/dw_0r66.htm. sources/daqarta/dw_0r66.htm; sources/daqarta/text/dw_0r66.txt
- S16. "Revision History - v3.50", https://www.daqarta.com/dw_0r44.htm. sources/daqarta/dw_0r44.htm; sources/daqarta/text/dw_0r44.txt
- S17. "Revision History - v3.01", https://www.daqarta.com/dw_0r11.htm. sources/daqarta/dw_0r11.htm; sources/daqarta/text/dw_0r11.txt
- S18. "Revision History - v3.00", https://www.daqarta.com/dw_0r00.htm. sources/daqarta/dw_0r00.htm; sources/daqarta/text/dw_0r00.txt

**Help topics.** Each source is listed as page title, then URL, then HTML copy and text copy.

S19–S27: features, licence, installation, privacy and the out-of-date licence pages.
- S19. "Introduction and Features", https://www.daqarta.com/dw_ii00.htm. sources/daqarta/dw_ii00.htm; sources/daqarta/text/dw_ii00.txt
- S20. "Purchasing Daqarta - Not Required", https://www.daqarta.com/dw_ii11.htm. sources/daqarta/dw_ii11.htm; sources/daqarta/text/dw_ii11.txt
- S21. "Trial Period And Beyond", https://www.daqarta.com/dw_ii22.htm. sources/daqarta/dw_ii22.htm; sources/daqarta/text/dw_ii22.txt
- S22. "End-User License Agreement", https://www.daqarta.com/dw_ii33.htm. sources/daqarta/dw_ii33.htm; sources/daqarta/text/dw_ii33.txt
- S23. "Installing, Upgrading, or Uninstalling Daqarta", https://www.daqarta.com/dw_ii44.htm. sources/daqarta/dw_ii44.htm; sources/daqarta/text/dw_ii44.txt
- S24. "Privacy And Security", https://www.daqarta.com/dw_ii0p.htm. sources/daqarta/dw_ii0p.htm; sources/daqarta/text/dw_ii0p.txt
- S25. "8-Channel Sound Card Signal Generator Features" (out of date), https://www.daqarta.com/dw_gen.htm. sources/daqarta/dw_gen.htm; sources/daqarta/text/dw_gen.txt
- S26. "Macro System Features" (partly out of date), https://www.daqarta.com/dw_macro.htm. sources/daqarta/dw_macro.htm; sources/daqarta/text/dw_macro.txt
- S27. "Sound Card Spectrum Limit Testing" (out of date), https://www.daqarta.com/dw_limit.htm. sources/daqarta/dw_limit.htm; sources/daqarta/text/dw_limit.txt

S28–S49: audio devices, sample rates, bit depth, duplex synchronisation, multi-channel output, card tests and display updates.
- S28. "Sound Card Device Selects", https://www.daqarta.com/dw_0pnn.htm. sources/daqarta/dw_0pnn.htm; sources/daqarta/text/dw_0pnn.txt
- S29. "Managing Multiple Devices", https://www.daqarta.com/dw_0p0n.htm. sources/daqarta/dw_0p0n.htm; sources/daqarta/text/dw_0p0n.txt
- S30. "Removable (USB) Sound Cards", https://www.daqarta.com/dw_0p0u.htm. sources/daqarta/dw_0p0u.htm; sources/daqarta/text/dw_0p0u.txt
- S31. "Start Preferences Dialog", https://www.daqarta.com/dw_0p11.htm. sources/daqarta/dw_0p11.htm; sources/daqarta/text/dw_0p11.txt
- S32. "Wave Block Size", https://www.daqarta.com/dw_0pbb.htm. sources/daqarta/dw_0pbb.htm; sources/daqarta/text/dw_0pbb.txt
- S33. "Sample Rate Select", https://www.daqarta.com/dw_0xrr.htm. sources/daqarta/dw_0xrr.htm; sources/daqarta/text/dw_0xrr.txt
- S34. "Sample Rate Adjust", https://www.daqarta.com/dw_0xaa.htm. sources/daqarta/dw_0xaa.htm; sources/daqarta/text/dw_0xaa.txt
- S35. "Slow (Decimate) Controls", https://www.daqarta.com/dw_0x0s.htm. sources/daqarta/dw_0x0s.htm; sources/daqarta/text/dw_0x0s.txt
- S36. "Generator Output Bits (Left / Right)", https://www.daqarta.com/dw_0gbb.htm. sources/daqarta/dw_0gbb.htm; sources/daqarta/text/dw_0gbb.txt
- S37. "WAV File Convert-to-16bit Macro", https://www.daqarta.com/dw_0o66.htm. sources/daqarta/dw_0o66.htm; sources/daqarta/text/dw_0o66.txt
- S38. "Peter Knight's Windows 10 Guide for Daqarta", https://www.daqarta.com/dw_0m0k.htm. sources/daqarta/dw_0m0k.htm; sources/daqarta/text/dw_0m0k.txt
- S39. "Vista / 7 / 8 / 10 / 11 Issues", https://www.daqarta.com/dw_0m0z.htm. sources/daqarta/dw_0m0z.htm; sources/daqarta/text/dw_0m0z.txt
- S40. "Stuttering Sound Output", https://www.daqarta.com/dw_0m0v.htm. sources/daqarta/dw_0m0v.htm; sources/daqarta/text/dw_0m0v.txt
- S41. "Input Control Dialog", https://www.daqarta.com/dw_0i00.htm. sources/daqarta/dw_0i00.htm; sources/daqarta/text/dw_0i00.txt
- S42. "Duplex Delay Dialog", https://www.daqarta.com/dw_0udd.htm. sources/daqarta/dw_0udd.htm; sources/daqarta/text/dw_0udd.txt
- S43. "Full-Duplex Techniques", https://www.daqarta.com/dw_0u0d.htm. sources/daqarta/dw_0u0d.htm; sources/daqarta/text/dw_0u0d.txt
- S44. "Sync Restart Generator", https://www.daqarta.com/dw_0p0y.htm. sources/daqarta/dw_0p0y.htm; sources/daqarta/text/dw_0p0y.txt
- S45. "Sound Card Duplex, Half and Full", https://www.daqarta.com/dw_gg0d.htm. sources/daqarta/dw_gg0d.htm; sources/daqarta/text/dw_gg0d.txt
- S46. "Multi-Channel Output Controls", https://www.daqarta.com/dw_0gmm.htm. sources/daqarta/dw_0gmm.htm; sources/daqarta/text/dw_0gmm.txt
- S47. "Multi-Channel Sound Card Configuration", https://www.daqarta.com/dw_mmxx.htm. sources/daqarta/dw_mmxx.htm; sources/daqarta/text/dw_mmxx.txt
- S48. "Sound Card Performance Tests", https://www.daqarta.com/dw_gguu.htm. sources/daqarta/dw_gguu.htm; sources/daqarta/text/dw_gguu.txt
- S49. "Trace Update Interval", https://www.daqarta.com/dw_0xuu.htm. sources/daqarta/dw_0xuu.htm; sources/daqarta/text/dw_0xuu.txt

S50–S79: triggering, displays, generator, meters, distortion, frequency response, averaging, histograms, events and calibration.
- S50. "Sound Card Trigger Control Features", https://www.daqarta.com/dw_trig.htm. sources/daqarta/dw_trig.htm; sources/daqarta/text/dw_trig.txt
- S51. "Trigger Gen Sync Mode", https://www.daqarta.com/dw_0tgg.htm. sources/daqarta/dw_0tgg.htm; sources/daqarta/text/dw_0tgg.txt
- S52. "Trigger Delay", https://www.daqarta.com/dw_0tdd.htm. sources/daqarta/dw_0tdd.htm; sources/daqarta/text/dw_0tdd.txt
- S53. "Cursor Delta Readouts", https://www.daqarta.com/dw_000r.htm. sources/daqarta/dw_000r.htm; sources/daqarta/text/dw_000r.txt
- S54. "Sound Card Spectrum Window Function Select", https://www.daqarta.com/dw_0sff.htm. sources/daqarta/dw_0sff.htm; sources/daqarta/text/dw_0sff.txt
- S55. "Spectrogram / Pitch Track (Sgram/PT) Toggle", https://www.daqarta.com/dw_00mm.htm. sources/daqarta/dw_00mm.htm; sources/daqarta/text/dw_00mm.txt
- S56. "Generator Introduction and Features", https://www.daqarta.com/dw_0gii.htm. sources/daqarta/dw_0gii.htm; sources/daqarta/text/dw_0gii.txt
- S57. "DaqMusiq", https://www.daqarta.com/dw_0qqq.htm. sources/daqarta/dw_0qqq.htm; sources/daqarta/text/dw_0qqq.txt
- S58. "Voltmeter RMS", https://www.daqarta.com/dw_ll0m.htm. sources/daqarta/dw_ll0m.htm; sources/daqarta/text/dw_ll0m.txt
- S59. "Frequency Counter Update Rate (Fast/Slow)", https://www.daqarta.com/dw_kk0f.htm. sources/daqarta/dw_kk0f.htm; sources/daqarta/text/dw_kk0f.txt
- S60. "Sound Card Frequency Counter", https://www.daqarta.com/dw_kk00.htm. sources/daqarta/dw_kk00.htm; sources/daqarta/text/dw_kk00.txt
- S61. "Sound Card Sound Level Meter", https://www.daqarta.com/dw_ll11.htm. sources/daqarta/dw_ll11.htm; sources/daqarta/text/dw_ll11.txt
- S62. "Sound Card THD Meter Mini-App", https://www.daqarta.com/dw_0d0t.htm. sources/daqarta/dw_0d0t.htm; sources/daqarta/text/dw_0d0t.txt
- S63. "Sound Card IMD Meter Mini-App", https://www.daqarta.com/dw_0d0d.htm. sources/daqarta/dw_0d0d.htm; sources/daqarta/text/dw_0d0d.txt
- S64. "Sound Card Frequency Response Measurement", https://www.daqarta.com/dw_0akk.htm. sources/daqarta/dw_0akk.htm; sources/daqarta/text/dw_0akk.txt
- S65. "Sound Card Swept Frequency Response", https://www.daqarta.com/dw_0ass.htm. sources/daqarta/dw_0ass.htm; sources/daqarta/text/dw_0ass.txt
- S66. "Sound Card Impulse Response", https://www.daqarta.com/dw_0a0i.htm. sources/daqarta/dw_0a0i.htm; sources/daqarta/text/dw_0a0i.txt
- S67. "Sound Card White Noise Response", https://www.daqarta.com/dw_0aww.htm. sources/daqarta/dw_0aww.htm; sources/daqarta/text/dw_0aww.txt
- S68. "Synchronous Waveform Averaging", https://www.daqarta.com/dw_0vww.htm. sources/daqarta/dw_0vww.htm; sources/daqarta/text/dw_0vww.txt
- S69. "Sound Card Signal Averager Toggle", https://www.daqarta.com/dw_00aa.htm. sources/daqarta/dw_00aa.htm; sources/daqarta/text/dw_00aa.txt
- S70. "Waveform Averager Artifact Rejection Limits", https://www.daqarta.com/dw_0vjj.htm. sources/daqarta/dw_0vjj.htm; sources/daqarta/text/dw_0vjj.txt
- S71. "Waveform Amplitude Histogram", https://www.daqarta.com/dw_0vhh.htm. sources/daqarta/dw_0vhh.htm; sources/daqarta/text/dw_0vhh.txt
- S72. "Post-Stimulus Time Histogram (PSTH)", https://www.daqarta.com/dw_0vpp.htm. sources/daqarta/dw_0vpp.htm; sources/daqarta/text/dw_0vpp.txt
- S73. "Sound Card Event Counting", https://www.daqarta.com/dw_0aee.htm. sources/daqarta/dw_0aee.htm; sources/daqarta/text/dw_0aee.txt
- S74. "Pulse Meter Mini-App", https://www.daqarta.com/dw_0o0h.htm. sources/daqarta/dw_0o0h.htm; sources/daqarta/text/dw_0o0h.txt
- S75. "Macro Array Edge/Event/Trigger Detection", https://www.daqarta.com/dw_0o0e.htm. sources/daqarta/dw_0o0e.htm; sources/daqarta/text/dw_0o0e.txt
- S76. "Macro Math Functions", https://www.daqarta.com/dw_ooqq.htm. sources/daqarta/dw_ooqq.htm; sources/daqarta/text/dw_ooqq.txt
- S77. "LCR Meter Mini-App", https://www.daqarta.com/dw_0o0z.htm. sources/daqarta/dw_0o0z.htm; sources/daqarta/text/dw_0o0z.txt
- S78. "Sound Card Calibration Overview", https://www.daqarta.com/dw_00uu.htm. sources/daqarta/dw_00uu.htm; sources/daqarta/text/dw_00uu.txt
- S79. "Auto-Calibrate Dialog", https://www.daqarta.com/dw_0uoo.htm. sources/daqarta/dw_0uoo.htm; sources/daqarta/text/dw_0uoo.txt

S80–S99: recording, file formats, macros, remote control, ports, Arduino, accessibility, updates, context help and the help index.
- S80. "Direct-To-Disk (DDisk) Toggle", https://www.daqarta.com/dw_0fdd.htm. sources/daqarta/dw_0fdd.htm; sources/daqarta/text/dw_0fdd.txt
- S81. "Save Trace as .DQA Data File", https://www.daqarta.com/dw_0fqq.htm. sources/daqarta/dw_0fqq.htm; sources/daqarta/text/dw_0fqq.txt
- S82. "Save Trace as .WAV Data File", https://www.daqarta.com/dw_0fww.htm. sources/daqarta/dw_0fww.htm; sources/daqarta/text/dw_0fww.txt
- S83. "Save Trace as .TXT Text File", https://www.daqarta.com/dw_0ftt.htm. sources/daqarta/dw_0ftt.htm; sources/daqarta/text/dw_0ftt.txt
- S84. "Open Existing Data File", https://www.daqarta.com/dw_0foo.htm. sources/daqarta/dw_0foo.htm; sources/daqarta/text/dw_0foo.txt
- S85. "DAT File Format Dialog", https://www.daqarta.com/dw_0f0a.htm. sources/daqarta/dw_0f0a.htm; sources/daqarta/text/dw_0f0a.txt
- S86. "Sound Card Macro Overview", https://www.daqarta.com/dw_oooo.htm. sources/daqarta/dw_oooo.htm; sources/daqarta/text/dw_oooo.txt
- S87. "Multitasking Macros", https://www.daqarta.com/dw_oo0q.htm. sources/daqarta/dw_oo0q.htm; sources/daqarta/text/dw_oo0q.txt
- S88. "Log Files", https://www.daqarta.com/dw_oojj.htm. sources/daqarta/dw_oojj.htm; sources/daqarta/text/dw_oojj.txt
- S89. "Sound Card Remote Control", https://www.daqarta.com/dw_ooxx.htm. sources/daqarta/dw_ooxx.htm; sources/daqarta/text/dw_ooxx.txt
- S90. "DqaCmd Command-Line Remote Control", https://www.daqarta.com/dw_oo0e.htm. sources/daqarta/dw_oo0e.htm; sources/daqarta/text/dw_oo0e.txt
- S91. "Custom Remote Control", https://www.daqarta.com/dw_oo0k.htm. sources/daqarta/dw_oo0k.htm; sources/daqarta/text/dw_oo0k.txt
- S92. "DqaDlg Dialog Remote Control Demonstration", https://www.daqarta.com/dw_oo0a.htm. sources/daqarta/dw_oo0a.htm; sources/daqarta/text/dw_oo0a.txt
- S93. "Macro Edit ID", https://www.daqarta.com/dw_oo0i.htm. sources/daqarta/dw_oo0i.htm; sources/daqarta/text/dw_oo0i.txt
- S94. "USB / Serial Communications Port Access", https://www.daqarta.com/dw_rrpp.htm. sources/daqarta/dw_rrpp.htm; sources/daqarta/text/dw_rrpp.txt
- S95. "DaquinOscope Mini-App", https://www.daqarta.com/dw_rroo.htm. sources/daqarta/dw_rroo.htm; sources/daqarta/text/dw_rroo.txt
- S96. "Accessibility", https://www.daqarta.com/dw_iiaa.htm. sources/daqarta/dw_iiaa.htm; sources/daqarta/text/dw_iiaa.txt
- S97. "Auto-Update Check", https://www.daqarta.com/dw_0puu.htm. sources/daqarta/dw_0puu.htm; sources/daqarta/text/dw_0puu.txt
- S98. "Context Help for Controls", https://www.daqarta.com/dw_hh0c.htm. sources/daqarta/dw_hh0c.htm; sources/daqarta/text/dw_hh0c.txt
- S99. Help Index, https://www.daqarta.com/dw_nnxx.htm. sources/daqarta/dw_nnxx.htm; sources/daqarta/text/dw_nnxx.txt

**Daqarta for DOS pages** (legacy pages about DOS v2.21; their footers are dated 2006–2012).
- S100. "DAQARTA for DOS: Introduction", https://www.daqarta.com/intro.htm. sources/daqarta/dos_intro.htm; sources/daqarta/text/dos_intro.txt
- S101. "Daqarta for DOS: Board and Attenuator Drivers", https://www.daqarta.com/00bbdrvr.htm. sources/daqarta/dos_00bbdrvr.htm; sources/daqarta/text/dos_00bbdrvr.txt
- S102. "Daqarta for DOS - Download Options", https://www.daqarta.com/download.htm. sources/daqarta/dos_download.htm; sources/daqarta/text/dos_download.txt

**Archive copy.**
- S103. "Daqarta - Purchase", Wayback Machine capture of 2024-10-04 (pre-v12 terms), https://web.archive.org/web/20241004030641/https://daqarta.com/purchase.htm. This is a secondary archive of the developer's own page. sources/daqarta/wb_purchase_2024.html; sources/daqarta/text/wb_purchase_2024.txt

**The author's own Usenet posts** (third-party archives; the version given is the Daqarta version in his signature).
- S104. comp.os.ms-windows.programmer.win32, "Multimedia Timer Callback Function", posts of 2003-10-11 and 2003-10-14, https://groups.google.com/g/comp.os.ms-windows.programmer.win32/c/El3G8Cp3r28. sources/daqarta/gg_win32_El3G8Cp3r28.html; sources/daqarta/text/gg_win32_El3G8Cp3r28.txt
- S105. "Purpose of waveOutPrepareHeader (and waveInPrepareHeader)", posts of 2003-10-28 to 2003-10-31, https://groups.google.com/g/comp.os.ms-windows.programmer.win32/c/IemSIjkBpQk. sources/daqarta/gg_win32_IemSIjkBpQk.html; sources/daqarta/text/gg_win32_IemSIjkBpQk.txt
- S106. microsoft.public.win32.programmer.mmedia, "WaveIn/WaveOut and sound distortion", post of 2004-04-07, https://microsoft.public.win32.programmer.mmedia.narkive.com/ppi7Fo3y/wavein-waveout-and-sound-distortion. sources/daqarta/nk_wavein_waveout_distortion.html; sources/daqarta/text/nk_wavein_waveout_distortion.txt
- S107. comp.lang.asm.x86, "MASM INVOKE and Win32 API", posts of 2004-08-24 and 2004-08-25, https://groups.google.com/g/comp.lang.asm.x86/c/kpSZjGWzN04. sources/daqarta/gg_kpSZjGWzN04.html; sources/daqarta/text/gg_kpSZjGWzN04.txt
- S108. "Using MASM32 (ML.exe) assembler", post of 2007-12-30, signed v3.50, https://groups.google.com/g/comp.lang.asm.x86/c/-8JIpzRg_14. sources/daqarta/gg_-8JIpzRg_14.html; sources/daqarta/text/gg_-8JIpzRg_14.txt
- S109. "SEH on Wow64 (Vista)", posts of 2009-08-14 to 2009-09-01, signed v4.51, https://groups.google.com/g/comp.lang.asm.x86/c/UImAxvq3XGI. sources/daqarta/gg_UImAxvq3XGI.html; sources/daqarta/text/gg_UImAxvq3XGI.txt
- S110. "which assembler", post of 2009-11-29, signed v4.51, https://groups.google.com/g/comp.lang.asm.x86/c/M3PiSuItS5U. sources/daqarta/gg_M3PiSuItS5U.html; sources/daqarta/text/gg_M3PiSuItS5U.txt
- S111. "Pointer to struct? (TASM)", post of 2011-06-28, signed v6.02, https://groups.google.com/g/comp.lang.asm.x86/c/7JGmTzFlhKA. sources/daqarta/gg_pointer_to_struct_tasm.html; sources/daqarta/text/gg_pointer_to_struct_tasm.txt
- S112. "Nasm lgdt and lidt", post of 2011-11-18, signed v6.02, https://groups.google.com/g/comp.lang.asm.x86/c/iU1KD73hupc. sources/daqarta/gg_iU1KD73hupc.html; sources/daqarta/text/gg_iU1KD73hupc.txt
- S113. "Converting goasm code to masm", post of 2009-10-05, signed v4.51, https://groups.google.com/g/comp.lang.asm.x86/c/IBmVf-ZbFqc. sources/daqarta/gg_IBmVf-ZbFqc.html; sources/daqarta/text/gg_IBmVf-ZbFqc.txt

**Other sources.**
- S114. Crossref metadata for the co-authored papers. This is secondary and used only for DOIs and page ranges, via https://api.crossref.org queries sent with a generic User-Agent and no personal data. sources/daqarta/crossref_brown1983.json and sources/daqarta/crossref_laurikainen1994.json. The other DOIs were printed from queries but not saved.
- S115. "No Sound Output", https://www.daqarta.com/dw_0m0o.htm. sources/daqarta/dw_0m0o.htm; sources/daqarta/text/dw_0m0o.txt

About 80 further Daqarta help pages were also saved in the downloads folder and read but are not cited above.

## J. Helper scripts and derived files

These are light, standard-library scripts. Each was run with `C:\ProgramData\anaconda3\python.exe -I`.
- scripts_archive/research_helpers/daqarta/html2txt.py converts a saved page to text, keeping only the main content cell of Daqarta pages.
- scripts_archive/research_helpers/daqarta/convert_all.py builds the text copies in the text folder.
- scripts_archive/research_helpers/daqarta/gg_author_posts.py extracts one author's posts from a saved Google Groups thread.
- scripts_archive/research_helpers/daqarta/locate_anchors.py finds the line numbers cited above. Its anchor-list inputs are scripts_archive/research_helpers/daqarta/anchors.txt and scripts_archive/research_helpers/daqarta/anchors2.txt.

The downloads folder holds only downloaded pages and the Crossref JSON. The text copies are in sources/daqarta/text, and the renders folder is empty because there were no PDFs.