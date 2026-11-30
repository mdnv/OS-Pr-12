#!/usr/bin/env python3
import argparse
import hashlib
import os
from pathlib import Path
import stat
import tempfile


def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b''):
            h.update(chunk)
    return h.digest()


def same_content(a, b):
    with a.open('rb') as left, b.open('rb') as right:
        while True:
            x, y = left.read(1024 * 1024), right.read(1024 * 1024)
            if x != y:
                return False
            if not x:
                return True


def metadata(path, st):
    attrs = tuple((name, os.getxattr(path, name)) for name in sorted(os.listxattr(path)))
    return st.st_dev, stat.S_IMODE(st.st_mode), st.st_uid, st.st_gid, attrs


def dedup(root, apply=False):
    seen = {}
    removed = {}
    count = saved = 0
    for base, dirs, files in os.walk(root, followlinks=False):
        dirs.sort()
        for name in sorted(files):
            path = Path(base) / name
            try:
                st = path.lstat()
                if not stat.S_ISREG(st.st_mode):
                    continue
                key = (st.st_size, digest(path), metadata(path, st))
                candidates = seen.setdefault(key, [])
                original = next((p for p in candidates if same_content(p, path)), None)
                if original is None:
                    candidates.append(path)
                    continue
                if os.path.samefile(original, path):
                    continue
                print(f'{path} -> {original}')
                # Если есть другие ссылки на старый inode, его блоки не освободятся.
                inode = (st.st_dev, st.st_ino)
                remaining = st.st_nlink if apply else st.st_nlink - removed.get(inode, 0)
                freed = st.st_blocks * 512 if remaining == 1 else 0
                if apply:
                    with tempfile.TemporaryDirectory(prefix='.dedup-', dir=path.parent) as tmp:
                        link = Path(tmp) / 'link'
                        os.link(original, link)
                        os.replace(link, path)
                removed[inode] = removed.get(inode, 0) + 1
                count += 1
                saved += freed
            except OSError as exc:
                print(f'Пропуск {path}: {exc}')
    print(f'Дубликатов: {count}; оценка освобождаемых блоков: {saved} байт')
    return count, saved


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Поиск дубликатов по SHA-256')
    parser.add_argument('directory', type=Path)
    parser.add_argument('--apply', action='store_true', help='заменить дубликаты ссылками')
    args = parser.parse_args()
    if not args.directory.is_dir():
        parser.error('нужен существующий каталог')
    dedup(args.directory, args.apply)
