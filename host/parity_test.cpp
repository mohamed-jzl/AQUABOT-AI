// Test de parite : rejoue la mission V1 (graine 42, sans bruit GNSS) avec la logique C++ de l'ESP32
// et ecrit cpp_nav.csv ; compare_parity.py le compare ensuite a results/navigation.csv de Python.
#include <cstdio>
#include "../firmware/bench_sim/aquabot_control.h"
int main() {
  aq::Boat b;
  aq::Guidance g;
  aq::Supervisor s;
  s.command(aq::AUTO);
  FILE* f = fopen("cpp_nav.csv", "w");
  fprintf(f, "t,x,y,psi,u,r,waypoint,cross_error,heading_error,left_N,right_N\n");
  double t = 0;
  for (int k = 0; k < 6000; ++k) {
    double l = 0, r = 0;
    bool unsafe = s.evaluate(t, b.x, b.y);
    if (!unsafe && s.mode == aq::AUTO) g.compute(b.x, b.y, b.psi, b.r, b.u, &l, &r);
    b.step(l, r, 0.1);
    t += 0.1;
    fprintf(f, "%.10f,%.10f,%.10f,%.10f,%.10f,%.10f,%d,%.10f,%.10f,%.10f,%.10f\n",
            t, b.x, b.y, b.psi, b.u, b.r, g.index, g.cross, g.herr, l, r);
  }
  fclose(f);
  return 0;
}
