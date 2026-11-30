"""Habillage de l'application : thème, en-têtes, cartes et accès aux données."""
from __future__ import annotations

import numpy as np
import pandas as pd
import streamlit as st

from . import config as C
from . import store
from .fmt import date_courte

CSS = f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');
html, body, [class*="css"], .stMarkdown, .stDataFrame {{ font-family: 'Inter', sans-serif; }}
.block-container {{ padding-top: 3rem; padding-bottom: 3rem; max-width: 1420px; }}
/* Menu latéral clair : le logo de l'entreprise s'y affiche sur fond blanc */
[data-testid="stSidebar"] {{ background: #FFFFFF; border-right: 1px solid {C.GRID}; }}
[data-testid="stSidebarNavLink"] {{ border-radius: 8px; margin: 1px 0; }}
[data-testid="stSidebarNavLink"] span {{ color: {C.INK}; font-weight: 500; }}
[data-testid="stSidebarNavLink"]:hover {{ background: {C.BG}; }}
[data-testid="stSidebarNavLink"][aria-current="page"] {{ background: {C.NAVY}14; box-shadow: inset 3px 0 0 {C.GOLD}; }}
[data-testid="stSidebarNavLink"][aria-current="page"] span {{ color: {C.NAVY}; font-weight: 700; }}
[data-testid="stNavSectionHeader"], [data-testid="stSidebarNavSeparator"] + div span {{ color: {C.MUTED} !important;
  text-transform: uppercase; letter-spacing: .8px; font-size: .72rem !important; font-weight: 600; }}
[data-testid="stLogo"] {{ height: 3rem; max-width: 100%; }}
/* En-tête de page */
.m20-banner {{ background: #FFFFFF; border: 1px solid {C.GRID}; border-radius: 14px; padding: 16px 22px;
  margin-bottom: 18px; display:flex; justify-content:space-between; align-items:center; gap: 18px; flex-wrap: wrap;
  box-shadow: 0 1px 2px rgba(16,24,40,.04); border-left: 6px solid {C.NAVY}; }}
.m20-banner .m20-g {{ display:flex; align-items:center; gap: 18px; }}
.m20-banner img {{ height: 46px; width: auto; }}
.m20-banner .m20-sep {{ width:1px; height: 44px; background: {C.GRID}; }}
.m20-banner .m20-app {{ font-size: .74rem; font-weight: 700; letter-spacing: 1.2px; color: {C.MUTED}; text-transform: uppercase; }}
.m20-banner .m20-app span {{ color: {C.GOLD}; }}
.m20-banner .m20-t {{ font-size: 1.5rem; font-weight: 700; color: {C.NAVY} !important; line-height: 1.2; margin-top: 1px; }}
.m20-banner p {{ margin: 3px 0 0; color: {C.MUTED}; font-size: .88rem; }}
.m20-banner .m20-date {{ text-align:right; font-size:.78rem; color:{C.MUTED}; background:{C.BG}; border-radius:10px; padding: 8px 14px; }}
.m20-banner .m20-date b {{ color:{C.NAVY}; font-size: 1.05rem; display:block; }}
/* Titres de section */
.m20-section {{ color: {C.NAVY}; font-weight: 700; font-size: 1rem; margin: 26px 0 10px; padding: 2px 0 6px 12px;
  border-left: 4px solid {C.GOLD}; border-bottom: 1px solid {C.GRID}; }}
/* Cartes de chiffres clés */
.m20-kpis {{ display:grid; grid-template-columns: repeat(auto-fit, minmax(175px, 1fr)); gap: 12px; margin: 4px 0 10px; }}
.m20-kpi {{ background: {C.CARD}; border: 1px solid {C.GRID}; border-radius: 12px; padding: 13px 15px;
  box-shadow: 0 1px 2px rgba(16,24,40,.04); position: relative; overflow: hidden; }}
.m20-kpi:before {{ content:""; position:absolute; left:0; top:0; bottom:0; width:4px; background:{C.NAVY}; }}
.m20-kpi.gold:before {{ background:{C.GOLD}; }}
.m20-kpi .lab {{ font-size: .7rem; text-transform: uppercase; letter-spacing: .7px; color: {C.MUTED}; font-weight:600; }}
.m20-kpi .val {{ font-size: 1.42rem; font-weight: 700; color: {C.INK}; margin-top: 3px; line-height:1.2; }}
.m20-kpi .sub {{ font-size: .8rem; color: {C.MUTED}; margin-top: 3px; }}
.up {{ color: {C.UP} !important; }} .down {{ color: {C.DOWN} !important; }} .flat {{ color: {C.MUTED} !important; }}
.m20-note {{ background: #FFF8E6; border: 1px solid #F0DCA0; border-radius: 10px; padding: 9px 13px;
  font-size: .85rem; color: #5C4A12; margin: 6px 0 10px; }}
.m20-pill {{ display:inline-block; padding: 2px 10px; border-radius: 999px; font-size: .78rem; font-weight:600; }}
.m20-pill.up {{ background:#E3F4EA; }} .m20-pill.down {{ background:#FBE6E6; }} .m20-pill.flat {{ background:#EEF0F4; }}
.m20-foot {{ color:{C.MUTED}; font-size:.75rem; margin-top: 34px; border-top:1px solid {C.GRID}; padding-top:10px;
  display:flex; justify-content:space-between; gap: 12px; flex-wrap: wrap; }}
[data-testid="stPlotlyChart"], [data-testid="stDataFrame"] {{ background:#fff; border:1px solid {C.GRID}; border-radius:12px; padding: 6px; }}
div[data-testid="stMetric"] {{ background:{C.CARD}; border:1px solid {C.GRID}; border-radius:12px; padding:10px 14px; }}
/* Finitions : cartes plus lisibles, survol, onglets, boutons */
.m20-kpi {{ transition: box-shadow .15s ease, transform .15s ease; }}
.m20-kpi:hover {{ box-shadow: 0 4px 14px rgba(16,24,40,.08); transform: translateY(-1px); }}
.m20-kpi .val {{ letter-spacing: -.2px; }}
[data-testid="stTabs"] button[role="tab"] {{ font-weight: 600; color: {C.MUTED}; }}
[data-testid="stTabs"] button[role="tab"][aria-selected="true"] {{ color: {C.NAVY}; }}
[data-testid="stTabs"] [data-baseweb="tab-highlight"] {{ background-color: {C.GOLD}; height: 3px; }}
[data-testid="stExpander"] details {{ border-radius: 12px; border: 1px solid {C.GRID}; background: #fff; }}
[data-testid="stBaseButton-primary"] {{ background: {C.NAVY}; border-color: {C.NAVY}; }}
[data-testid="stBaseButton-primary"]:hover {{ background: {C.NAVY}E6; border-color: {C.GOLD}; }}
[data-testid="stDownloadButton"] button {{ border-color: {C.GOLD}; font-weight: 600; }}
/* Chapitres (grandes parties d'une page) */
.m20-chap {{ display:flex; align-items:center; gap: 14px; margin: 38px 0 12px; padding: 14px 18px; background:#fff;
  border: 1px solid {C.GRID}; border-radius: 14px; box-shadow: 0 1px 2px rgba(16,24,40,.04); }}
.m20-chap .num {{ min-width: 40px; height: 40px; border-radius: 10px; background: {C.NAVY}; color: #fff; font-weight: 700;
  display:flex; align-items:center; justify-content:center; font-size: 1.1rem; box-shadow: inset 0 -3px 0 {C.GOLD}; }}
.m20-chap .t {{ font-size: 1.22rem; font-weight: 700; color: {C.NAVY}; line-height: 1.2; }}
.m20-chap .s {{ font-size: .84rem; color: {C.MUTED}; margin-top: 2px; }}
/* Encadré de synthèse */
.m20-box {{ background: #FBF8EF; border: 1px solid #EADFC0; border-left: 5px solid {C.GOLD}; border-radius: 0 12px 12px 0;
  padding: 12px 18px; margin: 6px 0 12px; color: {C.INK}; font-size: .95rem; line-height: 1.55; }}
.m20-box ul {{ margin: 0; padding-left: 18px; }} .m20-box li {{ margin: 3px 0; }}
/* État des données dans le menu */
.m20-etat {{ margin: 18px 4px 4px; padding: 12px 12px; border-radius: 12px; background: {C.BG}; border: 1px solid {C.GRID};
  font-size: .78rem; color: {C.MUTED}; line-height: 1.6; }}
.m20-etat b {{ color: {C.INK}; font-weight: 600; }}
.m20-etat .ti {{ font-size: .68rem; text-transform: uppercase; letter-spacing: .8px; font-weight: 700; color: {C.MUTED}; margin-bottom: 4px; }}
</style>
"""


def page(titre: str, sous_titre: str = "", date_ref=None, theme: str = "classique") -> None:
    """En-tête de page. theme : classique, antique (journal), bourse (cotation), trading (écran sombre)."""
    from . import brand
    from . import themes
    themes.activer(theme)
    st.markdown(CSS + themes.css(themes.actif()), unsafe_allow_html=True)
    logo = brand.logo_data_uri()
    gauche = (f"<img src='{logo}' alt='{C.NOM_ENTREPRISE}'><div class='m20-sep'></div>" if logo else "")
    droite = f"<div class='m20-date'>Dernière séance<b>{date_courte(date_ref)}</b></div>" if date_ref is not None else ""
    st.markdown(f"<div class='m20-banner'><div class='m20-g'>{gauche}<div>"
                f"<div class='m20-app'>MASI<span>20</span>TRACKER · {C.NOM_ENTREPRISE}</div>"
                f"<div class='m20-t'>{titre}</div><p>{sous_titre or C.SOUS_TITRE}</p></div></div>{droite}</div>",
                unsafe_allow_html=True)
    if themes.actif() == "bourse":
        try:
            ticker(db())
        except Exception:
            pass


def ticker(d: dict) -> None:
    """Bandeau défilant : MASI, MASI 20 et les valeurs du MASI 20 à la dernière séance."""
    from .fmt import nombre, pct
    act, compo, m20, ind = d.get("actions"), d.get("composition"), d.get("masi20"), d.get("indices")
    items = []

    def it(nom, cours, var):
        cls = "s" if var is None or pd.isna(var) or var == 0 else "h" if var > 0 else "b"
        fl = "▲" if cls == "h" else "▼" if cls == "b" else "■"
        return (f"<span class='it'><b>{nom}</b><span class='c'>{nombre(cours)}</span>"
                f"<span class='{cls}'>{fl} {pct(var) if var is not None and not pd.isna(var) else '–'}</span></span>")
    if ind is not None and not ind.empty:
        x = ind[(ind["indice"] == "MASI") & (ind["date"] == ind["date"].max())]
        if len(x):
            items.append(it("MASI", x["valeur"].iloc[0], x["var_veille"].iloc[0] / 100))
    if m20 is not None and len(m20) > 1:
        m = m20.sort_values("date")
        items.append(it("MASI 20", m["cloture"].iloc[-1], m["cloture"].iloc[-1] / m["cloture"].iloc[-2] - 1))
    if act is not None and not act.empty:
        a = act[act["date"] == act["date"].max()]
        if compo is not None and not compo.empty:
            actifs = compo[compo["date_fin"].isna() | (compo["date_fin"].astype(str).str.strip() == "")]["isin"]
            if len(actifs):
                a = a[a["isin"].isin(actifs)]
        a = a.sort_values("nom")
        for _, r in a.iterrows():
            ref = r.get("cours_ref")
            v = r["cloture"] / ref - 1 if ref and not pd.isna(ref) and ref > 0 else None
            items.append(it(str(r["nom"]).title(), r["cloture"], v))
    if items:
        st.markdown(f"<div class='m20-ticker'><span class='lbl'>Cours</span><div class='rail'>{''.join(items)}</div></div>",
                    unsafe_allow_html=True)


def tableau(t, height: int | None = None, **kw) -> None:
    """Tableau : en HTML pour les thèmes antique et trading (polices et couleurs du thème), sinon st.dataframe."""
    from . import themes
    kw.pop("width", None)
    kw.pop("hide_index", None)
    if themes.actif() in ("antique", "trading"):
        kw.pop("column_config", None)
        sty = t if hasattr(t, "to_html") and not isinstance(t, pd.DataFrame) else t.style.hide(axis="index")
        if isinstance(t, pd.DataFrame):
            sty = sty.format(na_rep="–")
        h = f"max-height:{height}px;" if height and height >= 500 else ""
        st.markdown(f"<div class='m20-tab' style='{h}'>{sty.to_html()}</div>", unsafe_allow_html=True)
    else:
        if height:
            kw["height"] = height
        st.dataframe(t, width="stretch", hide_index=True, **kw)


def section(titre: str) -> None:
    st.markdown(f"<div class='m20-section'>{titre}</div>", unsafe_allow_html=True)


def chapitre(titre: str, sous_titre: str = "", num: str | None = None) -> None:
    """Grande partie d'une page (« 1 · Le marché »)."""
    from . import themes
    if themes.actif() == "antique":
        badge = f"<div class='num'>{themes.roman(num)}</div>" if num else "<div class='num'>❦</div>"
    else:
        badge = f"<div class='num'>{num}</div>" if num else "<div class='num'>◆</div>"
    st.markdown(f"<div class='m20-chap'>{badge}<div><div class='t'>{titre}</div>"
                f"{f'<div class=s>{sous_titre}</div>' if sous_titre else ''}</div></div>", unsafe_allow_html=True)


def encadre(html: str, liste: bool = False) -> None:
    """Encadré de synthèse (fond crème, filet or)."""
    st.markdown(f"<div class='m20-box'>{'<ul>' + html + '</ul>' if liste else html}</div>", unsafe_allow_html=True)


def etat_donnees(db: dict) -> None:
    """Petit état des données, dans le menu latéral."""
    def der(df, col="date"):
        return date_courte(df[col].max()) if df is not None and not df.empty else "–"
    act = db.get("actions")
    n = act["date"].nunique() if act is not None and not act.empty else 0
    st.sidebar.markdown(f"<div class='m20-etat'><div class='ti'>Données</div>"
                        f"Cote : <b>{der(act)}</b> · {n} séances<br>Marché à terme : <b>{der(db.get('futures'))}</b><br>"
                        f"MASI 20 : <b>{der(db.get('masi20'))}</b></div>", unsafe_allow_html=True)


def note(texte: str) -> None:
    st.markdown(f"<div class='m20-note'>{texte}</div>", unsafe_allow_html=True)


def classe(x) -> str:
    if x is None or pd.isna(x) or x == 0:
        return "flat"
    return "up" if x > 0 else "down"


def kpis(items: list[dict]) -> None:
    """items : {lab, val, sub, sens (valeur signée pour la couleur du sous-titre), gold}"""
    html = "<div class='m20-kpis'>"
    for it in items:
        cls = classe(it.get("sens")) if "sens" in it else ""
        html += (f"<div class='m20-kpi {'gold' if it.get('gold') else ''}'><div class='lab'>{it['lab']}</div>"
                 f"<div class='val'>{it['val']}</div><div class='sub {cls}'>{it.get('sub', '')}</div></div>")
    st.markdown(html + "</div>", unsafe_allow_html=True)


def pied() -> None:
    st.markdown(f"<div class='m20-foot'><span>MASI20TRACKER · {C.NOM_ENTREPRISE} – {C.SERVICE} · usage interne</span>"
                "<span>Source : bulletins officiels de la Bourse de Casablanca. Ne constitue pas un conseil en investissement."
                "</span></div>", unsafe_allow_html=True)


# ------------------------------------------------------------- données
def _empreinte() -> tuple:
    return tuple((p.name, p.stat().st_mtime) for p in sorted(store.DATA.glob("*.csv")))


@st.cache_data(show_spinner=False)
def _charger(_empreinte_):
    from .hebdo import charger
    return charger()


def db() -> dict:
    return _charger(_empreinte())


def vider_cache() -> None:
    _charger.clear()


def couleur_var(v) -> str:
    return C.UP if v > 0 else C.DOWN if v < 0 else C.NEUTRE


def avec_total(df: pd.DataFrame, sommes: dict, libelle: str = "Total") -> pd.DataFrame:
    """Ajoute une ligne de total. sommes : {colonne: "sum" | valeur}. La ligne est repérée par style_table(total=True)."""
    df = df.reset_index(drop=True)
    for c in df.columns:
        if isinstance(df[c].dtype, pd.CategoricalDtype):
            df[c] = df[c].astype(object)
    # cellule vide : texte invisible ou 0 masqué à l'affichage (une valeur nulle s'afficherait « None »)
    def _vide(c):
        if df[c].dtype != object:
            return 0.0
        return [] if df[c].map(lambda v: isinstance(v, (list, tuple, np.ndarray))).any() else "\u200b"
    row = {c: _vide(c) for c in df.columns}
    vides = [c for c in df.columns if c not in sommes and c != df.columns[0] and df[c].dtype != object]
    row[df.columns[0]] = libelle
    for c, v in sommes.items():
        if c in df.columns:
            val = pd.to_numeric(df[c], errors="coerce").sum() if isinstance(v, str) and v == "sum" else v
            if val is None or (isinstance(val, float) and np.isnan(val)):
                vides.append(c)
                val = 0.0
            row[c] = val
    out = pd.concat([df, pd.DataFrame([row])], ignore_index=True)
    out.attrs["total"] = True
    out.attrs["vides"] = vides
    return out


def style_table(df: pd.DataFrame, pct_cols=(), signe_cols=(), fmt=None, total=None):
    """Mise en forme d'un tableau : % en vert/rouge, formats français. total : dernière ligne = total (en gras)."""
    from .fmt import nombre, pct
    fmt = dict(fmt or {})
    df = df.copy()
    for c in set(fmt) | set(pct_cols) | set(signe_cols):
        if c in df.columns and df[c].dtype == object:
            try:
                df[c] = pd.to_numeric(df[c])
            except (ValueError, TypeError):
                pass
    for c in pct_cols:
        fmt.setdefault(c, lambda v: pct(v))
    sty = df.style.format(fmt, na_rep="–")

    from . import themes
    pal = themes.GRAPHES.get(themes.actif(), {}).get("map", {})
    up, down = pal.get(C.UP, C.UP), pal.get(C.DOWN, C.DOWN)

    def col(v):
        if v is None or pd.isna(v) or not isinstance(v, (int, float)):
            return ""
        return f"color: {up}; font-weight:600" if v > 0 else f"color: {down}; font-weight:600" if v < 0 else ""
    cols = [c for c in list(pct_cols) + list(signe_cols) if c in df.columns]
    if cols:
        sty = sty.map(col, subset=cols)
    if total is None:
        total = bool(df.attrs.get("total"))
    if total and len(df):
        last = df.index[-1]
        vides = [c for c in df.columns if c in df.attrs.get("vides", []) or
                 (not isinstance(df.at[last, c], (list, tuple, np.ndarray)) and pd.isna(df.at[last, c]))]
        if vides:
            sty = sty.format(lambda v: "\u200b", subset=pd.IndexSlice[[last], vides])
        from . import themes as _t
        fond = {"trading": "#1A2232", "antique": "#EFE5CF", "bourse": "#E3EAF4"}.get(_t.actif(), "#EEF1F6")
        sty = sty.apply(lambda r: [f"font-weight:700; background-color:{fond}; border-top:2px solid {C.NAVY}"
                                   if r.name == last else "" for _ in r], axis=1)
    return sty.hide(axis="index")
