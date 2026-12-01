"""Figures du poster V3 (cartes), regenerees depuis results/*.csv. Depuis la racine : python sim/make_poster_figures.py"""
from pathlib import Path
import numpy as np, pandas as pd
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from core import water, idw
plt.rcParams.update({'font.family': 'Inter', 'font.size': 15, 'axes.spines.top': False, 'axes.spines.right': False})
FIG = Path('figures'); FIG.mkdir(exist_ok=True)
m = pd.read_csv('results/measurements.csv'); n = pd.read_csv('results/navigation.csv')
xs, ys = np.meshgrid(np.linspace(0, 60, 121), np.linspace(0, 40, 81)); q = np.c_[xs.ravel(), ys.ravel()]
truth = water(xs, ys, 600)[..., 0]
sel = m[m.t >= 180]; est = idw(sel[['x', 'y']].values, sel['do'].values, q).reshape(xs.shape)
fig, ax = plt.subplots(1, 2, figsize=(11.5, 4.3), sharey=True)
for a, z, title in [(ax[0], truth, 'Réalité (champ simulé)'), (ax[1], np.ma.masked_invalid(est), 'Carte reconstruite par le bateau')]:
    cmap = plt.get_cmap('RdYlBu').copy(); cmap.set_bad('#eeeeee')
    im = a.imshow(z, origin='lower', extent=[0, 60, 0, 40], vmin=3, vmax=7.4, cmap=cmap, aspect='equal')
    a.contour(xs, ys, np.nan_to_num(z, nan=9), levels=[5], colors='white', linewidths=2.4, linestyles='--')
    a.set(title=title, xlabel='x (m)')
ax[0].set_ylabel('y (m)'); ax[1].plot(n.x, n.y, color='white', lw=1.4, ls=':')
cb = fig.colorbar(im, ax=ax, shrink=.85, pad=.02); cb.set_label('Oxygène dissous (mg/L)')
fig.savefig(FIG / 'fig_poster_cartes.png', dpi=200, bbox_inches='tight'); plt.close(fig)
print('ok')
