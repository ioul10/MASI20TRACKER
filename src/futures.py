"""Marché à terme sur MASI 20 : échéances, base, courbe, open interest, volumes."""
from __future__ import annotations

import re

import numpy as np
import pandas as pd

from . import config as C

MOIS = {"MAR": 3, "JUI": 6, "JUN": 6, "SEP": 9, "DEC": 12}


def echeance(ticker: str) -> tuple[str, pd.Timestamp] | tuple[None, None]:
    """FMASI20DEC26 -> ('DEC', 2026-12-01)."""
    m = re.search(r"(MAR|JUI|JUN|SEP|DEC)(\d{2})$", str(ticker))
    if not m:
        return None, None
    return m.group(1), pd.Timestamp(2000 + int(m.group(2)), MOIS[m.group(1)], 1)


def libelle(ticker: str) -> str:
    return str(ticker).replace("FMASI20", "")


def couleur(ticker: str) -> str:
    """Couleur stable par échéance : rang trimestriel modulo 6 (palette validée),
    pour que SEP26 et SEP27 n'aient jamais la même couleur."""
    _, m = echeance(ticker)
    if m is None:
        return C.NEUTRE
    return C.SERIES[(m.year * 4 + (m.month - 1) // 3) % len(C.SERIES)]


def preparer(fut: pd.DataFrame, trades: pd.DataFrame) -> pd.DataFrame:
    """Ajoute l'échéance, la variation et les volumes du jour."""
    if fut.empty:
        return fut
    f = fut.copy()
    f["mois_echeance"] = f["ticker"].map(lambda t: echeance(t)[1])
    f = f.sort_values(["ticker", "date"])
    f["var"] = f.groupby("ticker")["cloture"].pct_change()
    f["delta_oi"] = f.groupby("ticker")["open_interest"].diff()
    if not trades.empty:
        v = trades.groupby(["date", "ticker"]).agg(volume=("volume", "sum"), contrats=("quantite", "sum"),
                                                   transactions=("nb", "sum")).reset_index()
        f = f.merge(v, on=["date", "ticker"], how="left")
    for col in ("volume", "contrats", "transactions"):
        if col not in f:
            f[col] = 0.0
        f[col] = f[col].fillna(0.0)
    return f.sort_values(["date", "mois_echeance"]).reset_index(drop=True)


def avec_base(f: pd.DataFrame, masi20: pd.DataFrame) -> pd.DataFrame:
    """Base = future − indice (points et %)."""
    if f.empty or masi20.empty:
        return f
    x = f.merge(masi20[["date", "cloture"]].rename(columns={"cloture": "spot"}), on="date", how="left")
    x["base"] = x["cloture"] - x["spot"]
    x["base_pct"] = x["base"] / x["spot"]
    return x


def lecture_prix_oi(var: float, d_oi: float) -> tuple[str, str]:
    """Lecture classique prix × positions ouvertes."""
    if pd.isna(var) or pd.isna(d_oi) or d_oi == 0 or var == 0:
        return "Indéterminé", "Prix ou positions ouvertes inchangés"
    if var > 0 and d_oi > 0:
        return "Hausse confirmée", "Nouvelles positions acheteuses"
    if var > 0 and d_oi < 0:
        return "Hausse fragile", "Rachats de positions vendeuses"
    if var < 0 and d_oi > 0:
        return "Baisse confirmée", "Nouvelles positions vendeuses"
    return "Baisse en fin de course", "Liquidation de positions acheteuses"


def semaine(f: pd.DataFrame, debut, fin) -> dict:
    """Synthèse d'une semaine. Les variations partent de la clôture de la
    dernière séance AVANT la semaine (et non du lundi)."""
    debut, fin = pd.Timestamp(debut), pd.Timestamp(fin)
    wk = f[(f["date"] >= debut) & (f["date"] <= fin)]
    if wk.empty:
        return {}
    dern = wk["date"].max()
    avant = f[f["date"] < debut]
    ref_date = avant["date"].max() if not avant.empty else None
    lignes = []
    for t, g in wk.groupby("ticker"):
        z = g.sort_values("date").iloc[-1]
        if z["date"] != dern:
            continue  # contrat échu pendant la semaine
        ref = avant[(avant["ticker"] == t) & (avant["date"] == ref_date)] if ref_date is not None else pd.DataFrame()
        c0 = ref["cloture"].iloc[0] if len(ref) else g.sort_values("date")["cours_ref"].iloc[0]
        oi0 = ref["open_interest"].iloc[0] if len(ref) else np.nan
        var = z["cloture"] / c0 - 1
        d_oi = z["open_interest"] - oi0
        sig, expl = lecture_prix_oi(var, d_oi)
        lignes.append({"ticker": t, "contrat": libelle(t), "mois_echeance": z["mois_echeance"],
                       "cloture": z["cloture"], "compensation": z["compensation"], "var_semaine": var,
                       "open_interest": z["open_interest"], "delta_oi": d_oi,
                       "volume": g["volume"].sum(), "contrats": g["contrats"].sum(),
                       "transactions": g["transactions"].sum(),
                       "base": z.get("base", np.nan), "base_pct": z.get("base_pct", np.nan),
                       "signal": sig, "explication": expl})
    tab = pd.DataFrame(lignes).sort_values("mois_echeance").reset_index(drop=True)
    jours = wk.groupby("date")["volume"].sum()
    hist = f[f["date"] <= fin]
    return {
        "tableau": tab,
        "derniere_seance": dern,
        "seances": int(wk["date"].nunique()),
        "seances_sans_transaction": int((jours == 0).sum()),
        "volume_semaine": float(wk["volume"].sum()),
        "oi_total": float(tab["open_interest"].sum()),
        "delta_oi_total": float(tab["delta_oi"].sum()) if tab["delta_oi"].notna().any() else np.nan,
        "seances_depuis_lancement": int(hist["date"].nunique()),
        "volume_depuis_lancement": float(hist["volume"].sum()),
    }


def contrat_continu(f: pd.DataFrame) -> pd.DataFrame:
    """Série continue sur l'échéance la plus proche (roulement à l'échéance)."""
    if f.empty:
        return f
    x = f.sort_values(["date", "mois_echeance"]).groupby("date").first().reset_index()
    return x[["date", "ticker", "cloture", "compensation", "open_interest"]]


# ------------------------------------------------------------------ vue hebdomadaire (tableau de bord futures)
def hebdo(f: pd.DataFrame, masi20: pd.DataFrame, fin, nb_semaines: int = 3) -> dict:
    """Vision de la semaine qui se termine à `fin` : spot, volumes, positions ouvertes et base par échéance.
    f : sortie de avec_base(preparer(...)). Référence « avant » = dernière séance de la semaine précédente."""
    fin = pd.Timestamp(fin)
    debut = fin - pd.Timedelta(days=fin.weekday())
    wk = f[(f["date"] >= debut) & (f["date"] <= fin)]
    if wk.empty:
        return {}
    dern = wk["date"].max()
    avant = f[f["date"] < debut]
    ref = avant["date"].max() if not avant.empty else wk["date"].min()
    m = masi20.sort_values("date")
    spot = m[(m["date"] >= debut) & (m["date"] <= dern)][["date", "cloture"]]
    sp_ref = m.loc[m["date"] <= ref, "cloture"]
    sp0 = float(sp_ref.iloc[-1]) if len(sp_ref) else (float(spot["cloture"].iloc[0]) if len(spot) else np.nan)
    sp1 = float(spot["cloture"].iloc[-1]) if len(spot) else np.nan
    # échéances vivantes en fin de semaine
    z1 = f[f["date"] == dern].sort_values("mois_echeance")
    z0 = f[f["date"] == ref].set_index("ticker")
    ech = pd.DataFrame({
        "ticker": z1["ticker"].values, "contrat": [libelle(t) for t in z1["ticker"]],
        "oi_debut": [z0["open_interest"].get(t, np.nan) for t in z1["ticker"]], "oi_fin": z1["open_interest"].values,
        "base_debut": [z0["base"].get(t, np.nan) if "base" in z0 else np.nan for t in z1["ticker"]],
        "base_fin": z1["base"].values if "base" in z1 else np.nan,
        "base_pct_fin": z1["base_pct"].values if "base_pct" in z1 else np.nan,
        "cloture": z1["cloture"].values})
    ech["delta_oi"] = ech["oi_fin"] - ech["oi_debut"]
    v = wk.groupby("ticker").agg(volume=("volume", "sum"), contrats=("contrats", "sum"), transactions=("transactions", "sum"))
    ech = ech.join(v, on="ticker").fillna({"volume": 0, "contrats": 0, "transactions": 0})
    # volumes des dernières semaines
    g = f.assign(sem=f["date"] - pd.to_timedelta(f["date"].dt.weekday, unit="D"))
    g = g[g["sem"] <= debut].groupby("sem").agg(volume=("volume", "sum"), contrats=("contrats", "sum"),
                                                 seances=("date", "nunique")).tail(nb_semaines).reset_index()
    g["libelle"] = [f"{s:%d/%m}–{(s + pd.Timedelta(days=4)):%d/%m}" for s in g["sem"]]
    jours_ouvres = pd.bdate_range(debut, debut + pd.Timedelta(days=4))
    feries = [d for d in jours_ouvres if d <= dern and d not in set(wk["date"])]
    return {"debut": debut, "fin": dern, "ref": ref, "seances": int(wk["date"].nunique()), "feries": feries,
            "spot": spot, "spot_debut": sp0, "spot_fin": sp1, "spot_var": sp1 / sp0 - 1 if sp0 else np.nan,
            "spot_min": spot.loc[spot["cloture"].idxmin()] if len(spot) else None,
            "volume": float(wk["volume"].sum()), "contrats": float(wk["contrats"].sum()),
            "transactions": float(wk["transactions"].sum()), "echeances": ech, "semaines": g, "jours": wk}


def lecture_desk(h: dict) -> str:
    """Commentaire automatique de la semaine (style note de desk)."""
    if not h:
        return ""
    from .fmt import nombre, pct
    e = h["echeances"]
    s = []
    oi = e["oi_fin"].sum()
    doi = e["delta_oi"].sum()
    if h["transactions"] == 0:
        s.append(f"Semaine blanche : aucune transaction sur {h['seances']} séance(s), positions ouvertes "
                 f"{'inchangées à' if not doi else 'à'} {nombre(oi, 0)} contrats.")
    else:
        s.append(f"{nombre(h['transactions'], 0)} transaction(s) pour {nombre(h['contrats'], 0)} contrats et "
                 f"{nombre(h['volume'] / 1e6, 2)} M MAD ; positions ouvertes à {nombre(oi, 0)} contrats "
                 f"({nombre(doi, 0, True)} sur la semaine).")
        act = e.sort_values("volume", ascending=False).iloc[0]
        if act["volume"] > 0:
            s.append(f"L'activité se concentre sur {act['contrat']} ({pct(act['volume'] / h['volume'], 0, False)} du volume).")
    mn = h.get("spot_min")
    txt = f"Le MASI 20 {'progresse' if h['spot_var'] > 0 else 'recule'} de {pct(abs(h['spot_var']), 2, False)} sur la semaine"
    if mn is not None and len(h["spot"]) > 2 and mn["date"] not in (h["spot"]["date"].iloc[0], h["spot"]["date"].iloc[-1]):
        txt += f", avec un point bas à {nombre(mn['cloture'])} le {mn['date']:%d/%m}"
    s.append(txt + ".")
    b = e.dropna(subset=["base_fin"])
    if len(b):
        signe = "déport (futures sous le spot)" if (b["base_fin"] < 0).all() else \
            "report (futures au-dessus du spot)" if (b["base_fin"] > 0).all() else "base mixte"
        ordre = b["base_fin"].abs().is_monotonic_increasing
        chg = (b["base_fin"].abs() - b["base_debut"].abs()).mean()
        s.append(f"Structure en {signe}, {'ordonnée par maturité' if ordre else 'non ordonnée par maturité'} : "
                 f"base de {nombre(b['base_fin'].iloc[0], 2, True)} pt sur {b['contrat'].iloc[0]} à "
                 f"{nombre(b['base_fin'].iloc[-1], 2, True)} pts sur {b['contrat'].iloc[-1]}"
                 + (f", qui {'se resserre' if chg < 0 else 's’élargit'} sur la semaine." if pd.notna(chg) and abs(chg) > 0.05 else ", stable sur la semaine."))
    if h["transactions"] == 0:
        s.append("Sans échange, les clôtures des futures suivent le spot.")
    return " ".join(s)
