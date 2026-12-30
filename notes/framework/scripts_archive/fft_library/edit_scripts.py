import sys, os
root = sys.argv[1]


def edit(rel, reps):
    p = os.path.join(root, rel)
    s = open(p, encoding="utf-8", newline="").read()
    crlf = "\r\n" in s
    s = s.replace("\r\n", "\n")
    assert "\r" not in s
    for a, b in reps:
        assert s.count(a) == 1, (rel, a[:80])
        s = s.replace(a, b)
    open(p, "w", encoding="utf-8", newline="").write(s.replace("\n", "\r\n") if crlf else s)
    for i, line in enumerate(s.split("\n"), 1):
        if len(line) > 120:
            print(rel, "long", i, len(line))


edit("build.ps1", [
    ("Step \"the programs start\"\n"
     "# fft_wisdom, built with FFTW only, measures FFTW's plans for the engine and the gateway (plan Section 98)\n"
     "$wisdomExe = Join-Path (BuildDir \"engine\") \"fft_wisdom.exe\"\n"
     "$started = @($engineExe, $gatewayExe) + $(if ($Fftw -eq \"on\") { @($wisdomExe) } else { @() })\n"
     "foreach ($exe in $started) {\n",
     "Step \"the programs start\"\n"
     "foreach ($exe in @($engineExe, $gatewayExe)) {\n"),
])

edit("build.sh", [
    ("step \"the programs start\"\n"
     "# fft_wisdom, built with FFTW only, measures FFTW's plans for the engine and the gateway (plan Section 98)\n"
     "wisdom_exe=\"\"\n"
     "[ \"$fftw\" = on ] && wisdom_exe=$(build_dir engine)/fft_wisdom\n"
     "for exe in \"$engine_exe\" \"$gateway_exe\" $wisdom_exe; do\n",
     "step \"the programs start\"\n"
     "for exe in \"$engine_exe\" \"$gateway_exe\"; do\n"),
])

edit("start.ps1", [
    ("# fft_wisdom, in a build with FFTW: measures the FFT lengths not yet measured on this computer, once, into the wisdom\n"
     "# file the engine and the gateway read, and ends at once when all are there (notes/framework/framework_plan.md, Section\n"
     "# 98); with the engine's --fftw-wisdom FILE into that file, with off not at all.\n"
     "$wisdomExe = Join-Path (Split-Path $engineExe) \"fft_wisdom.exe\"\n"
     "if (-not $other -and (Test-Path $wisdomExe)) {\n"
     "    $wisdomArgs = @()\n"
     "    $i = [Array]::IndexOf([string[]]$EngineArgs, \"--fftw-wisdom\")\n"
     "    if ($i -ge 0 -and $i + 1 -lt $EngineArgs.Count) { $wisdomArgs = @(\"--fftw-wisdom\", $EngineArgs[$i + 1]) }\n"
     "    if ($wisdomArgs.Count -eq 0 -or $wisdomArgs[1] -ne \"off\") { & $wisdomExe @wisdomArgs }\n"
     "}\n",
     "# FFTW's plans: this script measures none. In a build with FFTW the engine plans from the wisdom file what was\n"
     "# measured and estimates the lengths it lacks; the package's launcher measures them before it starts the engine\n"
     "# (notes/framework/framework_plan.md, Sections 98 and 178.6).\n"),
])

edit("start.sh", [
    ("    # fft_wisdom, in a build with FFTW: measures the FFT lengths not yet measured on this computer, once, into the\n"
     "    # wisdom file the engine and the gateway read, and ends at once when all are there (notes/framework/\n"
     "    # framework_plan.md, Section 98); with the engine's --fftw-wisdom FILE into that file, with off not at all.\n"
     "    wisdom_tool=$(dirname \"$engine\")/fft_wisdom\n"
     "    if [ -x \"$wisdom_tool\" ] && [ -z \"$stop\" ]; then\n"
     "        wisdom_file=\"\"\n"
     "        prev=\"\"\n"
     "        old_ifs=$IFS\n"
     "        IFS=$nl\n"
     "        for a in $engine_args; do\n"
     "            if [ \"$prev\" = \"--fftw-wisdom\" ]; then wisdom_file=$a; fi\n"
     "            prev=$a\n"
     "        done\n"
     "        IFS=$old_ifs\n"
     "        if [ -z \"$wisdom_file\" ]; then \"$wisdom_tool\"\n"
     "        elif [ \"$wisdom_file\" != off ]; then \"$wisdom_tool\" --fftw-wisdom \"$wisdom_file\"\n"
     "        fi\n"
     "        if [ -n \"$stop\" ]; then\n"
     "            say \"stopped ($stop) while fft_wisdom measured; nothing was started.\"\n"
     "            exit 0\n"
     "        fi\n"
     "    fi\n",
     "    # FFTW's plans: this script measures none. In a build with FFTW the engine plans from the wisdom file what was\n"
     "    # measured and estimates the lengths it lacks; the package's launcher measures them before it starts the engine\n"
     "    # (notes/framework/framework_plan.md, Sections 98 and 178.6).\n"),
])
print("ok")
