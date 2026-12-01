#!/usr/bin/env bash
# Regenere TOUS les resultats, figures et le poster, puis lance les tests. Depuis la racine du depot.
set -e
python sim/experiments.py      > results/logs/experiments.log
python sim/run_power.py        > results/logs/run_power.log
python sim/make_diagrams.py
python sim/analysis_extra.py   > results/logs/analysis_extra.log
python sim/make_poster_figures.py
( cd host && g++ -O2 -std=c++17 -o /tmp/parity_test parity_test.cpp && /tmp/parity_test \
  && python compare_parity.py ../results/navigation.csv cpp_nav.csv > ../results/logs/parity.log && rm -f cpp_nav.csv )
python tests/test_regression.py
python tests/test_wokwi_static.py
( python sim/server.py > results/logs/server.log 2>&1 & echo $! > /tmp/aq_server.pid ); sleep 3
python tests/test_http.py; kill "$(cat /tmp/aq_server.pid)"
[ "$1" = "--poster" ] && python poster/build_poster.py
echo "TOUT EST OK"
