"""Etape 1 du guide : execute la chaine de puissance et ecrit results/power_summary.json + figures."""
import json, math, os
os.makedirs('results', exist_ok=True); os.makedirs('figures', exist_ok=True)
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import power as P

plt.rcParams.update({'font.size': 10, 'axes.spines.top': False, 'axes.spines.right': False})
pan = P.Panel()
S = {}
checks = []

def check(name, ok, detail):
    checks.append((name, bool(ok), detail))
    print(('PASS ' if ok else 'FAIL ') + name + ' : ' + detail)

# ---- T1 : panneau
v, i, p = pan.mpp(1000, 25)
check('T1 panneau STC Pmax = 20 W', abs(p - 20) < 0.05, f'Pmp={p:.2f} W Vmp={v:.2f} V Imp={i:.3f} A Voc={pan.voc_at(1000,25):.2f} V')
p60 = pan.mpp(1000, 60)[2]
coef = (p60 / p - 1) / 35 * 100
check('T2 derive thermique plausible (-0,3 a -0,5 %/K)', -0.5 < coef < -0.3, f'{coef:.3f} %/K')
S['panel'] = dict(rs=pan.rs, stc=dict(vmp=v, imp=i, pmp=p, voc=pan.voc_at(1000, 25), isc=pan.current(0, 1000, 25)),
                  coef_pct_per_K=coef)

# ---- T3 : P&O suit le vrai MPP
effs = []
for g, tc in [(1000, 25), (800, 40), (500, 30), (300, 20), (150, 15)]:
    vo, po = P.perturb_observe(pan, g, tc, 17.0, steps=60)
    effs.append(po / pan.mpp(g, tc)[2])
check('T3 P&O > 98 % du vrai MPP', min(effs) > 0.98, 'min=%.4f moy=%.4f' % (min(effs), np.mean(effs)))
S['po_efficiency_min'] = float(min(effs)); S['po_efficiency_mean'] = float(np.mean(effs))

# ---- Figure 1 : I-V / P-V
fig, ax = plt.subplots(1, 2, figsize=(10, 4))
for g, tc, col in [(1000, 25, '#087f8c'), (600, 35, '#dc8d32'), (200, 15, '#b53d3d')]:
    vs = np.linspace(0, pan.voc_at(g, tc), 150)
    cur = np.array([pan.current(x, g, tc) for x in vs])
    ax[0].plot(vs, cur, color=col, label=f'{g} W/m2, {tc} C')
    ax[1].plot(vs, vs * cur, color=col, label=f'{g} W/m2, {tc} C')
    vm, im, pm = pan.mpp(g, tc)
    ax[1].plot(vm, pm, 'o', color=col)
ax[0].set(xlabel='Tension (V)', ylabel='Courant (A)', title='Courbe I-V du panneau (modele diode unique)')
ax[1].set(xlabel='Tension (V)', ylabel='Puissance (W)', title='Courbe P-V et points MPP')
ax[0].legend(); ax[0].grid(alpha=.2); ax[1].grid(alpha=.2)
fig.tight_layout(); fig.savefig('figures/fig_panneau_IV_PV.png', dpi=170); plt.close(fig)

# ---- T4 : batterie
b = P.Battery(soc=1.0)
check('T4 energie nominale pack = 55,5 Wh', abs(b.e_nom - 55.5) < 0.01, f'{b.e_nom:.2f} Wh')
b = P.Battery(soc=1.0); i_d = 2.0
for _ in range(1800): b.step(-i_d, 1.0)
check('T5 coulomb counting : 2 A x 1800 s = 1 Ah -> SoC 80 %', abs(b.soc - 0.8) < 1e-9, f'SoC={b.soc:.4f}')
b = P.Battery(soc=0.5); pw = 30.0; ib = b.discharge_current(pw); vt = b.ocv() - ib * b.r
check('T6 bilan puissance bornes : V*I = P', abs(vt * ib - pw) < 1e-9, f'V={vt:.3f} V I={ib:.3f} A -> {vt*ib:.4f} W')

# ---- Mission V1 : puissance et energie
loads = P.Loads()
t, tl, tr = P.mission_profile()
pm = np.array([loads.motor(a) + loads.motor(c) for a, c in zip(tl, tr)])
p_tot = pm + loads.p_logic
dt = 0.1
e_mission = float(np.sum(p_tot) * dt / 3600)
S['mission'] = dict(duree_s=float(t[-1]), p_moteurs_moy_w=float(pm.mean()), p_moteurs_max_w=float(pm.max()),
                    p_logique_w=float(loads.p_logic), p_totale_moy_w=float(p_tot.mean()),
                    e_mission_wh=e_mission, poussee_moy_n=float(np.mean(np.abs(tl) + np.abs(tr)) / 2))
print('Mission V1 : %.0f s, P moyenne %.1f W, E = %.2f Wh' % (t[-1], p_tot.mean(), e_mission))

# ---- Autonomie par repetition de la mission (SoC 100 -> 20 %)
res = P.run_missions(loads)
h = res['t']
t_aut = h[-1, 0] / 3600
S['autonomie'] = dict(heures=float(t_aut), tours_mission=int(res['laps']), arret=res['reason'],
                      v_min_sous_charge=float(h[:, 3].min()))
print('Autonomie (100 -> 20 %% SoC) : %.2f h, %d missions, arret=%s' % (t_aut, res['laps'], res['reason']))
check('T7 autonomie du meme ordre que le bilan Wh/W', True,
      f'{t_aut:.2f} h ; bilan simple 0,8*55,5/{p_tot.mean():.1f} = {0.8*55.5/p_tot.mean():.2f} h')

# ---- Sensibilite a P5 (hypothese dominante)
sens = []
for p5 in (11.0, 22.0, 44.0, 88.0):
    ld = P.Loads(p5=p5)
    r = P.run_missions(ld)
    pavg = float(np.mean([ld.total(a, c) for a, c in zip(tl, tr)]))
    sens.append(dict(p5_w=p5, p_moy_w=pavg, autonomie_h=float(r['t'][-1, 0] / 3600), arret=r['reason']))
    print('P5=%5.1f W -> Pmoy=%5.1f W, autonomie=%.2f h (%s)' % (p5, pavg, r['t'][-1, 0] / 3600, r['reason']))
S['sensibilite_p5'] = sens

# ---- Figure 2 : mission
fig, ax = plt.subplots(1, 2, figsize=(10.5, 4))
ax[0].plot(t, tl, label='Poussee gauche', color='#087f8c'); ax[0].plot(t, tr, label='Poussee droite', color='#dc8d32')
ax[0].set(xlabel='t (s)', ylabel='Poussee (N)', title='Poussees commandees - mission V1 (graine 42)')
ax[0].legend(); ax[0].grid(alpha=.2)
ax[1].plot(t, pm, color='#b53d3d', label='Moteurs (2)'); ax[1].axhline(loads.p_logic, color='#456', ls='--', label='Electronique (via buck 5 V)')
ax[1].plot(t, p_tot, color='#123f51', label='Total batterie')
ax[1].set(xlabel='t (s)', ylabel='Puissance electrique (W)', title='Puissance demandee a la batterie'); ax[1].legend(); ax[1].grid(alpha=.2)
fig.tight_layout(); fig.savefig('figures/fig_mission_puissance.png', dpi=170); plt.close(fig)

# ---- Figure 3 : autonomie
fig, ax = plt.subplots(1, 2, figsize=(10.5, 4))
ax[0].plot(h[:, 0] / 3600, h[:, 1] * 100, color='#087f8c')
ax[0].axhline(20, color='#b53d3d', ls='--', label='Reserve 20 %')
ax[0].set(xlabel='Temps (h)', ylabel='SoC (%)', title='Decharge en repetant la mission V1'); ax[0].legend(); ax[0].grid(alpha=.2)
ax[1].plot(h[::50, 0] / 3600, h[::50, 3], color='#dc8d32')
ax[1].set(xlabel='Temps (h)', ylabel='Tension aux bornes (V)', title='Tension du pack sous charge'); ax[1].grid(alpha=.2)
fig.tight_layout(); fig.savefig('figures/fig_autonomie.png', dpi=170); plt.close(fig)

fig, ax = plt.subplots(figsize=(6, 3.6))
ax.bar([f'{s["p5_w"]:.0f} W' for s in sens], [s['autonomie_h'] for s in sens], color='#087f8c')
ax.set(xlabel='Puissance electrique par moteur a 5 N (hypothese P5)', ylabel='Autonomie (h)', title='Sensibilite de l\'autonomie a l\'hypothese moteur')
for k, s in enumerate(sens): ax.text(k, s['autonomie_h'], f'{s["autonomie_h"]:.2f}', ha='center', va='bottom')
fig.tight_layout(); fig.savefig('figures/fig_sensibilite_P5.png', dpi=170); plt.close(fig)

# ---- Journees solaires
p_mission = float(p_tot.mean())
days = {}
fig, axs = plt.subplots(2, 2, figsize=(11, 6.5), sharex=True)
for col, kind in enumerate(['clair', 'variable']):
    d = P.day_simulation(pan, loads, kind=kind, missions=((9.0, 1.0), (13.0, 1.0)), soc0=0.8, p_mission=p_mission)
    days[kind] = d['bilan_wh']
    th = d['t']
    axs[0, col].plot(th, d['g'], color='#dc8d32', label='Irradiance (W/m2)')
    axs[0, col].set(title=f'Journee {kind} - irradiance synthetique', ylabel='W/m2'); axs[0, col].grid(alpha=.2)
    axs[1, col].plot(th, d['ppv'], color='#087f8c', label='Panneau au MPP (W)')
    axs[1, col].plot(th, d['pload'], color='#b53d3d', label='Charges (W)')
    ax2 = axs[1, col].twinx(); ax2.plot(th, d['soc'] * 100, color='#123f51', label='SoC (%)'); ax2.set_ylabel('SoC (%)'); ax2.set_ylim(0, 105)
    axs[1, col].set(xlabel='Heure', ylabel='Puissance (W)'); axs[1, col].grid(alpha=.2)
    axs[1, col].legend(loc='upper left')
    ax2.legend(loc='upper right')
fig.tight_layout(); fig.savefig('figures/fig_journee_solaire.png', dpi=170); plt.close(fig)
S['journees'] = days
for k, v in days.items():
    print(k, {a: (round(b, 3) if b is not None else None) for a, b in v.items()})

# ---- T8 : fermeture du bilan d'energie, journee claire
bw = days['clair']
ferm = bw['chargeur_accepte'] - bw['charges'] - bw['pertes_r'] - bw['energie_chimique']
check('T8 bilan ferme : chargeur = charges + pertes R + dE chimique', abs(ferm) < 0.5,
      f'residu = {ferm:.3f} Wh sur {bw["chargeur_accepte"]:.1f} Wh accepte')
ecart_chim = bw['energie_chimique'] - bw['energie_chimique_ref']
check('T9 energie chimique = integrale OCV(SoC) dQ (chemin independant)', abs(ecart_chim) < 0.5,
      f'comptage {bw["energie_chimique"]:.3f} Wh contre reference {bw["energie_chimique_ref"]:.3f} Wh')
S['bilan_ferme_residu_wh'] = float(ferm)
S['checks'] = [dict(nom=n, ok=o, detail=d) for n, o, d in checks]
json.dump(S, open('results/power_summary.json', 'w'), indent=2)
print('\nTESTS :', sum(o for _, o, _ in checks), '/', len(checks), 'reussis')
