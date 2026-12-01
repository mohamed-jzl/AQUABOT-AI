import os
os.makedirs('figures', exist_ok=True)
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

def box(ax, x, y, w, h, text, fc='#e8f3f4', ec='#087f8c', fs=9, bold=False):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle='round,pad=0.02,rounding_size=0.08', fc=fc, ec=ec, lw=1.6))
    ax.text(x + w / 2, y + h / 2, text, ha='center', va='center', fontsize=fs, fontweight='bold' if bold else 'normal')

def arrow(ax, p, q, text='', color='#123f51', ls='-', dy=0.12, dx=0):
    ax.add_patch(FancyArrowPatch(p, q, arrowstyle='-|>', mutation_scale=14, lw=1.6, color=color, ls=ls))
    if text:
        ax.text((p[0] + q[0]) / 2 + dx, (p[1] + q[1]) / 2 + dy, text, ha='center', fontsize=7.5, color=color)

# ---------------- schema electrique
fig, ax = plt.subplots(figsize=(11, 5.2)); ax.set_xlim(0, 11); ax.set_ylim(0, 5.2); ax.axis('off')
box(ax, 0.1, 3.7, 1.9, 1.1, 'Panneau solaire\n20 W (Vmp 18 V)', '#fff3de', '#dc8d32', bold=True)
box(ax, 2.6, 3.7, 1.9, 1.1, 'Chargeur MPPT\n(P&O, rendement 95 %)', '#e8f3f4')
box(ax, 5.1, 3.7, 2.0, 1.1, 'Batterie Li-ion 3S\n11,1 V - 5 Ah - 55,5 Wh', '#dff0e0', '#3c8d40', bold=True)
box(ax, 7.7, 3.7, 1.5, 1.1, 'Fusible +\narret d\'urgence\n(coupure materielle)', '#fbe3e3', '#b53d3d', fs=8)
arrow(ax, (2.0, 4.25), (2.6, 4.25), 'Vpv, Ipv'); arrow(ax, (4.5, 4.25), (5.1, 4.25), 'CC-CV'); arrow(ax, (7.1, 4.25), (7.7, 4.25))
ax.plot([8.45, 8.45], [3.7, 3.1], color='#123f51', lw=2); ax.plot([1.2, 9.9], [3.1, 3.1], color='#123f51', lw=3)
ax.text(5.5, 3.2, 'Bus batterie 9 - 12,6 V', ha='center', fontsize=8.5, color='#123f51', fontweight='bold')
box(ax, 0.4, 1.7, 1.7, 1.0, '2 x ESC', '#fff3de', '#dc8d32', bold=True)
box(ax, 0.4, 0.3, 0.8, 0.9, 'Moteur\nG', '#fff3de', '#dc8d32'); box(ax, 1.4, 0.3, 0.8, 0.9, 'Moteur\nD', '#fff3de', '#dc8d32')
arrow(ax, (1.25, 3.1), (1.25, 2.7)); arrow(ax, (0.8, 1.7), (0.8, 1.2)); arrow(ax, (1.8, 1.7), (1.8, 1.2))
box(ax, 3.5, 1.9, 1.7, 0.9, 'Buck 5 V\n(rendement 88 %)', '#e8f3f4')
arrow(ax, (4.35, 3.1), (4.35, 2.8))
box(ax, 5.9, 1.6, 2.0, 1.2, 'ESP32\nsupervision + guidage\nWi-Fi, 10 Hz', '#e0e8f8', '#345c9c', bold=True)
arrow(ax, (5.2, 2.35), (5.9, 2.35), '5 V')
box(ax, 8.5, 2.1, 2.3, 0.7, 'GNSS + compas', '#eef5f6'); box(ax, 8.5, 1.25, 2.3, 0.7, 'DO - pH - T - turbidite', '#eef5f6'); box(ax, 8.5, 0.4, 2.3, 0.7, 'Tension batterie / panneau (ADC)', '#eef5f6', fs=8)
arrow(ax, (7.9, 2.4), (8.5, 2.45), 'UART', dy=0.08); arrow(ax, (7.9, 2.0), (8.5, 1.6), '')
ax.text(7.95, 1.2, 'ADC / 1-Wire', fontsize=7.5, color='#123f51'); arrow(ax, (7.9, 1.8), (8.5, 0.8), '', ls=':')
arrow(ax, (5.9, 1.78), (2.1, 1.78), 'PWM 50 Hz (commande ESC)', color='#345c9c', ls='--', dy=-0.3)
ax.set_title('Architecture electrique simulee - AQUABOT AI V2 (conception proposee, non construite)', fontsize=11)
fig.tight_layout(); fig.savefig('figures/fig_schema_electrique.png', dpi=170); plt.close(fig)

# ---------------- machine a etats
fig, ax = plt.subplots(figsize=(9, 4.6)); ax.set_xlim(0, 9); ax.set_ylim(0, 4.6); ax.axis('off')
box(ax, 0.4, 1.7, 2.0, 1.1, 'MANUAL\npoussee = commande\noperateur', '#e8f3f4', bold=True)
box(ax, 3.5, 3.1, 2.0, 1.1, 'AUTO\nguidage LOS + PD', '#dff0e0', '#3c8d40', bold=True)
box(ax, 6.6, 1.7, 2.0, 1.1, 'SAFE\npoussee = 0', '#fbe3e3', '#b53d3d', bold=True)
arrow(ax, (2.4, 2.5), (3.5, 3.4), 'commande AUTO\n(si pas d\'arret verrouille)', dx=-0.5, dy=0.15)
arrow(ax, (3.5, 3.6), (2.4, 2.8), '', color='#456')
ax.text(2.3, 3.55, 'commande MANUAL', fontsize=7.5, color='#456')
arrow(ax, (5.5, 3.4), (6.9, 2.8), 'arret d\'urgence, liaison > 1 s,\nbatterie < 20 %, obstacle,\nsortie de zone', dx=1.1, dy=0.25, color='#b53d3d')
arrow(ax, (6.6, 2.0), (2.4, 2.0), 'REARMER (liaison ok, SoC > 20 %, pas d\'obstacle,\narret relache) -> retour MANUAL', color='#3c8d40', dy=-0.55)
ax.text(0.4, 0.5, 'Regles verifiees par le banc de test PC : AUTO refuse tant que l\'arret est verrouille ;\nreinitialisation refusee si obstacle actif ou batterie < 20 % ; reprise MANUAL immediate.', fontsize=8, color='#123f51')
ax.set_title('Machine a etats de supervision (firmware ESP32 = logique de core.py)', fontsize=11)
fig.tight_layout(); fig.savefig('figures/fig_machine_etats.png', dpi=170); plt.close(fig)

# ---------------- architecture de simulation
fig, ax = plt.subplots(figsize=(11, 4.6)); ax.set_xlim(0, 11); ax.set_ylim(0, 4.6); ax.axis('off')
box(ax, 0.2, 2.6, 3.2, 1.5, 'COUCHE 1 - Python (PC)\nbateau 3 etats + capteurs + IDW\n(core.py, experiments.py, dashboard)', '#e8f3f4', bold=True, fs=9)
box(ax, 0.2, 0.3, 3.2, 1.5, 'COUCHE 2 - Puissance (Python)\npanneau - MPPT - batterie - charges\n(power.py, run_power.py)', '#fff3de', '#dc8d32', bold=True, fs=9)
box(ax, 4.3, 1.5, 2.8, 1.7, 'PARITE C++ <-> Python\naquabot_control.h\n(meme loi de commande)\necart max 5e-11', '#dff0e0', '#3c8d40', bold=True, fs=9)
box(ax, 8.0, 1.5, 2.8, 1.7, 'COUCHE 3 - ESP32 (Wokwi)\nfirmware + circuit\nADC - PWM - NMEA - securites', '#e0e8f8', '#345c9c', bold=True, fs=9)
arrow(ax, (3.4, 3.2), (4.3, 2.7), 'memes gains,\nmemes bornes'); arrow(ax, (3.4, 1.1), (4.3, 2.0), 'poussees G/D\n-> puissance')
arrow(ax, (7.1, 2.35), (8.0, 2.35), 'meme code')
ax.text(5.5, 0.55, 'Pas de liaison Python <-> Wokwi en direct : la coherence est prouvee par comparaison de traces.\nLe jour du jury : Python en direct (hors ligne) + video d\'une execution Wokwi reellement enregistree.', ha='center', fontsize=8.5, color='#123f51')
ax.set_title('Architecture de la simulation V2', fontsize=11)
fig.tight_layout(); fig.savefig('figures/fig_architecture_simulation.png', dpi=170); plt.close(fig)
print('ok')
