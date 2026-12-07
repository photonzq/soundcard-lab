#!/bin/sh
# Fetch selected REW help pages (beta help and release help) as HTML and convert to text.
# Usage: sh fetch_help.sh <downloads_dir> <scripts_dir>
DL="$1"
SC="$2"
UA="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
PY="C:/ProgramData/anaconda3/python.exe"
mkdir -p "$DL/betahelp" "$DL/relhelp"

BETA="welcome newin5.40 gettingstarted primer rewoverview calsoundcard measurementlevel inputcal makingmeasurements offlinemeasurements fsafmeasurement impedancemeasurement multichannelcapture thielesmall hintsandtips measurementspanel impulseresponse minimumphase splmeter siggen scope levelmeters interchan graph_splphase graph_allspl graph_distortion graph_impulse graph_filteredir graph_groupdelay graph_rt60 graph_rt60decay graph_clarity graph_csd graph_waterfall graph_spectrogram graph_3d graph_captured overlays spectrum eqwindow eqfilters equaliser arithmetic iacc sti distcomp dataimport soundcard calfiles comms analysis eqsettings view shortcuts file tools settings graph help proupgrades api modalsim"
REL="welcome newin5.30 calsoundcard makingmeasurements soundcard api file dataimport spectrum analysis calfiles multichannelcapture impedancemeasurement"

for p in $BETA; do
  curl -sSL -A "$UA" -o "$DL/betahelp/$p.html" -w "beta $p %{http_code} %{size_download}\n" "https://www.roomeqwizard.com/betahelp/help/html/$p.html"
  "$PY" -I "$SC/html2txt.py" "$DL/betahelp/$p.html" --links --out "$DL/betahelp/$p.txt"
  sleep 1
done
for p in $REL; do
  curl -sSL -A "$UA" -o "$DL/relhelp/$p.html" -w "rel $p %{http_code} %{size_download}\n" "https://www.roomeqwizard.com/help/help/html/$p.html"
  "$PY" -I "$SC/html2txt.py" "$DL/relhelp/$p.html" --links --out "$DL/relhelp/$p.txt"
  sleep 1
done
