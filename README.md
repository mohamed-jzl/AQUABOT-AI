# AQUABOT AI V3 : conception et simulation d'un bateau autonome pour cartographier l'oxygene dissous en aquaculture
*Design and Simulation of an Autonomous Surface Vehicle for Spatial Water Quality Monitoring in Aquaculture Ponds* — PEPPERS 2026, INPT Rabat.
Auteurs : JAZOUL Mohamed Amine, BOUHRAOUA Billal (ENSAM Rabat). Encadrant : Ahmed BIR-JMEL.

> **SIMULATION != VALIDATION TERRAIN.** Eau simulee, materiel non construit, carte ESP32 reelle non testee, solaire et puissance moteur = hypotheses.

## Contenu
| Dossier | Role |
|---|---|
| `sim/` | Simulateur (`core.py`), metriques corrigees (`metrics.py`), experiences (`experiments.py`), analyses V3 (`analysis_extra.py`), chaine de puissance (`power.py`, `run_power.py`), tableau de bord (`server.py`, `dashboard.html`) |
| `firmware/` | `hardware_reference/` : firmware de reference (non valide sur materiel) ; `bench_sim/` : logique de commande en C++ pour le banc |
| `host/` | Test de parite Python/C++ et banc PC du sketch (stubs Arduino) |
| `wokwi/` | Projet Wokwi + procedure (`README_WOKWI.md`) |
| `tests/` | Non-regression des chiffres, API HTTP, coherence Wokwi |
| `results/`, `figures/` | Sorties de reference regenerables (`results/logs/` = journaux) |
| `poster/` | Source et PDF 90 x 120 cm du poster V3 |
| `docs/` | Reponse au jury ; manuel technique v1.0 (**ses valeurs de guidage sont remplacees, voir CHANGELOG**) |

## Demarrage
```bash
pip install -r requirements.txt        # versions de reference : requirements-lock.txt
./run_all.sh                           # resultats + figures + parite + tests (ajouter --poster pour le PDF ; playwright install chromium)
python sim/server.py                   # tableau de bord sur http://127.0.0.1:8765
```
Tout est deterministe (graines fixes) : deux executions donnent les memes chiffres.

## Resultats de reference (tous simules)
| Resultat | Valeur | Source |
|---|---|---|
| Mission | 7/7 points, 380,5 s, erreur de guidage 0,13 m | `results/summary.json` |
| Carte d'oxygene | 72 % du bassin couvert, RMSE 0,38 mg/L | `results/summary.json` |
| Zones locales detectees | bateau 17/20 (IC 95 % 64-95 %), station fixe 3/20 (5-36 %) | `results/analysis_extra.json` |
| Station fixe, 45 emplacements | 0 a 30 % (moyenne 13 %) ; theorie 16 % | `results/analysis_extra.json` |
| Detection sans seuil (AUC) | DO seul 1,00 (manque d'O2) / 0,44 (evenement pH+T+turbidite) ; z-score 0,999 ; Isolation Forest 0,985 | `results/analysis_extra.json` |
| Energie | 2,40 Wh par mission, 22,7 W, autonomie 1,98 h (0,3 a 3,7 h selon la puissance moteur supposee) | `results/power_summary.json` |
| Parite Python / C++ | ecart max 5e-11 m | `results/logs/parity.log` |

## Limites (a dire clairement)
Champ d'eau synthetique ; pas de vent ni de vagues ; puissance moteur, rendements et parametres du panneau = hypotheses a remplacer par des fiches techniques ;
la parite C++ prouve la fidelite de la traduction, pas le fonctionnement sur carte ; le banc Wokwi reste a executer ; aucune mesure en bassin reel.
