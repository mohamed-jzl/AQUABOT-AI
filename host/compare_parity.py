"""Compare la sortie C++ (logique ESP32) a la reference Python V1. Usage : python compare_parity.py <navigation.csv Python> <cpp_nav.csv>"""
import sys
import numpy as np
import pandas as pd

py = pd.read_csv(sys.argv[1]); cc = pd.read_csv(sys.argv[2])
n = min(len(py), len(cc))
d = {c: float(np.max(np.abs(py[c].values[:n] - cc[c].values[:n]))) for c in ['x', 'y', 'psi', 'u', 'r', 'left_N', 'right_N', 'cross_error']}
for k, v in d.items():
    print(f'ecart max {k:12s} = {v:.3e}')
wp_py = py.groupby('waypoint').t.min(); wp_cc = cc.groupby('waypoint').t.min()
print('instants d\'arrivee aux points (Python vs C++), s :')
for w in wp_py.index:
    print(f'  point {w}: {wp_py[w]:.1f}  {wp_cc.get(w, float("nan")):.1f}')
ok = d['x'] < 1e-6 and d['y'] < 1e-6 and (wp_py - wp_cc).abs().max() < 1e-6
print('PARITE', 'OK : memes trajectoire et memes poussees' if ok else 'ECART : verifier les constantes')
