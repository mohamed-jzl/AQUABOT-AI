# Journal des changements

## V3 (depot unique, 29-30 nov 2026)
**Corrections de la V1 (a connaitre si vous citez des valeurs du manuel v1.0 ou du premier poster)**
- Erreur de guidage nominale : **0,10 m -> 0,13 m** (0,125 m). La V1 moyennait sur 600 s alors que la mission dure 380 s : 220 s d'arret faisaient baisser le chiffre (`sim/metrics.py`).
- Cas « bruit GNSS 1 m » : **1,13 m -> 0,54 m** d'erreur vraie (la V1 melait la position mesuree bruitee ; l'erreur mesuree, 1,14 m, reste publiee dans `results/summary.json`). Le poster V2 affichait 0,55 m : valeur recalculee, 0,54 m.
- Courant 0,08 m/s : 0,13 -> 0,16 m. Pertes de mesures 20 % : 0,10 -> 0,13 m.
**Ajouts**
- Depot unique : science (V1) + chaine de puissance et firmware (V2) + analyses V3 + poster.
- `sim/analysis_extra.py` : station fixe testee a 45 emplacements (0-30 %, moyenne 13 %, 16 % attendu par la geometrie) ; effet de la taille de la zone ; hybride bateau+station ; detection sans seuil unique (AUC) pour deux types d'anomalies, avec un z-score multi-parametres comme reference simple.
- `tests/` : non-regression des chiffres du poster, API HTTP, coherence Wokwi.
- Poster : 13 -> 8 panneaux, chiffres cles agrandis, conclusion/limites/suite remises, enjeu source (UF/IFAS, Texas A&M, NSW DPI).
**Inchange** : les resultats V1 17/20 vs 3/20, 72 %, 0,38 mg/L, 2,40 Wh, 1,98 h, parite C++ 5e-11 m (reproduits).

## V2 (17 nov 2026) : chaine de puissance (panneau, MPPT, batterie), firmware ESP32 de banc, parite C++/Python, banc Wokwi.
## V1 (15 nov 2026) : simulateur de navigation, carte IDW, comparaison bateau/station, IA, tableau de bord, manuel technique v1.0.
