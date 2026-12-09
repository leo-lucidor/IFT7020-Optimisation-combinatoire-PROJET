"""Instances des expériences de la nuit du 8 déc. (phase 3, suite).

1. Sensibilité (18×18, vents NW, S, W, vitesses 2 et 3), un paramètre à la fois autour
   du scénario de base : CAP_PCT, ALERT_DELAY, EVAC_SPEED_KMH, NS, capacité d'arc.
   -> results/phase3/instances/sensibilite/grille_18x18_<vent>_v<vit>__<param>_<val>.dzn
2. Plan factoriel complet : 8 vents × vitesses 1..4 × k ∈ {9, 6, 4, 3}.
   -> results/phase3/instances/factoriel/
3. Grille la plus fine : 72×72 (k = 1), vent NW, vitesse 2.
   -> results/phase3/instances/grand/

    python results/phase3/nuit/preparer_instances.py [sensibilite] [croise] [factoriel] [72]

4. (croise) Abris à 100 % × délai d'alerte 5 à 240 min, vitesses 3 et 4.
"""
import os
import re
import sys
import tempfile

RACINE = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
sys.path.insert(0, os.path.join(RACINE, "scripts"))
from generer_instance import generer, SCENARIO, PAQUETS_CIBLE  # noqa: E402

INST = os.path.join(RACINE, "results", "phase3", "instances")
# paramètre du scénario -> valeurs testées (valeur de base : 70, 5, 10, 3 ; paquets 40)
SENSIBILITE = {
    "CAP_PCT": [50, 85, 100],
    "ALERT_DELAY": [30, 60, 120],
    "EVAC_SPEED_KMH": [5, 20],
    "NS": [2, 5],
    "paquets": [20, 80],   # capacité d'arc = population / paquets (×2 et ÷2)
}


def scenario_modifie(param, val, **autres):
    with open(SCENARIO, encoding="utf-8") as f:
        sc = f.read()
    for prm, v in {param: val, **autres}.items():
        sc, n = re.subn(rf"^(\s*{prm}\s*=\s*)\d+", rf"\g<1>{v}", sc, flags=re.M)
        assert n == 1, prm
    t = tempfile.NamedTemporaryFile("w", suffix=".dzn", delete=False, encoding="utf-8")
    t.write(sc)
    t.close()
    return t.name


def un(k, dossier, vent, vit, nom, **kw):
    if os.path.exists(os.path.join(dossier, nom + ".dzn")):
        return
    try:
        generer(k, dossier, vent, vit, nom=nom, **kw)
        print("ok", nom, flush=True)
    except Exception as e:  # noqa: BLE001
        print("ÉCHEC", nom, str(e)[:200], flush=True)


def sensibilite():
    d = os.path.join(INST, "sensibilite")
    for param, vals in SENSIBILITE.items():
        for val in vals:
            sc = None if param == "paquets" else scenario_modifie(param, val)
            for vent in ("NW", "S", "W"):
                for vit in (2, 3):
                    nom = f"grille_18x18_{vent}_v{vit}__{param}_{val}"
                    kw = {"paquets_cible": val} if param == "paquets" else {"scenario": sc}
                    un(4, d, vent, vit, nom, **kw)
            if sc:
                os.unlink(sc)


def croise():
    """Abris à 100 % (ils ne limitent plus) × délai d'alerte, feux rapides (vitesses 3, 4)."""
    d = os.path.join(INST, "sensibilite")
    for alerte in (5, 30, 60, 120, 240):
        sc = scenario_modifie("ALERT_DELAY", alerte, CAP_PCT=100)
        for vent in ("NW", "S", "W"):
            for vit in (3, 4):
                un(4, d, vent, vit, f"grille_18x18_{vent}_v{vit}__CAP100_ALERT_{alerte}", scenario=sc)
        os.unlink(sc)


def factoriel():
    d = os.path.join(INST, "factoriel")
    for k in (9, 6, 4, 3):
        n = 72 // k
        for vent in ("NW", "W", "SW", "S", "SE", "E", "NE", "N"):
            for vit in (1, 2, 3, 4):
                un(k, d, vent, vit, f"grille_{n}x{n}_{vent}_v{vit}")


if __name__ == "__main__":
    quoi = sys.argv[1:] or ["sensibilite", "factoriel", "72"]
    if "sensibilite" in quoi:
        sensibilite()
    if "croise" in quoi:
        croise()
    if "factoriel" in quoi:
        factoriel()
    if "72" in quoi:
        un(1, os.path.join(INST, "grand"), "NW", 2, "grille_72x72_NW_v2")
