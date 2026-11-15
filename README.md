# AQUABOT AI - V1 pédagogique
Toutes les données et performances de results/ sont simulées.
Python 3.11 ou 3.12, environnement virtuel conseillé.

    python -m pip install -r requirements.txt
    python experiments.py
    python server.py

Ouvrir http://127.0.0.1:8765. AUTO lance une mission de 600 s maximum.
Arrêt d'urgence verrouillé ; Réarmer revient en MANUAL neutre.
Fermer l'onglet déclenche la coupure de poussée après absence de heartbeat.
Téléphone sur réseau privé : python server.py --host 0.0.0.0
Puis http://ADRESSE_IP_DU_PC:8765. Ce serveur non authentifié est uniquement
un simulateur ; ne pas l'exposer à Internet ni le connecter à des moteurs.

core.py : dynamique, capteurs, guidage LOS/PD, modes, interpolation.
experiments.py : scénarios, apprentissage, métriques, figures et CSV.
server.py + dashboard.html : interface web sans framework supplémentaire.
firmware/ : référence ESP32 MANUAL/AUTO avec calibration obligatoire, à compiler et valider sur banc.
Le firmware ne constitue pas un pilote autonome validé.

Le PDF contient les hypothèses, procédures, limites et essais matériels.
