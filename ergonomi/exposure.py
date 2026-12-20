"""Zaman tabanli maruziyet ve darbogaz istatistikleri.

Kare sayisi degil SURE toplanir: web kamerasinda FPS degiskendir.
"""
from .rula import BOTTLENECK_PARTS, PARTS


def video_time(pos_msec, frame_idx, fps, prev_t):
    """Video karesinin zamani (sn).

    Telefon videolari cogu zaman degisken kare hiziyla (VFR) kaydedilir; o zaman
    kare_no / fps yanlis sure verir. Once kapsayicinin zaman damgasi (pos_msec)
    kullanilir; yoksa veya geriye gidiyorsa kare_no / fps'e dusulur.
    """
    t = pos_msec / 1000.0 if pos_msec and pos_msec > 0 else None
    if t is None or (prev_t is not None and t <= prev_t):
        t = frame_idx / fps
        if prev_t is not None and t <= prev_t:
            t = prev_t + 1.0 / fps
    return t


class DtTracker:
    """Ardisik kareler arasindaki sureyi verir (ilk kare 0, ust sinirli)."""

    def __init__(self, max_dt):
        self.max_dt = max_dt
        self.prev = None

    def step(self, t):
        dt = 0.0 if self.prev is None else min(max(t - self.prev, 0.0), self.max_dt)
        self.prev = t
        return dt


def _weighted_percentile(samples, q):
    total = sum(dt for _, dt in samples)
    if total <= 0:
        return 0
    acc = 0.0
    for v, dt in sorted(samples):
        acc += dt
        if acc >= q * total - 1e-9:
            return v
    return samples[-1][0]


class Exposure:
    """Bir yontem (RULA veya REBA) icin sure agirlikli istatistikler."""

    def __init__(self, threshold):
        self.threshold = threshold
        self.total = 0.0
        self.high = 0.0
        self.samples = []        # (puan, sure)
        self.level_time = {}

    def add(self, dt, value, level):
        self.total += dt
        if value >= self.threshold:
            self.high += dt
        self.samples.append((value, dt))
        self.level_time[level] = self.level_time.get(level, 0.0) + dt

    @property
    def pct_high(self):
        return 100.0 * self.high / self.total if self.total > 0 else 0.0

    @property
    def mean(self):
        if self.total <= 0:
            return 0.0
        return sum(v * dt for v, dt in self.samples) / self.total

    @property
    def max(self):
        return max((v for v, _ in self.samples), default=0)

    def summary(self):
        tot = self.total
        return {
            "mean": round(self.mean, 2),
            "median": _weighted_percentile(self.samples, 0.5),
            "p90": _weighted_percentile(self.samples, 0.9),
            "max": self.max,
            "high_risk_threshold": self.threshold,
            "pct_time_high_risk": round(self.pct_high, 1),
            "level_distribution_pct": {
                str(k): round(100.0 * v / tot, 1) if tot > 0 else 0.0
                for k, v in sorted(self.level_time.items())},
        }


class PartStats:
    """Oturum geneli darbogaz: bolge basina notr duruşa gore ortalama puan fazlasi."""

    def __init__(self):
        self.total = 0.0
        self.sum_excess = {p: 0.0 for p in PARTS}
        self.time_elevated = {p: 0.0 for p in PARTS}

    def add(self, dt, excess):
        self.total += dt
        for p in PARTS:
            self.sum_excess[p] += excess[p] * dt
            if excess[p] > 0:
                self.time_elevated[p] += dt

    def mean_excess(self):
        if self.total <= 0:
            return {p: 0.0 for p in PARTS}
        return {p: self.sum_excess[p] / self.total for p in PARTS}

    def overall(self):
        me = self.mean_excess()
        best = max(BOTTLENECK_PARTS, key=lambda p: (me[p], -PARTS.index(p)))
        return best if me[best] > 0 else "none"

    def summary(self):
        me = self.mean_excess()
        tot = self.total
        return {
            "overall": self.overall(),
            "mean_excess": {p: round(me[p], 2) for p in PARTS},
            "pct_time_elevated": {
                p: round(100.0 * self.time_elevated[p] / tot, 1) if tot > 0 else 0.0
                for p in PARTS},
        }
