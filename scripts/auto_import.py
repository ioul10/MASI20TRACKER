"""Intégration automatique des bulletins de la Bourse de Casablanca.

Lancé chaque soir par GitHub Actions (.github/workflows/bulletins.yml), ou à la main :

    python scripts/auto_import.py                 # séances manquantes (jusqu'à 15 jours en arrière)
    python scripts/auto_import.py --date 2026-12-23   # une séance précise

Pour chaque séance manquante (jours ouvrés) :
  1. télécharge la cote (BCFR_AAAAMMJJ.pdf) et le marché à terme (BCFR_D_AAAAMMJJ.pdf) ;
  2. les lit avec le même lecteur que l'application (src/parsers.py) ;
  3. contrôle : MASI 20 présent, 20 valeurs retrouvées, volume lu = volume imprimé ;
  4. enregistre dans data/ (le workflow fait ensuite un seul commit).
Un bulletin pas encore publié (jour férié, publication tardive) est simplement ignoré.
Un bulletin publié mais refusé par les contrôles fait échouer le programme : GitHub envoie un e-mail.
"""
from __future__ import annotations

import argparse
import sys
import time
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
import requests

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from src import store  # noqa: E402
from src.importer import _lu, analyser, enregistrer  # noqa: E402
from src.parsers import lire_cote  # noqa: E402

BASE = "https://www.casablanca-bourse.com/sites/default/files/bulletins/{mois}/fr/{fichier}"
FICHIERS = {"cote": "BCFR_{d:%Y%m%d}.pdf", "futures": "BCFR_D_{d:%Y%m%d}.pdf"}
JOURS_MAX = 15            # rattrapage maximal
ENTETES = {"User-Agent": "Mozilla/5.0 (MASI20TRACKER; CDG Capital DRF)", "Accept": "application/pdf"}

# Alertes de l'import qui empêchent l'enregistrement automatique (les autres sont seulement signalées)
BLOQUANTES = ("absentes du bulletin", "introuvable", "Aucun contrat")


def telecharger(d: date, kind: str) -> bytes | None:
    """Le PDF du jour, ou None s'il n'est pas (encore) publié. Le dossier est celui du mois de la
    séance ; on essaie aussi le mois suivant (bulletin du dernier jour du mois mis en ligne le 1er)."""
    fichier = FICHIERS[kind].format(d=d)
    suivant = (d.replace(day=1) + timedelta(days=32)).replace(day=1)
    for mois in (f"{d:%Y-%m}", f"{suivant:%Y-%m}"):
        url = BASE.format(mois=mois, fichier=fichier)
        for essai in range(3):
            try:
                r = requests.get(url, headers=ENTETES, timeout=60)
            except requests.RequestException as e:
                print(f"   réseau ({e.__class__.__name__}), nouvel essai…")
                time.sleep(5 * (essai + 1))
                continue
            if r.status_code == 200 and r.content[:4] == b"%PDF":
                return r.content
            if r.status_code in (403, 429) or r.status_code >= 500:
                print(f"   {url} -> HTTP {r.status_code}, nouvel essai…")
                time.sleep(5 * (essai + 1))
                continue
            break      # 404 ou page HTML : pas dans ce dossier
    return None


def seances_a_traiter(aujourdhui: date) -> list[date]:
    """Jours ouvrés après la dernière séance de la base (cote ET futures), jusqu'à aujourd'hui."""
    derniere = {}
    for kind, table in (("cote", "masi20"), ("futures", "futures")):
        t = store.load(table)
        derniere[kind] = t["date"].max().date() if not t.empty else aujourdhui - timedelta(days=JOURS_MAX)
    debut = max(min(derniere.values()) + timedelta(days=1), aujourdhui - timedelta(days=JOURS_MAX))
    return [d.date() for d in pd.bdate_range(debut, aujourdhui)]


def deja_en_base(d: date, kind: str) -> bool:
    t = store.load("masi20" if kind == "cote" else "futures")
    return not t.empty and (t["date"].dt.date == d).any()


def ecart_volume(flux: pd.DataFrame, totaux: dict) -> str | None:
    """Volume des actions du marché central lu, ligne par ligne, contre le total imprimé du marché central.
    Le total imprimé inclut aussi les droits et obligations (quelques centaines ou milliers de MAD) :
    on accepte un écart de 0,1 % au plus, et jamais un volume lu supérieur au total."""
    tot = totaux.get("central")
    if not tot:
        return None
    lu = float(flux.loc[flux["marche"] == "central", "volume"].sum())
    if lu > tot["volume"] + 1 or tot["volume"] - lu > 0.001 * tot["volume"]:
        return f"volume lu {lu:,.2f} MAD different du total imprime {tot['volume']:,.2f} MAD"
    return None


def traiter(d: date, kind: str, forcer: bool = False) -> str:
    if not forcer and deja_en_base(d, kind):
        return "déjà en base"
    contenu = telecharger(d, kind)
    if contenu is None:
        return "non publié"
    rep = analyser(contenu)
    if rep.type != kind:
        raise RuntimeError(f"{FICHIERS[kind].format(d=d)} : le fichier n'est pas un bulletin « {kind} ».")
    if rep.seance.date() != d:
        raise RuntimeError(f"{FICHIERS[kind].format(d=d)} : le bulletin porte la date du {rep.seance:%d/%m/%Y}.")
    bloq = [a for a in rep.alertes if any(m in a for m in BLOQUANTES)]
    if kind == "cote":
        ecart = ecart_volume(rep.tables["flux"], _lu(lire_cote, contenu).totaux)
        if ecart:
            bloq.append(ecart)
    if bloq:
        raise RuntimeError(f"{kind} du {d:%d/%m/%Y} refusé : " + " | ".join(bloq))
    for a in rep.alertes:
        print(f"   ⚠ {a}")
    enregistrer(rep, contenu, f"{kind}_{d:%Y%m%d}.pdf")
    return "intégré · " + " · ".join(f"{k} : {v}" for k, v in list(rep.resume.items())[:3])


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--date", help="AAAA-MM-JJ : une séance précise (elle est réimportée)")
    a = p.parse_args()
    aujourdhui = pd.Timestamp.now(tz="Africa/Casablanca").date()
    jours = [date.fromisoformat(a.date)] if a.date else seances_a_traiter(aujourdhui)
    print(f"Séances examinées : {', '.join(f'{d:%d/%m}' for d in jours) or 'aucune'}")
    erreurs, integres = [], 0
    for d in jours:
        for kind in ("cote", "futures"):      # la cote d'abord : la base du future utilise le MASI 20 du jour
            try:
                res = traiter(d, kind, forcer=bool(a.date))
            except Exception as e:
                res = f"ERREUR · {e}"
                erreurs.append(res)
            integres += res.startswith("intégré")
            print(f"{d:%d/%m/%Y} {kind:<8} {res}")
    print(f"\n{integres} bulletin(s) intégré(s), {len(erreurs)} erreur(s).")
    return 1 if erreurs else 0


if __name__ == "__main__":
    sys.exit(main())
