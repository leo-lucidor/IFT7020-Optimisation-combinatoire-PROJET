#!/usr/bin/env python3
"""Synthèse d'un CSV produit par scripts/lancer_lot.py (tableaux Markdown et figures).

    python scripts/analyser_lot.py results/phase2/passage_echelle.csv -o results/phase2/

Écrit :
- <nom>_synthese.md : par instance, pour chaque (configuration, solveur) : statut, sauvés,
  écart à la borne, makespan, temps jusqu'à la meilleure solution ; puis la « taille de
  rupture » de chaque méthode (plus grande grille où elle trouve une solution, où elle
  prouve l'optimum, où elle atteint la meilleure valeur connue) ;
- <nom>_qualite.png : écart des sauvés à la meilleure solution connue en fonction du
  nombre de cellules ;
- <nom>_temps.png : temps jusqu'à la meilleure solution (ou temps limite) en fonction du
  nombre de cellules.

La meilleure valeur connue d'une instance est le meilleur objectif valide (contrôle OK)
toutes méthodes confondues. On en déduit ses sauvés et son makespan ; l'écart d'une
méthode est donné séparément sur les sauvés (relatif) et sur le makespan (en pas).
"""

import argparse
import os

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

ABREV = {"OPTIMAL": "opt", "SATISFAIT": "sat", "INCONNU": "—", "INSATISFAISABLE": "insat",
         "ERREUR": "err"}


def charger(chemin):
    d = pd.read_csv(chemin)
    d["methode"] = d["config"] + " / " + d["solveur"].str.replace(" (API)", "", regex=False)
    ok = d["controle"].eq("OK")
    d.loc[~ok, ["sauves", "makespan_pas", "objectif"]] = None
    meilleur = d[ok].groupby("instance")["objectif"].max()
    d["meilleur_connu"] = d["instance"].map(meilleur)
    d["ecart_meilleur"] = (d["meilleur_connu"] - d["objectif"]) / d["meilleur_connu"]
    d["atteint"] = d["objectif"].eq(d["meilleur_connu"])
    # écarts séparés : sauvés (relatif) et makespan (en pas, à la meilleure solution connue)
    K1 = d["K"] + 1
    best_s = d["meilleur_connu"].floordiv(K1) + (d["meilleur_connu"].mod(K1) > 0)
    best_mk = best_s * K1 - d["meilleur_connu"]
    d["ecart_sauves"] = (best_s - d["sauves"]) / best_s
    # makespan comparé seulement quand la méthode sauve autant que la meilleure solution
    d["ecart_mk"] = (d["makespan_pas"] - best_mk).where(d["sauves"].eq(best_s))
    d["taille"] = d["rows"].astype(str) + "×" + d["cols"].astype(str)
    return d


def cellule(l):
    if pd.isna(l["sauves"]):
        return ABREV.get(l["statut"], l["statut"])
    t = l["temps_derniere_sol_s"]
    t = f"{t:.0f}" if pd.notna(t) else "?"
    s = f"{int(l['sauves'])} / {int(l['makespan_pas'])} ({t} s)"
    if l["statut"] == "OPTIMAL":
        s = f"**{s}**"
    return s


def synthese(d, chemin_md, titre):
    lignes = [f"# {titre}", "",
              "Cellule : sauvés / makespan en pas (temps jusqu'à la meilleure solution). "
              "**Gras** : optimum prouvé. « — » : aucune solution dans le temps limite. "
              "Borne : borne supérieure des sauvés (capacités d'arcs ignorées).", ""]
    methodes = sorted(d["methode"].unique())
    ordre = d.sort_values(["N", "instance"])["instance"].unique()
    lignes.append("| Instance | N | K | borne | " + " | ".join(methodes) + " |")
    lignes.append("|---|---|---|---|" + "---|" * len(methodes))
    for inst in ordre:
        di = d[d["instance"] == inst]
        l0 = di.iloc[0]
        cases = []
        for m in methodes:
            dm = di[di["methode"] == m]
            cases.append(cellule(dm.iloc[0]) if len(dm) else "")
        lignes.append(f"| {inst} | {l0['N']} | {l0['K']} | {l0['borne']} | " + " | ".join(cases) + " |")

    lignes += ["", "## Taille de rupture", "",
               "Plus grand nombre de cellules N où la méthode : trouve une solution valide sur "
               "toutes les instances de cette taille ; prouve l'optimum sur toutes ; atteint la "
               "meilleure valeur connue sur toutes. Écarts moyens à la meilleure solution "
               "connue, sur les instances où la méthode a une solution : sauvés (%) et "
               "makespan (pas, seulement quand elle sauve autant que la meilleure).", "",
               "| Méthode | solution | optimum prouvé | meilleure valeur | écart sauvés | "
               "écart makespan | temps compil. max (s) |", "|---|---|---|---|---|---|---|"]
    for m in methodes:
        dm = d[d["methode"] == m]

        def plus_grand(cond):
            par_n = dm.assign(c=cond(dm)).groupby("N")["c"].all()
            ok = par_n[par_n]
            return int(ok.index.max()) if len(ok) else 0

        sol = plus_grand(lambda x: x["sauves"].notna())
        opt = plus_grand(lambda x: x["statut"].eq("OPTIMAL"))
        best = plus_grand(lambda x: x["atteint"])
        es, em = dm["ecart_sauves"].mean(), dm["ecart_mk"].mean()
        comp = dm["temps_compilation_s"].max()
        es = f"{es:.2%}" if pd.notna(es) else "—"
        em = f"{em:+.1f}" if pd.notna(em) else "—"
        comp = f"{comp:.1f}" if pd.notna(comp) else "—"
        lignes.append(f"| {m} | {sol or '—'} | {opt or '—'} | {best or '—'} | {es} | {em} | "
                      f"{comp} |")
    with open(chemin_md, "w", encoding="utf-8") as f:
        f.write("\n".join(lignes) + "\n")


def figures(d, prefixe):
    methodes = sorted(d["methode"].unique())
    styles = ["o-", "s-", "^-", "D-", "v-", "P-", "X-", "*-", "o--", "s--", "^--", "D--"]
    g = d.groupby(["methode", "N"]).agg(ecart=("ecart_sauves", "mean"),
                                        resolu=("sauves", lambda s: s.notna().mean()),
                                        temps=("temps_derniere_sol_s", "mean"),
                                        limite=("temps_limite", "max")).reset_index()
    fig, ax = plt.subplots(figsize=(7, 4.2))
    for i, m in enumerate(methodes):
        gm = g[(g["methode"] == m) & g["ecart"].notna()]
        if len(gm):
            ax.plot(gm["N"], 100 * gm["ecart"], styles[i % len(styles)], label=m, ms=4, lw=1.2,
                    color=plt.cm.tab20(i % 20))
    ax.set_xscale("log")
    ax.set_xlabel("nombre de cellules N (échelle log)")
    ax.set_ylabel("écart des sauvés à la meilleure solution connue (%)")
    ax.set_title("Qualité des solutions (méthodes sans solution : absentes)", fontsize=10)
    ax.grid(alpha=0.3)
    ax.legend(fontsize=6.5, ncol=2)
    fig.tight_layout()
    fig.savefig(prefixe + "_qualite.png", dpi=160)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(7, 4.2))
    for i, m in enumerate(methodes):
        gm = g[(g["methode"] == m) & g["temps"].notna()]
        if len(gm):
            ax.plot(gm["N"], gm["temps"], styles[i % len(styles)], label=m, ms=4, lw=1.2,
                    color=plt.cm.tab20(i % 20))
    ax.axhline(d["temps_limite"].max(), color="#888", ls="--", lw=1, label="temps limite")
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlabel("nombre de cellules N (échelle log)")
    ax.set_ylabel("temps jusqu'à la meilleure solution (s)")
    ax.grid(alpha=0.3)
    ax.legend(fontsize=6.5, ncol=2)
    fig.tight_layout()
    fig.savefig(prefixe + "_temps.png", dpi=160)
    plt.close(fig)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("csv")
    ap.add_argument("-o", "--dossier", default=None)
    ap.add_argument("--titre", default=None)
    a = ap.parse_args(argv)
    d = charger(a.csv)
    nom = os.path.splitext(os.path.basename(a.csv))[0]
    dossier = a.dossier or os.path.dirname(os.path.abspath(a.csv))
    os.makedirs(dossier, exist_ok=True)
    prefixe = os.path.join(dossier, nom)
    synthese(d, prefixe + "_synthese.md", a.titre or f"Synthèse de {os.path.basename(a.csv)}")
    figures(d, prefixe)
    print(f"{prefixe}_synthese.md\n{prefixe}_qualite.png\n{prefixe}_temps.png")


if __name__ == "__main__":
    main()
