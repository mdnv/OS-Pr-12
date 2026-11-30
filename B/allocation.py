#!/usr/bin/env python3
"""Модель диска: один блок = одна ячейка списка."""


class Disk:
    def __init__(self, size=16, occupied=()):
        self.blocks = [None] * size
        for i in occupied:
            self.blocks[i] = 'occupied'

    def free(self):
        return [i for i, value in enumerate(self.blocks) if value is None]

    def contiguous(self, data):
        n = len(data)
        for start in range(len(self.blocks) - n + 1):
            if all(v is None for v in self.blocks[start:start+n]):
                self.blocks[start:start+n] = data
                return start
        raise ValueError('Нет непрерывного участка')

    def linked(self, data):
        slots = self.free()[:len(data)]
        if len(slots) != len(data):
            raise ValueError('Недостаточно блоков')
        for i, (slot, value) in enumerate(zip(slots, data)):
            self.blocks[slot] = (value, slots[i+1] if i+1 < len(slots) else None)
        return slots[0]

    def indexed(self, data):
        slots = self.free()[:len(data)+1]
        if len(slots) != len(data)+1:
            raise ValueError('Нет места для данных и индекса')
        index, *addresses = slots
        self.blocks[index] = addresses
        for slot, value in zip(addresses, data):
            self.blocks[slot] = value
        return index

    def read(self, method, start, offset):
        if method == 'contiguous':
            return self.blocks[start+offset], 1
        if method == 'indexed':
            return self.blocks[self.blocks[start][offset]], 2
        slot = start
        for _ in range(offset):
            slot = self.blocks[slot][1]
        return self.blocks[slot][0], offset+1


def demo(occupied):
    data = list('ABCDE')
    for method in ('contiguous', 'linked', 'indexed'):
        disk = Disk(16, occupied)
        try:
            start = getattr(disk, method)(data)
            value, reads = disk.read(method, start, 4)
            assert value == 'E'
            print(f'{method:10} | блоков занято: {16-len(disk.free())-len(occupied)} | чтений для E: {reads}')
            print(disk.blocks)
        except ValueError as exc:
            print(f'{method:10} | {exc}')


if __name__ == '__main__':
    print('Свободный диск:')
    demo([])
    print('\nФрагментированный диск:')
    demo([2, 5, 8, 11, 14])
