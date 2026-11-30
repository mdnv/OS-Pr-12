#!/usr/bin/env bash
set -euo pipefail
if [[ $# != 3 || ( $1 != backup && $1 != restore ) ]]; then
  echo 'Использование: backup.sh backup|restore SOURCE DEST' >&2; exit 2
fi
mode=$1
src=$(realpath -e -- "$2")
dst=$(realpath -m -- "$3")
[[ -d "$src" ]] || { echo 'Источник должен быть каталогом' >&2; exit 1; }
# Не допускаем копирование каталога в себя или в его родителя.
if [[ $src == / || $dst == / || $src == "$dst" || $dst == "$src/"* || $src == "$dst/"* ]]; then
  echo 'Источник и назначение должны быть независимыми каталогами' >&2; exit 1
fi
mkdir -p -- "$dst"
log=${BACKUP_LOG:-"$dst.backup.log"}
log=$(realpath -m -- "$log")
if [[ $log == "$src" || $log == "$dst" || $log == "$src/"* || $log == "$dst/"* ]]; then
  echo 'Журнал должен быть вне копируемых каталогов' >&2; exit 1
fi
# Без --delete: файлы, исчезнувшие из источника, остаются в копии.
# -c сравнивает содержимое даже при одинаковом размере и времени.
printf '\n[%s] %s: %s -> %s\n' "$(date -Is)" "$mode" "$src" "$dst" | tee -a "$log"
if rsync -aHc --itemize-changes -- "$src/" "$dst/" 2>&1 | tee -a "$log"; then
  echo 'OK' | tee -a "$log"
else
  echo 'Ошибка rsync' | tee -a "$log" >&2; exit 1
fi
