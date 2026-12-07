#!/usr/bin/env python3
"""Visualisation d'un plan d'évacuation (lot L4, étape 15).

Trois figures, pour le rapport et le débogage :

1. **carte** : temps d'arrivée du feu (couleur), population à évacuer, abris (étoiles,
   remplissage / capacité) et flux agrégés sur tout l'horizon (flèches d'épaisseur
   proportionnelle au nombre de personnes) ;
2. **instantanés** : quelques pas k ; cellules impraticables (feu + marge) en noir,
   personnes présentes (cercles bleus, plan rejoué pas à pas), mouvements du pas k
   (flèches), personnes restées dans une cellule rattrapée par le feu (croix rouges) ;
3. **courbe** : personnes à l'abri en fonction du temps (minutes), une courbe par
   solution, avec la capacité des abris et la borne supérieure des sauvés.

Usage :
    python scripts/visualiser.py inst.dzn par.dzn sol.json -o results/figures/plan
        -> plan_carte.png, plan_instantanes.png, plan_courbe.png
    python scripts/visualiser.py inst.dzn par.dzn a.json b.json --noms A,B -o comp --figures courbe
    python scripts/resoudre.py A inst.dzn par.dzn | python scripts/visualiser.py inst.dzn par.dzn - -o x
    python scripts/visualiser.py ... --gif            # animation pas à pas (plan_anim.gif)

La première solution sert aux figures 1 et 2 ; toutes servent à la courbe.
Le module relit l'instance avec le lecteur du vérificateur (aucune dépendance aux modèles).
"""

import argparse
import os
import sys
from collections import defaultdict

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.colors import ListedColormap  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from verificateur import Instance, lire_dzn, lire_solution  # noqa: E402

COULEUR_FLUX = "#1f4e9e"
COULEUR_ABRI = "#1a7f37"


# ---------------------------------------------------------------------------
# Rejouer un plan
# ---------------------------------------------------------------------------

def rejouer(inst, sol):
    """Occupation de chaque cellule à chaque pas et entrées dans les abris.

    Renvoie (occ, flux, entrees) avec occ[k][(l, c)] = personnes présentes au pas k,
    flux[k] = {((l,c), (l',c')): nb} partis pendant le pas k, entrees[k] = {j: nb}.
    Ceux qui ne bougent plus restent dans leur cellule (attente ou abandon).
    """
    K = inst.K
    flux = defaultdict(lambda: defaultdict(int))
    for k, u, v, nb in sol.get("mouvements", []):
        flux[k][(tuple(u), tuple(v))] += nb
    entrees = defaultdict(lambda: defaultdict(int))
    for k, j, nb in sol.get("arrivees", []):
        entrees[k][j] += nb
    occ = []
    courant = {(l, c): inst.pop[l - 1][c - 1] for (l, c) in inst.cellules()}
    for k in range(K + 1):
        occ.append(dict(courant))
        suivant = dict(courant)
        for j, nb in entrees[k].items():
            suivant[inst.abris[j - 1]] -= nb
        for (u, v), nb in flux[k].items():
            suivant[u] -= nb
            suivant[v] += nb
        courant = suivant
    return occ, flux, entrees


def courbe_sauves(inst, sol):
    """(minutes, cumul des personnes à l'abri) aux instants t_k."""
    par_pas = defaultdict(int)
    for k, _, nb in sol.get("arrivees", []):
        par_pas[k] += nb
    t = [inst.instant(k) for k in range(inst.K + 1)]
    return t, list(np.cumsum([par_pas[k] for k in range(inst.K + 1)]))


# ---------------------------------------------------------------------------
# Dessins
# ---------------------------------------------------------------------------

def _fond_feu(ax, inst, jamais):
    feu = np.array(inst.fire, dtype=float)
    masque = feu >= jamais
    feu_aff = np.ma.masked_where(masque, feu / 60.0)
    im = ax.imshow(feu_aff, cmap="YlOrRd_r", origin="upper",
                   extent=(0.5, inst.cols + 0.5, inst.rows + 0.5, 0.5))
    ax.imshow(np.ma.masked_where(~masque, np.ones_like(feu)), cmap=ListedColormap(["#e8f0e0"]),
              origin="upper", extent=(0.5, inst.cols + 0.5, inst.rows + 0.5, 0.5))
    return im


def _cadre(ax, inst, titre):
    ax.set_xlim(0.5, inst.cols + 0.5)
    ax.set_ylim(inst.rows + 0.5, 0.5)
    ax.set_aspect("equal")
    pas = max(1, inst.cols // 8)
    ax.set_xticks(range(1, inst.cols + 1, pas))
    ax.set_yticks(range(1, inst.rows + 1, pas))
    ax.set_xlabel("colonne")
    ax.set_ylabel("ligne")
    ax.set_title(titre, fontsize=10)


def _fleches(ax, aretes, max_nb, couleur=COULEUR_FLUX, largeur_max=6.0):
    for (u, v), nb in aretes.items():
        if nb <= 0:
            continue
        lw = 0.4 + largeur_max * nb / max_nb
        ax.annotate("", xy=(v[1] - 0.25 * (v[1] - u[1]), v[0] - 0.25 * (v[0] - u[0])),
                    xytext=(u[1] + 0.25 * (v[1] - u[1]), u[0] + 0.25 * (v[0] - u[0])),
                    arrowprops=dict(arrowstyle="-|>", color=couleur, lw=lw,
                                    mutation_scale=6 + 2 * lw, shrinkA=0, shrinkB=0,
                                    alpha=0.85))


def _abris(ax, inst, remplis=None, taille=260):
    for j, (l, c) in enumerate(inst.abris, start=1):
        ax.scatter([c], [l], marker="*", s=taille, c=COULEUR_ABRI, edgecolors="white",
                   linewidths=1.0, zorder=5)
        texte = f"{j}" if remplis is None else f"{j}: {remplis.get(j, 0)}/{inst.cap_abri[j - 1]}"
        ax.annotate(texte, (c, l), xytext=(4, 6), textcoords="offset points", fontsize=7,
                    color=COULEUR_ABRI, weight="bold", zorder=6,
                    bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="none", alpha=0.7))


def figure_carte(inst, sol, chemin, titre=""):
    jamais = max(max(l) for l in inst.fire)
    fig, ax = plt.subplots(figsize=(7.2, 6.2))
    im = _fond_feu(ax, inst, jamais)
    cb = fig.colorbar(im, ax=ax, shrink=0.8)
    cb.set_label("arrivée du feu (h)")
    # population à évacuer
    popmax = max(max(l) for l in inst.pop) or 1
    xs, ys, ss = [], [], []
    for (l, c) in inst.cellules():
        p = inst.pop[l - 1][c - 1]
        if p > 0:
            xs.append(c)
            ys.append(l)
            ss.append(15 + 300 * p / popmax)
    ax.scatter(xs, ys, s=ss, facecolors="none", edgecolors="#333333", linewidths=0.8, zorder=3,
               label="population à évacuer")
    # flux agrégés
    total = defaultdict(int)
    for _, u, v, nb in sol.get("mouvements", []):
        total[(tuple(u), tuple(v))] += nb
    if total:
        _fleches(ax, total, max(total.values()))
    remplis = defaultdict(int)
    for _, j, nb in sol.get("arrivees", []):
        remplis[j] += nb
    _abris(ax, inst, remplis)
    borne = inst.borne_sauves()
    _cadre(ax, inst, titre or (
        f"{sol.get('modele', '?')} / {sol.get('solveur', '?')} : {sol['sauves']} sauvés sur "
        f"{inst.total} (borne {borne}), makespan {sol['makespan_pas']} pas "
        f"= {sol.get('makespan_min', '?')} min"))
    ax.legend(loc="lower left", fontsize=7, framealpha=0.8)
    fig.tight_layout()
    fig.savefig(chemin, dpi=160)
    plt.close(fig)


def pas_choisis(inst, sol, n=4):
    mk = max(1, sol.get("makespan_pas", inst.K))
    return sorted({0} | {round(i * mk / (n - 1)) for i in range(1, n)})


def _instantane(ax, inst, sol, occ, flux, k, occmax, fluxmax):
    jamais = max(max(l) for l in inst.fire)
    _fond_feu(ax, inst, jamais)
    brule = np.array([[0 if inst.praticable((l, c), k) else 1 for c in range(1, inst.cols + 1)]
                      for l in range(1, inst.rows + 1)], dtype=float)
    ax.imshow(np.ma.masked_where(brule == 0, brule), cmap=ListedColormap(["#222222"]),
              origin="upper", alpha=0.85, extent=(0.5, inst.cols + 0.5, inst.rows + 0.5, 0.5))
    xs, ys, ss, xr, yr = [], [], [], [], []
    for (l, c), p in occ[k].items():
        if p <= 0:
            continue
        if inst.praticable((l, c), k):
            xs.append(c)
            ys.append(l)
            ss.append(10 + 250 * p / occmax)
        else:
            xr.append(c)
            yr.append(l)
    ax.scatter(xs, ys, s=ss, c="#3b82f6", alpha=0.75, edgecolors="white", linewidths=0.5,
               zorder=3)
    ax.scatter(xr, yr, marker="x", c="#dc2626", s=30, zorder=4)
    if k in flux:
        _fleches(ax, flux[k], fluxmax, largeur_max=3.5)
    abri_cumul = defaultdict(int)
    for kk, j, nb in sol.get("arrivees", []):
        if kk <= k:
            abri_cumul[j] += nb
    _abris(ax, inst, abri_cumul, taille=160)
    sauves = sum(abri_cumul.values())
    _cadre(ax, inst, f"pas {k} (t = {inst.instant(k)} min) : {sauves} à l'abri")


def figure_instantanes(inst, sol, chemin, pas=None):
    occ, flux, _ = rejouer(inst, sol)
    pas = pas or pas_choisis(inst, sol)
    occmax = max([max(o.values()) for o in occ] + [1])
    fluxmax = max([max(f.values()) for f in flux.values() if f] + [1])
    n = len(pas)
    cols = min(n, 4)
    lignes = (n + cols - 1) // cols
    fig, axes = plt.subplots(lignes, cols, figsize=(4.2 * cols, 4.0 * lignes), squeeze=False)
    for i, k in enumerate(pas):
        _instantane(axes[i // cols][i % cols], inst, sol, occ, flux, k, occmax, fluxmax)
    for i in range(n, lignes * cols):
        axes[i // cols][i % cols].axis("off")
    fig.suptitle("Noir : cellule impraticable (feu + marge). Bleu : personnes présentes. "
                 "Croix : personnes rattrapées. Flèches : mouvements du pas.", fontsize=9)
    fig.tight_layout()
    fig.savefig(chemin, dpi=140)
    plt.close(fig)


def figure_courbe(inst, sols, noms, chemin):
    fig, ax = plt.subplots(figsize=(6.4, 3.8))
    for sol, nom in zip(sols, noms):
        t, cumul = courbe_sauves(inst, sol)
        ax.step(t, cumul, where="post", lw=1.8,
                label=f"{nom} ({sol['sauves']}, mk {sol['makespan_pas']} pas)")
    ax.axhline(sum(inst.cap_abri), color="#888888", ls="--", lw=1, label="capacité des abris")
    ax.axhline(inst.borne_sauves(), color="#444444", ls=":", lw=1, label="borne des sauvés")
    ax.set_xlabel("temps depuis l'ignition (min)")
    ax.set_ylabel("personnes à l'abri")
    ax.set_xlim(inst.instant(0), inst.instant(inst.K))
    ax.grid(alpha=0.3)
    ax.legend(fontsize=7, loc="lower right")
    fig.tight_layout()
    fig.savefig(chemin, dpi=160)
    plt.close(fig)


def animation_gif(inst, sol, chemin, fps=3):
    from matplotlib.animation import FuncAnimation, PillowWriter
    occ, flux, _ = rejouer(inst, sol)
    occmax = max([max(o.values()) for o in occ] + [1])
    fluxmax = max([max(f.values()) for f in flux.values() if f] + [1])
    fin = min(inst.K, sol.get("makespan_pas", inst.K) + 2)
    fig, ax = plt.subplots(figsize=(5.5, 5.2))

    def dessiner(k):
        ax.clear()
        _instantane(ax, inst, sol, occ, flux, k, occmax, fluxmax)

    anim = FuncAnimation(fig, dessiner, frames=range(fin + 1))
    anim.save(chemin, writer=PillowWriter(fps=fps))
    plt.close(fig)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("instance")
    ap.add_argument("parametres")
    ap.add_argument("solutions", nargs="+", help="JSON (ou JSON Lines, '-' = stdin)")
    ap.add_argument("-o", "--sortie", required=True, help="préfixe des fichiers PNG")
    ap.add_argument("--noms", default="", help="noms des solutions pour la légende (a,b,...)")
    ap.add_argument("--figures", default="carte,instantanes,courbe")
    ap.add_argument("--pas", default="", help="pas des instantanés, ex. 0,3,6,9")
    ap.add_argument("--titre", default="")
    ap.add_argument("--gif", action="store_true", help="animation pas à pas (Pillow)")
    a = ap.parse_args(argv)

    inst = Instance(lire_dzn(a.instance, a.parametres))
    sols = [lire_solution(s) for s in a.solutions]
    noms = a.noms.split(",") if a.noms else [
        f"{s.get('modele', '?')} {s.get('solveur', '')}".strip() for s in sols]
    os.makedirs(os.path.dirname(os.path.abspath(a.sortie)), exist_ok=True)
    figs = a.figures.split(",")
    faits = []
    if "carte" in figs:
        figure_carte(inst, sols[0], a.sortie + "_carte.png", a.titre)
        faits.append(a.sortie + "_carte.png")
    if "instantanes" in figs:
        pas = [int(x) for x in a.pas.split(",")] if a.pas else None
        figure_instantanes(inst, sols[0], a.sortie + "_instantanes.png", pas)
        faits.append(a.sortie + "_instantanes.png")
    if "courbe" in figs:
        figure_courbe(inst, sols, noms, a.sortie + "_courbe.png")
        faits.append(a.sortie + "_courbe.png")
    if a.gif:
        animation_gif(inst, sols[0], a.sortie + "_anim.gif")
        faits.append(a.sortie + "_anim.gif")
    print("\n".join(faits), file=sys.stderr)


if __name__ == "__main__":
    main()
