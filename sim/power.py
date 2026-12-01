"""AQUABOT V2 - chaine de puissance : panneau -> chargeur MPPT -> batterie 3S -> charges.
TOUS les parametres sont des HYPOTHESES de simulation (fiche type 20 W, Li-ion 3S 5 Ah).
Remplacer par les valeurs des fiches techniques reelles des composants achetes.
Unites SI : V, A, W, s, Wh. Aucune donnee mesuree sur materiel."""
import math
import numpy as np
from scipy.optimize import brentq

Q = 1.602176634e-19
KB = 1.380649e-23

# ------------------------------------------------------------------ panneau (diode unique)
class Panel:
    def __init__(self, ns=36, isc=1.25, voc=22.0, rsh=250.0, n=1.3, alpha_isc=0.0005,
                 eg=1.12, p_stc=20.0):
        self.ns, self.isc, self.voc, self.rsh, self.n = ns, isc, voc, rsh, n
        self.alpha, self.eg = alpha_isc, eg
        t0 = 298.15
        self.a0 = ns * n * KB * t0 / Q
        self.i0_ref = isc / (math.exp(voc / self.a0) - 1.0)
        # Rs calibree pour que Pmax(STC) = p_stc
        self.rs = 0.0
        self.rs = brentq(lambda rs: self._pmax_with_rs(rs) - p_stc, 0.0, 6.0)

    def _pmax_with_rs(self, rs):
        old = self.rs
        self.rs = rs
        p = self.mpp(1000.0, 25.0)[2]
        self.rs = old
        return p

    def params(self, g, tc):
        t = tc + 273.15
        iph = self.isc * (g / 1000.0) * (1 + self.alpha * (tc - 25.0))
        a = self.ns * self.n * KB * t / Q
        i0 = self.i0_ref * (t / 298.15) ** 3 * math.exp(Q * self.eg / (self.n * KB) * (1 / 298.15 - 1 / t))
        return iph, a, i0

    def current(self, v, g, tc):
        """Courant du panneau a la tension v (resolution de l'equation implicite)."""
        if g <= 1e-6:
            return 0.0
        iph, a, i0 = self.params(g, tc)
        f = lambda i: i - iph + i0 * (math.exp(min((v + i * self.rs) / a, 700)) - 1) + (v + i * self.rs) / self.rsh
        lo = -1.0
        while f(lo) > 0 and lo > -1e4:
            lo *= 4.0
        return brentq(f, lo, iph + 1.0, xtol=1e-10)

    def voc_at(self, g, tc):
        if g <= 1e-6:
            return 0.0
        return brentq(lambda v: self.current(v, g, tc), 0.0, self.voc * 1.15)

    def mpp(self, g, tc):
        """Point de puissance maximale (vrai) par balayage fin + raffinement."""
        if g <= 1e-6:
            return 0.0, 0.0, 0.0
        vo = self.voc_at(g, tc)
        vs = np.linspace(0, vo, 120)
        ps = [v * self.current(v, g, tc) for v in vs]
        k = int(np.argmax(ps))
        lo, hi = vs[max(k - 1, 0)], vs[min(k + 1, len(vs) - 1)]
        for _ in range(40):  # section doree
            m1, m2 = lo + 0.382 * (hi - lo), lo + 0.618 * (hi - lo)
            if m1 * self.current(m1, g, tc) < m2 * self.current(m2, g, tc):
                lo = m1
            else:
                hi = m2
        v = 0.5 * (lo + hi)
        i = self.current(v, g, tc)
        return v, i, v * i

def perturb_observe(panel, g, tc, v0, steps=40, dv=0.15):
    """P&O : perturbe la tension, garde le sens si la puissance augmente, sinon l'inverse."""
    v, direction = v0, 1.0
    p_prev = v * panel.current(v, g, tc)
    for _ in range(steps):
        v += direction * dv
        p = v * panel.current(v, g, tc)
        if p < p_prev:
            direction = -direction
        p_prev = p
    return v, p_prev

# ------------------------------------------------------------------ batterie 3S (Li-ion)
SOC_PTS = np.array([0, 5, 10, 20, 30, 40, 50, 60, 70, 80, 90, 100]) / 100.0
OCV_CELL = np.array([3.00, 3.30, 3.45, 3.55, 3.62, 3.68, 3.74, 3.82, 3.92, 4.02, 4.12, 4.20])

class Battery:
    def __init__(self, cells=3, cap_ah=5.0, r_int=0.15, soc=1.0, v_cv=12.6, i_cc=2.5, v_min=9.0):
        self.cells, self.cap, self.r = cells, cap_ah, r_int
        self.soc, self.v_cv, self.i_cc, self.v_min = soc, v_cv, i_cc, v_min
        self.e_nom = cells * 3.7 * cap_ah  # 55,5 Wh pour 3S 5 Ah

    def ocv(self, soc=None):
        s = self.soc if soc is None else soc
        return self.cells * float(np.interp(s, SOC_PTS, OCV_CELL))

    def discharge_current(self, p_load):
        """Courant de decharge pour fournir p_load aux bornes : (OCV - R I) I = P."""
        v = self.ocv()
        disc = v * v - 4 * self.r * p_load
        if disc < 0:
            return None  # puissance impossible a fournir
        return (v - math.sqrt(disc)) / (2 * self.r)

    def charge_current(self, p_avail):
        """Courant de charge accepte : limite CC, puissance dispo, puis CV a v_cv."""
        v = self.ocv()
        i_pow = p_avail / max(v, 1e-6)
        i_cv = max((self.v_cv - v) / self.r, 0.0)
        return max(0.0, min(self.i_cc, i_pow, i_cv))

    def step(self, i_net, dt):
        """i_net > 0 : charge. Comptage de coulombs."""
        self.soc = min(1.0, max(0.0, self.soc + i_net * dt / (self.cap * 3600.0)))

# ------------------------------------------------------------------ charges
class Loads:
    def __init__(self, p5=22.0, p_esc_idle=0.3, p_logic_5v=1.3, eta_buck=0.88):
        self.p5, self.p_esc_idle = p5, p_esc_idle
        self.p_logic = p_logic_5v / eta_buck   # vu de la batterie
        self.eta_buck = eta_buck

    def motor(self, thrust):
        """Puissance electrique (ESC+moteur+helice) pour une poussee T (N) : P = P5 (|T|/5)^1.5."""
        return self.p5 * (abs(thrust) / 5.0) ** 1.5 + self.p_esc_idle

    def total(self, tl, tr):
        return self.motor(tl) + self.motor(tr) + self.p_logic

# ------------------------------------------------------------------ simulations
def mission_profile(seed=42):
    """Poussees G/D de la mission V1 (graine 42), de t=0 a la fin des 7 points."""
    from core import Simulation
    s = Simulation(seed=seed)
    s.run(600.0)
    nav = np.array(s.nav)
    end = np.where(nav[:, 6] == len(s.wps))[0][0]
    return nav[:end + 1, 0], nav[:end + 1, 9], nav[:end + 1, 10]

def run_missions(loads, soc0=1.0, soc_stop=0.20, battery_kwargs=None):
    """Repete la mission V1 jusqu'a SoC reserve (20 %) ou tension mini. Retourne l'historique."""
    t, tl, tr = mission_profile()
    dt = 0.1
    b = Battery(soc=soc0, **(battery_kwargs or {}))
    p_prof = np.array([loads.total(a, c) for a, c in zip(tl, tr)])
    hist, clock, laps = [], 0.0, 0
    while b.soc > soc_stop:
        for p in p_prof:
            i = b.discharge_current(p)
            if i is None or (b.ocv() - i * b.r) < b.v_min:
                return dict(t=np.array(hist), laps=laps, reason='tension mini', battery=b)
            b.step(-i, dt)
            clock += dt
            hist.append((clock, b.soc, p, b.ocv() - i * b.r))
            if b.soc <= soc_stop:
                break
        laps += 1
    return dict(t=np.array(hist), laps=laps, reason='SoC reserve', battery=b)

def irradiance(t_h, kind='clair', seed=0, gmax=650.0, t_sr=7.5, t_ss=17.75):
    """Irradiance synthetique sur plan horizontal (W/m2) - hypothese de scenario, pas une mesure."""
    base = np.where((t_h > t_sr) & (t_h < t_ss), gmax * np.sin(np.pi * (t_h - t_sr) / (t_ss - t_sr)), 0.0)
    if kind == 'clair':
        return base
    rng = np.random.default_rng(seed)
    n = len(t_h)
    noise = rng.normal(size=n)
    k = np.exp(-np.arange(-30, 31) ** 2 / (2 * 8.0 ** 2)); k /= k.sum()
    smooth = np.convolve(noise, k, mode='same')
    factor = np.clip(0.65 + 0.45 * smooth / smooth.std(), 0.2, 1.0)
    return base * factor

def day_simulation(panel, loads, kind='clair', missions=((8.5, 1.0), (13.0, 1.0)), soc0=0.5,
                   eta_chg=0.95, p_mission=None, dt=60.0, seed=1):
    """Journee complete (pas 60 s). Architecture : panneau -> MPPT (eta_chg) -> bus batterie -> charges.
    Bilan par pas : P_bus = P_chargeur_accepte - P_charges = V_borne * I_batt, V_borne = OCV + R*I.
    Grandeurs de bilan : chargeur accepte = charges + pertes R + variation d'energie chimique."""
    t_h = np.arange(0, 24, dt / 3600.0)
    g = irradiance(t_h, kind, seed)
    tamb = 14.0 - 6.0 * np.cos(2 * math.pi * (t_h - 5.0) / 24.0)   # decembre : 8 -> 20 C
    b = Battery(soc=soc0)
    v_op = 17.0
    out = dict(t=t_h, g=g, ppv=[], pacc=[], pload=[], soc=[], pcurt=[])
    e_pv = e_acc = e_load = e_loss = e_curt = e_chem = 0.0
    blackout_min = 0
    t_reserve = None
    for k, th in enumerate(t_h):
        tc = tamb[k] + 0.034 * g[k]
        if g[k] > 5:
            v_op, ppv = perturb_observe(panel, g[k], tc, v_op, steps=12)
            ppv = max(ppv, 0.0)
        else:
            ppv = 0.0
        p_ch = eta_chg * ppv
        in_mission = any(s <= th < s + d for s, d in missions)
        p_load = p_mission if in_mission else loads.p_logic
        ocv = b.ocv()
        # courant batterie si tout le chargeur est accepte : (OCV + R I) I = p_ch - p_load
        p_net = p_ch - p_load
        i = (-ocv + math.sqrt(max(ocv * ocv + 4 * b.r * p_net, 0.0))) / (2 * b.r)
        # limites de charge : CC puis CV (tension de fin de charge)
        i_max = max(min(b.i_cc, (b.v_cv - ocv) / b.r), 0.0)
        if i > i_max:
            i = i_max
        brownout = (p_net < 0 and (ocv * ocv + 4 * b.r * p_net) < 0) or b.soc <= 1e-6 and p_net < 0
        if brownout:
            blackout_min += 1
            p_load = 0.0
            i = max(min(i_max, p_ch / max(ocv, 1e-6)), 0.0)
        v_t = ocv + b.r * i
        p_acc = v_t * i + p_load                 # puissance reellement prise au chargeur
        p_acc = min(max(p_acc, 0.0), p_ch) if p_ch > 0 else 0.0
        i_new = i
        b.step(i_new, dt)
        if t_reserve is None and b.soc <= 0.20 and th > 0:
            t_reserve = float(th)
        e_pv += ppv * dt / 3600
        e_acc += p_acc * dt / 3600
        e_load += p_load * dt / 3600
        e_loss += (i * i * b.r) * dt / 3600
        e_curt += max(p_ch - p_acc, 0.0) * dt / 3600
        e_chem += ocv * i * dt / 3600
        out['ppv'].append(ppv); out['pacc'].append(p_acc); out['pload'].append(p_load)
        out['soc'].append(b.soc); out['pcurt'].append(max(p_ch - p_acc, 0.0))
    for k_ in ('ppv', 'pacc', 'pload', 'soc', 'pcurt'):
        out[k_] = np.array(out[k_])
    s_grid = np.linspace(min(soc0, b.soc), max(soc0, b.soc), 2001)
    e_ref = b.cells * b.cap * float(np.trapezoid(np.interp(s_grid, SOC_PTS, OCV_CELL), s_grid))
    e_ref *= 1.0 if b.soc >= soc0 else -1.0
    out['bilan_wh'] = dict(pv_mppt=e_pv, chargeur_accepte=e_acc, charges=e_load, pertes_r=e_loss,
                           ecretee=e_curt, energie_chimique=e_chem, energie_chimique_ref=e_ref,
                           soc_fin=float(b.soc), soc_debut=soc0, soc_min=float(out['soc'].min()),
                           coupure_minutes=blackout_min,
                           heure_reserve_20pct=t_reserve)
    return out

if __name__ == '__main__':
    pan = Panel()
    print('Rs calibree = %.3f ohm' % pan.rs)
