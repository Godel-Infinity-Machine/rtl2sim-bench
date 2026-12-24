"""Existing fetch model. Calibrate its cycle-level behavior against the RTL."""


class Model:
    def __init__(self):
        self.pc = 0
        self.words = []

    def step(self, clear, addr, valid, word, fault, ready):
        # Busy reports registered occupancy. Track incoming data separately.
        pc = self.pc
        n = len(self.words)
        busy = int(n >= 2) + 2 * int(n >= 3)
        if valid:
            self.words.append((word, fault))
        available = n
        result = [pc, busy, 0, 0, 0, 0]
        if available:
            head, err = self.words[0]
            high = bool(pc & 2)
            first = (head >> (16 if high else 0)) & 0xFFFF
            short = not err and first & 3 != 3
            spans = high and not short
            if not spans or available >= 2:
                payload = first if short else head
                plus2 = 0
                if spans:
                    second, next_err = self.words[1]
                    payload = first | ((second & 0xFFFF) << 16)
                    plus2 = 0
                    err |= next_err
                result = [pc, busy, 1, 0 if err else payload, err, plus2]
                if ready:
                    self.pc = (pc + (2 if short else 4)) & 0xFFFFFFFF
                    if not short:
                        self.words.pop(0)
        if clear:
            self.pc = addr & 0xFFFFFFFE
            self.words.clear()
        return result
