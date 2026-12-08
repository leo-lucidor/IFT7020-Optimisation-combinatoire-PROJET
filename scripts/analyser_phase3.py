#!/usr/bin/env python3
"""Analyse de la campagne de la phase 3 (étapes 19-20 du plan).

    python scripts/analyser_phase3.py results/phase3/campagne_t120.csv -o results/phase3/analyse_t120

Complète scripts/analyser_lot.py (une ligne par lancement) avec ce que demande le protocole
(results/phase3/PROTOCOLE.md) :

1. méthodes : par taille de grille, agrégé sur les 3 vents et les graines (médiane) :
   % évacués, écart des sauvés à la meilleure solution connue, makespan en minutes, temps
   jusqu'à la meilleure solution, part des lancements avec solution et avec optimum prouvé ;
2. résolution : à vitesse de feu fixe, meilleure solution connue par instance (% évacués,
   makespan en minutes) et temps de la méthode la plus rapide à l'atteindre, en fonction de
   k ; la grille de Zhou (cellule = vitesse × 6 h, soit k = SPEED/4) est repérée ;
3. variantes (12×12, vitesse 2) comparées à l'instance de base du même vent ;
4. graines : dispersion de l'objectif entre graines pour CP-SAT et la LNS.

On compare des pourcentages d'évacués et des makespans en minutes, pas des nombres bruts :
la population menacée et la durée d'un pas changent avec k.
"""

import argparse
import os
import re

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

SPEED = {1: 4, 2: 12, 3: 24, 4: 36}  # chaînes/h, comme models/grid/scenario.dzn
NOMS = {"A+redondante=false+anti_echange=false": "A"}
ORDRE = ["A / chuffed", "A / cp-sat", "AL / highs", "B / chuffed", "B / cp-sat", "LNS / cp-sat"]


def k_zhou(vitesse):
    """Règle de Zhou : côté de cellule = vitesse × 6 h ; un bloc = 24 chaînes."""
    return SPEED[vitesse] * 6 // 24


CLE = ["instance", "config", "solveur", "graine", "temps_limite"]


def charger(chemin, remplacements=()):
    d = pd.read_csv(chemin)
    for r in remplacements:  # lancements refaits (ex. seuls, après manque de mémoire)
        n = pd.read_csv(r)
        d = pd.concat([d.merge(n[CLE], on=CLE, how="left", indicator=True)
                       .query("_merge == 'left_only'").drop(columns="_merge"), n],
                      ignore_index=True)
    d["config"] = d["config"].replace(NOMS)
    d["solveur"] = d["solveur"].str.replace(" (API)", "", regex=False)
    d["methode"] = d["config"] + " / " + d["solveur"]
    ok = d["controle"].eq("OK")
    d.loc[~ok, ["sauves", "makespan_pas", "makespan_min", "objectif"]] = None
    m = d["instance"].str.extract(r"grille_(\d+)x\d+_([A-Z]+)_v(\d)(?:_(\w+))?")
    d["n"], d["vent"], d["vitesse"], d["variante"] = (m[0].astype(int), m[1],
                                                      m[2].astype(int), m[3].fillna("base"))
    meilleur = d[ok].groupby("instance")["objectif"].max()
    d["meilleur"] = d["instance"].map(meilleur)
    K1 = d["K"] + 1
    d["best_sauves"] = -(-d["meilleur"] // K1)
    d["best_mk"] = d["best_sauves"] * K1 - d["meilleur"]
    d["pct_evac"] = 100 * d["sauves"] / d["population"]
    d["ecart_sauves"] = 100 * (d["best_sauves"] - d["sauves"]) / d["best_sauves"]
    d["atteint"] = d["objectif"].eq(d["meilleur"])
    d["temps_meilleure"] = d["temps_derniere_sol_s"].where(d["sauves"].notna())
    return d


def md(df, floatfmt="{:.1f}"):
    cols = list(df.columns)
    lignes = ["| " + " | ".join(map(str, cols)) + " |", "|" + "---|" * len(cols)]
    for _, r in df.iterrows():
        cel = []
        for c in cols:
            v = r[c]
            if isinstance(v, float):
                cel.append("—" if pd.isna(v) else floatfmt.format(v))
            else:
                cel.append(str(v))
        lignes.append("| " + " | ".join(cel) + " |")
    return "\n".join(lignes)


def tableau_methodes(d):
    base = d[d["variante"].eq("base")]
    g = base.groupby(["n", "methode"])
    t = pd.DataFrame({
        "lancements": g.size(),
        "avec solution (%)": 100 * g["sauves"].apply(lambda s: s.notna().mean()),
        "optimum prouvé (%)": 100 * g["statut"].apply(lambda s: s.eq("OPTIMAL").mean()),
        "meilleure valeur atteinte (%)": 100 * g["atteint"].mean(),
        "évacués (%) méd.": g["pct_evac"].median(),
        "écart sauvés (%) méd.": g["ecart_sauves"].median(),
        "makespan (min) méd.": g["makespan_min"].median(),
        "temps meilleure sol. (s) méd.": g["temps_meilleure"].median(),
    }).reset_index()
    t["taille"] = t["n"].astype(str) + "×" + t["n"].astype(str)
    t["o"] = t["methode"].map({m: i for i, m in enumerate(ORDRE)}).fillna(99)
    t = t.sort_values(["n", "o"]).drop(columns=["o", "n"])
    return t[["taille"] + [c for c in t.columns if c != "taille"]]


def tableau_resolution(d):
    base = d[d["variante"].eq("base") & d["sauves"].notna()]
    lignes = []
    for inst, g in base.groupby("instance"):
        best = g[g["atteint"]]
        r = g.iloc[0]
        rapide = best.sort_values("temps_meilleure").iloc[0]
        b = g[g["methode"].eq("B / cp-sat")]
        lignes.append({"vitesse": r["vitesse"], "k": r["k"], "n": r["n"], "vent": r["vent"],
                       "pop": r["population"], "évacués (%)": 100 * r["best_sauves"] / r["population"],
                       "makespan (min)": r["best_mk"] * r["pas_min"],
                       "méthode la plus rapide": rapide["methode"],
                       "temps (s)": rapide["temps_meilleure"],
                       "optimum prouvé": "oui" if g["statut"].eq("OPTIMAL").any() else "non",
                       "B cp-sat : évacués (%)": b["pct_evac"].median(),
                       "B cp-sat : makespan (min)": b["makespan_min"].median()})
    t = pd.DataFrame(lignes)
    agg = t.groupby(["vitesse", "k", "n"]).agg(**{
        "évacués (%) moy.": ("évacués (%)", "mean"),
        "makespan (min) moy.": ("makespan (min)", "mean"),
        "temps (s) méd.": ("temps (s)", "median"),
        "B cp-sat : évacués (%) moy.": ("B cp-sat : évacués (%)", "mean"),
        "B cp-sat : makespan (min) moy.": ("B cp-sat : makespan (min)", "mean"),
        "instances avec optimum prouvé": ("optimum prouvé", lambda s: f"{(s == 'oui').sum()}/{len(s)}"),
    }).reset_index()
    agg["grille"] = agg["n"].astype(str) + "×" + agg["n"].astype(str) + agg.apply(
        lambda r: " (Zhou)" if r["k"] == k_zhou(r["vitesse"]) else "", axis=1)
    agg = agg.sort_values(["vitesse", "k"], ascending=[True, False])
    return t, agg[["vitesse", "grille", "k"] + [c for c in agg.columns
                                                if c not in ("vitesse", "grille", "k", "n")]]


def tableau_variantes(d):
    v = d[d["n"].eq(12) & d["vitesse"].eq(2)]
    g = v.groupby(["variante", "methode"])
    t = pd.DataFrame({
        "évacués (%) méd.": g["pct_evac"].median(),
        "écart sauvés (%) méd.": g["ecart_sauves"].median(),
        "makespan (min) méd.": g["makespan_min"].median(),
        "optimum prouvé (%)": 100 * g["statut"].apply(lambda s: s.eq("OPTIMAL").mean()),
        "temps meilleure sol. (s) méd.": g["temps_meilleure"].median(),
    }).reset_index()
    t["o"] = t["methode"].map({m: i for i, m in enumerate(ORDRE)}).fillna(99)
    return t.sort_values(["variante", "o"]).drop(columns="o")


def tableau_graines(d):
    s = d[d["solveur"].eq("cp-sat") & d["objectif"].notna()]
    lignes = []
    for (m, inst), g in s.groupby(["methode", "instance"]):
        if len(g) < 2:
            continue
        o, t = g["objectif"], g["temps_meilleure"]
        lignes.append({"methode": m, "obj": (o.max() - o.min()) / o.max() * 100,
                       "differe": o.nunique() > 1, "sauves_differe": g["sauves"].nunique() > 1,
                       "t_rel": (t.max() - t.min()) / max(t.median(), 1e-9) * 100})
    t = pd.DataFrame(lignes)
    return t.groupby("methode").agg(**{
        "instances": ("obj", "size"),
        "objectif différent entre graines": ("differe", "sum"),
        "sauvés différents entre graines": ("sauves_differe", "sum"),
        "écart d'objectif max (%)": ("obj", "max"),
        "écart de temps max-min / médiane (%), médiane": ("t_rel", "median"),
    }).reset_index()


def figures(d, res, sortie):
    base = d[d["variante"].eq("base")]
    for col, titre, fichier, ylab in [
            ("ecart_sauves", "Écart des sauvés à la meilleure solution connue", "methodes_qualite.png",
             "écart (%), médiane"),
            ("temps_meilleure", "Temps jusqu'à la meilleure solution", "methodes_temps.png",
             "temps (s), médiane")]:
        fig, ax = plt.subplots(figsize=(7, 4.2))
        for m in ORDRE:
            s = base[base["methode"].eq(m)].groupby("n")[col].median()
            if len(s):
                ax.plot(s.index * s.index, s.values, marker="o", label=m)
        ax.set_xscale("log")
        ax.set_xlabel("nombre de cellules (échelle log)")
        ax.set_ylabel(ylab)
        ax.set_title(titre)
        ax.grid(alpha=.3)
        ax.legend(fontsize=8)
        fig.tight_layout()
        fig.savefig(os.path.join(sortie, fichier), dpi=150)
        plt.close(fig)

    fig, axes = plt.subplots(1, 2, figsize=(9, 3.8))
    for v, g in res.groupby("vitesse"):
        g = g.groupby(["k", "n"]).mean(numeric_only=True).reset_index().sort_values("k", ascending=False)
        for ax, col, lab in [(axes[0], "évacués (%)", "évacués (%)"),
                             (axes[1], "makespan (min)", "makespan (min)")]:
            l, = ax.plot(g["n"], g[col], marker="o", label=f"vitesse {v} ({SPEED[v]} ch/h), meilleure solution")
            bcol = "B cp-sat : " + col
            ax.plot(g["n"], g[bcol], ls="--", marker="x", color=l.get_color(),
                    label=f"vitesse {v}, B / CP-SAT")
            z = g[g["k"].eq(k_zhou(v))]
            ax.scatter(z["n"], z[col], s=160, facecolors="none", edgecolors="k", zorder=3)
            ax.set_xlabel("grille (n × n)")
            ax.set_ylabel(lab)
            ax.grid(alpha=.3)
    axes[0].legend(fontsize=8)
    fig.suptitle("Effet de la résolution (meilleure solution, moyenne des 3 vents ; tirets = B / CP-SAT ; cercle = grille de Zhou)",
                 fontsize=9)
    fig.tight_layout()
    fig.savefig(os.path.join(sortie, "resolution.png"), dpi=150)
    plt.close(fig)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("csv")
    ap.add_argument("-o", "--sortie", required=True)
    ap.add_argument("--remplacer", nargs="*", default=[],
                    help="CSV de lancements refaits qui remplacent ceux du CSV principal")
    a = ap.parse_args(argv)
    os.makedirs(a.sortie, exist_ok=True)
    d = charger(a.csv, a.remplacer)
    res, agg = tableau_resolution(d)
    parties = [
        f"# Analyse de la campagne de la phase 3 ({os.path.basename(a.csv)})\n",
        f"{len(d)} lancements, {d['instance'].nunique()} instances, "
        f"{int(d['controle'].eq('OK').sum())} solutions validées par le vérificateur, "
        f"{int((d['sauves'].isna()).sum())} sans solution, "
        f"{int(d['controle'].str.startswith('ÉCHEC', na=False).sum())} refusées.\n",
        "## 1. Méthodes par taille (plan principal, médiane sur vents et graines)\n",
        md(tableau_methodes(d)),
        "\n## 2. Effet de la résolution (meilleure solution connue par instance)\n",
        md(agg),
        "\nDétail par instance :\n",
        md(res.sort_values(["vitesse", "k", "vent"], ascending=[True, False, True])),
        "\n## 3. Variantes (12×12, vitesse 2)\n",
        md(tableau_variantes(d)),
        "\n## 4. Dispersion entre graines (CP-SAT, LNS)\n",
        md(tableau_graines(d), "{:.2f}"),
    ]
    with open(os.path.join(a.sortie, "analyse.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(parties) + "\n")
    figures(d, res, a.sortie)
    print(os.path.join(a.sortie, "analyse.md"))


if __name__ == "__main__":
    main()
