"""Verifications statiques du banc Wokwi (sans lancer Wokwi) : coherence broches/cablage et comportements du sketch compile sur PC.
Depuis la racine : python tests/test_wokwi_static.py"""
import json, re, subprocess, sys, pathlib
ok = lambda c, m: (print(('PASS ' if c else 'FAIL ') + m), c)[1]
r = []
d = json.load(open('wokwi/diagram.json')); sk = open('wokwi/sketch.ino').read()
pins = {n: int(v) for n, v in re.findall(r'(PIN_\w+)\s*=\s*(\d+)', sk)}
wired = set()
for c in d["connections"]:
    a, b = c[0], c[1]
    for end in (a, b):
        m = re.match(r'esp:(\d+)$', end)
        if m: wired.add(int(m.group(1)))
wired.add(36)  # VP = GPIO36
used = {n: p for n, p in pins.items() if n != 'PIN_GPS_TX'}
r.append(ok(all(p in wired for p in used.values()), 'toutes les broches du sketch sont cablees dans diagram.json : ' + str(sorted(used.values()))))
r.append(ok(len(set(pins.values())) == len(pins), 'aucune broche utilisee deux fois'))
r.append(ok(all(p in (32, 33, 34, 35, 36) for n, p in pins.items() if n in ('PIN_DO', 'PIN_PH', 'PIN_TURB', 'PIN_VBAT', 'PIN_VPV')), 'entrees analogiques sur ADC1 (compatibles Wi-Fi)'))
r.append(ok(open('wokwi/aquabot_control.h').read() == open('firmware/bench_sim/aquabot_control.h').read() and sk == open('firmware/bench_sim/aquabot_sim.ino').read(), 'wokwi/ identique a firmware/bench_sim/'))
r.append(ok(set(open('wokwi/libraries.txt').read().split()) >= {'OneWire', 'DallasTemperature'}, 'libraries.txt : OneWire, DallasTemperature'))
subprocess.run(['g++', '-O2', '-std=c++17', '-Ihost/stub', '-o', '/tmp/harness', 'host/sketch_harness.cpp'], check=True)
out = subprocess.run(['/tmp/harness', 'securite'], capture_output=True, text=True).stdout
reasons = set(re.findall(r',SAFE,(\w+),', out))
r.append(ok({'ESTOP', 'LINK', 'OBSTACLE', 'BATTERY'} <= reasons, 'banc PC : la poussee est coupee pour ' + ', '.join(sorted(reasons))))
sys.exit(0 if all(r) else 1)
