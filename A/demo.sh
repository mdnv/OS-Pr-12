#!/usr/bin/env bash
set -euo pipefail
# Запуск через sudo нужен только для проверки прав другим пользователем.
if (( EUID != 0 )); then
  echo 'Запуск: sudo bash A/demo.sh' >&2; exit 1
fi
owner=${SUDO_USER:-root}
other=nobody
work=$(mktemp -d /tmp/os-p12-a.XXXXXX)
chmod 755 "$work"
mkdir -p "$work"/{docs,links,data}
printf 'Linux filesystem\n' > "$work/docs/original.txt"
cd "$work"
echo '--- 1. Дерево и метаданные ---'
find . -print
ls -li docs

echo '--- 2. Ссылки ---'
ln docs/original.txt links/hard.txt
ln -s ../docs/original.txt links/symbolic.txt
ls -li docs links
rm docs/original.txt
ls -li docs links
cat links/hard.txt
if [[ -L links/symbolic.txt && ! -e links/symbolic.txt ]]; then
  echo 'Символическая ссылка не работает: исходный путь удалён.'
else
  echo 'Ошибка проверки ссылки' >&2; exit 1
fi

echo '--- 3. Права ---'
printf 'private text\n' > data/private.txt
chown "$owner:$(id -gn "$other")" data/private.txt
chmod u=w,g=r,o= data/private.txt
ls -li data/private.txt
chmod 240 data/private.txt
ls -li data/private.txt
runuser -u "$other" -- cat data/private.txt
if runuser -u "$other" -- test -w data/private.txt; then
  echo 'Ошибка: группе разрешена запись' >&2; exit 1
else
  echo 'Группа читает, но не пишет.'
fi
# Тот же непривилегированный UID, но без группы-владельца файла.
file_gid=$(stat -c %g data/private.txt)
foreign_gid=0
if [[ $file_gid == 0 ]]; then foreign_gid=1; fi
setpriv --reuid="$(id -u "$other")" --regid="$foreign_gid" --clear-groups -- sh -c 'test ! -r "$1" && test ! -w "$1"' sh "$work/data/private.txt"
echo 'Остальные не могут читать и писать.'
if [[ $owner != root && $owner != "$other" ]]; then
  runuser -u "$owner" -- sh -c 'test -w "$1" && test ! -r "$1"' sh "$work/data/private.txt"
  echo 'Владелец может писать, но не читать.'
fi

echo '--- 4. Поиск ---'
dd if=/dev/zero of=data/big.bin bs=1M count=2 status=none
find . -type f -size +1M -mtime -1 -print
printf 'Результаты сохранены в %s\n' "$work"
