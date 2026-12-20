"""Gurultu filtreleme: aci basina kayan ortalama."""
from collections import deque


class Smoother:
    """Her aci icin son N degerin kayan ortalamasi.
    Filtre ACILARA uygulanir; puanlar ayriktir, ortalamalari anlamsizdir."""

    def __init__(self, n):
        self.n = max(1, int(n))
        self.bufs = {}

    def push(self, name, value):
        if value is None:
            self.bufs.pop(name, None)
            return None
        buf = self.bufs.setdefault(name, deque(maxlen=self.n))
        buf.append(value)
        return sum(buf) / len(buf)

    def reset(self):
        self.bufs.clear()
