# Banc Wokwi (simulation de l'electronique de commande)

**Statut honnete : ce banc n'a PAS ete execute dans l'environnement Wokwi par l'equipe de preparation.**
Ce qui est verifie sans Wokwi (`python tests/test_wokwi_static.py`) : coherence des broches avec `diagram.json`,
compilation du sketch sur PC (g++ avec des stubs Arduino) et coupure de la poussee pour ESTOP, LINK, OBSTACLE et BATTERY.
Ce qui reste a faire (15 minutes) : l'executer dans Wokwi et noter le resultat dans `docs/wokwi_result.md`.

## Procedure
1. wokwi.com > New Project > **ESP32** (Arduino-ESP32).
2. Remplacer `sketch.ino` par `wokwi/sketch.ino` ; ajouter `aquabot_control.h` ; remplacer `diagram.json` ; remplacer `libraries.txt`.
3. Lancer la simulation (bouton vert). Ouvrir le moniteur serie.
4. Attendu : lignes `T,<s>,x,y,psi,MODE,RAISON,...` ; commande AUTO -> les deux servos (poussees G/D) bougent ; LED AUTO allumee.
5. Verifier un par un :
   - bouton **E-STOP** (GPIO27) : mode SAFE, raison ESTOP, servos au neutre ; AUTO refuse tant que non reinitialise ;
   - bouton **RESET** (GPIO14) : retour MANUAL si liaison OK, charge > 20 %, pas d'obstacle ;
   - interrupteur **LINK** (GPIO13) : le couper > 1 s -> SAFE, raison LINK ;
   - potentiometre **VBAT** : descendre sous le seuil -> SAFE, raison BATTERY ;
   - potentiometres DO / pH / turbidite : les valeurs lues suivent ; alerte DO < 5 mg/L.
6. Consigner dans `docs/wokwi_result.md` : date, version du coeur Arduino-ESP32 de Wokwi, ce qui a marche / echoue, capture d'ecran.

## Ce que Wokwi ne prouve pas
Un comportement logique correct sur ESP32 simule. Pas la poussee reelle, pas la precision GNSS, pas l'etancheite, pas l'energie.
