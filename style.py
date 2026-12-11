"""
style.py - Apparence de l'interface (couleurs, cartes, anneaux de progression).

Palette inspiree d'une maquette de tableau de bord : fond mauve doux, panneaux
creme, cartes lilas, anneaux colores. Ce fichier ne contient que de l'habillage :
aucune logique metier.
"""

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Quicksand:wght@400;500;600;700&display=swap');

:root {
  --creme: #F6EEE3;  --creme2: #F1E7DC;  --lilas: #E3D3E0;  --lilas2: #D9C6D6;
  --mauve: #8E6B8A;  --mauve-fonce: #755373;  --prune: #3B2A3E;
  --fond1: #CDB4C9;  --fond2: #DCC8D8;
  --rose: #E0708F;   --menthe: #6FB1A8;  --ambre: #F2B544;
}

/* ---------- Fond de page et panneau principal ---------- */
.stApp {
  background: linear-gradient(160deg, var(--fond1) 0%, var(--fond2) 100%);
  font-family: 'Quicksand', sans-serif;
  color: var(--prune);
}
[data-testid="stHeader"] { background: transparent; }
[data-testid="stMainBlockContainer"], .block-container {
  background: var(--creme);
  border-radius: 28px;
  padding: 2rem 2.4rem 2.5rem 2.4rem;
  margin: 1rem 1.2rem;
  box-shadow: 0 12px 40px rgba(80, 50, 85, .18);
}
.stApp h1, .stApp h2, .stApp h3, .stApp h4, .stApp p, .stApp label, .stApp li {
  color: var(--prune);
  font-family: 'Quicksand', sans-serif;
}

/* ---------- Barre laterale ---------- */
[data-testid="stSidebar"] {
  background: var(--creme2);
  border-radius: 0 28px 28px 0;
  box-shadow: 6px 0 30px rgba(80, 50, 85, .12);
}
[data-testid="stSidebar"] > div:first-child { background: transparent; }
[data-testid="stSidebar"] .stButton { width: 100%; }
[data-testid="stSidebar"] .stButton > button,
[data-testid="stSidebar"] .stButton > button[kind="secondary"],
[data-testid="stSidebar"] .stButton > button[data-testid="stBaseButton-secondary"] {
  width: 100%; justify-content: flex-start; text-align: left;
  border: none; border-radius: 16px; padding: .7rem 1rem;
  background: transparent; color: var(--prune); font-weight: 500; box-shadow: none;
}
[data-testid="stSidebar"] .stButton > button p { text-align: left; color: var(--prune); }
[data-testid="stSidebar"] .stButton > button:hover { background: var(--lilas); }
[data-testid="stSidebar"] .stButton > button[kind="primary"],
[data-testid="stSidebar"] .stButton > button[data-testid="stBaseButton-primary"] {
  background: #FBF6EE; color: var(--prune); font-weight: 700;
  box-shadow: 0 3px 12px rgba(80, 50, 85, .16);
}
[data-testid="stSidebar"] .stButton > button[kind="primary"] p,
[data-testid="stSidebar"] .stButton > button[data-testid="stBaseButton-primary"] p { color: var(--prune); }
.logo { font-size: 1.55rem; font-weight: 700; color: var(--mauve-fonce); padding: .2rem .4rem 1rem .4rem; }
.logo span { color: var(--rose); }
.profil { display: flex; align-items: center; gap: .8rem; padding: .2rem .4rem 1.2rem .4rem; }
.profil .avatar {
  width: 52px; height: 52px; border-radius: 50%; flex: none;
  background: linear-gradient(135deg, var(--mauve), var(--rose));
  color: #fff; display: grid; place-items: center; font-weight: 700;
}
.profil .nom { font-weight: 700; color: var(--prune); line-height: 1.2; }
.profil .detail { font-size: .8rem; color: #7A6580; }

/* ---------- En-tete de page ---------- */
.entete { display: flex; justify-content: space-between; align-items: flex-start;
          gap: 1rem; margin-bottom: 1.3rem; }
.entete h1 { margin: 0; padding: 0; font-size: 1.9rem; font-weight: 600;
             letter-spacing: .03em; text-transform: uppercase; color: var(--prune); }
.entete p { margin: .3rem 0 0 0; color: #6B5470; }
.puce { background: var(--lilas); border-radius: 999px; padding: .45rem 1.1rem;
        font-size: .85rem; display: inline-flex; align-items: center; gap: .5rem;
        color: var(--prune); white-space: nowrap; }
.puce .point { width: .6rem; height: .6rem; border-radius: 50%; background: var(--menthe); }
.puce .point.off { background: #B9A5B6; }

/* ---------- Cartes ---------- */
[data-testid="stMetric"] {
  background: var(--lilas); border-radius: 18px; padding: .9rem 1.1rem;
  box-shadow: 0 2px 8px rgba(80, 50, 85, .08);
}
[data-testid="stMetricLabel"] { color: #6B5470; }
[data-testid="stMetricValue"] { color: var(--prune); font-weight: 700; }
[data-testid="stPlotlyChart"] {
  background: var(--lilas); border-radius: 18px; padding: .5rem;
  box-shadow: 0 2px 8px rgba(80, 50, 85, .08);
}
[data-testid="stExpander"] { background: var(--lilas); border: none; border-radius: 16px; }
[data-testid="stExpander"] details { border: none; }
[data-testid="stAlert"] { border-radius: 14px; }
.etape { background: var(--lilas); border-radius: 16px; padding: .85rem 1.1rem;
         margin-bottom: .6rem; color: var(--prune); }

/* ---------- Boutons ---------- */
.stButton > button[kind="primary"],
.stButton > button[data-testid="stBaseButton-primary"] {
  background: var(--mauve); color: #fff; border: none; border-radius: 999px;
  padding: .5rem 1.5rem; font-weight: 600;
}
.stButton > button[kind="primary"] p,
.stButton > button[data-testid="stBaseButton-primary"] p { color: #fff; }
.stButton > button[kind="primary"]:hover,
.stButton > button[data-testid="stBaseButton-primary"]:hover { background: var(--mauve-fonce); color: #fff; }
.stButton > button[kind="secondary"],
.stButton > button[data-testid="stBaseButton-secondary"],
.stDownloadButton > button, [data-testid="stFormSubmitButton"] > button {
  background: var(--lilas); color: var(--prune); border: none; border-radius: 999px;
  padding: .5rem 1.4rem; font-weight: 600;
}

/* ---------- Champs ---------- */
[data-baseweb="input"], [data-baseweb="select"] > div, [data-baseweb="textarea"] { border-radius: 14px; }

/* ---------- Panneau d'anneaux (colonne de droite du tableau de bord) ---------- */
.panneau { background: var(--lilas2); border: 1px solid rgba(142, 107, 138, .35);
           border-radius: 24px; padding: .9rem; }
.carte-anneau { background: var(--mauve); border-radius: 20px; padding: 1rem .8rem 1.1rem .8rem;
                margin-bottom: .8rem; text-align: center; }
.carte-anneau, .carte-anneau * { color: #fff !important; }
.carte-anneau .titre { opacity: .92; font-size: .95rem; margin-bottom: .7rem; }
.anneau { --p: 50; --c: var(--rose); position: relative; width: 104px; height: 104px;
          border-radius: 50%; margin: 0 auto; display: grid; place-items: center;
          background: conic-gradient(var(--c) calc(var(--p) * 1%), rgba(255, 255, 255, .22) 0); }
.anneau::before { content: ""; position: absolute; inset: 11px; border-radius: 50%;
                  background: var(--mauve); }
.anneau span { position: relative; font-weight: 700; font-size: 1.15rem; }
.panneau .legende { font-size: .78rem; color: #6B5470; text-align: center; padding: .1rem .3rem 0 .3rem; }
</style>
"""

COULEUR_ROSE, COULEUR_MENTHE, COULEUR_AMBRE = "#E0708F", "#6FB1A8", "#F2B544"


def entete_html(titre, sous_titre="", connecte=False):
    """Titre de page en majuscules + pastille d'etat de la connexion."""
    point = "point" if connecte else "point off"
    etat = "Base connectée" if connecte else "Connexion à tester"
    return ('<div class="entete"><div><h1>%s</h1><p>%s</p></div>'
            '<div class="puce"><span class="%s"></span>%s</div></div>'
            % (titre, sous_titre, point, etat))


def logo_html():
    return '<div class="logo">BI<span>·</span>Commandes</div>'


def profil_html(nom, detail, initiales):
    return ('<div class="profil"><div class="avatar">%s</div><div>'
            '<div class="nom">%s</div><div class="detail">%s</div></div></div>'
            % (initiales, nom, detail))


def anneau_html(titre, pourcentage, couleur):
    """Carte sombre avec un anneau de progression (conic-gradient)."""
    p = int(max(0, min(100, round(pourcentage))))
    return ('<div class="carte-anneau"><div class="titre">%s</div>'
            '<div class="anneau" style="--p:%d; --c:%s"><span>%d%%</span></div></div>'
            % (titre, p, couleur, p))


def panneau_anneaux_html(elements, legende=""):
    """elements : liste de (titre, pourcentage, couleur)."""
    cartes = "".join(anneau_html(t, p, c) for t, p, c in elements)
    pied = '<div class="legende">%s</div>' % legende if legende else ""
    return '<div class="panneau">%s%s</div>' % (cartes, pied)
