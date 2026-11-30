#!/usr/bin/env bash
set -euo pipefail
if (( EUID != 0 )); then echo 'Запуск: sudo bash B/inodes.sh' >&2; exit 1; fi
work=$(mktemp -d /tmp/os-p12-inodes.XXXXXX)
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
mkfs.ext4 -q -F -N 128 -m 0 "$img"
mount -o loop "$img" "$mnt"
mkdir "$mnt/files"
echo 'До создания файлов:'
df -i "$mnt"; df -h "$mnt"
count=0
while (( count < 10000 )); do
  if touch "$mnt/files/file_$count"; then
    count=$((count+1))
  else
    break
  fi
done
echo "Создано пустых файлов: $count"
df -i "$mnt"; df -h "$mnt"
free_inodes=$(df --output=iavail "$mnt" | tail -n 1 | tr -d ' ')
free_blocks=$(df -k --output=avail "$mnt" | tail -n 1 | tr -d ' ')
if [[ $free_inodes == 0 && $free_blocks -gt 0 ]]; then
  echo 'Подтверждено: inode закончились, свободные блоки ещё есть.'
else
  echo 'Ожидаемый результат не получен' >&2; exit 1
fi
