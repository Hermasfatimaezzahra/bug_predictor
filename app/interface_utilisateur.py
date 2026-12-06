"""app/interface_utilisateur.py : interface Streamlit de Bug Predictor.

Lancer depuis la racine du projet :  streamlit run app/interface_utilisateur.py

Écrans : connexion et inscription (US1, US11), import de code collé, d'un fichier ou d'un lien Git (US2, US3),
score de risque (US4), classement des fichiers et export CSV (US5, US8),
métriques qui expliquent le risque (US6), fiabilité du modèle (US7),
mon compte (mot de passe) et administration des comptes.

Le score de risque est la sortie du modèle, entre 0 et 1 : il classe les fonctions,
ce n'est pas une probabilité calibrée de contenir un bogue.
"""
import sys
from datetime import datetime
from html import escape
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))   # permet « from app... » et « from core... »

import streamlit as st

from app import base_donnees as bd
from pipeline.predictor import LANGAGES, MODES, ErreurImport, predicteur

# Étape 11 du notebook : variables les plus influentes du modèle
METRIQUES_INFLUENTES = ["loc", "loblank", "i"]
NOMS_METRIQUES = {
    "loc": "Nombre total de lignes", "loblank": "Lignes vides", "i": "Contenu d'information (Halstead)",
    "locode": "Lignes de code", "d": "Difficulté (Halstead)", "v(g)": "Complexité cyclomatique",
}
MODES_TEXTE = {
    "prioritaire": "Prioritaire : peu de fonctions signalées, les plus sûres",
    "equilibre": "Équilibré : le compromis par défaut",
    "sensible": "Sensible : signale beaucoup de fonctions pour en rater peu",
}
NOMS_MODES = {"prioritaire": "prioritaire", "equilibre": "équilibré", "sensible": "sensible"}
COLONNES_CLASSEMENT = {
    "fichier": "Fichier", "chemin": "Fichier", "fonctions": "Fonctions", "nb_fonctions": "Fonctions",
    "lignes": "Lignes", "nb_lignes": "Lignes", "risque_fichier": "Risque du fichier", "risque_max": "Score max",
    "fonctions_a_risque": "Fonctions à risque", "fonction_la_plus_risquee": "À relire en premier",
}
PAGES = ["Analyser un projet", "Mes analyses", "Fiabilité du modèle", "Mon compte"]
PAGE_ADMIN = "Administration"

ACCENT = "#FF7A59"
COULEURS_NIVEAU = {"élevé": ACCENT, "moyen": "#F2C14E", "faible": "#4CC38A"}
LOGO = ('<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="#0D1321" stroke-width="2.2" '
        'stroke-linecap="round" aria-hidden="true"><path d="M8 9h8v7a4 4 0 0 1-8 0z"/><path d="M9 9a3 3 0 0 1 6 0"/>'
        '<path d="M4 13h4M16 13h4M5 18l3-1M19 18l-3-1M5 8l3 2M19 8l-3 2"/></svg>')

st.set_page_config(page_title="Bug Predictor", page_icon="🐞", layout="wide", initial_sidebar_state="expanded")

# ---------- Habillage (thème : .streamlit/config.toml) ----------

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@500;700&family=Inter:wght@400;500;600&family=JetBrains+Mono:wght@400;600&display=swap');
html, body, .stApp, .stMarkdown, p, label, input, button, textarea, select { font-family: 'Inter', sans-serif; }
h1, h2, h3, .bp-h { font-family: 'Space Grotesk', sans-serif !important; letter-spacing: -0.02em; }
.block-container { padding-top: 2.2rem; padding-bottom: 4rem; max-width: 1280px; }
#MainMenu, footer { visibility: hidden; }
[data-testid="stExpandSidebarButton"], [data-testid="stSidebarCollapseButton"] { visibility: visible !important; opacity: 1 !important; }
[data-testid="stExpandSidebarButton"] { background: #FF7A59; border-radius: 10px; color: #0D1321 !important; box-shadow: 0 0 18px rgba(255,122,89,.5); }
[data-testid="stExpandSidebarButton"] svg { color: #0D1321 !important; fill: #0D1321 !important; }

.bp-mono { font-family: 'JetBrains Mono', monospace; }
.bp-sur { font-family: 'JetBrains Mono', monospace; font-size: 13px; color: #FF7A59; letter-spacing: .08em;
  text-transform: uppercase; margin-bottom: 6px; }
.bp-titre { font-family: 'Space Grotesk', sans-serif; font-size: 40px; font-weight: 700; letter-spacing: -.02em;
  line-height: 1.1; margin: 0; color: #EEF1F7; }
.bp-sous { color: #A3AEC4; font-size: 15px; margin: 8px 0 22px 0; }
.bp-section { font-family: 'Space Grotesk', sans-serif; font-size: 22px; font-weight: 700; color: #EEF1F7;
  margin: 30px 0 2px 0; }
.bp-legende { color: #A3AEC4; font-size: 13px; margin-bottom: 10px; }

/* cartes */
div[data-testid="stMetric"] { background: #141C2E; border: 1px solid #26324D; border-radius: 16px; padding: 18px 22px; }
div[data-testid="stMetricLabel"] p { color: #A3AEC4 !important; font-size: 14px; }
div[data-testid="stMetricValue"] { font-family: 'Space Grotesk', sans-serif; font-size: 42px; font-weight: 700; }
.bp-carte { background: #141C2E; border: 1px solid #26324D; border-radius: 16px; padding: 20px 24px; }
div[data-testid="stVerticalBlockBorderWrapper"] { border-radius: 16px !important; border-color: #26324D !important; background: #141C2E; }
div[data-testid="stDataFrame"] { border: 1px solid #26324D; border-radius: 14px; overflow: hidden; }

/* champs et boutons */
.stTextInput input { height: 46px; font-family: 'JetBrains Mono', monospace; font-size: 14px; }
.stButton button[kind="primary"], .stFormSubmitButton button[kind="primary"] { height: 48px; border-radius: 10px;
  font-weight: 600; color: #0D1321; border: 0; }
.stButton button[kind="primary"]:hover { filter: brightness(1.08); }
button[data-testid="stBaseButton-segmented_controlActive"] { background: #1E2942 !important; color: #EEF1F7 !important; }

/* pastilles et barres */
.bp-pastille { display: inline-block; white-space: nowrap; padding: 4px 11px; border-radius: 999px; color: #0D1321; font-weight: 600; font-size: 12px; }
.bp-barre { flex: 1; height: 6px; border-radius: 3px; background: #26324D; overflow: hidden; }
.bp-barre > div { height: 6px; }

/* panneau « pourquoi » */
.bp-fonction { display: flex; align-items: center; justify-content: space-between; gap: 12px; background: #0D1321;
  border-radius: 12px; padding: 14px 16px; margin: 6px 0 14px 0; }
.bp-ligne-metrique { display: flex; justify-content: space-between; align-items: baseline; border-bottom: 1px solid #1E2942;
  padding: 10px 0; color: #D5DBE7; font-size: 14px; }
.bp-ligne-metrique b { font-family: 'Space Grotesk', sans-serif; font-size: 26px; color: #EEF1F7; }

/* barre latérale */
.bp-logo { display: flex; align-items: center; gap: 10px; font-family: 'Space Grotesk', sans-serif; font-size: 19px;
  font-weight: 700; color: #EEF1F7; margin: 4px 0 26px 0; }
.bp-logo-carre { width: 34px; height: 34px; border-radius: 9px; background: #FF7A59; display: flex; align-items: center;
  justify-content: center; }
section[data-testid="stSidebar"] div[role="radiogroup"] { gap: 4px; }
section[data-testid="stSidebar"] div[role="radiogroup"] label { padding: 11px 14px; border-radius: 10px; width: 100%;
  border-left: 3px solid transparent; }
section[data-testid="stSidebar"] div[role="radiogroup"] label > div:first-child { display: none; }
section[data-testid="stSidebar"] div[role="radiogroup"] label p { font-size: 15px; color: #A3AEC4; }
section[data-testid="stSidebar"] div[role="radiogroup"] label:has(input:checked) { background: #1E2942; border-left-color: #FF7A59; }
section[data-testid="stSidebar"] div[role="radiogroup"] label:has(input:checked) p { color: #EEF1F7; font-weight: 600; }
.bp-compte { border-top: 1px solid #26324D; margin-top: 28px; padding-top: 16px; font-size: 13px; color: #A3AEC4; line-height: 1.6; }
.bp-compte b { color: #EEF1F7; word-break: break-all; }

/* connexion */
.bp-accueil-titre { font-family: 'Space Grotesk', sans-serif; font-size: 58px; font-weight: 700; line-height: 1.04;
  letter-spacing: -.025em; color: #EEF1F7; margin: 18px 0 18px 0; }
.bp-accueil-texte { color: #A3AEC4; font-size: 18px; line-height: 1.6; max-width: 600px; }
.bp-apercu { background: #141C2E; border: 1px solid #26324D; border-radius: 16px; max-width: 600px; margin-top: 30px; overflow: hidden; }
.bp-apercu-haut { display: flex; justify-content: space-between; align-items: center; padding: 13px 20px;
  border-bottom: 1px solid #26324D; color: #A3AEC4; font-size: 13px; }
.bp-etapes { display: flex; gap: 30px; margin-top: 30px; color: #A3AEC4; font-size: 14px; }
.bp-etapes span { color: #FF7A59; font-family: 'JetBrains Mono', monospace; margin-right: 8px; }
div[data-testid="stForm"] { background: #141C2E; border: 1px solid #26324D; border-radius: 18px; padding: 30px 28px; }

/* comparaison du modèle */
.bp-comp { display: grid; grid-template-columns: 230px minmax(0, 1fr); gap: 20px; align-items: center; margin: 16px 0; }
.bp-comp-barre { display: flex; align-items: center; gap: 12px; margin: 6px 0; }
.bp-comp-barre .bp-barre, .bp-comp-barre .bp-barre > div { height: 14px; border-radius: 4px; }
.bp-comp-barre .bp-barre { background: #1E2942; }
.bp-comp-barre b { font-family: 'JetBrains Mono', monospace; width: 48px; text-align: right; font-size: 14px; }

/* ---------- Animations ---------- */
@keyframes bp-aurore { 0% { background-position: 0% 0%, 100% 0%, 50% 100%; } 50% { background-position: 30% 20%, 70% 30%, 40% 80%; } 100% { background-position: 0% 0%, 100% 0%, 50% 100%; } }
@keyframes bp-monte { from { opacity: 0; transform: translateY(14px); } to { opacity: 1; transform: none; } }
@keyframes bp-remplit { from { transform: scaleX(0); } to { transform: scaleX(1); } }
@keyframes bp-reflet { from { background-position: 200% 0; } to { background-position: -200% 0; } }
@keyframes bp-pouls { 0% { box-shadow: 0 0 0 0 rgba(255,122,89,.55); } 70% { box-shadow: 0 0 0 10px rgba(255,122,89,0); } 100% { box-shadow: 0 0 0 0 rgba(255,122,89,0); } }
@keyframes bp-flotte { 0%, 100% { transform: translateY(0) rotate(0); } 50% { transform: translateY(-3px) rotate(-4deg); } }
@keyframes bp-curseur { 50% { opacity: 0; } }

.stApp { background-color: #0D1321;
  background-image: radial-gradient(40vw 40vw at 0% 0%, rgba(255,122,89,.13), transparent 60%),
                    radial-gradient(45vw 45vw at 100% 0%, rgba(91,140,255,.12), transparent 60%),
                    radial-gradient(50vw 40vw at 50% 100%, rgba(76,195,138,.07), transparent 60%);
  background-size: 140% 140%, 140% 140%, 140% 140%; background-attachment: fixed;
  animation: bp-aurore 26s ease-in-out infinite; }
.stApp::before { content: ""; position: fixed; inset: 0; pointer-events: none; z-index: 0;
  background-image: linear-gradient(rgba(255,255,255,.025) 1px, transparent 1px), linear-gradient(90deg, rgba(255,255,255,.025) 1px, transparent 1px);
  background-size: 48px 48px; mask-image: radial-gradient(ellipse at 50% 0%, #000 30%, transparent 75%);
  -webkit-mask-image: radial-gradient(ellipse at 50% 0%, #000 30%, transparent 75%); }

/* apparition en cascade */
.block-container [data-testid="stVerticalBlock"] > div { animation: bp-monte .55s cubic-bezier(.2,.8,.2,1) both; }
.block-container [data-testid="stVerticalBlock"] > div:nth-child(2) { animation-delay: .05s; }
.block-container [data-testid="stVerticalBlock"] > div:nth-child(3) { animation-delay: .10s; }
.block-container [data-testid="stVerticalBlock"] > div:nth-child(4) { animation-delay: .15s; }
.block-container [data-testid="stVerticalBlock"] > div:nth-child(5) { animation-delay: .20s; }
.block-container [data-testid="stVerticalBlock"] > div:nth-child(n+6) { animation-delay: .25s; }

/* cartes en verre dépoli, qui se soulèvent au survol */
div[data-testid="stMetric"], .bp-carte, div[data-testid="stForm"], .bp-apercu,
div[data-testid="stVerticalBlockBorderWrapper"] {
  background: rgba(20,28,46,.62) !important; backdrop-filter: blur(14px); -webkit-backdrop-filter: blur(14px);
  box-shadow: 0 1px 0 rgba(255,255,255,.04) inset, 0 12px 32px rgba(0,0,0,.25);
  transition: transform .25s ease, border-color .25s ease, box-shadow .25s ease; }
div[data-testid="stMetric"]:hover, .bp-carte:hover, .bp-apercu:hover {
  transform: translateY(-3px); border-color: rgba(255,122,89,.55) !important;
  box-shadow: 0 1px 0 rgba(255,255,255,.06) inset, 0 18px 40px rgba(0,0,0,.35), 0 0 0 1px rgba(255,122,89,.15), 0 0 28px rgba(255,122,89,.12); }
div[data-testid="stMetricValue"] { text-shadow: 0 0 24px rgba(255,122,89,.25); }

/* titres en dégradé animé */
.bp-titre, .bp-accueil-titre { background: linear-gradient(100deg, #EEF1F7 0%, #EEF1F7 40%, #FF9A7F 55%, #EEF1F7 70%, #EEF1F7 100%);
  background-size: 250% 100%; -webkit-background-clip: text; background-clip: text; color: transparent;
  animation: bp-reflet 9s linear infinite; }
.bp-sur::after { content: "_"; margin-left: 2px; animation: bp-curseur 1s steps(1) infinite; }

/* barres qui se remplissent */
.bp-barre > div { transform-origin: left; animation: bp-remplit 1.1s cubic-bezier(.2,.8,.2,1) both .2s;
  box-shadow: 0 0 12px rgba(255,122,89,.45); }

/* bouton principal lumineux */
.stButton button[kind="primary"], .stFormSubmitButton button[kind="primary"] {
  background: linear-gradient(120deg, #FF7A59, #FF5C7A 50%, #FF7A59) !important; background-size: 200% 100% !important;
  box-shadow: 0 8px 24px rgba(255,92,122,.35); transition: transform .15s ease, box-shadow .25s ease, background-position .6s ease; }
.stButton button[kind="primary"]:hover, .stFormSubmitButton button[kind="primary"]:hover {
  background-position: 100% 0 !important; transform: translateY(-1px); box-shadow: 0 12px 32px rgba(255,92,122,.5); }
.stButton button[kind="primary"]:active { transform: translateY(1px) scale(.99); }

/* pastille « risque élevé » qui pulse, logo qui flotte */
.bp-pastille[style*="#FF7A59"] { animation: bp-pouls 2s ease-out infinite; }
.bp-logo-carre { box-shadow: 0 0 24px rgba(255,122,89,.45); animation: bp-flotte 4s ease-in-out infinite; }

/* zone de dépôt et champs */
section[data-testid="stFileUploaderDropzone"] { border: 1.5px dashed #33405E; transition: border-color .25s, background .25s; }
section[data-testid="stFileUploaderDropzone"]:hover { border-color: #FF7A59; background: rgba(255,122,89,.05); }
.stTextInput input:focus { box-shadow: 0 0 0 3px rgba(255,122,89,.25) !important; }

/* menu latéral : élément actif lumineux */
section[data-testid="stSidebar"] { background: rgba(16,24,40,.85) !important; backdrop-filter: blur(16px); }
section[data-testid="stSidebar"] div[role="radiogroup"] label { transition: background .2s, transform .2s; }
section[data-testid="stSidebar"] div[role="radiogroup"] label:hover { background: rgba(30,41,66,.6); transform: translateX(3px); }
section[data-testid="stSidebar"] div[role="radiogroup"] label:has(input:checked) {
  background: linear-gradient(90deg, rgba(255,122,89,.18), rgba(30,41,66,.9) 60%); box-shadow: -6px 0 18px -6px rgba(255,122,89,.6); }

/* respect du réglage « réduire les animations » */
@media (prefers-reduced-motion: reduce) { *, *::before, *::after { animation: none !important; transition: none !important; } }
</style>
""", unsafe_allow_html=True)


# ---------- Petits composants ----------

def entete(sur_titre, titre, texte):
    st.markdown(f'<div class="bp-sur">{sur_titre}</div><div class="bp-titre">{titre}</div>'
                f'<div class="bp-sous">{texte}</div>', unsafe_allow_html=True)


def section(titre, legende=""):
    st.markdown(f'<div class="bp-section">{titre}</div>'
                + (f'<div class="bp-legende">{legende}</div>' if legende else ""), unsafe_allow_html=True)


def niveau(risque, seuils):
    if risque >= seuils["prioritaire"]:
        return "élevé"
    if risque >= seuils["sensible"]:
        return "moyen"
    return "faible"


def pastille(texte, niv):
    return f'<span class="bp-pastille" style="background:{COULEURS_NIVEAU[niv]}">{texte}</span>'


def score(x):
    return f"{x:.2f}".replace(".", ",")


def en_csv(tableau):
    """CSV lisible par Excel en français : séparateur « ; », virgule décimale, accents conservés."""
    return tableau.to_csv(sep=";", decimal=",", index=False).encode("utf-8-sig")


def nombre(n):
    return f"{n:,}".replace(",", " ")


def afficher_classement(tableau):
    """US5 : tableau des fichiers, du plus risqué au moins risqué, avec des titres lisibles."""
    tableau = tableau.rename(columns=COLONNES_CLASSEMENT)
    st.dataframe(
        tableau, hide_index=True, width="stretch",
        column_config={
            "Fichier": st.column_config.TextColumn("Fichier", width="large"),
            "Risque du fichier": st.column_config.ProgressColumn(
                "Risque du fichier", help="Somme des scores de risque de ses fonctions : plus il est élevé, plus il y a à relire",
                format="%.2f", min_value=0.0, max_value=max(float(tableau["Risque du fichier"].max()), 0.01)),
            "Score max": st.column_config.ProgressColumn(
                "Score max", help="Score de risque de la fonction la plus risquée du fichier (entre 0 et 1)",
                format="%.2f", min_value=0.0, max_value=1.0),
            "À relire en premier": st.column_config.TextColumn("À relire en premier", width="medium"),
        })


def date_lisible(iso):
    return datetime.fromisoformat(iso).strftime("%d/%m/%Y à %H:%M")


# ---------- US1 : connexion ----------

def ecran_connexion():
    gauche, droite = st.columns([1.3, 1], gap="large")
    with gauche:
        st.markdown(f"""
<div class="bp-logo"><div class="bp-logo-carre">{LOGO}</div>Bug Predictor</div>
<div class="bp-sur" style="margin-top:40px">Analyse de code C et C++</div>
<div class="bp-accueil-titre">Relisez d’abord le code qui a le plus de chances de casser.</div>
<div class="bp-accueil-texte">Bug Predictor mesure chaque fonction de votre projet et lui donne un score
de risque. Vous savez par où commencer la relecture.</div>
<div class="bp-apercu">
  <div class="bp-apercu-haut"><span class="bp-mono">libuv / src/win/fs.c</span>{pastille("Risque élevé", "élevé")}</div>
  <div style="padding:18px 20px">
    <div style="display:flex;justify-content:space-between;align-items:baseline">
      <div class="bp-mono" style="font-size:16px;font-weight:600;color:#EEF1F7">fs__open <span style="color:#7D8AA5;font-weight:400">· ligne 442</span></div>
      <div class="bp-h" style="font-size:28px;font-weight:700;color:{ACCENT}">0,62</div>
    </div>
    <div class="bp-barre" style="margin:12px 0"><div style="width:62%;background:{ACCENT}"></div></div>
    <div style="display:flex;gap:24px;font-size:13px;color:#A3AEC4"><span>254 lignes</span><span>23 lignes vides</span><span>contenu d’information 134,8</span></div>
  </div>
</div>
<div class="bp-etapes"><div><span>01</span>Importer</div><div><span>02</span>Analyser</div><div><span>03</span>Relire dans l’ordre</div></div>
""", unsafe_allow_html=True)
    with droite:
        st.markdown("<div style='height:120px'></div>", unsafe_allow_html=True)
        onglet_connexion, onglet_inscription = st.tabs(["Connexion", "Créer un compte"])
        with onglet_connexion:
            with st.form("connexion"):
                st.markdown('<div class="bp-h" style="font-size:32px;font-weight:700">Connexion</div>'
                            '<div class="bp-sous" style="margin:4px 0 8px 0">Connectez-vous pour analyser vos projets.</div>',
                            unsafe_allow_html=True)
                email = st.text_input("Email", placeholder="vous@exemple.com")
                mot_de_passe = st.text_input("Mot de passe", type="password")
                valider = st.form_submit_button("Se connecter", type="primary", width="stretch")
                st.caption("Mot de passe oublié ? Demandez à un administrateur de le réinitialiser.")
            if valider:
                utilisateur = bd.authentifier(email, mot_de_passe)
                if utilisateur:
                    st.session_state.utilisateur = utilisateur
                    st.rerun()
                else:
                    st.error("Email ou mot de passe incorrect.")
        with onglet_inscription:
            with st.form("inscription"):
                st.markdown('<div class="bp-h" style="font-size:32px;font-weight:700">Créer un compte</div>'
                            '<div class="bp-sous" style="margin:4px 0 8px 0">Votre mot de passe est stocké haché (PBKDF2).</div>',
                            unsafe_allow_html=True)
                nouvel_email = st.text_input("Email ", placeholder="vous@exemple.com")
                nouveau = st.text_input("Mot de passe ", type="password",
                                        help=f"Au moins {bd.LONGUEUR_MIN_MOT_DE_PASSE} caractères")
                confirmation = st.text_input("Confirmer le mot de passe", type="password")
                inscrire = st.form_submit_button("Créer mon compte", type="primary", width="stretch")
            if inscrire:
                if nouveau != confirmation:
                    st.error("Les deux mots de passe sont différents.")
                else:
                    try:
                        bd.creer_compte(nouvel_email, nouveau)
                    except bd.ErreurCompte as erreur:
                        st.error(str(erreur))
                    else:
                        st.session_state.utilisateur = bd.authentifier(nouvel_email, nouveau)
                        st.rerun()


# ---------- US2, US3, US4 : importer puis analyser ----------

def ecran_analyse():
    entete("Analyse", "Analyser un projet", "Le modèle analyse le code C et C++ (.c, .h, .cc, .cpp, .cxx, .hpp).")

    with st.container(border=True):
        onglet_code, onglet_fichier, onglet_git = st.tabs(["Coller du code", "Fichier ou archive ZIP", "Lien Git"])
        with onglet_code:
            c_code, c_langage = st.columns([5, 1])
            code = c_code.text_area("Code C ou C++", height=220, placeholder="int maximum(int a, int b) {\n    return a > b ? a : b;\n}")
            langage = c_langage.radio("Langage", list(LANGAGES), format_func=lambda x: {"c": "C", "cpp": "C++"}[x])
        with onglet_fichier:
            envoi = st.file_uploader("Fichier source ou archive ZIP du projet",
                                     type=["zip", "c", "h", "cc", "cpp", "cxx", "hpp"])
        with onglet_git:
            lien = st.text_input("Lien d'un dépôt Git public", placeholder="https://github.com/libuv/libuv")

        c_mode, c_bouton = st.columns([4, 1], vertical_alignment="bottom")
        with c_mode:
            mode = st.segmented_control("Mode", MODES, default="equilibre", required=True,
                                        format_func=lambda m: MODES_TEXTE[m].split(" :")[0]) or "equilibre"
        lancer = c_bouton.button("Analyser", type="primary", width="stretch")
        st.caption(MODES_TEXTE[mode] + ".")

    if lancer:
        if not code.strip() and not envoi and not lien.strip():
            st.warning("Collez du code, choisissez un fichier ou collez un lien Git.")
            return
        p = predicteur()
        try:
            with st.spinner("Import et analyse en cours…"):
                if code.strip():
                    dossier = p.importer_code(code, langage)
                    nom, source, url = f"Code collé ({'C' if langage == 'c' else 'C++'})", "CODE", None
                elif envoi:
                    dossier = p.importer_fichier(envoi.name, envoi.getvalue())
                    nom, source, url = envoi.name, "FICHIER", None
                else:
                    dossier = p.importer_git(lien)
                    nom, source, url = p.nom_du_depot(lien), "GIT", lien.strip()
                fonctions, fichiers = p.analyser(dossier, mode)
                bd.enregistrer_analyse(st.session_state.utilisateur["id"], nom, source, url, mode,
                                       p.meta["modele"], fichiers)
        except ErreurImport as erreur:
            st.error(str(erreur))
            return
        st.session_state.resultat = {"nom": nom, "mode": mode, "fonctions": fonctions, "fichiers": fichiers}
        n = int(fonctions['a_risque'].sum())
        st.toast(f"Analyse terminée : {n} fonction{'s' if n > 1 else ''} à risque sur {len(fonctions)}.")

    if "resultat" in st.session_state:
        afficher_resultat(st.session_state.resultat)


def afficher_resultat(resultat):
    fonctions, fichiers = resultat["fonctions"], resultat["fichiers"]
    meta = predicteur().meta
    seuils = meta["seuils"]
    nb_risque = int(fonctions["a_risque"].sum())

    st.markdown(f'<div style="display:flex;justify-content:space-between;align-items:baseline;flex-wrap:wrap;gap:12px;margin-top:30px">'
                f'<div class="bp-section" style="margin:0">Résultat : {escape(resultat["nom"])}</div>'
                f'<div style="color:#A3AEC4;font-size:14px">mode {NOMS_MODES[resultat["mode"]]} · modèle {meta["modele"]}</div></div>',
                unsafe_allow_html=True)
    c1, c2, c3 = st.columns(3)
    c1.metric("Fichiers analysés", len(fichiers))
    c2.metric("Fonctions analysées", len(fonctions))
    c3.metric("Fonctions à risque", nb_risque, delta=f"{nb_risque / len(fonctions):.0%} des fonctions",
              delta_color="off", delta_arrow="off")

    # US5 : classement des fichiers
    section("Classement des fichiers, du plus risqué au moins risqué",
            "Le risque d'un fichier est la somme des scores de risque de ses fonctions. Cliquez sur un titre de colonne pour trier.")
    afficher_classement(fichiers.reset_index())

    # US8 : export du rapport de risque
    nom_fichier = Path(resultat["nom"]).stem
    c_fichiers, c_fonctions, _ = st.columns([1, 1, 2])
    c_fichiers.download_button("Exporter le classement (CSV)", en_csv(fichiers.reset_index().rename(columns=COLONNES_CLASSEMENT)),
                               file_name=f"{nom_fichier}_classement.csv", mime="text/csv", width="stretch")
    colonnes = {"fichier": "Fichier", "fonction": "Fonction", "ligne": "Ligne", "risque": "Score de risque",
                "a_risque": "À risque"}
    c_fonctions.download_button("Exporter les fonctions (CSV)",
                                en_csv(fonctions[list(colonnes)].rename(columns=colonnes)),
                                file_name=f"{nom_fichier}_fonctions.csv", mime="text/csv", width="stretch")

    # US4 : score de risque par fonction  |  US6 : métriques qui expliquent le risque
    gauche, droite = st.columns([3, 2], gap="medium")
    with gauche:
        section("Détail d'un fichier")
        choix = st.selectbox("Fichier", fichiers.index)
        du_fichier = fonctions[fonctions["fichier"] == choix].sort_values("risque", ascending=False)
        detail = du_fichier[["fonction", "ligne", "risque"]].assign(
            niveau=du_fichier["risque"].map(lambda r: niveau(r, seuils).capitalize()),
            a_risque=du_fichier["a_risque"].map({True: "oui", False: "non"}))
        detail.columns = ["Fonction", "Ligne", "Score de risque", "Niveau", "À risque"]
        st.dataframe(detail, hide_index=True, width="stretch", height=min(380, 35 * (len(detail) + 1) + 3),
                     column_config={"Score de risque": st.column_config.ProgressColumn(
                         "Score de risque", help="Sortie du modèle entre 0 et 1 : sert à classer, ce n'est pas une probabilité",
                         format="%.2f", min_value=0.0, max_value=1.0)})
        st.caption(f"{len(du_fichier)} fonctions dans ce fichier · {int(du_fichier['a_risque'].sum())} à risque.")

    with droite:
        section("Pourquoi cette fonction ?", "Les trois métriques qui pèsent le plus dans la décision du modèle.")
        k = st.selectbox("Fonction", range(len(du_fichier)),
                         format_func=lambda j: f"{du_fichier.iloc[j]['fonction']} (l. {du_fichier.iloc[j]['ligne']})")
        ligne = du_fichier.iloc[k]
        niv = niveau(ligne["risque"], seuils)
        lignes_metriques = "".join(
            f'<div class="bp-ligne-metrique"><span>{NOMS_METRIQUES[m]}</span>'
            f'<b>{ligne[m]:.1f}</b></div>'.replace(".", ",") if m == "i" else
            f'<div class="bp-ligne-metrique"><span>{NOMS_METRIQUES[m]}</span><b>{ligne[m]:.0f}</b></div>'
            for m in METRIQUES_INFLUENTES)
        st.markdown(f"""
<div class="bp-carte">
  <div class="bp-fonction"><div class="bp-mono" style="font-size:15px;font-weight:600;color:#EEF1F7">{escape(str(ligne['fonction']))}
    <span style="color:#7D8AA5;font-weight:400">l. {ligne['ligne']}</span></div>
    {pastille(f"Score {score(ligne['risque'])} · Risque {niv}", niv)}</div>
  {lignes_metriques}
  <div style="color:#7D8AA5;font-size:13px;margin-top:12px;line-height:1.55">Plus une fonction est longue, plus son risque
  estimé augmente (étape 11 du notebook).</div>
</div>""", unsafe_allow_html=True)


# ---------- US5 : analyses enregistrées ----------

def ecran_historique():
    entete("Historique", "Mes analyses", "Chaque analyse est enregistrée : retrouvez son classement à tout moment.")
    analyses = bd.analyses_de(st.session_state.utilisateur["id"])
    if analyses.empty:
        st.info("Aucune analyse enregistrée pour l'instant.")
        return
    c1, c2, c3 = st.columns(3)
    c1.metric("Analyses enregistrées", len(analyses))
    c2.metric("Projets différents", analyses["nom"].nunique())
    c3.metric("Dernière analyse", datetime.fromisoformat(analyses.iloc[0]["date"]).strftime("%d/%m/%Y"))

    libelles = analyses.apply(lambda a: f"{date_lisible(a['date'])} · {a['nom']} · mode {NOMS_MODES[a['mode']]}"
                                        f" · {a['nb_fichiers']} fichier{'s' if a['nb_fichiers'] > 1 else ''}", axis=1)
    section("Classement enregistré")
    choix = st.selectbox("Analyse", range(len(analyses)), format_func=lambda i: libelles[i])
    id_prediction = int(analyses.loc[choix, "id_prediction"])
    classement = bd.classement_enregistre(id_prediction)
    afficher_classement(classement)

    c_export, c_suppr, _ = st.columns([1, 1, 2], vertical_alignment="bottom")
    c_export.download_button("Exporter (CSV)", en_csv(classement.rename(columns=COLONNES_CLASSEMENT)),
                             file_name=f"{Path(analyses.loc[choix, 'nom']).stem}_classement.csv",
                             mime="text/csv", width="stretch")
    with c_suppr.popover("Supprimer cette analyse", width="stretch"):
        st.write("Cette analyse sera définitivement supprimée.")
        if st.button("Confirmer la suppression", type="primary"):
            bd.supprimer_analyse(id_prediction, st.session_state.utilisateur["id"])
            st.toast("Analyse supprimée.")
            st.rerun()


# ---------- US7 : fiabilité du modèle ----------

def virgule(x):
    return f"{x:.2f}".replace(".", ",")


def barre_comparaison(titre, modele, taille):
    largeur = lambda v: max(0, round((v - 0.5) / 0.5 * 100))     # les barres partent de 0,5 (le hasard)
    return (f'<div class="bp-comp"><div style="color:#D5DBE7;font-size:14px">{titre}</div><div>'
            f'<div class="bp-comp-barre"><div class="bp-barre"><div style="width:{largeur(modele)}%;background:{ACCENT}"></div></div>'
            f'<b>{virgule(modele)}</b></div>'
            f'<div class="bp-comp-barre"><div class="bp-barre"><div style="width:{largeur(taille)}%;background:#6B7894"></div></div>'
            f'<b style="color:#A3AEC4;font-weight:400">{virgule(taille)}</b></div></div></div>')


def ecran_fiabilite():
    meta = predicteur().meta
    connus, inconnu, taille = meta["test_projets_connus"], meta["projet_inconnu_moyenne"], meta["test_tri_par_taille"]
    entete("Modèle", "Fiabilité du modèle",
           f"Modèle utilisé : {meta['modele']}, entraîné sur cinq projets NASA écrits en C et C++.")

    c1, c2, c3 = st.columns(3)
    c1.metric("AUC (projets connus)", virgule(connus["ROC_AUC"]))
    c2.metric("AUC (projet jamais vu)", virgule(inconnu["ROC_AUC"]))
    c3.metric("Bogues trouvés en relisant 20 % des fonctions", f"{connus['Rappel_top20']:.0%}".replace("%", "\u202f%"))

    st.markdown(f"""
<div class="bp-carte" style="margin-top:22px">
  <div style="display:flex;justify-content:space-between;align-items:flex-end;flex-wrap:wrap;gap:12px">
    <div><div class="bp-h" style="font-size:20px;font-weight:700">Le modèle comparé à un simple tri par taille</div>
      <div class="bp-legende" style="margin:4px 0 0 0">AUC : 0,5 correspond au hasard, 1 à un classement parfait. Les barres partent de 0,5.</div></div>
    <div style="display:flex;gap:18px;font-size:13px;color:#D5DBE7">
      <span><span style="display:inline-block;width:12px;height:12px;border-radius:3px;background:{ACCENT};margin-right:6px"></span>Modèle</span>
      <span><span style="display:inline-block;width:12px;height:12px;border-radius:3px;background:#6B7894;margin-right:6px"></span>Tri par taille</span>
    </div>
  </div>
  {barre_comparaison("Projets connus (test)", connus["ROC_AUC"], taille["ROC_AUC"])}
  {barre_comparaison("Projet jamais vu (moyenne)", inconnu["ROC_AUC"], inconnu["ROC_AUC_taille"])}
</div>""", unsafe_allow_html=True)

    gauche, droite = st.columns(2, gap="medium")
    gauche.markdown(f"""
<div class="bp-carte" style="margin-top:16px;height:100%">
  <div class="bp-h" style="font-size:18px;font-weight:700;margin-bottom:8px">Lire ces chiffres</div>
  <ul style="color:#D5DBE7;font-size:14px;line-height:1.6;padding-left:18px;margin:0">
    <li><b>Score de risque</b> : la sortie du modèle, entre 0 et 1. Il sert à classer les fonctions ; ce n'est pas une probabilité calibrée (un score de 0,60 ne veut pas dire 60 % de chances de bogue).</li>
    <li><b>AUC</b> : chance que le modèle classe une fonction boguée avant une fonction saine. Ici {connus['ROC_AUC']:.2f}.</li>
    <li><b>Rappel en relisant 20 %</b> : en relisant les 20 % de fonctions les plus risquées, on trouve {connus['Rappel_top20']:.0%} des bogues.</li>
    <li><b>Projet jamais vu</b> : AUC de {inconnu['ROC_AUC']:.2f}, à peu près comme un simple tri par taille ({inconnu['ROC_AUC_taille']:.2f}).</li>
    <li><b>Comparaison</b> : un tri par taille obtient une AUC de {taille['ROC_AUC']:.2f} sur les projets connus.</li>
  </ul>
</div>""", unsafe_allow_html=True)
    droite.markdown("""
<div class="bp-carte" style="margin-top:16px;background:#1B2540;border-color:#33405E;height:100%">
  <div class="bp-h" style="font-size:18px;font-weight:700;margin-bottom:8px">À retenir</div>
  <div style="color:#D5DBE7;font-size:14px;line-height:1.6">Le modèle sert à choisir quoi relire en premier :
  il ne prouve pas qu'une fonction contient un bogue.</div>
</div>""", unsafe_allow_html=True)


# ---------- Mon compte ----------

def ecran_compte():
    utilisateur = st.session_state.utilisateur
    entete("Compte", "Mon compte", f"Connecté en tant que {escape(utilisateur['email'])}.")
    with st.form("mot_de_passe"):
        section("Changer mon mot de passe")
        actuel = st.text_input("Mot de passe actuel", type="password")
        nouveau = st.text_input("Nouveau mot de passe", type="password",
                                help=f"Au moins {bd.LONGUEUR_MIN_MOT_DE_PASSE} caractères")
        confirmation = st.text_input("Confirmer le nouveau mot de passe", type="password")
        changer = st.form_submit_button("Changer le mot de passe", type="primary")
    if changer:
        if not bd.authentifier(utilisateur["email"], actuel):
            st.error("Mot de passe actuel incorrect.")
        elif nouveau != confirmation:
            st.error("Les deux nouveaux mots de passe sont différents.")
        else:
            try:
                bd.changer_mot_de_passe(utilisateur["email"], nouveau)
                st.success("Mot de passe changé.")
            except bd.ErreurCompte as erreur:
                st.error(str(erreur))


# ---------- Administration (rôle administrateur) ----------

def ecran_administration():
    entete("Administration", "Comptes", "Réinitialiser un mot de passe oublié, changer un rôle ou supprimer un compte.")
    liste = bd.comptes()
    st.dataframe(liste.rename(columns={"email": "Email", "role": "Rôle", "nb_analyses": "Analyses"})
                 .drop(columns="id_utilisateur"), hide_index=True, width="stretch")
    i = st.selectbox("Compte", range(len(liste)), format_func=lambda j: liste.loc[j, "email"])
    id_compte, email = int(liste.loc[i, "id_utilisateur"]), liste.loc[i, "email"]
    moi = id_compte == st.session_state.utilisateur["id"]

    gauche, droite = st.columns(2, gap="medium")
    with gauche.form("reinitialiser"):
        section("Réinitialiser le mot de passe")
        nouveau = st.text_input("Nouveau mot de passe", type="password",
                                help=f"Au moins {bd.LONGUEUR_MIN_MOT_DE_PASSE} caractères ; à transmettre à l'utilisateur")
        if st.form_submit_button("Réinitialiser", type="primary"):
            try:
                bd.changer_mot_de_passe(email, nouveau)
                st.success(f"Mot de passe de {email} réinitialisé.")
            except bd.ErreurCompte as erreur:
                st.error(str(erreur))
    with droite:
        section("Rôle et suppression")
        role = st.selectbox("Rôle", bd.ROLES, index=bd.ROLES.index(liste.loc[i, "role"]), disabled=moi)
        if st.button("Enregistrer le rôle", disabled=moi):
            bd.changer_role(id_compte, role)
            st.rerun()
        with st.popover("Supprimer ce compte", disabled=moi):
            st.write(f"Le compte {email} et ses {liste.loc[i, 'nb_analyses']} analyses seront supprimés.")
            if st.button("Confirmer la suppression du compte", type="primary"):
                bd.supprimer_compte(id_compte)
                st.rerun()
        if moi:
            st.caption("Vous ne pouvez pas modifier ni supprimer votre propre compte ici.")


# ---------- Navigation ----------

if "utilisateur" not in st.session_state:
    ecran_connexion()
else:
    utilisateur = st.session_state.utilisateur
    st.sidebar.markdown(f'<div class="bp-logo"><div class="bp-logo-carre">{LOGO}</div>Bug Predictor</div>',
                        unsafe_allow_html=True)
    pages = PAGES + ([PAGE_ADMIN] if utilisateur["role"] == "administrateur" else [])
    page = st.sidebar.radio("Menu", pages, label_visibility="collapsed")
    st.sidebar.markdown(f'<div class="bp-compte">Connecté<br><b>{escape(utilisateur["email"])}</b><br>'
                        f'Rôle : {escape(utilisateur["role"])}</div>', unsafe_allow_html=True)
    if st.sidebar.button("Se déconnecter", width="stretch"):
        st.session_state.clear()
        st.rerun()
    {"Analyser un projet": ecran_analyse, "Mes analyses": ecran_historique, "Fiabilité du modèle": ecran_fiabilite,
     "Mon compte": ecran_compte, PAGE_ADMIN: ecran_administration}[page]()
