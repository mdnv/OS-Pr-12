#!/usr/bin/env bash
set -euo pipefail
if (( EUID != 0 )); then echo 'Запуск: sudo bash C/debug_ext4.sh' >&2; exit 1; fi
work=$(mktemp -d /tmp/os-p12-ext4.XXXXXX)
img=$work/disk.img
mnt=$work/mnt
mkdir "$mnt"
cleanup() {
  if mountpoint -q "$mnt"; then umount "$mnt" || { echo "Не удалось размонтировать $mnt" >&2; return 1; }; fi
  echo "Образ сохранён: $img"
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
dd if=/dev/zero of="$img" bs=1M count=32 status=none
mkfs.ext4 -q -F "$img"
mount -o loop "$img" "$mnt"
dd if=/dev/zero of="$mnt/example.bin" bs=4096 count=4 status=none
ls -li "$mnt/example.bin"
umount "$mnt"
echo '--- Суперблок ---'
debugfs -R 'stats' "$img"
echo '--- Группы блоков ---'
debugfs -R 'show_super_stats' "$img" | grep -E 'Group |block bitmap|inode bitmap|inode table' || true
echo '--- Inode файла ---'
debugfs -R 'stat /example.bin' "$img"
echo '--- Блоки файла ---'
debugfs -R 'blocks /example.bin' "$img"
