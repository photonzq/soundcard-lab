r"""engine/README.md: the setup of a Linux machine made generic, at the user's request, with the concrete commands for
Ubuntu and Debian, Fedora, Arch and openSUSE: the packages, real-time priority through the audio group, and an
optional build drive named by placeholders. Replaces the section between its heading and the next one.
Run from the repository root: python edit_readme_linux_setup.py ."""
import sys
from pathlib import Path

p = Path(sys.argv[1]) / "engine" / "README.md"
t = p.read_text(encoding="utf-8")

NEW = r"""## Setting up a Linux machine

The engine and the gateway build on Linux with a C++17 compiler (gcc or Clang), CMake and Ninja (framework_plan.md,
Section 37). A machine needs three things: the build tools and libraries, the right to give the audio threads
real-time priority, and room for the build folders. The commands below are for the mainstream distributions; others
name the packages alike.

### 1. The build tools and libraries

The programs need a compiler, CMake, Ninja, git and pkg-config, and the development files of ALSA (the audio layer),
D-Bus (the optional real-time service) and HDF5 (the gateway's HDF5 export).

Ubuntu and Debian:

```bash
sudo apt update
sudo apt install -y build-essential cmake ninja-build git pkg-config libasound2-dev libdbus-1-dev libhdf5-dev
```

Fedora (and RHEL, Rocky or Alma with the CodeReady Builder or CRB repository enabled):

```bash
sudo dnf install -y gcc-c++ cmake ninja-build git pkgconf-pkg-config alsa-lib-devel dbus-devel hdf5-devel
```

Arch Linux and Manjaro:

```bash
sudo pacman -S --needed base-devel cmake ninja git pkgconf alsa-lib dbus hdf5
```

openSUSE:

```bash
sudo zypper install -y gcc-c++ cmake ninja git pkg-config alsa-devel dbus-1-devel hdf5-devel
```

Check that pkg-config finds the libraries; it prints one version for each:

```bash
pkg-config --modversion alsa dbus-1 hdf5
```

### 2. Real-time priority for the audio threads

The capture and render threads ask for real-time priority (`SCHED_FIFO`), which Linux gives only to users who are
allowed it. The same two steps work on every distribution above, since all of them have an `audio` group and apply
`/etc/security/limits.d` at login. Add yourself to the group, then let the group raise threads to priority 95 and lock
memory:

```bash
sudo usermod -aG audio "$USER"
```

```bash
printf '@audio - rtprio 95\n@audio - memlock unlimited\n' | sudo tee /etc/security/limits.d/95-audio-rt.conf
```

Both apply from the next login, and a new SSH session counts as one. Check it there: `ulimit -r` prints 95, and
`id -nG` lists `audio`. Without it the engine runs its threads at normal priority and says so at start.

### 3. Room for the build folders (optional)

The presets build into `~/soundcard-engine-build` and `~/soundcard-gateway-build`. On a machine whose system drive is
small, make these links to folders on a larger drive. A USB drive formatted as btrfs with compression holds build trees
in about half the space, and its checksums catch the silent errors cheap flash can make. Install the btrfs tools
(`btrfs-progs`, the same name on every distribution above, for example `sudo apt install -y btrfs-progs`), then find
the drive. In the commands below, `/dev/sdX` stands for the drive and `/dev/sdX1` for its partition, as `lsblk` shows
them. Formatting erases the drive, so make sure the name is the drive you mean:

```bash
lsblk -o NAME,SIZE,MODEL,MOUNTPOINTS
```

```bash
udisksctl unmount -b /dev/sdX1
```

```bash
sudo mkfs.btrfs -f -L artifacts /dev/sdX1
```

Mount it at a fixed place on every start, by its UUID so that a changed device name does not matter. `nofail` lets the
machine start without the drive:

```bash
sudo mkdir -p /mnt/artifacts
```

```bash
echo "UUID=$(sudo blkid -s UUID -o value /dev/sdX1) /mnt/artifacts btrfs noatime,compress=zstd:1,nofail,x-systemd.device-timeout=10s 0 0" | sudo tee -a /etc/fstab
```

```bash
sudo systemctl daemon-reload && sudo mount /mnt/artifacts && sudo chown "$USER": /mnt/artifacts
```

Then point the build folders there:

```bash
mkdir -p /mnt/artifacts/scm/engine-build /mnt/artifacts/scm/gateway-build
ln -s /mnt/artifacts/scm/engine-build ~/soundcard-engine-build
ln -s /mnt/artifacts/scm/gateway-build ~/soundcard-gateway-build
```

To unplug the drive for a while, run `sudo umount /mnt/artifacts` first; the line in `/etc/fstab` can stay. To give the
drive up for good, unmount it, delete its line (`sudo sed -i.bak '\|/mnt/artifacts|d' /etc/fstab`, which keeps the old
file as `/etc/fstab.bak`) and run `sudo systemctl daemon-reload`. For ext4 instead of btrfs, use `mkfs.ext4` and the
options `ext4 noatime,nofail 0 2`.

"""

start = t.index("## Setting up a Linux machine\n")
end = t.index("## Building and checking on Linux\n")
if t.count("## Setting up a Linux machine\n") != 1 or end < start:
    raise SystemExit("section bounds not found once; nothing written")
p.write_text(t[:start] + NEW + t[end:], encoding="utf-8", newline="\n")
print("setup section rewritten")
