"""Tests de non-regression : les chiffres du poster doivent sortir du code, pas d'un texte.
Usage (depuis la racine) : python tests/test_regression.py  (apres sim/experiments.py, sim/run_power.py, sim/analysis_extra.py)"""
import json, sys, pathlib
import numpy as np
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / 'sim'))
import metrics as M
from core import Simulation

S = json.load(open('results/summary.json')); P = json.load(open('results/power_summary.json')); X = json.load(open('results/analysis_extra.json'))
ok = lambda c, m: (print(('PASS ' if c else 'FAIL ') + m), c)[1]
r = []
r.append(ok(S['navigation']['completed'] == 7, 'mission 7/7'))
r.append(ok(abs(S['navigation']['finish_time'] - 380.5) < 0.2, 'fin de mission 380,5 s'))
r.append(ok(abs(S['navigation']['cross_rmse'] - 0.125) < 0.005, 'erreur de guidage vraie ~0,13 m (fenetre = mission)'))
r.append(ok(S['comparison']['mobile']['local'] == 0.85 and S['comparison']['fixed']['local'] == 0.15, 'bateau 17/20 vs station 3/20'))
r.append(ok(abs(S['maps']['do']['coverage'] - 0.723) < 0.005 and abs(S['maps']['do']['rmse'] - 0.384) < 0.005, 'couverture 72 %, RMSE DO 0,38'))
r.append(ok(abs(P['mission']['e_mission_wh'] - 2.40) < 0.01 and abs(P['autonomie']['heures'] - 1.98) < 0.01, 'energie 2,40 Wh ; autonomie 1,98 h'))
r.append(ok(abs(P['bilan_ferme_residu_wh']) < 1e-6, "bilan d'energie ferme"))
r.append(ok(X['boat_vs_station']['boat'] == 17 and X['boat_vs_station']['station'] == 3, 'analyse extra : meme 17/20 vs 3/20'))
r.append(ok(X['station_sweep']['max'] <= 0.30 and abs(X['station_sweep']['mean'] - 0.126) < 0.01, 'station fixe : 0 a 30 % selon emplacement (moyenne 13 %)'))
r.append(ok(X['detection']["A : manque d'oxygène"]['DO seul']['auc'] > 0.99 and X['detection']['B : pH + T° + turbidité, DO normal']['DO seul']['auc'] < 0.5, 'DO seul : AUC 1,00 (type A), < 0,5 (type B)'))
s = Simulation(seed=42); s.run(); n = np.array(s.nav)
full = float(np.sqrt(np.mean(n[:, 7] ** 2)))
r.append(ok(full < M.cross_rmse_measured(n, s.wps) - 0.02, 'RMS sur 600 s (V1) < RMS sur la mission (sous-estimation corrigee)'))
r.append(ok(M.mission_end_index(n, len(s.wps)) < len(n) - 1000, 'la mission se termine bien avant la fin de simulation'))
sys.exit(0 if all(r) else 1)
