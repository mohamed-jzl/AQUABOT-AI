"""Analyses complementaires V3 (repondent aux remarques du jury sur la generalisation et l'equite de la comparaison).
Depuis la racine : python sim/analysis_extra.py   -> results/analysis_extra.json + figures/fig_*.png
 A. Station fixe : sensibilite a l'emplacement (45 positions), hybride bateau+station, taille de la zone.
 B. Detection sans seuil unique : AUC / PR-AUC / rappel a 1 % de fausses alertes, pour deux types d'anomalies.
Toutes les donnees sont simulees (graines fixes, memes scenarios que experiments.py)."""
import json, math
from pathlib import Path
import numpy as np
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from sklearn.ensemble import IsolationForest
from sklearn.metrics import roc_auc_score, average_precision_score, precision_recall_fscore_support
import core
from core import Simulation, Sensor, threshold
plt.rcParams.update({'font.size': 13, 'axes.spines.top': False, 'axes.spines.right': False})
OUT, FIG = Path('results'), Path('figures'); OUT.mkdir(exist_ok=True); FIG.mkdir(exist_ok=True)
TEAL, AMB, NAVY = '#087f8c', '#dc8d32', '#0b2a3c'

def wilson(k, n, z=1.96):
    p = k / n; d = 1 + z * z / n; c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return [round(c - h, 3), round(c + h, 3)]

def water_s(x, y, t, center=(40., 25.), kind='local', sigma=6.):
    """Meme champ synthetique que core.water, avec le rayon sigma de la zone en parametre."""
    g = np.exp(-((np.asarray(x) - center[0]) ** 2 + (np.asarray(y) - center[1]) ** 2) / (2 * sigma ** 2))
    growth = np.clip((np.asarray(t) - 60) / 120, 0, 1)
    if kind == 'normal': growth = growth * 0.
    if kind == 'global': g = np.ones_like(g)
    do = 7. + .15 * np.sin(np.asarray(t) / 300) - 4 * growth * g
    ph = 7.5 + .15 * np.sin(np.asarray(x) / 12) + .5 * growth * g
    temp = 24. + .8 * np.asarray(y) / 40 + .5 * growth * g
    turb = 12. + np.asarray(x) / 60 + 9 * growth * g
    return np.stack(np.broadcast_arrays(do, ph, temp, turb), axis=-1)

def centers(seed):
    rng = np.random.default_rng(500 + seed); return (rng.uniform(10, 50), rng.uniform(8, 32))

def detect(t, z, center, sigma):
    """Alerte DO < 5 mg/L apres l'apparition reelle de la zone (meme regle que experiments.py)."""
    ok = np.isfinite(z).all(axis=1) & (z[:, 0] < 5)
    dc = water_s(center[0], center[1], t, center, 'local', sigma)[:, 0]
    on = float(t[np.argmax(dc < 5)]) if (dc < 5).any() else None
    after = t[ok & (t >= on)] if on is not None else np.array([])
    return (int(len(after) > 0), float(after[0] - on) if len(after) else None)

def fixed_readings(t, pos, center, seed, sigma):
    sensor = Sensor(np.random.default_rng(1000 + seed))
    truth = water_s(pos[0], pos[1], t, center, 'local', sigma)
    return np.array([sensor.read(row) for row in truth])

_orig = core.water
def run_boat(seed, sigma):
    core.water = lambda x, y, t, center=(40., 25.), kind='local': water_s(x, y, t, center, kind, sigma)
    c = centers(seed); d = Simulation(seed=seed, center=c, kind='local').run()
    core.water = _orig
    return c, d

# ---------------------------------------------------------------- A. station fixe
S = {}; SEEDS = range(20); STATION = (30., 20.)
boat_cache = {s: run_boat(s, 6.) for s in SEEDS}
xs, ys = np.linspace(10, 50, 9), np.linspace(8, 32, 5)
grid = np.zeros((len(ys), len(xs)))
for iy, y in enumerate(ys):
    for ix, x in enumerate(xs):
        grid[iy, ix] = np.mean([detect(boat_cache[s][1][:, 0], fixed_readings(boat_cache[s][1][:, 0], (x, y), boat_cache[s][0], s, 6.), boat_cache[s][0], 6.)[0] for s in SEEDS])
mob = [detect(boat_cache[s][1][:, 0], boat_cache[s][1][:, 3:7], boat_cache[s][0], 6.) for s in SEEDS]
fix = [detect(boat_cache[s][1][:, 0], fixed_readings(boat_cache[s][1][:, 0], STATION, boat_cache[s][0], s, 6.), boat_cache[s][0], 6.) for s in SEEDS]
hyb = [int(a[0] or b[0]) for a, b in zip(mob, fix)]
km, kf, kh = sum(m[0] for m in mob), sum(f[0] for f in fix), sum(hyb)
r = 6. * math.sqrt(2 * math.log(2))
S['station_sweep'] = dict(positions=int(grid.size), min=float(grid.min()), mean=float(grid.mean()), max=float(grid.max()),
    best_position=[float(xs[np.unravel_index(grid.argmax(), grid.shape)[1]]), float(ys[np.unravel_index(grid.argmax(), grid.shape)[0]])],
    rate_at_poster_position=float(grid[2, 4]), theory_radius_m=round(r, 2), theory_area_fraction=round(math.pi * r * r / (40 * 24), 3))
S['boat_vs_station'] = dict(boat=km, boat_ci95=wilson(km, 20), station=kf, station_ci95=wilson(kf, 20), hybrid=kh, hybrid_ci95=wilson(kh, 20),
    delay_mean_boat_s=round(float(np.mean([m[1] for m in mob if m[1] is not None])), 1),
    delay_mean_station_s=round(float(np.mean([f[1] for f in fix if f[1] is not None])), 1))
fig, ax = plt.subplots(figsize=(7, 3.8))
im = ax.imshow(grid * 100, origin='lower', extent=[8, 52, 5, 35], cmap='YlOrBr', vmin=0, vmax=40, aspect='auto')
ax.plot(*STATION, 's', color=NAVY, ms=8); ax.annotate('emplacement du poster', STATION, (31, 29), color=NAVY, fontsize=11, arrowprops=dict(arrowstyle='-', color=NAVY))
ax.set(xlabel='x de la station fixe (m)', ylabel='y (m)', title='Station fixe : % de zones détectées selon son emplacement')
fig.colorbar(im, label='% détecté (échelle 0–40 % ; bateau : 85 %)'); fig.tight_layout(); fig.savefig(FIG / 'fig_balayage_station.png', dpi=200); plt.close(fig)

S['sigma_sweep'] = {}
for sg in [3., 4.5, 6., 9.]:
    bm = bf = bh = 0
    for s in SEEDS:
        c, d = boat_cache[s] if sg == 6. else run_boat(s, sg)
        m = detect(d[:, 0], d[:, 3:7], c, sg)[0]
        f = detect(d[:, 0], fixed_readings(d[:, 0], STATION, c, s, sg), c, sg)[0]
        bm += m; bf += f; bh += int(m or f)
    S['sigma_sweep'][str(sg)] = dict(rayon_DO5_m=round(sg * math.sqrt(2 * math.log(2)), 1), bateau=bm, station=bf, hybride=bh,
                                     bateau_ci95=wilson(bm, 20), station_ci95=wilson(bf, 20))
fig, ax = plt.subplots(figsize=(6.4, 3.8)); lab = list(S['sigma_sweep']); w = .27
for k, (key, col, name) in enumerate([('bateau', TEAL, 'Bateau'), ('station', AMB, 'Station fixe'), ('hybride', NAVY, 'Hybride')]):
    ax.bar(np.arange(4) + (k - 1) * w, [S['sigma_sweep'][l][key] / 20 * 100 for l in lab], w, color=col, label=name)
ax.set_xticks(range(4)); ax.set_xticklabels(['%.1f m' % S['sigma_sweep'][l]['rayon_DO5_m'] for l in lab])
ax.set(xlabel='Rayon de la zone sous 5 mg/L', ylabel='% de zones détectées', ylim=(0, 128), title='Bateau, station fixe, hybride'); ax.legend(frameon=False, ncol=3, loc='upper center')
fig.tight_layout(); fig.savefig(FIG / 'fig_taille_zone.png', dpi=200); plt.close(fig)

# ---------------------------------------------------------------- B. detection sans seuil unique
def sample(seeds, kind):
    xx, yy = [], []
    for seed in seeds:
        rng = np.random.default_rng(seed); n = 400
        x, y, t = rng.uniform(3, 57, n), rng.uniform(3, 37, n), rng.uniform(0, 600, n)
        c = (rng.uniform(10, 50), rng.uniform(8, 32))
        base = water_s(x, y, t, c, 'normal'); z = base.copy()
        g = np.exp(-((x - c[0]) ** 2 + (y - c[1]) ** 2) / 72); growth = np.clip((t - 60) / 120, 0, 1)
        if kind == 'A':     # appauvrissement en oxygene (celui de experiments.py)
            z = water_s(x, y, t, c, 'local'); lab = base[:, 0] - z[:, 0] >= 1.5
        elif kind == 'B':   # evenement multi-parametres, oxygene inchange : pH +0,8, T +2 C, turbidite +20
            z[:, 1] += .8 * growth * g; z[:, 2] += 2. * growth * g; z[:, 3] += 20. * growth * g; lab = growth * g >= .375
        else:
            lab = np.zeros(n, bool)
        z = z + rng.normal(size=z.shape) * core.SIGMA
        xx.append(z); yy.append(lab)
    return np.vstack(xx), np.hstack(yy)

train, _ = sample(range(0, 10), 'normal'); valid, _ = sample(range(100, 105), 'normal')
mu, sd = train.mean(0), train.std(0)
iforest = IsolationForest(n_estimators=100, random_state=7, contamination='auto').fit(train)
scores = {'DO seul': lambda z: -z[:, 0],
          'z-score multi-paramètres': lambda z: np.max(np.abs((z - mu) / sd), axis=1),
          'Isolation Forest': lambda z: -iforest.score_samples(z)}
XA, yA = sample(range(200, 210), 'A'); XB, yB = sample(range(300, 310), 'B')
sets = {"A : manque d'oxygène": (XA, yA), 'B : pH + T° + turbidité, DO normal': (XB, yB), 'A + B mélangés': (np.vstack([XA, XB]), np.hstack([yA, yB]))}
S['detection'] = {}
for sname, (X, y) in sets.items():
    row = {'prevalence': round(float(y.mean()), 3)}
    for dname, f in scores.items():
        s_test, s_val = f(X), f(valid); cut = np.quantile(s_val, .99)      # coupure fixee sur donnees normales, a 1 % de fausses alertes
        p = s_test > cut; pr, rc, f1, _ = precision_recall_fscore_support(y, p, average='binary', zero_division=0)
        row[dname] = dict(auc=round(float(roc_auc_score(y, s_test)), 3), pr_auc=round(float(average_precision_score(y, s_test)), 3),
                          rappel_a_1pct_fausses_alertes=round(float(rc), 3), precision=round(float(pr), 3), f1=round(float(f1), 3))
    pr, rc, f1, _ = precision_recall_fscore_support(y, threshold(X), average='binary', zero_division=0)
    row['Règle de seuils (point fixe)'] = dict(rappel=round(float(rc), 3), precision=round(float(pr), 3), f1=round(float(f1), 3))
    S['detection'][sname] = row
fig, ax = plt.subplots(figsize=(7.6, 4.0)); names = list(scores); w = .26
for k, (dn, col) in enumerate(zip(names, [AMB, TEAL, NAVY])):
    v = [S['detection'][s][dn]['auc'] for s in sets]; ax.bar(np.arange(3) + (k - 1) * w, v, w, color=col, label=dn)
    for i, a in enumerate(v): ax.text(i + (k - 1) * w, a + .01, '%.2f' % a, ha='center', fontsize=11)
ax.set_xticks(range(3)); ax.set_xticklabels([s.replace(' : ', '\n') for s in sets], fontsize=11); ax.set(ylim=(.4, 1.22), ylabel='AUC (sans seuil)', title='Qualité de détection sans seuil (AUC)')
ax.legend(frameon=False, ncol=3, loc='upper center'); fig.tight_layout(); fig.savefig(FIG / 'fig_detection_sans_seuil.png', dpi=200); plt.close(fig)
(OUT / 'analysis_extra.json').write_text(json.dumps(S, indent=2, ensure_ascii=False))
print(json.dumps({k: S[k] for k in ['station_sweep', 'boat_vs_station']}, ensure_ascii=False))
