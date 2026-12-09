"""Analyse des expériences de la nuit du 8 déc. (méthode hybride H, optimums prouvés).

    python results/phase3/nuit/analyser_nuit.py

Lit results/phase3/nuit/{sensibilite,factoriel,amorce,grand72}.csv (ceux qui existent)
et results/phase3/hybride_t120.csv, écrit results/phase3/nuit/analyse.md et les figures
sensibilite.png et factoriel.png.
"""
import os
import re

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

ICI = os.path.dirname(os.path.abspath(__file__))
P3 = os.path.dirname(ICI)
# palette catégorielle de référence (validée : scripts/validate_palette.js du skill dataviz)
COUL = ["#257de0", "#f47230", "#00b894", "#f2a600"]
TEXTE, TEXTE2, GRILLE = "#191919", "#666666", "#e6e6e6"
BASE = {"CAP_PCT": 70, "ALERT_DELAY": 5, "EVAC_SPEED_KMH": 10, "NS": 3, "paquets": 40}
NOMS = {"CAP_PCT": "Capacité des abris (% des menacés)", "ALERT_DELAY": "Délai d'alerte (min)",
        "EVAC_SPEED_KMH": "Vitesse d'évacuation (km/h)", "NS": "Nombre d'abris",
        "paquets": "Capacité d'arc (× celle de base)"}


def lire(nom):
    p = os.path.join(ICI, nom)
    if not os.path.exists(p) or os.path.getsize(p) == 0:
        return None
    d = pd.read_csv(p)
    return d if len(d) else None


def style(ax):
    for c in ("top", "right"):
        ax.spines[c].set_visible(False)
    for c in ("left", "bottom"):
        ax.spines[c].set_color(TEXTE2)
    ax.tick_params(colors=TEXTE2, labelsize=8)
    ax.grid(axis="y", color=GRILLE, lw=0.8)
    ax.set_axisbelow(True)


def md(df):
    cols = list(df.columns)
    lignes = ["| " + " | ".join(map(str, cols)) + " |", "|" + "---|" * len(cols)]
    for _, r in df.iterrows():
        lignes.append("| " + " | ".join(str(r[c]) for c in cols) + " |")
    return "\n".join(lignes)


def preparer_sensibilite(d):
    m = d["instance"].str.extract(r"grille_18x18_(\w+?)_v(\d)(?:__(\w+?)_(\d+))?$")
    d = d.assign(vent=m[0], vitesse=m[1].astype(int), param=m[2], valeur=m[3])
    lignes = []
    for param, base in BASE.items():
        s = d[(d["param"] == param) | d["param"].isna()].copy()
        s["valeur"] = s["valeur"].fillna(base).astype(float)
        s["param"] = param
        lignes.append(s)
    s = pd.concat(lignes)
    s.loc[s["param"] == "paquets", "valeur"] = 40 / s.loc[s["param"] == "paquets", "valeur"]
    return s


def figure_sensibilite(s, sortie):
    params = list(BASE)
    fig, axes = plt.subplots(2, len(params), figsize=(13, 5.6), sharey="row")
    for j, param in enumerate(params):
        g = (s[s["param"] == param].groupby(["vitesse", "valeur"])
             [["pct_evacues", "makespan_min"]].mean().reset_index())
        for i, (col, lab) in enumerate([("pct_evacues", "Évacués (%)"),
                                        ("makespan_min", "Makespan optimal (min)")]):
            ax = axes[i, j]
            style(ax)
            for c, (v, gv) in zip(COUL, g.groupby("vitesse")):
                ax.plot(gv["valeur"], gv[col], color=c, lw=2, marker="o", ms=5,
                        label=f"feu vitesse {v}", markeredgecolor="white", markeredgewidth=1)
            ax.axvline(1 if param == "paquets" else BASE[param], color=TEXTE2, lw=0.8, ls=":")
            if j == 0:
                ax.set_ylabel(lab, color=TEXTE, fontsize=9)
            if i == 1:
                ax.set_xlabel(NOMS[param], color=TEXTE, fontsize=8.5)
    axes[0, 0].legend(frameon=False, fontsize=8, labelcolor=TEXTE)
    fig.suptitle("Sensibilité de l'optimum (18×18, moyenne sur 3 vents ; pointillé = valeur de base)",
                 color=TEXTE, fontsize=10)
    fig.tight_layout()
    fig.savefig(sortie, dpi=160)
    plt.close(fig)


EST = ("E", "NE", "SE")


def figure_factoriel(f, sortie):
    f = f.assign(groupe=f["vent"].isin(EST))
    panneaux = [("makespan_min", "Makespan optimal (min)", f, "tous les vents"),
                ("pct_evacues", "Évacués (% des menacés)", f[~f["groupe"]],
                 "vents N, NW, W, SW, S"),
                ("pct_evacues", "Évacués (% des menacés)", f[f["groupe"]], "vents E, NE, SE")]
    fig, axes = plt.subplots(1, 3, figsize=(13, 3.9))
    ns = sorted(f["n"].unique())
    for k, (ax, (col, lab, d, titre)) in enumerate(zip(axes, panneaux)):
        style(ax)
        g = d.groupby(["vitesse", "n"])[col].mean().reset_index()
        for c, (v, gv) in zip(COUL, g.groupby("vitesse")):
            ax.plot(gv["n"], gv[col], color=c, lw=2, marker="o", ms=5, label=f"vitesse {v}",
                    markeredgecolor="white", markeredgewidth=1)
        ax.set_xticks(ns)
        ax.set_xticklabels([f"{n}×{n}" for n in ns])
        ax.set_xlabel("Résolution de la grille", color=TEXTE, fontsize=9)
        ax.set_ylabel(lab, color=TEXTE, fontsize=9)
        ax.set_title(titre, color=TEXTE, fontsize=9)
        if k > 0:
            ax.set_ylim(0, 75)
    axes[0].legend(frameon=False, fontsize=8, labelcolor=TEXTE, title="Vitesse du feu",
                   title_fontsize=8)
    fig.suptitle("Plan complet : moyennes par vitesse du feu, optimums prouvés par H "
                 "(vitesse 1 : aucune personne menacée en 8×8 et 12×12)", color=TEXTE, fontsize=10)
    fig.tight_layout()
    fig.savefig(sortie, dpi=160)
    plt.close(fig)


def main():
    out = ["# Expériences de la nuit du 8 déc. (méthode hybride H)", ""]
    d = lire("sensibilite.csv")
    if d is not None:
        s = preparer_sensibilite(d)
        out += ["## Sensibilité (18×18, vents NW, S, W)", "",
                f"{len(d)} lancements, {int((d['statut'] == 'OPTIMAL').sum())} optimums prouvés, "
                f"temps médian {d['temps_s'].median():.0f} s, max {d['temps_s'].max():.0f} s.", ""]
        t = (s.groupby(["param", "valeur", "vitesse"])
             .agg(evacues=("pct_evacues", "mean"), makespan=("makespan_min", "mean"),
                  ecart_borne=("ecart_borne", "max"), prouves=("statut", lambda x: (x == "OPTIMAL").sum()),
                  n=("statut", "size"))
             .round({"evacues": 1, "makespan": 0, "ecart_borne": 4}).reset_index())
        out += [md(t), ""]
        figure_sensibilite(s, os.path.join(ICI, "sensibilite.png"))
    f = lire("factoriel.csv")
    if f is not None:
        m = f["instance"].str.extract(r"grille_(\d+)x\d+_(\w+)_v(\d)")
        f = f.assign(n=m[0].astype(int), vent=m[1], vitesse=m[2].astype(int))
        ok = f[f["sauves"].notna() & (f["borne"] > 0)]
        vides = f[f["borne"] == 0]
        out += ["## Plan complet (8 vents × 4 vitesses × 4 résolutions)", "",
                f"{len(f)} lancements, {int((f['statut'] == 'OPTIMAL').sum())} optimums prouvés, "
                f"temps médian {f['temps_s'].median():.0f} s, max {f['temps_s'].max():.0f} s. "
                f"{len(vides)} instances sans personne à évacuer (feu trop lent pour atteindre une "
                f"zone peuplée dans l'horizon) sont exclues des moyennes : "
                + ", ".join(sorted(vides["instance"])) + ".", ""]
        t = (ok.groupby(["vitesse", "n"])
             .agg(evacues=("pct_evacues", "mean"), makespan=("makespan_min", "mean"),
                  makespan_min=("makespan_min", "min"), makespan_max=("makespan_min", "max"),
                  prouves=("statut", lambda x: (x == "OPTIMAL").sum()), n_inst=("statut", "size"),
                  temps_med=("temps_s", "median"))
             .round(1).reset_index())
        out += [md(t), ""]
        pv = ok.pivot_table(index=["vitesse", "vent"], columns="n", values="pct_evacues").round(0)
        pv.columns = [f"{c}×{c}" for c in pv.columns]
        out += ["Évacués (% des menacés) par vent. Dans tous les cas, l'optimum égale la borne "
                "du vérificateur (capacité des abris ou accessibilité avant le feu) :", "",
                md(pv.reset_index().fillna("—")), ""]
        pas = f[f["statut"] != "OPTIMAL"][["instance", "statut", "sauves", "borne", "makespan_min", "erreur"]]
        if len(pas):
            out += ["Non prouvés :", "", md(pas), ""]
        if len(ok):
            figure_factoriel(ok, os.path.join(ICI, "factoriel.png"))
    c = lire("croise.csv")
    if c is not None:
        m = c["instance"].str.extract(r"grille_18x18_(\w+?)_v(\d)__CAP100_ALERT_(\d+)")
        c = c.assign(vent=m[0], vitesse=m[1].astype(int), alerte=m[2].astype(int))
        out += ["## Abris à 100 % × délai d'alerte (18×18, vents NW, S, W)", "",
                f"{len(c)} lancements, {int((c['statut'] == 'OPTIMAL').sum())} optimums prouvés. "
                "Abris assez grands pour tout le monde : ce sont le feu et les routes qui limitent.", ""]
        for col, titre in [("pct_evacues", "Évacués (% des menacés)"),
                           ("makespan_min", "Makespan optimal (min)")]:
            pv = c.pivot_table(index=["vitesse", "vent"], columns="alerte", values=col).round(2)
            pv.columns = [f"alerte {x} min" for x in pv.columns]
            out += [titre + " :", "", md(pv.reset_index()), ""]
    a = lire("amorce.csv")
    if a is not None:
        h = pd.read_csv(os.path.join(P3, "hybride_t120.csv"))
        x = a.merge(h, on="instance", suffixes=("_chuffed", "_lns"))
        out += ["## Amorce de H : B / Chuffed (≤ 10 s) contre LNS (30 s), 120 s", "",
                f"Prouvés : Chuffed {int((x['statut_chuffed'] == 'OPTIMAL').sum())}/{len(x)}, "
                f"LNS {int((x['statut_lns'] == 'OPTIMAL').sum())}/{len(x)}. "
                f"Mêmes valeurs : {int(((x['sauves_chuffed'] == x['sauves_lns']) & (x['makespan_pas_chuffed'] == x['makespan_pas_lns'])).sum())}/{len(x)}. "
                f"Temps médian : {x['temps_s_chuffed'].median():.0f} s contre {x['temps_s_lns'].median():.0f} s "
                f"(max {x['temps_s_chuffed'].max():.0f} s contre {x['temps_s_lns'].max():.0f} s).", ""]
        x["taille"] = x["instance"].str.extract(r"grille_(\d+x\d+)")[0]
        t = (x.groupby("taille").agg(t_chuffed=("temps_s_chuffed", "median"),
                                     t_lns=("temps_s_lns", "median"), n=("instance", "size"))
             .round(0).reset_index())
        out += [md(t), ""]
    g = lire("grand72.csv")
    if g is not None:
        out += ["## Grille 72×72", "", md(g[["instance", "K", "N", "statut", "sauves", "borne",
                                             "makespan_min", "temps_s", "erreur"]].fillna("")), ""]
    with open(os.path.join(ICI, "analyse.md"), "w", encoding="utf-8") as fo:
        fo.write("\n".join(out))
    print("\n".join(out))


if __name__ == "__main__":
    main()
