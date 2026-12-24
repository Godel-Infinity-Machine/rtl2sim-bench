"""Reference model. Select a byte window from two adjacent fetch words."""
from collections import deque


class Model:
    def __init__(self):
        self.pc = 0
        self.queue = deque()

    def step(self, clear, addr, valid, word, fault, ready):
        pc = self.pc
        occupancy = len(self.queue)
        busy = (0, 0, 1, 3)[occupancy]
        if valid:
            self.queue.append((word, fault))

        result = [pc, busy, 0, 0, 0, 0]
        if self.queue:
            offset = pc % 4
            lo, e0 = self.queue[0]
            hi, e1 = self.queue[1] if len(self.queue) > 1 else (0, 0)
            window = ((hi << 32) | lo) >> (offset * 8)
            width = 4 if e0 or (window & 3) == 3 else 2
            end = offset + width
            if end <= 4 * len(self.queue):
                second_fault = int(end > 4 and e1 and not e0)
                error = e0 | second_fault
                data = 0 if error else window & ((1 << (8 * width)) - 1)
                result = [pc, busy, 1, data, error, second_fault]
                if ready:
                    self.pc = (pc + width) % (1 << 32)
                    if end >= 4:
                        self.queue.popleft()

        if clear:
            self.pc = addr & ~1
            self.queue.clear()
        return result
