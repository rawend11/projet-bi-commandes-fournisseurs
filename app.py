"""
app.py - Interface Streamlit pour piloter tout le processus BI :
configuration, sources, ETL, tableau de bord, analyse OLAP, automatisation.

Ce fichier ne contient que l'INTERFACE. La logique est dans :
  etl.py (ETL), dashboard.py (tableau de bord), olap.py (cube OLAP).
Lancement : streamlit run app.py   (depuis le dossier du projet)
"""
import os
import re
import time
from glob import glob

import pandas as pd
import streamlit as st

import dashboard
import etl
import ml
import olap
import style

st.set_page_config(page_title="BI - Commandes fournisseurs",
                   page_icon="📦", layout="wide")

st.markdown(style.CSS, unsafe_allow_html=True)

PARAMS_DEFAUT = {"host": "localhost", "port": 5432, "dbname": "dw_commandes",
                 "user": "postgres", "password": ""}

DIMENSIONS_FILTRE = {
    "Année": "annee", "Trimestre": "trimestre", "Mois": "mois",
    "Pays de livraison": "pays_livraison",
    "Pays du fournisseur": "pays_fournisseur", "Fournisseur": "nom_fournisseur",
}


# ---------------------------------------------------------------
# Outils communs
# ---------------------------------------------------------------
def get_params():
    return st.session_state.setdefault("params", dict(PARAMS_DEFAUT))


def bandeau(titre, sous_titre=""):
    """En-tete de page : titre en majuscules et pastille d'etat de la connexion."""
    st.markdown(style.entete_html(titre, sous_titre,
                                  bool(st.session_state.get("connexion_ok"))),
                unsafe_allow_html=True)


def _cle_tri(libelle):
    """Trie « Pays 2 » avant « Pays 10 » (ordre numerique)."""
    nombres = re.findall(r"\d+", libelle)
    return (int(nombres[-1]), libelle) if nombres else (10**9, libelle)


def creer_suivi(barre, zone):
    """Fabrique les deux fonctions de suivi : barre de progression et journal."""
    lignes = []

    def progression(pct, message=""):
        barre.progress(max(0, min(100, int(pct))))

    def journal(message):
        lignes.append("%s  %s" % (time.strftime("%H:%M:%S"), message))
        zone.code("\n".join(lignes[-200:]), language=None)

    return progression, journal


def fmt(valeur, decimales=0):
    return dashboard.formater_nombre(valeur, decimales)


def afficher_bilan(bilan):
    rejetees = (bilan["lignes_vides_supprimees"] + bilan["doublons_supprimes"]
                + bilan.get("pays_inconnus_supprimes", 0))
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Lignes lues", fmt(bilan["lignes_lues"]))
    c2.metric("Lignes rejetées", fmt(rejetees))
    c3.metric("Commandes chargées", fmt(bilan["fait_commande"]))
    c4.metric("Durée (s)", fmt(bilan["duree_secondes"], 2))
    with st.expander("Détail du chargement"):
        st.write({
            "dim_temps (jours)": bilan["dim_temps"],
            "dim_fournisseur": bilan["dim_fournisseur"],
            "dim_pays": bilan["dim_pays"],
            "fait_commande": bilan["fait_commande"],
            "temps de livraison mis à NULL": bilan["temps_livraison_aberrants"],
            "ids rejetés (pays inconnus)": bilan.get("ids_pays_inconnus", []),
            "erreurs de chargement": bilan["erreurs"] or "aucune",
        })


def afficher_historique():
    historique = etl.lire_historique()
    st.subheader("Historique des exécutions")
    if historique.empty:
        st.caption("Aucune exécution enregistrée pour le moment.")
        return
    st.dataframe(historique.iloc[::-1])
    st.download_button("Exporter l'historique (CSV)",
                       historique.to_csv(index=False).encode("utf-8"),
                       "historique_etl.csv", "text/csv")


def charger_dw():
    """Lit le DW dans la session. Renvoie True si tout s'est bien passe."""
    try:
        with st.spinner("Lecture du Data Warehouse..."):
            st.session_state["df"] = dashboard.charger_donnees(get_params())
        return True
    except (ConnectionError, RuntimeError, ValueError) as erreur:
        st.session_state.pop("df", None)
        st.error(str(erreur))
        return False


# ---------------------------------------------------------------
# Page 0 : accueil
# ---------------------------------------------------------------
def page_accueil():
    bandeau("Pilotage du processus BI",
            "Commandes fournisseurs : Data Warehouse, ETL, tableau de bord et OLAP")
    etat = st.session_state
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Connexion", "OK" if etat.get("connexion_ok") else "à tester")
    c2.metric("Source", os.path.basename(etat["chemin_csv"]) if etat.get("chemin_csv") else "à choisir")
    c3.metric("ETL", "exécuté" if etat.get("etl_ok") else "à lancer")
    c4.metric("Tableau de bord", "chargé" if etat.get("df") is not None else "à charger")

    st.markdown("### Parcours conseillé")
    etapes = [
        ("1. Configuration", "saisir les paramètres PostgreSQL et tester la connexion"),
        ("2. Sources", "choisir le fichier à charger et vérifier son aperçu"),
        ("3. ETL", "lancer l'extraction, le nettoyage et le chargement du Data Warehouse"),
        ("4. Tableau de bord", "analyser les indicateurs avec des filtres"),
        ("5. Analyse OLAP", "roll-up, drill-down, slice et dice sur le cube"),
        ("6. Automatisation", "tout enchaîner en un seul clic"),
        ("7. Prévision (ML, optionnel)", "prévoir une mesure mensuelle avec scikit-learn"),
    ]
    for titre, texte in etapes:
        st.markdown('<div class="etape"><b>%s</b> : %s</div>' % (titre, texte),
                    unsafe_allow_html=True)


# ---------------------------------------------------------------
# Page 1 : configuration
# ---------------------------------------------------------------
def page_configuration():
    bandeau("Configuration", "Connexion au Data Warehouse PostgreSQL")
    p = get_params()
    with st.form("form_connexion"):
        c1, c2 = st.columns(2)
        host = c1.text_input("Hôte", p["host"])
        port = c2.number_input("Port", value=int(p["port"]), step=1)
        dbname = c1.text_input("Base de données", p["dbname"])
        user = c2.text_input("Utilisateur", p["user"])
        password = st.text_input("Mot de passe", p["password"], type="password")
        envoi = st.form_submit_button("Tester la connexion")

    if envoi:
        st.session_state["params"] = {"host": host, "port": int(port),
                                      "dbname": dbname, "user": user,
                                      "password": password}
        ok, message = etl.tester_connexion(st.session_state["params"])
        st.session_state["connexion_ok"] = ok
        (st.success if ok else st.error)(message)
    elif st.session_state.get("connexion_ok"):
        st.success("Connexion déjà validée pour la base « %s »." % p["dbname"])


# ---------------------------------------------------------------
# Page 2 : sources de donnees
# ---------------------------------------------------------------
def page_sources():
    bandeau("Sources de données", "Choix du fichier source et aperçu")
    dossier = st.text_input("Dossier des sources",
                            value=st.session_state.get("dossier", "data"))
    st.session_state["dossier"] = dossier

    if not os.path.isdir(dossier):
        st.error("Dossier introuvable : %s" % os.path.abspath(dossier))
        return
    fichiers = sorted(glob(os.path.join(dossier, "*.csv")))
    if not fichiers:
        st.warning("Aucun fichier .csv dans le dossier « %s »." % dossier)
        return

    noms = [os.path.basename(f) for f in fichiers]
    defaut = noms.index("Projet3.csv") if "Projet3.csv" in noms else 0
    nom = st.selectbox("Fichier source", noms, index=defaut)
    chemin = os.path.join(dossier, nom)
    st.session_state["chemin_csv"] = chemin

    try:
        apercu = etl.lire_apercu(chemin)
    except (FileNotFoundError, ValueError) as erreur:
        st.error(str(erreur))
        return

    c1, c2 = st.columns(2)
    c1.metric("Lignes", fmt(len(apercu)))
    c2.metric("Colonnes", fmt(apercu.shape[1]))
    st.subheader("10 premières lignes")
    st.dataframe(apercu.head(10))

    manquantes = [c for c in etl.COLONNES_ATTENDUES if c not in apercu.columns]
    if manquantes:
        st.warning("Ce fichier n'a pas la structure attendue par l'ETL. "
                   "Colonnes manquantes : %s" % ", ".join(manquantes))
    else:
        st.success("Structure compatible avec l'ETL.")


# ---------------------------------------------------------------
# Page 3 : ETL
# ---------------------------------------------------------------
def page_etl():
    bandeau("ETL", "Extraction, transformation et chargement avec pygrametl")
    chemin = st.session_state.get("chemin_csv")
    if chemin:
        st.info("Fichier source : **%s**" % chemin)
    else:
        st.warning("Choisissez d'abord un fichier dans la page « 2. Sources ».")

    if st.button("Lancer l'ETL", type="primary", disabled=not chemin):
        barre = st.progress(0)
        zone = st.empty()
        progression, journal = creer_suivi(barre, zone)
        try:
            bilan = etl.executer_etl(chemin, get_params(), progression, journal)
            progression(100)
            etl.enregistrer_historique(chemin, "Succès", bilan)
            st.session_state["etl_ok"] = True
            st.session_state.pop("df", None)    # le tableau de bord devra etre actualise
            st.success("ETL terminé : %d commandes chargées dans le Data Warehouse."
                       % bilan["fait_commande"])
            afficher_bilan(bilan)
        except (FileNotFoundError, ValueError, ConnectionError) as erreur:
            journal("ERREUR : %s" % erreur)
            etl.enregistrer_historique(chemin, "Échec", message=str(erreur))
            st.error(str(erreur))
        except Exception as erreur:      # ne jamais faire planter l'application
            journal("ERREUR INATTENDUE : %s" % erreur)
            etl.enregistrer_historique(chemin, "Échec", message=str(erreur))
            st.error("Erreur inattendue pendant l'ETL : %s" % erreur)

    afficher_historique()


# ---------------------------------------------------------------
# Page 4 : tableau de bord
# ---------------------------------------------------------------
def page_dashboard():
    bandeau("Tableau de bord", "Indicateurs et graphiques filtrables")
    if st.button("Charger / actualiser les données"):
        if charger_dw():
            st.success("Données chargées.")

    df = st.session_state.get("df")
    if df is None:
        st.info("Cliquez sur « Charger / actualiser les données » "
                "(après avoir testé la connexion et lancé l'ETL).")
        return

    with st.expander("Filtres", expanded=True):
        annee_min, annee_max = int(df["annee"].min()), int(df["annee"].max())
        periode = st.slider("Période (années)", annee_min, annee_max,
                            (annee_min, annee_max))
        f1, f2, f3 = st.columns(3)
        pays_liv = f1.multiselect("Pays de livraison",
                                  sorted(df["pays_livraison"].unique(), key=_cle_tri))
        pays_four = f2.multiselect("Pays du fournisseur",
                                   sorted(df["pays_fournisseur"].unique(), key=_cle_tri))
        fournisseurs = f3.multiselect("Fournisseur",
                                      sorted(df["nom_fournisseur"].unique()))
        st.caption("Aucune sélection = pas de filtre.")

    filtre = dashboard.filtrer(df, periode[0], periode[1], pays_liv, pays_four, fournisseurs)

    kpi = dashboard.calculer_kpi(filtre)
    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Montant total", fmt(kpi["montant_total"]))
    c2.metric("Quantité totale", fmt(kpi["qte_totale"]))
    c3.metric("Commandes", fmt(kpi["nb_commandes"]))
    c4.metric("Prix unitaire moyen", fmt(kpi["prix_unitaire_moyen"], 2))
    c5.metric("Délai moyen (min)", fmt(kpi["delai_moyen_min"], 2))

    if filtre.empty:
        st.warning("Aucune commande ne correspond à ces filtres.")
        return

    gauche, droite = st.columns([3, 1])
    with gauche:
        g1, g2 = st.columns(2)
        g1.plotly_chart(dashboard.fig_evolution(filtre))
        g2.plotly_chart(dashboard.fig_histogramme_montants(filtre))
        g3, g4 = st.columns(2)
        g3.plotly_chart(dashboard.fig_top_fournisseurs(filtre))
        fig_delai = dashboard.fig_delai_par_pays(filtre)
        if fig_delai is not None:
            g4.plotly_chart(fig_delai)
    with droite:
        poids = dashboard.calculer_poids(df, filtre)
        st.markdown(style.panneau_anneaux_html(
            [("Part du montant", poids["montant"], style.COULEUR_ROSE),
             ("Part des commandes", poids["commandes"], style.COULEUR_MENTHE),
             ("Fournisseurs concernés", poids["fournisseurs"], style.COULEUR_AMBRE)],
            "Poids de la sélection dans tout le Data Warehouse"),
            unsafe_allow_html=True)

    st.download_button("Exporter les données filtrées (CSV)",
                       filtre.to_csv(index=False).encode("utf-8"),
                       "donnees_filtrees.csv", "text/csv")
    with st.expander("Aperçu des données filtrées (100 premières lignes)"):
        st.dataframe(filtre.head(100))


# ---------------------------------------------------------------
# Page 5 : analyse OLAP
# ---------------------------------------------------------------
@st.cache_resource(show_spinner="Construction du cube...")
def construire_cube(_df, signature, utiliser_atoti):
    # _df commence par « _ » : Streamlit ne le hache pas ; c'est `signature`
    # qui force la reconstruction quand les donnees changent.
    return olap.creer_cube(_df, utiliser_atoti=utiliser_atoti)


def page_olap():
    bandeau("Analyse OLAP", "Roll-up, drill-down, slice et dice sur le cube des commandes")
    df = st.session_state.get("df")
    if df is None:
        st.info("Chargez d'abord les données dans la page « 4. Tableau de bord ».")
        return

    utiliser_atoti = st.checkbox(
        "Utiliser atoti (à cocher seulement si l'application tourne dans "
        "l'environnement où atoti fonctionne)", value=False)
    signature = (len(df), round(float(df["prix_commande"].sum()), 2))
    try:
        cube = construire_cube(df, signature, utiliser_atoti)
    except Exception as erreur:
        st.error("Impossible de construire le cube : %s" % erreur)
        return
    st.caption("Moteur OLAP utilisé : **%s**" % cube.moteur)
    if cube.message:
        st.warning(cube.message)

    etat = st.session_state.setdefault("olap", {"prof": 1, "filtres": {}})
    donnees_cube = olap.preparer_donnees(df)

    c1, c2 = st.columns(2)
    mesure = c1.selectbox("Mesure", list(olap.MESURES))
    nom_autre = c2.selectbox("Dimension supplémentaire", ["Aucune"] + list(olap.AUTRES_DIMENSIONS))
    autre = None if nom_autre == "Aucune" else olap.AUTRES_DIMENSIONS[nom_autre]

    b1, b2, b3 = st.columns(3)
    if b1.button("⬆ Roll-up (moins de détail)"):
        etat["prof"] = olap.profondeur_roll_up(etat["prof"])
    if b2.button("⬇ Drill-down (plus de détail)"):
        etat["prof"] = olap.profondeur_drill_down(etat["prof"])
    if b3.button("Réinitialiser"):
        etat["prof"], etat["filtres"] = 1, {}

    with st.expander("Slice : fixer UNE dimension sur UNE valeur"):
        libelle = st.selectbox("Dimension", list(DIMENSIONS_FILTRE), key="slice_dim")
        colonne = DIMENSIONS_FILTRE[libelle]
        valeurs = sorted(donnees_cube[colonne].unique(), key=_cle_tri)
        valeur = st.selectbox("Valeur", valeurs, key="slice_val")
        if st.button("Appliquer le slice"):
            etat["filtres"] = {colonne: [valeur]}

    with st.expander("Dice : restreindre PLUSIEURS dimensions"):
        annees = st.multiselect("Années", sorted(donnees_cube["annee"].unique()), key="dice_annee")
        pays = st.multiselect("Pays de livraison",
                              sorted(donnees_cube["pays_livraison"].unique(), key=_cle_tri),
                              key="dice_pays")
        if st.button("Appliquer le dice"):
            choix = {k: v for k, v in {"annee": annees, "pays_livraison": pays}.items() if v}
            if len(choix) < 2:
                st.warning("Un dice porte sur au moins deux dimensions : choisissez des "
                           "années ET des pays.")
            else:
                etat["filtres"] = choix

    niveaux_temps = " > ".join(olap.HIERARCHIE_TEMPS[:etat["prof"]])
    st.markdown("**Niveau du Temps :** %s &nbsp;|&nbsp; **Filtres :** %s"
                % (niveaux_temps, etat["filtres"] or "aucun"))

    try:
        resultat = cube.vue(mesure, etat["prof"], autre, etat["filtres"])
    except Exception as erreur:
        st.error("Requête OLAP impossible : %s" % erreur)
        return
    if resultat.empty:
        st.warning("Aucune donnée pour cette combinaison.")
        return

    st.dataframe(resultat)
    if autre and resultat[autre].nunique() <= 30:
        st.subheader("Tableau croisé")
        croise = cube.pivoter(resultat, mesure, olap.HIERARCHIE_TEMPS[:etat["prof"]], autre)
        st.dataframe(croise)
    elif autre:
        st.caption("Tableau croisé non affiché : plus de 30 colonnes.")
    st.download_button("Exporter ce résultat (CSV)",
                       resultat.to_csv(index=False).encode("utf-8"),
                       "resultat_olap.csv", "text/csv")


# ---------------------------------------------------------------
# Page 6 : automatisation
# ---------------------------------------------------------------
def page_automatisation():
    bandeau("Automatisation", "Test de connexion, ETL et actualisation du tableau de bord en un clic")
    chemin = st.session_state.get("chemin_csv") or os.path.join("data", "Projet3.csv")
    st.info("Fichier source : **%s**" % chemin)

    if not st.button("Exécuter tout le processus", type="primary"):
        return
    barre = st.progress(0)
    zone = st.empty()
    progression, journal = creer_suivi(barre, zone)
    params = get_params()
    try:
        journal("ETAPE 1/3 : test de la connexion")
        ok, message = etl.tester_connexion(params)
        journal(message)
        st.session_state["connexion_ok"] = ok
        if not ok:
            raise ConnectionError(message)
        progression(5)

        journal("ETAPE 2/3 : ETL")
        bilan = etl.executer_etl(chemin, params,
                                 lambda p, m: progression(5 + p * 0.8), journal)
        etl.enregistrer_historique(chemin, "Succès", bilan)
        st.session_state["etl_ok"] = True

        journal("ETAPE 3/3 : actualisation du tableau de bord")
        st.session_state["df"] = dashboard.charger_donnees(params)
        progression(100)
        journal("Processus terminé avec succès.")
        st.success("Processus terminé : %d commandes chargées. Le tableau de bord et "
                   "l'analyse OLAP sont à jour." % bilan["fait_commande"])
        afficher_bilan(bilan)
    except (ConnectionError, FileNotFoundError, ValueError, RuntimeError) as erreur:
        journal("ERREUR : %s" % erreur)
        etl.enregistrer_historique(chemin, "Échec", message=str(erreur))
        st.error(str(erreur))
    except Exception as erreur:
        journal("ERREUR INATTENDUE : %s" % erreur)
        etl.enregistrer_historique(chemin, "Échec", message=str(erreur))
        st.error("Erreur inattendue : %s" % erreur)


# ---------------------------------------------------------------
# Page 7 : prevision (machine learning, optionnelle)
# ---------------------------------------------------------------
def page_prevision():
    bandeau("Prévision (machine learning)",
            "Prévoir une mesure mensuelle avec scikit-learn")
    df = st.session_state.get("df")
    if df is None:
        st.info("Chargez d'abord les données dans la page « 4. Tableau de bord ».")
        return

    c1, c2 = st.columns(2)
    mesure = c1.selectbox("Mesure à prévoir", list(ml.MESURES_ML))
    horizon = c2.slider("Horizon de prévision (mois)", 3, 12, 6)
    st.caption("Évaluation chronologique : entraînement sur le passé, test sur les "
               "%d derniers mois (jamais vus par le modèle)." % 12)

    if st.button("Entraîner le modèle", type="primary"):
        try:
            with st.spinner("Entraînement des modèles..."):
                st.session_state["prevision"] = ml.entrainer(df, mesure, horizon=horizon)
        except ImportError:
            st.error("La bibliothèque scikit-learn n'est pas installée "
                     "(pip install scikit-learn).")
        except ValueError as erreur:
            st.session_state.pop("prevision", None)
            st.error(str(erreur))
        except Exception as erreur:
            st.session_state.pop("prevision", None)
            st.error("Erreur inattendue pendant l'entraînement : %s" % erreur)

    res = st.session_state.get("prevision")
    if res is None:
        return

    st.info("Série utilisée : **%d mois consécutifs**, de %s à %s (les années sans aucune "
            "commande avant cette période ne sont pas comblées avec des zéros)."
            % (res["nb_mois_serie"], res["debut_serie"].strftime("%m/%Y"),
               res["fin_serie"].strftime("%m/%Y")))
    st.plotly_chart(ml.figure(res))

    niveau, texte = ml.conclusion(res)
    (st.success if niveau == "success" else st.warning)(texte)

    st.subheader("Comparaison des modèles sur la période de test")
    st.dataframe(res["metriques"][["Type", "MAE", "RMSE", "R2"]])
    st.subheader("Prévision des prochains mois")
    futur = res["futur"].copy()
    futur["periode"] = futur["periode"].dt.strftime("%m/%Y")
    futur.columns = ["Mois", "Valeur prévue (%s)" % res["mesure"]]
    st.dataframe(futur)
    st.download_button("Exporter la prévision (CSV)",
                       futur.to_csv(index=False).encode("utf-8"),
                       "prevision.csv", "text/csv")

    with st.expander("Comment lire ces résultats ?"):
        st.markdown(
            "- **MAE** : erreur moyenne absolue (dans l'unité de la mesure).\n"
            "- **RMSE** : comme la MAE, mais pénalise davantage les grosses erreurs.\n"
            "- **R²** : 1 = parfait ; 0 = aussi bon que prévoir la moyenne ; "
            "négatif = moins bon que cette moyenne.\n"
            "- **Références** : « mois précédent » (on recopie le mois d'avant) et "
            "« moyenne d'entraînement ». Un modèle n'est utile que s'il les bat nettement.\n"
            "- Les prévisions futures sont calculées mois après mois : chaque prévision "
            "sert à prévoir la suivante, donc l'incertitude grandit avec l'horizon.")


# ---------------------------------------------------------------
# Navigation
# ---------------------------------------------------------------
PAGES = {   # nom de la page : (icone, fonction)
    "Accueil": ("🏠", page_accueil),
    "1. Configuration": ("⚙️", page_configuration),
    "2. Sources": ("📁", page_sources),
    "3. ETL": ("🔄", page_etl),
    "4. Tableau de bord": ("📊", page_dashboard),
    "5. Analyse OLAP": ("🧊", page_olap),
    "6. Automatisation": ("⚡", page_automatisation),
    "7. Prévision (ML)": ("📈", page_prevision),
}


def aller(nom):
    """Callback d'un bouton du menu : memorise la page choisie."""
    st.session_state["page"] = nom


st.sidebar.markdown(style.logo_html(), unsafe_allow_html=True)
st.sidebar.markdown(style.profil_html("Commandes fournisseurs",
                                      "Data Warehouse · LE&amp;BI", "BI"),
                    unsafe_allow_html=True)
page_active = st.session_state.get("page", "Accueil")
for position, (nom, (icone, _)) in enumerate(PAGES.items()):
    st.sidebar.button("%s  %s" % (icone, nom), key="nav_%d" % position,
                      type="primary" if nom == page_active else "secondary",
                      on_click=aller, args=(nom,))

PAGES[page_active][1]()
