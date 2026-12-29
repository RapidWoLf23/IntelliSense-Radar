"""Simulated LD2410 data for testing without hardware. Everything produced here
is flagged simulated=True and labelled as such in the GUI."""
import time
import numpy as np
from model import Reading

# (phase, seconds)
SCRIPT = [("empty", 6), ("walk_in", 12), ("still", 20), ("walk_out", 8), ("empty", 6)]
TOTAL = sum(s for _, s in SCRIPT)


class Simulator:
    def __init__(self):
        self.t0 = time.time()
        self.rng = np.random.default_rng()

    def _phase(self, el):
        for name, dur in SCRIPT:
            if el < dur:
                return name, el, dur
            el -= dur
        return SCRIPT[-1][0], 0, 1

    def _gates(self, dist, energy):
        g = self.rng.integers(0, 4, 9).astype(float)
        if energy > 0:
            i = min(8, int(dist / 75))
            g[i] = energy
            if i > 0:
                g[i - 1] = max(g[i - 1], energy * 0.4)
            if i < 8:
                g[i + 1] = max(g[i + 1], energy * 0.4)
        return [int(np.clip(x, 0, 100)) for x in g]

    def read(self, now=None):
        now = time.time() if now is None else now
        name, pt, dur = self._phase((now - self.t0) % TOTAL)
        n = self.rng.normal
        moving = stationary = False
        md = sd = me = se = 0
        if name == "walk_in":
            moving = True
            md = int(400 - 250 * pt / dur + n(0, 6))
            me = int(np.clip(60 + 25 * np.sin(pt * 3) + n(0, 6), 5, 100))
            if pt > dur * 0.6:
                stationary, sd, se = True, 150, int(np.clip(25 + n(0, 4), 0, 100))
        elif name == "still":
            stationary = True
            sd = int(150 + n(0, 2))
            se = int(np.clip(45 + 8 * np.sin(pt * 0.7) + n(0, 3), 0, 100))
            if pt < 3 or self.rng.random() < 0.04:  # settling / small fidget
                moving, md, me = True, 150, int(np.clip(30 * (1 - pt / 3) + 8 + n(0, 3), 0, 100))
        elif name == "walk_out":
            moving = True
            md = int(150 + 300 * pt / dur + n(0, 6))
            me = int(np.clip(70 + 15 * np.sin(pt * 4) + n(0, 6), 5, 100))
        det = md if moving else sd
        gm = self._gates(md, me) if moving else self._gates(0, 0)
        gs = self._gates(sd, se) if stationary else self._gates(0, 0)
        return Reading(t=now, moving=moving, stationary=stationary, move_dist_cm=md,
                       move_energy=me, stat_dist_cm=sd, stat_energy=se,
                       detect_dist_cm=det, gate_move=gm, gate_stat=gs, simulated=True)
