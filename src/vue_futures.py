"""Vue hebdomadaire du marché à terme (futures sur MASI 20).
Affichée dans la page Marché à terme (onglet « Semaine ») et dans le bilan de la semaine."""
import pandas as pd
import streamlit as st

from . import charts as G
from . import futures as F
from . import ui
from .fmt import date_courte, mad, nombre, pct


def donnees(db: dict, fin) -> dict:
    f = F.avec_base(F.preparer(db["futures"], db["futures_trades"]), db["masi20"])
    if f.empty:
        return {}
    return F.hebdo(f, db["masi20"].sort_values("date"), fin)


def semaines(db: dict) -> list:
    f = db["futures"]
    if f is None or f.empty:
        return []
    d = pd.to_datetime(f["date"])
    return sorted(d.groupby(d - pd.to_timedelta(d.dt.weekday, unit="D")).max().tolist(), reverse=True)


def afficher(db: dict, fin=None, choix: bool = True, cle: str = "fut_sem") -> dict:
    """Affiche la vue de la semaine. choix=True : liste des semaines ; sinon semaine se terminant à `fin`."""
    if choix:
        sem = semaines(db)
        if not sem:
            st.info("Aucune donnée futures.")
            return {}
        # par défaut : la dernière semaine d'au moins 3 séances (la semaine en cours peut n'en compter qu'une)
        d = pd.to_datetime(db["futures"]["date"]).drop_duplicates()
        nb = d.groupby(d - pd.to_timedelta(d.dt.weekday, unit="D")).size()
        nb.index = [d[d - pd.to_timedelta(d.dt.weekday, unit="D") == k].max() for k in nb.index]
        idx = next((i for i, w in enumerate(sem) if nb.get(w, 0) >= 3), 0)
        fin = st.selectbox("Semaine", sem, key=cle, index=idx,
                           format_func=lambda d: f"Semaine {d.isocalendar().week} · du "
                                                 f"{date_courte(d - pd.Timedelta(days=d.weekday()))} au {date_courte(d)}")
    h = donnees(db, fin)
    if not h:
        st.info("Aucun bulletin du marché à terme sur cette semaine.")
        return {}
    e = h["echeances"]
    fer = f" · {len(h['feries'])} jour(s) sans séance ({', '.join(f'{d:%d/%m}' for d in h['feries'])})" if h["feries"] else ""
    st.caption(f"Du {date_courte(h['debut'])} au {date_courte(h['fin'])} · {h['seances']} séance(s){fer} · "
               f"comparaison avec la clôture du {date_courte(h['ref'])}")

    ui.kpis([
        {"lab": "MASI 20 spot", "val": nombre(h["spot_fin"]), "sens": h["spot_var"], "gold": True,
         "sub": f"{pct(h['spot_var'])} vs {h['ref']:%d/%m}"},
        {"lab": "Volume de la semaine", "val": mad(h["volume"]) if h["volume"] else "0 MAD",
         "sub": f"{nombre(h['contrats'], 0)} contrats" if h["volume"] else "aucune transaction"},
        {"lab": "Activité", "val": nombre(h["transactions"], 0), "sub": "transaction(s)"},
        {"lab": "Positions ouvertes", "val": nombre(e["oi_fin"].sum(), 0), "sens": e["delta_oi"].sum(),
         "sub": " · ".join(f"{c} {nombre(d, 0, True) if pd.notna(d) else '–'}" for c, d in zip(e["contrat"], e["delta_oi"]))},
    ])
    c1, c2 = st.columns(2)
    with c1:
        ui.section("MASI 20 spot · clôtures de la semaine")
        if len(h["spot"]):
            st.plotly_chart(G.fut_h_spot(h), width="stretch", config=G.CFG)
    with c2:
        ui.section("Volume hebdomadaire · M MAD")
        st.plotly_chart(G.fut_h_volumes(h), width="stretch", config=G.CFG)
    c1, c2 = st.columns(2)
    with c1:
        ui.section("Positions ouvertes par échéance · contrats")
        st.plotly_chart(G.fut_h_oi(h), width="stretch", config=G.CFG)
    with c2:
        ui.section("Base par échéance · future − spot, en points")
        st.plotly_chart(G.fut_h_base(h), width="stretch", config=G.CFG)
    ui.encadre(f"<b>Lecture desk</b> · {F.lecture_desk(h)}")

    ui.section("Détail par séance")
    c1, c2 = st.columns(2)
    with c1:
        st.plotly_chart(G.fut_h_clotures(h), width="stretch", config=G.CFG)
        st.caption("Clôtures en points d'indice : MASI 20 et chaque échéance.")
    with c2:
        st.plotly_chart(G.fut_h_base_jours(h), width="stretch", config=G.CFG)
        st.caption("Base = future − MASI 20, en points. Négative = déport (future sous l'indice). "
                   "1 point = 10 MAD par contrat. La base converge vers 0 à l'échéance.")
    return h
