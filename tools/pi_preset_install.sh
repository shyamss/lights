#!/bin/bash
# Install Armbian first-boot preset + SSH key onto the Pi's SD card root partition.
# usage: sudo bash pi_preset_install.sh /dev/sda1 PRESET_FILE PUBKEY_FILE
set -euo pipefail
DEV=$1 PRESET=$2 PUBKEY=$3

[ "$(lsblk -no LABEL "$DEV")" = "armbi_root" ] || { echo "refusing: $DEV is not labeled armbi_root"; exit 1; }
[ "$(cat /sys/block/$(lsblk -no PKNAME "$DEV")/removable)" = 1 ] || { echo "refusing: not removable"; exit 1; }

MNT=$(mktemp -d)
mount "$DEV" "$MNT"
trap 'umount "$MNT"; rmdir "$MNT"' EXIT

[ -f "$MNT/etc/armbian-release" ] || { echo "refusing: no /etc/armbian-release on $DEV"; exit 1; }
echo "existing /root/.not_logged_in_yet: $( [ -e "$MNT/root/.not_logged_in_yet" ] && echo present || echo MISSING)"

install -m 600 -o root -g root "$PRESET" "$MNT/root/.not_logged_in_yet"
install -d -m 700 -o root -g root "$MNT/root/.ssh"
install -m 600 -o root -g root "$PUBKEY" "$MNT/root/.ssh/authorized_keys"
sync
echo "OK: preset + root SSH key installed"
grep -c '^PRESET_' "$MNT/root/.not_logged_in_yet" | sed 's/^/preset lines: /'
