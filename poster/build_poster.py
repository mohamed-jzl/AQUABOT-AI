"""Construit poster/poster_v3.html puis le PDF 90 x 120 cm. Depuis la racine : python poster/build_poster.py
Les figures viennent de ../figures (regenerees par sim/*.py). Chiffres : voir results/*.json."""
from pathlib import Path
from playwright.sync_api import sync_playwright
HERE = Path(__file__).resolve().parent
CSS = """
@page{margin:0}*{box-sizing:border-box;margin:0;padding:0}
:root{--n:#0B2A3C;--t:#0E7C86;--a:#E8A33D;--r:#C0392B;--l:#EAF4F5;--g:#5B6B75}
html,body{width:1800px;height:2400px;overflow:hidden;font-family:Inter,sans-serif;color:var(--n);background:#EEF3F5}body{display:flex;flex-direction:column}
header{height:236px;background:linear-gradient(120deg,#0B2A3C,#0E5E6B);color:#fff;padding:20px 50px;position:relative}
.k{font-size:20px;letter-spacing:5px;color:#9FD3D8;font-weight:600}h1{font-family:'Inter Display',Inter;font-size:104px;font-weight:800;line-height:1;margin-top:6px}h1 span{color:var(--a)}
.ttl{font-size:25px;font-weight:600;color:#CFE8EA;margin-top:2px}.au{font-size:22px;margin-top:8px;color:#CFE8EA}
.sim{position:absolute;right:50px;top:22px;background:var(--r);color:#fff;font-weight:700;font-size:20px;padding:6px 16px;border-radius:8px;letter-spacing:1px}
main{flex:1;padding:14px 40px 0;display:grid;gap:14px;grid-template-rows:172px 515px 462px 535px 1fr}.row{display:grid;gap:14px}
.c{background:#fff;border-radius:18px;padding:16px 24px;box-shadow:0 2px 8px rgba(11,42,60,.12);overflow:hidden}
h2{font-size:32px;font-weight:700;display:flex;align-items:center;gap:12px;margin-bottom:8px}
h2 s{text-decoration:none;background:var(--a);color:var(--n);width:42px;height:42px;border-radius:50%;display:flex;align-items:center;justify-content:center;font-size:24px;flex:none}
p{font-size:21px;line-height:1.35;color:#2E4755}p b{color:var(--n)}.cap{font-size:17px;color:var(--g);margin-top:6px;line-height:1.3}
svg text{font-family:Inter,sans-serif}
.kpi{display:grid;grid-template-columns:repeat(4,1fr);gap:14px}.k4{background:#fff;border-radius:18px;padding:12px 22px;box-shadow:0 2px 8px rgba(11,42,60,.12);border-left:10px solid var(--a)}
.k4 b{display:block;font-size:76px;line-height:1;color:var(--t);font-weight:800}.k4 span{font-size:21px;color:#2E4755;line-height:1.25;display:block;margin-top:2px}
.st3{display:flex;align-items:baseline;gap:14px;margin:3px 0}.st3 b{font-size:40px;color:var(--t);min-width:250px;font-weight:800;white-space:nowrap}.st3 span{font-size:21px;color:#2E4755;line-height:1.25}
.cols{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin-top:6px}.cols div{background:var(--l);border-radius:10px;padding:8px 12px;font-size:19px;line-height:1.3;color:#2E4755}.cols b{display:block;font-size:22px;color:var(--n)}
.kp{background:var(--l);border-radius:12px;padding:6px;text-align:center}.kp b{display:block;font-size:36px;color:var(--t);line-height:1.1}.kp i{font-style:normal;font-size:18px;color:var(--g)}
.big{font-size:44px;font-weight:800;color:var(--t);line-height:1}.big small{font-size:20px;font-weight:600;color:var(--g)}
.col3{display:grid;grid-template-columns:repeat(3,1fr);gap:16px}.blk{background:var(--l);border-radius:12px;padding:10px 14px}.blk h3{font-size:23px;margin-bottom:6px}.blk p{font-size:19px;margin-top:4px}
ul{list-style:none}li{font-size:20px;line-height:1.3;color:#2E4755;margin:5px 0;padding-left:20px;position:relative}li:before{content:'●';position:absolute;left:0;color:var(--a);font-size:14px;top:4px}
.warn{background:#FDF1EE;border:2px solid #F0C9C2}.warn h3{color:var(--r)}
.tb{width:100%;border-collapse:collapse}.tb td,.tb th{padding:2px 8px;font-size:18px;border-bottom:1px solid #DCE7EA;text-align:left}.tb th{color:var(--g);font-size:17px}.ok{color:var(--t);font-weight:700}
.tag{display:inline-block;background:var(--l);border-radius:8px;padding:4px 10px;font-size:18px;margin:6px 6px 0 0;font-weight:600}
footer{height:70px;background:var(--n);color:#9FB8C0;font-size:15px;line-height:1.3;padding:10px 50px;display:flex;gap:40px}footer b{color:#fff}footer div:last-child{flex:none;white-space:nowrap}
"""
BOAT = """<svg viewBox="0 0 1000 300" style="width:90%;display:block;margin:0 auto"><defs><pattern id="pv" width="22" height="22" patternUnits="userSpaceOnUse"><rect width="22" height="22" fill="#1d3557"/><path d="M0 0H22V22H0Z" fill="none" stroke="#7FA7D9" stroke-width="1.5"/></pattern></defs>
<g font-size="18" font-weight="700" fill="#5B6B75" text-anchor="middle"><text x="270" y="20">VUE DE DESSUS</text><text x="760" y="20">VUE DE CÔTÉ</text></g>
<rect x="120" y="44" width="310" height="56" rx="28" fill="#0E7C86"/><rect x="120" y="200" width="310" height="56" rx="28" fill="#0E7C86"/><rect x="155" y="92" width="240" height="116" fill="#DCE8EB" stroke="#0B2A3C" stroke-width="2"/>
<rect x="168" y="104" width="128" height="92" fill="url(#pv)" stroke="#0B2A3C" stroke-width="2"/><rect x="312" y="124" width="66" height="52" rx="6" fill="#fff" stroke="#0B2A3C" stroke-width="2"/><text x="345" y="155" text-anchor="middle" font-size="16" font-weight="700">ESP32</text><circle cx="345" cy="108" r="8" fill="#C0392B"/>
<rect x="76" y="53" width="44" height="38" rx="8" fill="#E8A33D"/><rect x="76" y="209" width="44" height="38" rx="8" fill="#E8A33D"/>
<g font-size="17" font-weight="700" text-anchor="middle"><text x="98" y="40" fill="#8A5600">Moteur G</text><text x="98" y="276" fill="#8A5600">Moteur D</text><text x="232" y="284" fill="#1d3557">Panneau solaire</text></g><text x="440" y="154" font-size="17" font-weight="700" fill="#0E7C86">AVANT →</text>
<line x1="520" y1="215" x2="1000" y2="215" stroke="#5B9BD5" stroke-dasharray="8 6" stroke-width="2"/><text x="998" y="207" text-anchor="end" font-size="14" fill="#3F78B0">ligne d’eau</text>
<rect x="540" y="190" width="385" height="60" rx="22" fill="#0E7C86"/><rect x="562" y="170" width="343" height="20" fill="#DCE8EB" stroke="#0B2A3C" stroke-width="2"/>
<polygon points="575,170 735,170 760,142 600,142" fill="url(#pv)" stroke="#0B2A3C" stroke-width="2"/><text x="680" y="124" text-anchor="middle" font-size="17" font-weight="700" fill="#1d3557">Panneau solaire</text>
<rect x="775" y="130" width="66" height="40" rx="5" fill="#E8A33D"/><g text-anchor="middle" font-size="14" font-weight="700" fill="#0B2A3C"><text x="808" y="147">Régul.</text><text x="808" y="163">solaire</text></g>
<rect x="850" y="130" width="55" height="40" rx="5" fill="#fff" stroke="#0B2A3C" stroke-width="2"/><text x="877" y="155" text-anchor="middle" font-size="14" font-weight="700">ESP32</text><line x1="877" y1="130" x2="877" y2="98" stroke="#0B2A3C" stroke-width="3"/><circle cx="877" cy="92" r="8" fill="#C0392B"/><text x="877" y="72" text-anchor="middle" font-size="16" font-weight="700">GNSS + compas</text>
<rect x="635" y="205" width="115" height="36" rx="6" fill="#0B2A3C"/><text x="692" y="229" text-anchor="middle" font-size="16" font-weight="700" fill="#fff">BATTERIE</text>
<path d="M758 150H775M808 170V223H750" stroke="#E8A33D" stroke-width="3" stroke-dasharray="5 4" fill="none"/><path d="M635 223H596" stroke="#C0392B" stroke-width="3"/>
<rect x="550" y="208" width="46" height="38" rx="8" fill="#E8A33D"/><circle cx="544" cy="227" r="11" fill="none" stroke="#8A5600" stroke-width="3"/><text x="573" y="278" text-anchor="middle" font-size="16" font-weight="700" fill="#8A5600">Moteur + hélice</text>
<line x1="895" y1="250" x2="895" y2="286" stroke="#C0392B" stroke-width="3"/><circle cx="895" cy="288" r="6" fill="#C0392B"/><text x="883" y="292" text-anchor="end" font-size="15" font-weight="700" fill="#C0392B">Sondes DO · pH · T° · turbidité</text></svg>"""
BODY = f"""<header><div class="k">PEPPERS 2026 · INPT RABAT</div><h1>AQUABOT <span>AI</span></h1>
<div class="ttl">Design and Simulation of an Autonomous Surface Vehicle for Spatial Water Quality Monitoring in Aquaculture Ponds</div>
<div class="au"><b style="color:#fff">JAZOUL Mohamed Amine</b> · <b style="color:#fff">BOUHRAOUA Billal</b> · ENSAM Rabat, Université Mohammed V · Encadrant : <b style="color:#fff">Ahmed BIR-JMEL</b></div>
<div class="sim">SIMULATION · MATÉRIEL NON CONSTRUIT</div></header><main>
<div class="kpi"><div class="k4"><b>17/20</b><span>zones locales détectées par le bateau (station fixe : 3/20)</span></div><div class="k4"><b>72 %</b><span>du bassin cartographié, erreur moyenne 0,38 mg/L</span></div><div class="k4"><b>0,13 m</b><span>erreur de guidage, 7 points sur 7 atteints</span></div><div class="k4"><b>≈ 2 h</b><span>autonomie simulée (0,3 à 3,7 h selon la puissance moteur)</span></div></div>
<div class="row" style="grid-template-columns:.62fr 1fr"><div class="c"><h2><s>1</s>Pourquoi surveiller l’oxygène ?</h2>
<div class="st3"><b>≥ 5 mg/L</b><span>niveau recommandé pour la santé des poissons</span></div><div class="st3"><b>2–4 mg/L</b><span>la plupart des espèces sont en détresse</span></div><div class="st3"><b>&lt; 2 mg/L</b><span>mortalité habituelle</span></div>
<p style="margin-top:8px"><b>Une sonde fixe ne mesure qu’un point du bassin.</b> Les grandes fermes envoient des équipes mesurer chaque bassin toutes les 2 h la nuit : AQUABOT AI automatise ce tour.</p><div class="cap">Sources : UF/IFAS (Francis-Floyd, FA002) ; Texas A&amp;M AquaPlant ; NSW DPI.</div></div>
<div class="c"><h2><s>2</s>La solution : un catamaran solaire à 2 moteurs</h2>{BOAT}
<div class="cols"><div><b>1 Naviguer</b>manuel ou auto, 0,6 m/s, arrêt d’urgence prioritaire</div><div><b>2 Mesurer</b>DO, pH, T°, turbidité à 1 Hz</div><div><b>3 Cartographier</b>interpolation IDW, blanc si &gt; 12 m d’une mesure</div><div><b>4 Alerter</b>DO &lt; 5 mg/L</div></div>
<div class="cap">Schéma original. Panneau solaire et régulateur : évolution proposée, non construite.</div></div></div>
<div class="row" style="grid-template-columns:1.3fr 1fr"><div class="c"><h2><s>3</s>Il retrouve la zone pauvre en oxygène</h2>
<div style="display:grid;grid-template-columns:1fr 200px;gap:14px;align-items:center"><img src="../figures/fig_poster_cartes.png" style="width:100%"><div style="display:grid;gap:10px"><div class="kp"><b>72 %</b><i>du bassin couvert</i></div><div class="kp"><b>0,38 mg/L</b><i>erreur moyenne (RMSE)</i></div><div class="kp"><b>7/7</b><i>points en 380 s</i></div></div></div>
<div class="cap">Gauche : champ simulé. Droite : carte reconstruite avec les seules mesures du bateau (pointillé blanc : trajet ; contour : 5 mg/L).</div></div>
<div class="c"><h2><s>4</s>Bateau ou station fixe ?</h2><img src="../figures/fig_taille_zone.png" style="width:64%;display:block;margin:0 auto">
<p style="font-size:20px;margin-top:6px"><b>Zone de 7 m de rayon : bateau 17/20</b> (IC 95 % 64–95 %), <b>station 3/20</b> (5–36 %). La station, testée à 45 emplacements, détecte 0 à 30 % (moyenne 13 %) ; la géométrie en prévoit 16 %. Hybride : gain d’au plus 1 zone sur 20.</p></div></div>
<div class="row" style="grid-template-columns:1fr 1fr"><div class="c"><h2><s>5</s>Faut-il de l’IA pour détecter ?</h2><img src="../figures/fig_detection_sans_seuil.png" style="width:86%;display:block;margin:0 auto">
<p style="font-size:20px;margin-top:4px">Le DO seul suffit pour un manque d’oxygène (AUC 1,00) mais échoue si seuls pH, T° et turbidité changent (0,44). Un <b>z-score multi-paramètres</b> égale ou bat l’IA (0,999 contre 0,985) : l’IA n’apporte rien ici.</p></div>
<div class="c"><h2><s>6</s>De la simulation au matériel</h2><div class="col3">
<div class="blk"><h3>Sécurité</h3><div class="big">0,1 s<br><small>arrêt, batterie, obstacle</small></div><p>1,0 s si la liaison est perdue.</p></div>
<div class="blk"><h3>Énergie</h3><div class="big">2,40 Wh<br><small>par mission, 22,7 W</small></div><p>Panneau 20 W : 73 Wh (clair), 33 Wh (nuageux).</p></div>
<div class="blk"><h3>Code ESP32</h3><div class="big">5·10⁻¹¹ m<br><small>écart Python / C++</small></div><p>GNSS NMEA à 5 Hz : 0,14 m.</p></div></div>
<table class="tb" style="margin-top:10px"><tr><th>Perturbation simulée</th><th>Mission</th><th>Erreur de guidage</th></tr><tr><td>Aucune</td><td class="ok">100 %</td><td>0,13 m</td></tr><tr><td>Bruit GPS de 1 m</td><td class="ok">100 %</td><td>0,54 m</td></tr><tr><td>Courant de 0,08 m/s</td><td class="ok">100 %</td><td>0,16 m</td></tr><tr><td>20 % de mesures perdues</td><td class="ok">100 %</td><td>0,13 m</td></tr></table>
<div class="cap">Banc de test sur PC ; carte ESP32 réelle non testée. Puissance moteur supposée.</div></div></div>
<div class="row" style="grid-template-columns:1.75fr 1fr"><div class="c"><h2><s>7</s>Conclusion, limites et suite</h2><div class="col3">
<div class="blk"><h3>Conclusion</h3><ul><li>Le bateau détecte 85 % des zones locales, la station fixe 15 %.</li><li>Fixe et mobile se complètent ; l’hybride reste à prouver.</li><li>Un seuil multi-paramètres suffit : l’IA n’apporte rien ici.</li></ul></div>
<div class="blk warn"><h3>Limites : simulation ≠ validation</h3><ul><li>Champ d’eau synthétique, sans vent ni vagues.</li><li>Matériel non construit, moteur supposé.</li><li>Aucun essai en bassin réel.</li></ul></div>
<div class="blk"><h3>Suite</h3><ul><li>Construire le prototype minimal.</li><li>Caler le modèle sur un bassin réel avec une sonde de référence.</li><li>Valider trajet et seuil sur site.</li></ul></div></div></div>
<div class="c"><h2><s>8</s>Notre apport</h2><p style="font-size:20px">Des bateaux de mesure existent (iDroneboat, ZiviCat, AquaMIB). Notre apport : un <b>cadre comparatif reproductible</b> (bateau contre station, règle contre IA), résultats défavorables compris.</p><span class="tag">20 scénarios appariés</span><span class="tag">graines fixes</span><span class="tag">tests de non-régression</span><span class="tag">Python · C++ ESP32</span></div></div></main>
<footer><div style="flex:1"><b>Références :</b> Francis-Floyd, UF/IFAS FA002 · Texas A&amp;M AquaPlant · NSW DPI · Ryu (2022), iDroneboat, HardwareX · Barry et al. (2019), ZiviCat · Temilolorun &amp; Singh (2024) · Duran &amp; Sonmez (2026), AquaMIB. Liste complète dans le manuel technique.</div><div><b>JAZOUL Mohamed Amine · BOUHRAOUA Billal</b> · Encadrant : <b>Ahmed BIR-JMEL</b><br>ENSAM Rabat · PEPPERS 2026, INPT</div></footer>"""
(HERE / 'poster_v3.html').write_text(f'<!DOCTYPE html><html lang="fr"><head><meta charset="utf-8"><style>{CSS}</style></head><body>{BODY}</body></html>')
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={'width': 1800, 'height': 2400})
    pg.goto((HERE / 'poster_v3.html').as_uri()); pg.wait_for_timeout(600)
    print('debordements :', pg.evaluate("""()=>{const o=[];document.querySelectorAll('.c,.k4').forEach(e=>{if(e.scrollHeight>e.clientHeight+2||e.scrollWidth>e.clientWidth+2)o.push((e.querySelector('h2')||e).innerText.slice(0,30))});return o}"""))
    pg.pdf(path=str(HERE / 'AQUABOT_AI_poster_V3_90x120.pdf'), width='90cm', height='120cm', scale=1.888, print_background=True)
    pg.screenshot(path=str(HERE / 'preview.png')); b.close()
