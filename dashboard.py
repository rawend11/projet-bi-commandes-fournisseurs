"""
dashboard.py - Logique du tableau de bord :
lecture du DW (requete SQL avec jointures), filtres, KPI, graphiques.
Aucun code d'interface ici : c'est app.py (Streamlit) qui affiche les resultats.
"""
import warnings

import pandas as pd

MESURES = ["qte", "prix_commande", "temps_livraison_min"]

# Requete en etoile : la table de faits jointe a ses 3 dimensions.
# dim_pays est jointe DEUX fois (alias pf et pl) : un alias par role.
REQUETE = """
SELECT f.id_commande,
       t.date_complete, t.annee, t.trimestre, t.mois, t.nom_mois,
       fo.nom_fournisseur,
       pf.libelle_pays AS pays_fournisseur,
       pl.libelle_pays AS pays_livraison,
       f.qte, f.prix_commande, f.temps_livraison_min
FROM fait_commande f
JOIN dim_temps       t  ON t.temps_key          = f.temps_key
JOIN dim_fournisseur fo ON fo.fournisseur_key   = f.fournisseur_key
JOIN dim_pays        pf ON pf.pays_key          = f.pays_fournisseur_key
JOIN dim_pays        pl ON pl.pays_key          = f.pays_livraison_key
"""


# ---------------------------------------------------------------
# Lecture du Data Warehouse
# ---------------------------------------------------------------
def charger_donnees(params):
    """Lit le DW et renvoie un DataFrame. Leve des erreurs claires."""
    import psycopg2
    try:
        conn = psycopg2.connect(connect_timeout=5, **params)
    except psycopg2.OperationalError as e:
        raise ConnectionError("Connexion refusee : %s" % str(e).strip())

    try:
        with warnings.catch_warnings():
            # pandas prefere SQLAlchemy mais accepte psycopg2 (comme en cours)
            warnings.simplefilter("ignore", UserWarning)
            df = pd.read_sql_query(REQUETE, conn)
    except Exception as e:
        raise RuntimeError(
            "Lecture du Data Warehouse impossible (tables creees et chargees ?) : %s"
            % str(e).strip())
    finally:
        conn.close()

    if df.empty:
        raise ValueError("Le Data Warehouse est vide : lancez d'abord l'ETL.")

    # PostgreSQL renvoie les NUMERIC sous forme de Decimal : on convertit en float
    for col in MESURES:
        df[col] = df[col].astype(float)
    df["date_complete"] = pd.to_datetime(df["date_complete"])
    return df


# ---------------------------------------------------------------
# Filtres et KPI
# ---------------------------------------------------------------
def filtrer(df, annee_min, annee_max, pays_livraison=None,
            pays_fournisseur=None, fournisseurs=None):
    """Applique les filtres. Une liste vide ou None = pas de filtre."""
    masque = df["annee"].between(annee_min, annee_max)
    if pays_livraison:
        masque &= df["pays_livraison"].isin(pays_livraison)
    if pays_fournisseur:
        masque &= df["pays_fournisseur"].isin(pays_fournisseur)
    if fournisseurs:
        masque &= df["nom_fournisseur"].isin(fournisseurs)
    return df[masque]


def calculer_kpi(df):
    """Indicateurs cles de performance du tableau de bord."""
    qte = df["qte"].sum()
    montant = df["prix_commande"].sum()
    return {
        "montant_total": montant,
        "qte_totale": qte,
        "nb_commandes": len(df),
        # moyenne PONDEREE : somme des prix / somme des quantites
        "prix_unitaire_moyen": montant / qte if qte else 0.0,
        "delai_moyen_min": df["temps_livraison_min"].mean(),  # ignore les NULL
    }


def calculer_poids(df_total, df_filtre):
    """Poids de la selection filtree dans tout le DW, en pourcentage (0 a 100).

    Sans filtre, les trois valeurs valent 100. Ce sont les valeurs des anneaux
    de l'interface.
    """
    def part(a, b):
        return 100.0 * a / b if b else 0.0

    return {
        "montant": part(df_filtre["prix_commande"].sum(), df_total["prix_commande"].sum()),
        "commandes": part(len(df_filtre), len(df_total)),
        "fournisseurs": part(df_filtre["nom_fournisseur"].nunique(),
                             df_total["nom_fournisseur"].nunique()),
    }


def formater_nombre(x, decimales=0):
    """12345678.9 -> '12 345 679' (separateur d'espace)."""
    if pd.isna(x):
        return "n/d"
    return f"{x:,.{decimales}f}".replace(",", " ")


# ---------------------------------------------------------------
# Agregations (separees des graphiques pour pouvoir les tester)
# ---------------------------------------------------------------
def agg_evolution(df):
    return df.groupby("annee", as_index=False)["prix_commande"].sum()


def agg_top_fournisseurs(df, n=10):
    g = df.groupby("nom_fournisseur", as_index=False)["prix_commande"].sum()
    return g.nlargest(n, "prix_commande").sort_values("prix_commande")


def agg_delai_par_pays(df, n=10):
    g = (df.dropna(subset=["temps_livraison_min"])
           .groupby("pays_livraison", as_index=False)["temps_livraison_min"].mean())
    return g.nlargest(n, "temps_livraison_min").sort_values("temps_livraison_min")


# ---------------------------------------------------------------
# Graphiques plotly (renvoient None si aucune donnee)
# ---------------------------------------------------------------
PALETTE = ["#8E6B8A", "#E0708F", "#6FB1A8", "#F2B544", "#B79AB3", "#5C4560"]


def _habiller(fig):
    """Fond transparent (la carte lilas de l'interface apparait derriere) et couleurs du theme."""
    fig.update_layout(paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                      font=dict(color="#3B2A3E"), margin=dict(l=20, r=20, t=55, b=25),
                      title_font_size=15)
    fig.update_xaxes(gridcolor="rgba(142,107,138,.18)")
    fig.update_yaxes(gridcolor="rgba(142,107,138,.18)")
    return fig


def _plotly():
    """Importe plotly express et applique le theme graphique du projet."""
    import plotly.express as px
    px.defaults.template = "plotly_white"
    px.defaults.color_discrete_sequence = PALETTE
    return px

def fig_evolution(df):
    """COURBE : montant total des commandes par annee."""
    px = _plotly()
    if df.empty:
        return None
    fig = px.line(agg_evolution(df), x="annee", y="prix_commande", markers=True,
                  title="Evolution du montant des commandes par annee",
                  labels={"annee": "Annee", "prix_commande": "Montant total"})
    return _habiller(fig)


def fig_top_fournisseurs(df, n=10):
    """DIAGRAMME A BARRES : les n fournisseurs au plus fort montant."""
    px = _plotly()
    if df.empty:
        return None
    fig = px.bar(agg_top_fournisseurs(df, n), x="prix_commande", y="nom_fournisseur",
                 orientation="h", title="Top %d fournisseurs par montant" % n,
                 labels={"prix_commande": "Montant total", "nom_fournisseur": "Fournisseur"})
    return _habiller(fig)


def fig_delai_par_pays(df, n=10):
    """DIAGRAMME A BARRES : les n pays de livraison au delai moyen le plus long."""
    px = _plotly()
    g = agg_delai_par_pays(df, n)
    if g.empty:
        return None
    fig = px.bar(g, x="temps_livraison_min", y="pays_livraison", orientation="h",
                 title="Delai moyen de livraison par pays (les %d plus longs)" % n,
                 labels={"temps_livraison_min": "Delai moyen (minutes)",
                         "pays_livraison": "Pays de livraison"})
    return _habiller(fig)


def fig_histogramme_montants(df):
    """HISTOGRAMME : repartition des montants de commande."""
    px = _plotly()
    if df.empty:
        return None
    fig = px.histogram(df, x="prix_commande", nbins=30,
                       title="Repartition des montants de commande",
                       labels={"prix_commande": "Montant d'une commande"})
    fig.update_layout(yaxis_title="Nombre de commandes")
    return _habiller(fig)
