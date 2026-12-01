// aquabot_control.h - logique de commande AQUABOT V2, C++ portable (aucune dependance Arduino).
// Meme loi que core.py (V1) : LOS (anticipation 3 m) + PD (Kp=2, Kd=0,8), melange differentiel, +-5 N.
// Utilisable sur ESP32 (Wokwi) ET sur PC (test de parite contre Python).
#pragma once
#include <math.h>

namespace aq {

const float PI_F = 3.14159265358979f;
const int   N_WP = 7;
const float WPS[N_WP][2] = {{55, 5}, {55, 15}, {5, 15}, {5, 25}, {55, 25}, {55, 35}, {5, 35}};

inline double wrap(double a) {
  double r = fmod(a + M_PI, 2.0 * M_PI);
  if (r < 0) r += 2.0 * M_PI;
  return r - M_PI;
}
inline double clip(double v, double lo, double hi) { return v < lo ? lo : (v > hi ? hi : v); }

// ---------------- modele du bateau (identique a Boat.step de core.py) ----------------
struct Boat {
  double x = 5, y = 5, psi = 0, u = 0, r = 0;
  double mass = 8, inertia = 0.8, drag = 10, yaw_drag = 1.2, arm = 0.18;
  void step(double left, double right, double dt, double cx = 0, double cy = 0) {
    left = clip(left, -5, 5);
    right = clip(right, -5, 5);
    u += dt * (left + right - drag * u) / mass;
    r += dt * (arm * (right - left) - yaw_drag * r) / inertia;
    psi = wrap(psi + dt * r);
    x += dt * (u * cos(psi) + cx);
    y += dt * (u * sin(psi) + cy);
  }
};

// ---------------- guidage LOS + PD (identique a Simulation.guidance) ----------------
struct Guidance {
  double kp = 2.0, kd = 0.8, lookahead = 3.0, accept = 1.0;
  int index = 0;
  double sx = 5, sy = 5;
  double cross = 0, herr = 0;
  bool finished() const { return index >= N_WP; }

  // pos = position mesuree (x,y) ; psi, r, u = cap, vitesse de lacet, vitesse d'avance
  void compute(double px, double py, double psi, double r, double u, double* left, double* right) {
    *left = 0; *right = 0;
    if (index >= N_WP) return;
    double tx = WPS[index][0], ty = WPS[index][1];
    double dist = hypot(px - tx, py - ty);
    if (dist < accept) {
      sx = tx; sy = ty; index++;
      if (index >= N_WP) return;
      tx = WPS[index][0]; ty = WPS[index][1];
    }
    double dx = tx - sx, dy = ty - sy;
    double len = hypot(dx, dy);
    double ux = dx / (len > 1e-9 ? len : 1e-9), uy = dy / (len > 1e-9 ? len : 1e-9);
    double along = (px - sx) * ux + (py - sy) * uy;
    double a = clip(along + lookahead, 0, len);
    double aimx = sx + a * ux, aimy = sy + a * uy;
    cross = ux * (py - sy) - uy * (px - sx);
    double desired = atan2(aimy - py, aimx - px);
    double e = wrap(desired - psi);
    herr = e;
    double moment = clip(kp * e - kd * r, -1.5, 1.5);
    double speed = 0.6 * fmax(0.0, cos(e));
    double force = clip(10.0 * speed + 3.0 * (speed - u), 0, 8);
    double l = (force - moment / 0.18) / 2.0;
    double rr = (force + moment / 0.18) / 2.0;
    double m = fmax(fabs(l), fabs(rr)) / 5.0;
    double scale = m > 1.0 ? m : 1.0;
    *left = l / scale;
    *right = rr / scale;
  }
};

// ---------------- etats et securites (memes regles que Simulation.step / command) ------
enum Mode { MANUAL = 0, AUTO = 1, SAFE = 2 };
enum Reason { RS_NONE = 0, RS_ESTOP, RS_LINK, RS_BATTERY, RS_OBSTACLE, RS_GEOFENCE };
inline const char* modeName(int m) { return m == AUTO ? "AUTO" : (m == SAFE ? "SAFE" : "MANUAL"); }
inline const char* reasonName(int r) {
  switch (r) {
    case RS_ESTOP: return "ESTOP";
    case RS_LINK: return "LINK";
    case RS_BATTERY: return "BATTERY";
    case RS_OBSTACLE: return "OBSTACLE";
    case RS_GEOFENCE: return "GEOFENCE";
    default: return "-";
  }
}

struct Supervisor {
  int mode = MANUAL, reason = RS_NONE;
  bool estop = false, link_ok = true, obstacle = false;
  double soc = 1.0;           // etat de charge estime (0..1)
  double last_heartbeat = 0;  // temps (s) du dernier signal de liaison valide
  double manual_l = 0, manual_r = 0;

  // Reproduit Simulation.command() : AUTO/MANUAL refuses si ARRET D'URGENCE verrouille.
  void command(int wanted, bool reset = false) {
    if (reset && link_ok && soc > 0.20 && !obstacle) {
      estop = false; mode = MANUAL; manual_l = manual_r = 0;
    }
    if ((wanted == AUTO || wanted == MANUAL) && !estop) mode = wanted;
  }
  void press_estop() { estop = true; }

  // Reproduit la logique "unsafe" de Simulation.step : 1 pas de commande (dt).
  // Retourne true si la poussee doit etre forcee a zero.
  bool evaluate(double now, double x, double y) {
    if (link_ok) last_heartbeat = now;
    bool geofence_ok = (x > 1 && x < 59 && y > 1 && y < 39);
    bool unsafe = estop || (now - last_heartbeat > 1.0) || soc < 0.20 || obstacle || !geofence_ok;
    if (unsafe) {
      mode = SAFE;
      reason = estop ? RS_ESTOP : (now - last_heartbeat > 1.0) ? RS_LINK
             : (soc < 0.20) ? RS_BATTERY : obstacle ? RS_OBSTACLE : RS_GEOFENCE;
    } else if (mode != SAFE) {
      reason = RS_NONE;   // V2 : la raison est effacee des qu'on n'est plus en SAFE
    }
    return unsafe;
  }
};

}  // namespace aq
