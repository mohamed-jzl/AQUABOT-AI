"""Metriques de guidage. Corrige la V1 : l'erreur est calculee (1) sur la duree de la mission seulement
(la V1 moyennait aussi les ~220 s d'arret apres l'arrivee, ce qui sous-estimait l'erreur) et (2) sur la
position REELLE du bateau, pas sur la position GNSS bruitee."""
import numpy as np

START = (5., 5.)

def mission_end_index(nav, n_wps):
    """Indice du premier pas ou le dernier point de passage est atteint (sinon, fin de simulation)."""
    done = np.where(nav[:, 6] >= n_wps)[0]
    return int(done[0]) if len(done) else len(nav) - 1

def true_cross_track(nav, wps, start=START):
    """Ecart transversal signe (m) entre la position vraie (x, y) et le segment de route en cours."""
    wp = np.array([start] + list(wps), dtype=float)
    k = np.minimum(nav[:, 6].astype(int), len(wps) - 1)
    a, b = wp[k], wp[k + 1]
    d = (b - a) / np.linalg.norm(b - a, axis=1, keepdims=True)
    return d[:, 0] * (nav[:, 2] - a[:, 1]) - d[:, 1] * (nav[:, 1] - a[:, 0])

def cross_rmse(nav, wps):
    """RMS de l'ecart transversal vrai pendant la mission (m)."""
    e = true_cross_track(nav, wps)[:mission_end_index(nav, len(wps)) + 1]
    return float(np.sqrt(np.mean(e ** 2)))

def cross_rmse_measured(nav, wps):
    """RMS de l'ecart calcule par le guidage avec la position mesuree (inclut le bruit GNSS), pendant la mission."""
    e = nav[:mission_end_index(nav, len(wps)) + 1, 7]
    return float(np.sqrt(np.mean(e ** 2)))
