#!/usr/bin/env python3
import argparse
import errno
import os
import stat
import time
from dataclasses import dataclass, field
from fuse import FUSE, FuseOSError, Operations, fuse_get_context


@dataclass
class File:
    mode: int
    uid: int
    gid: int
    data: bytearray = field(default_factory=bytearray)
    atime: float = field(default_factory=time.time)
    mtime: float = field(default_factory=time.time)
    ctime: float = field(default_factory=time.time)
    nlink: int = 1

    def attrs(self):
        return dict(st_mode=self.mode, st_uid=self.uid, st_gid=self.gid,
                    st_size=len(self.data), st_nlink=self.nlink,
                    st_atime=self.atime, st_mtime=self.mtime, st_ctime=self.ctime)


class MemoryFS(Operations):
    """Плоская файловая система в RAM; .stats показывает число обращений."""
    def __init__(self):
        self.root = File(stat.S_IFDIR | 0o755, os.getuid(), os.getgid(), nlink=2)
        self.files = {}
        self.handles = {}
        self.next_handle = 0
        self.reads = self.writes = 0

    def _file(self, path, fh=None):
        if fh is not None and fh in self.handles:
            return self.handles[fh]
        if path not in self.files:
            raise FuseOSError(errno.ENOENT)
        return self.files[path]

    def _handle(self, node):
        self.next_handle += 1
        self.handles[self.next_handle] = node
        return self.next_handle

    def _stats(self):
        # Фиксированная ширина счётчиков сохраняет размер виртуального файла.
        return f'read: {self.reads:020d}\nwrite: {self.writes:020d}\n'.encode()

    def getattr(self, path, fh=None):
        if path == '/':
            return self.root.attrs()
        if path == '/.stats':
            attrs = File(stat.S_IFREG | 0o444, self.root.uid, self.root.gid).attrs()
            attrs['st_size'] = len(self._stats())
            return attrs
        return self._file(path, fh).attrs()

    def readdir(self, path, fh):
        if path != '/':
            raise FuseOSError(errno.ENOTDIR)
        return ['.', '..', '.stats'] + sorted(p[1:] for p in self.files)

    def create(self, path, mode, fi=None):
        if path in self.files or path in ('/', '/.stats'):
            raise FuseOSError(errno.EEXIST)
        if path.count('/') != 1:
            raise FuseOSError(errno.ENOENT)
        uid, gid, _ = fuse_get_context()
        node = File(stat.S_IFREG | (mode & 0o777), uid, gid)
        self.files[path] = node
        self.root.mtime = self.root.ctime = time.time()
        return self._handle(node)

    def open(self, path, flags):
        if path == '/.stats':
            if flags & os.O_ACCMODE != os.O_RDONLY:
                raise FuseOSError(errno.EACCES)
            return 0
        if path == '/':
            raise FuseOSError(errno.EISDIR)
        return self._handle(self._file(path))

    def read(self, path, size, offset, fh):
        if path == '/.stats':
            return self._stats()[offset:offset+size]
        node = self._file(path, fh)
        self.reads += 1
        node.atime = time.time()
        return bytes(node.data[offset:offset+size])

    def write(self, path, data, offset, fh):
        if path == '/.stats':
            raise FuseOSError(errno.EACCES)
        node = self._file(path, fh)
        end = offset + len(data)
        if end > len(node.data):
            node.data.extend(b'\0' * (end-len(node.data)))
        node.data[offset:end] = data
        node.mtime = node.ctime = time.time()
        self.writes += 1
        return len(data)

    def truncate(self, path, length, fh=None):
        if path == '/.stats':
            raise FuseOSError(errno.EACCES)
        node = self._file(path, fh)
        if length < len(node.data):
            del node.data[length:]
        else:
            node.data.extend(b'\0' * (length-len(node.data)))
        node.mtime = node.ctime = time.time()
        return 0

    def unlink(self, path):
        if path == '/.stats':
            raise FuseOSError(errno.EPERM)
        node = self._file(path)
        node.nlink = 0
        node.ctime = time.time()
        del self.files[path]
        self.root.mtime = self.root.ctime = time.time()
        return 0

    def chmod(self, path, mode):
        node = self.root if path == '/' else self._file(path)
        node.mode = stat.S_IFMT(node.mode) | (mode & 0o777)
        node.ctime = time.time()
        return 0

    def utimens(self, path, times=None):
        node = self.root if path == '/' else self._file(path)
        node.atime, node.mtime = times or (time.time(), time.time())
        node.ctime = time.time()
        return 0

    def release(self, path, fh):
        self.handles.pop(fh, None)
        return 0

    def flush(self, path, fh):
        return 0

    def fsync(self, path, datasync, fh):
        return 0

    def destroy(self, path):
        self.handles.clear()
        self.files.clear()


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('mountpoint')
    args = parser.parse_args()
    FUSE(MemoryFS(), args.mountpoint, foreground=True, nothreads=True,
         default_permissions=True, direct_io=True)
