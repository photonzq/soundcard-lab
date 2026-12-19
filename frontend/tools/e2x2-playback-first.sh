#!/bin/sh
# Sets, checks or removes the Linux USB audio driver's flag `playback_first` for the Topping E2x2 (USB 152a:8752), which
# starts the E2x2's playback together with its capture and stops the two-packet slips of its playback
# (engine/README.md, "Setting up a Linux machine", step 7; notes/framework/e2x2_frame_drops.md, Sections 8.11 to 8.16).
#
#   e2x2-playback-first.sh [status]          what is set now, what is set for the next start, whether the E2x2 is there
#   e2x2-playback-first.sh enable [--now]    keep the flag in /etc/modprobe.d (read at every start); with --now also set
#                                            it in the running driver and detect the E2x2 afresh (kernel 6.18 and newer)
#   e2x2-playback-first.sh disable [--now]   remove the file; with --now also clear it in the running driver
#   e2x2-playback-first.sh verify            detect the E2x2 afresh with the driver's debug messages on and report
#                                            whether the driver applied the flag (kernel 6.18 and newer)
#
# Options: --dry-run prints what would be written and changes nothing (no root needed); --force replaces a quirk_flags
# value that this script did not write and detects the E2x2 afresh even while one of its streams is open.
# enable, disable and verify change the system and run themselves again through sudo when not started as root.
#
# The option's form depends on the kernel (uname -r): from 6.18 it is text, VID:PID:flags, read when a device is
# detected and writable while the driver runs (sound/usb/quirks.c, snd_usb_init_quirk_flags_parse_string); from 5.15 to
# 6.17 it is a number for a card slot, read when the driver is loaded, with vid and pid reserving the slot for the E2x2,
# and the number must carry the vendor's built-in dsd_raw (0x8000) besides playback_first (0x10) because it replaces the
# device's own flags (sound/usb/card.c, quirk_flags; sound/usb/usbaudio.h, QUIRK_FLAG_PLAYBACK_FIRST = bit 4,
# QUIRK_FLAG_DSD_RAW = bit 15). Older kernels have no such option.
set -eu

VIDPID=152a:8752
ENTRY=152a:8752:playback_first
NUMERIC_LINE='options snd-usb-audio vid=0x152a pid=0x8752 quirk_flags=0x8010'
TEXT_LINE="options snd-usb-audio quirk_flags=$ENTRY"
CONF=/etc/modprobe.d/e2x2-playback-first.conf
PARAM=/sys/module/snd_usb_audio/parameters/quirk_flags
DDEBUG=/sys/kernel/debug/dynamic_debug/control
MODPROBE_DIRS="/etc/modprobe.d /run/modprobe.d /usr/local/lib/modprobe.d /usr/lib/modprobe.d /lib/modprobe.d"

say() { printf '%s\n' "$*"; }
die() { printf 'e2x2-playback-first: %s\n' "$*" >&2; exit 1; }

cmd=status
now=0
dry=0
force=0
for a in "$@"; do
  case "$a" in
    status|enable|disable|verify) cmd=$a ;;
    --now) now=1 ;;
    --dry-run) dry=1 ;;
    --force) force=1 ;;
    -h|--help) sed -n '2,22p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    *) die "unknown argument '$a' (status, enable [--now], disable [--now], verify; --dry-run, --force)" ;;
  esac
done

# The kernel's major and minor version as one number, 6.18 -> 6018, and the option's form.
kver=$(uname -r | sed -n 's/^\([0-9][0-9]*\)\.\([0-9][0-9]*\).*/\1 \2/p')
[ -n "$kver" ] || die "cannot read the kernel version from '$(uname -r)'"
kmaj=${kver% *}
kmin=${kver#* }
kcode=$((kmaj * 1000 + kmin))
if [ "$kcode" -ge 6018 ]; then
  form=text; line=$TEXT_LINE; formdesc='the option is text (6.18 and newer)'
elif [ "$kcode" -ge 5015 ]; then
  form=numeric; line=$NUMERIC_LINE; formdesc='the option is a number for a card slot (5.15 to 6.17)'
else
  form=none; line=; formdesc='no quirk_flags option (older than 5.15)'
fi

# The E2x2's USB device folder, or nothing.
e2x2_dev() {
  for d in /sys/bus/usb/devices/*; do
    [ -r "$d/idVendor" ] && [ -r "$d/idProduct" ] || continue
    if [ "$(cat "$d/idVendor"):$(cat "$d/idProduct")" = "$VIDPID" ]; then printf '%s\n' "$d"; return 0; fi
  done
  return 0
}

# The E2x2's ALSA card number, or nothing.
e2x2_card() {
  for c in /proc/asound/card[0-9]*; do
    [ -r "$c/usbid" ] || continue
    if [ "$(cat "$c/usbid")" = "$VIDPID" ]; then printf '%s\n' "${c#/proc/asound/card}"; return 0; fi
  done
  return 0
}

# The E2x2's open streams, one line each; nothing when none is open.
e2x2_open_streams() {
  card=$(e2x2_card)
  [ -n "$card" ] || return 0
  for s in /proc/asound/card"$card"/pcm*/sub*/status; do
    [ -r "$s" ] || continue
    st=$(head -n 1 "$s")
    [ "$st" = closed ] || printf '%s: %s\n' "${s#/proc/asound/}" "$st"
  done
  return 0
}

# Lines of the modprobe configuration that give snd-usb-audio quirk_flags, vid or pid, other than this script's file.
foreign_options() {
  for dir in $MODPROBE_DIRS; do
    for f in "$dir"/*.conf; do
      [ -r "$f" ] || continue
      [ "$f" = "$CONF" ] && continue
      grep -HE '^[[:space:]]*options[[:space:]]+snd[-_]usb[-_]audio[[:space:]].*(quirk_flags|vid|pid)=' "$f" || true
    done
  done
}

# The first entry of the running driver's option (before the first comma); "(null)" when unset.
param_first() {
  if [ -r "$PARAM" ]; then cut -d, -f1 "$PARAM"; else printf '(not loaded)\n'; fi
}

# Succeeds when an entry after the first is set.
param_rest_set() {
  [ -r "$PARAM" ] || return 1
  cut -d, -f2- "$PARAM" | tr ',' '\n' | grep -v '^$' | grep -qv '^(null)$'
}

# Prints a text value with ENTRY added, keeping other devices' entries; fails for a value it does not understand (a
# number, which selects the older meaning, or other flags already given for the E2x2).
with_entry() {
  v=$1
  case "$v" in
    '(null)'|''|';') printf '%s\n' "$ENTRY"; return 0 ;;
    *"$ENTRY"*) printf '%s\n' "$v"; return 0 ;;
  esac
  case "$v" in
    *:*) ;;
    *) return 1 ;;
  esac
  if printf '%s' "$v" | tr ';' '\n' | grep -q "^$VIDPID:"; then return 1; fi
  printf '%s;%s\n' "${v%;}" "$ENTRY"
}

# Prints a text value with ENTRY removed. An empty result becomes ';', an entry that names no device: writing a number
# instead would select the older meaning and replace the device's own flags.
without_entry() {
  v=$(printf '%s\n' "$1" | tr ';' '\n' | grep -v "^$ENTRY\$" | grep -v '^$' | paste -sd ';' - || true)
  [ -n "$v" ] || v=';'
  printf '%s\n' "$v"
}

write_param() {
  if [ "$dry" = 1 ]; then say "would write '$1' to $PARAM"; else printf '%s' "$1" > "$PARAM"; say "Set the running driver's option to '$1'."; fi
}

# Detects the E2x2 afresh by withdrawing its USB authorization for two seconds.
redetect() {
  dev=$(e2x2_dev)
  if [ -z "$dev" ]; then say "The E2x2 is not connected; the setting applies when it is plugged in."; return 0; fi
  busy=$(e2x2_open_streams)
  if [ -n "$busy" ] && [ "$force" = 0 ]; then
    say "An E2x2 stream is open, so the E2x2 is not detected afresh now; stop the program and plug it in again"
    say "(or give --force):"
    say "$busy"
    return 0
  fi
  if [ "$dry" = 1 ]; then say "would detect the E2x2 afresh: 0 then 1 into $dev/authorized"; return 0; fi
  printf 0 > "$dev/authorized"
  sleep 2
  printf 1 > "$dev/authorized"
  sleep 2
  say "The E2x2 ($dev) was detected afresh."
}

# Runs the script again through sudo unless it is root already or only prints (--dry-run).
need_root() {
  [ "$dry" = 1 ] && return 0
  [ "$(id -u)" = 0 ] && return 0
  command -v sudo > /dev/null 2>&1 || die "this needs root, and sudo is not installed"
  exec sudo -- /bin/sh "$0" "$@"
}

status() {
  say "Kernel $(uname -r): $formdesc."
  if [ -r "$PARAM" ]; then
    say "Running driver, quirk_flags first entry: $(param_first)"
    if [ "$form" = numeric ] && [ -r /sys/module/snd_usb_audio/parameters/vid ]; then
      say "Running driver, vid/pid first entries: $(cut -d, -f1 /sys/module/snd_usb_audio/parameters/vid)/$(cut -d, -f1 /sys/module/snd_usb_audio/parameters/pid)"
    fi
    if param_rest_set; then say "Running driver, later entries: $(cut -d, -f2- "$PARAM")"; fi
  else
    say "The driver snd-usb-audio is not loaded."
  fi
  first=$(param_first)
  case "$form:$first" in
    text:*"$ENTRY"*) say "Now: set in the running driver (it applies to the E2x2 when the E2x2 is detected)." ;;
    numeric:0x8010|numeric:32784) say "Now: set in the running driver, for the card slot that vid and pid reserve." ;;
    *) say "Now: not set in the running driver." ;;
  esac
  if [ -r "$CONF" ]; then
    say "At the next start: $CONF says '$(grep -v '^[[:space:]]*#' "$CONF" | grep . | head -n 1)'."
  else
    say "At the next start: not set ($CONF does not exist)."
  fi
  other=$(foreign_options)
  if [ -n "$other" ]; then say "Other modprobe lines give the same options (the last one read wins):"; say "$other"; fi
  dev=$(e2x2_dev)
  if [ -n "$dev" ]; then
    say "E2x2: connected at $dev, ALSA card $(e2x2_card)."
    busy=$(e2x2_open_streams)
    if [ -n "$busy" ]; then say "Open streams:"; say "$busy"; fi
  else
    say "E2x2: not connected."
  fi
  if [ "$form" = text ]; then
    say "Whether the driver applied the flag to the E2x2 shows in its debug messages: 'sudo sh $0 verify'."
  fi
}

enable() {
  other=$(foreign_options)
  if [ -n "$other" ] && [ "$force" = 0 ]; then
    say "Other modprobe lines give the same options and would compete with this one (the last one read wins):"
    say "$other"
    die "merge them by hand into $CONF, or give --force to write $CONF anyway"
  fi
  if [ "$dry" = 1 ]; then
    say "would write '$line' to $CONF"
  else
    printf '# Written by frontend/tools/e2x2-playback-first.sh: start the Topping E2x2'"'"'s playback with its capture.\n%s\n' \
      "$line" > "$CONF"
    say "Wrote $CONF: $line"
  fi
  if [ "$now" = 0 ]; then
    say "It applies from the next start; 'sudo sh $0 enable --now' also applies it now (6.18 and newer)."
    return 0
  fi
  if [ "$form" != text ]; then
    say "Kernel $(uname -r) reads the option only when the driver is loaded: restart the computer (sudo reboot)."
    return 0
  fi
  [ -r "$PARAM" ] || die "snd-usb-audio is not loaded; the file applies when it is"
  if param_rest_set && [ "$force" = 0 ]; then
    die "the running option has entries beyond the first ($(cut -d, -f2- "$PARAM")); give --force to replace them"
  fi
  cur=$(param_first)
  if new=$(with_entry "$cur"); then
    :
  elif [ "$force" = 1 ]; then
    new=$ENTRY
  else
    die "the running option holds '$cur', which this script did not write; give --force to replace it"
  fi
  if [ "$new" = "$cur" ]; then
    say "The running driver already has the flag; 'sudo sh $0 verify' shows whether the E2x2 got it when last detected."
    return 0
  fi
  write_param "$new"
  redetect
}

disable() {
  if [ -e "$CONF" ]; then
    if [ "$dry" = 1 ]; then say "would remove $CONF"; else rm -f "$CONF"; say "Removed $CONF."; fi
  else
    say "$CONF does not exist."
  fi
  if [ "$now" = 0 ]; then
    say "The running driver keeps the flag until the next start; 'sudo sh $0 disable --now' clears it now (6.18 and newer)."
    return 0
  fi
  if [ "$form" != text ] || [ ! -r "$PARAM" ]; then
    say "Restart the computer (sudo reboot) to load the driver without the option."
    return 0
  fi
  cur=$(param_first)
  case "$cur" in
    *"$ENTRY"*) ;;
    *) say "The running driver does not have the flag."; return 0 ;;
  esac
  new=$(without_entry "$cur")
  case "$new" in
    *"$ENTRY"*) die "the running option holds '$cur', which combines the flag with others; write it by hand" ;;
  esac
  write_param "$new"
  redetect
}

verify() {
  if [ "$dry" = 1 ]; then say "would switch on snd_usb_audio's debug messages, detect the E2x2 afresh and read the log"; return 0; fi
  [ -n "$(e2x2_dev)" ] || die "the E2x2 is not connected"
  [ -w "$DDEBUG" ] || die "the driver's debug messages cannot be switched on ($DDEBUG is missing; is debugfs mounted?)"
  busy=$(e2x2_open_streams)
  if [ -n "$busy" ] && [ "$force" = 0 ]; then die "an E2x2 stream is open; stop the program first (or give --force)"; fi
  before=$(dmesg | wc -l)
  printf 'module snd_usb_audio +p' > "$DDEBUG"
  trap 'printf "module snd_usb_audio -p" > "$DDEBUG"' EXIT
  redetect
  found=$(dmesg | tail -n +"$((before + 1))" | grep -E "apply quirk flag .*for device $VIDPID" || true)
  printf 'module snd_usb_audio -p' > "$DDEBUG"
  trap - EXIT
  if [ -n "$found" ]; then say "$found"; fi
  if printf '%s\n' "$found" | grep -q 'From module param apply quirk flag playback_first'; then
    say "Verified: the driver applied playback_first to the E2x2 from the option."
  else
    say "Not applied: the driver's log shows no 'From module param apply quirk flag playback_first' for $VIDPID."
    exit 1
  fi
}

case "$cmd" in
  status) status ;;
  enable)
    [ "$form" != none ] || die "kernel $(uname -r) has no quirk_flags option for snd-usb-audio (5.15 or newer needed)"
    need_root "$@"; enable ;;
  disable) need_root "$@"; disable ;;
  verify)
    [ "$form" = text ] || die "verify needs kernel 6.18 or newer; on $(uname -r) see engine/README.md, step 7, 'Checking it'"
    need_root "$@"; verify ;;
esac
