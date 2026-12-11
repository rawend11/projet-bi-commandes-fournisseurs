"""
etl.py - Processus ETL complet : Extraction (E), Transformation (T)
et Chargement (L) avec pygrametl.
Projet LE&BI : Data Warehouse des commandes fournisseurs.
"""
import itertools
import os
import re
import time

import pandas as pd


COLONNES_ATTENDUES = [
    "id", "NomFournisseur", "AddressFournisseur", "idPays",
    "idPaysLivraison", "DateLivraison", "TempsLivraison", "Qte", "PrixCommande",
]

MOIS_FR = {
    1: "janvier", 2: "fevrier", 3: "mars", 4: "avril", 5: "mai", 6: "juin",
    7: "juillet", 8: "aout", 9: "septembre", 10: "octobre",
    11: "novembre", 12: "decembre",
}

# Codes pays supposes "inconnu / autre" (hypothese a confirmer)
CODES_SPECIAUX = {0, 98, 99}


# ---------------------------------------------------------------
# E : EXTRACTION
# ---------------------------------------------------------------
def extraire(chemin_csv):
    """Lit le fichier CSV (separateur ';') et renvoie un DataFrame de textes.

    Tout est lu en texte (dtype=str) : la conversion des types est faite
    explicitement ensuite, comme le recommande le cours (chapitre 3).
    """
    if not os.path.isfile(chemin_csv):
        raise FileNotFoundError(f"Fichier introuvable : {chemin_csv}")

    try:
        df = pd.read_csv(chemin_csv, sep=";", dtype=str, encoding="utf-8")
    except UnicodeDecodeError:
        # Si le fichier n'est pas en UTF-8 (cas frequent sous Windows)
        df = pd.read_csv(chemin_csv, sep=";", dtype=str, encoding="latin-1")

    manquantes = [c for c in COLONNES_ATTENDUES if c not in df.columns]
    if manquantes:
        raise ValueError(f"Colonnes manquantes dans le fichier : {manquantes}")
    return df


# ---------------------------------------------------------------
# T : TRANSFORMATION
# ---------------------------------------------------------------
def _convertir_temps_livraison(valeur):
    """Convertit 'mm:ss.0' en minutes decimales (ex. '26:40.0' -> 26.67).

    Toute valeur qui ne respecte pas ce format (ex. une date aberrante)
    devient None (NULL dans la base).
    """
    if not isinstance(valeur, str):
        return None
    m = re.fullmatch(r"(\d+):(\d{2})\.0", valeur.strip())
    if m is None:
        return None
    return round(int(m.group(1)) + int(m.group(2)) / 60, 2)


def _libelle_pays(code):
    if code in CODES_SPECIAUX:
        return f"Inconnu / autre (code {code})"
    return f"Pays {code}"


def transformer(df_brut, supprimer_pays_inconnus=True):
    """Nettoie et enrichit les donnees. Renvoie (DataFrame propre, bilan).

    supprimer_pays_inconnus : si True, les commandes dont un code pays vaut
    0, 98 ou 99 (codes hors de la serie normale 1-50) sont rejetees.
    """
    bilan = {"lignes_lues": len(df_brut)}
    df = df_brut.copy()

    # 1. Supprimer les lignes totalement vides
    df = df.dropna(how="all")
    bilan["lignes_vides_supprimees"] = bilan["lignes_lues"] - len(df)

    # 2. Supprimer les doublons exacts
    avant = len(df)
    df = df.drop_duplicates()
    bilan["doublons_supprimes"] = avant - len(df)

    # 3. Retirer les espaces superflus dans le nom du fournisseur
    df["NomFournisseur"] = df["NomFournisseur"].str.strip()

    # 4. Conversions de types (explicites)
    df["id_commande"] = df["id"].astype(int)
    df["code_pays_fournisseur"] = df["idPays"].astype(int)
    df["code_pays_livraison"] = df["idPaysLivraison"].astype(int)
    df["qte"] = df["Qte"].astype(float)
    df["prix_commande"] = df["PrixCommande"].astype(float)

    # 4 bis. Rejeter les commandes avec un code pays "inconnu" (0, 98, 99)
    if supprimer_pays_inconnus:
        inconnus = (df["code_pays_fournisseur"].isin(CODES_SPECIAUX)
                    | df["code_pays_livraison"].isin(CODES_SPECIAUX))
        bilan["pays_inconnus_supprimes"] = int(inconnus.sum())
        bilan["ids_pays_inconnus"] = sorted(df.loc[inconnus, "id_commande"].tolist())
        df = df[~inconnus]

    # 5. Date -> attributs de la dimension temps (l'heure est ignoree)
    dates = pd.to_datetime(df["DateLivraison"], format="%d/%m/%Y %H:%M")
    df["date_complete"] = dates.dt.date
    df["jour"] = dates.dt.day
    df["mois"] = dates.dt.month
    df["nom_mois"] = df["mois"].map(MOIS_FR)
    df["trimestre"] = dates.dt.quarter
    df["semestre"] = (df["mois"] > 6).astype(int) + 1
    df["annee"] = dates.dt.year

    # 6. Temps de livraison -> minutes (valeurs aberrantes -> None)
    df["temps_livraison_min"] = df["TempsLivraison"].map(_convertir_temps_livraison)
    bilan["temps_livraison_aberrants"] = int(df["temps_livraison_min"].isna().sum())

    # 7. Libelles des pays
    df["libelle_pays_fournisseur"] = df["code_pays_fournisseur"].map(_libelle_pays)
    df["libelle_pays_livraison"] = df["code_pays_livraison"].map(_libelle_pays)

    colonnes_finales = [
        "id_commande", "NomFournisseur", "code_pays_fournisseur",
        "libelle_pays_fournisseur", "code_pays_livraison",
        "libelle_pays_livraison", "date_complete", "jour", "mois", "nom_mois",
        "trimestre", "semestre", "annee", "qte", "prix_commande",
        "temps_livraison_min",
    ]
    df = df[colonnes_finales].reset_index(drop=True)
    bilan["lignes_finales"] = len(df)
    return df, bilan


# ---------------------------------------------------------------
# Outils de connexion
# ---------------------------------------------------------------
def tester_connexion(params):
    """Teste la connexion a PostgreSQL. Renvoie (succes: bool, message: str).

    params : dict avec host, port, dbname, user, password.
    """
    try:
        import psycopg2
    except ImportError:
        return False, "La bibliotheque psycopg2 n'est pas installee (pip install psycopg2-binary)."
    try:
        conn = psycopg2.connect(connect_timeout=5, **params)
        conn.close()
        return True, "Connexion reussie a la base '%s'." % params["dbname"]
    except psycopg2.OperationalError as e:
        return False, "Connexion refusee : %s" % str(e).strip()


def _python(valeur):
    """Convertit une valeur pandas/numpy en type Python natif.

    psycopg2 ne sait pas envoyer les types numpy (int64, float64) a PostgreSQL,
    et un NaN deviendrait la valeur 'NaN' au lieu de NULL.
    """
    if valeur is None or (not isinstance(valeur, str) and pd.isna(valeur)):
        return None
    if hasattr(valeur, "item"):
        return valeur.item()
    return valeur


def _generateur_cles():
    """Genere les cles substituts 1, 2, 3... (une suite par dimension)."""
    compteur = itertools.count(1)
    return lambda row, namemapping: next(compteur)


# ---------------------------------------------------------------
# L : CHARGEMENT avec pygrametl (dimensions d'abord, puis faits)
# ---------------------------------------------------------------
def charger(df, params, progression=None):
    
    import psycopg2
    import pygrametl
    from pygrametl.tables import CachedDimension, FactTable

    def suivre(pct, message):
        if progression:
            progression(pct, message)

    debut = time.time()
    bilan = {"erreurs": []}

    # --- Connexion ---
    suivre(0, "Connexion a PostgreSQL...")
    try:
        conn = psycopg2.connect(connect_timeout=5, **params)
    except psycopg2.OperationalError as e:
        raise ConnectionError("Connexion refusee : %s" % str(e).strip())

    try:
       
        suivre(5, "Vidage des tables existantes...")
        with conn.cursor() as cur:
            cur.execute("TRUNCATE fait_commande, dim_temps, dim_fournisseur, dim_pays")
        conn.commit()

        # Le wrapper pygrametl enveloppe la connexion. On le passe
        # explicitement a chaque table (targetconnection).
        cw = pygrametl.ConnectionWrapper(conn)

        dim_temps = CachedDimension(
            name="dim_temps", key="temps_key",
            attributes=["date_complete", "jour", "mois", "nom_mois",
                        "trimestre", "semestre", "annee"],
            lookupatts=["date_complete"],
            idfinder=_generateur_cles(), targetconnection=cw)

        dim_fournisseur = CachedDimension(
            name="dim_fournisseur", key="fournisseur_key",
            attributes=["nom_fournisseur"],
            lookupatts=["nom_fournisseur"],
            idfinder=_generateur_cles(), targetconnection=cw)

        dim_pays = CachedDimension(
            name="dim_pays", key="pays_key",
            attributes=["code_pays", "libelle_pays"],
            lookupatts=["code_pays"],
            idfinder=_generateur_cles(), targetconnection=cw)

        fait = FactTable(
            name="fait_commande",
            keyrefs=["id_commande", "temps_key", "fournisseur_key",
                     "pays_fournisseur_key", "pays_livraison_key"],
            measures=["qte", "prix_commande", "temps_livraison_min"],
            targetconnection=cw)

        # --- 1. Dimensions ---
        suivre(10, "Chargement de dim_temps...")
        jours = df.drop_duplicates("date_complete")
        for r in jours.to_dict("records"):
            dim_temps.ensure({
                "date_complete": r["date_complete"], "jour": _python(r["jour"]),
                "mois": _python(r["mois"]), "nom_mois": r["nom_mois"],
                "trimestre": _python(r["trimestre"]),
                "semestre": _python(r["semestre"]), "annee": _python(r["annee"])})
        bilan["dim_temps"] = len(jours)

        suivre(30, "Chargement de dim_fournisseur...")
        noms = sorted(df["NomFournisseur"].unique())
        for nom in noms:
            dim_fournisseur.ensure({"nom_fournisseur": nom})
        bilan["dim_fournisseur"] = len(noms)

        suivre(40, "Chargement de dim_pays...")
        codes = sorted(set(df["code_pays_fournisseur"]) | set(df["code_pays_livraison"]))
        for code in codes:
            dim_pays.ensure({"code_pays": int(code),
                             "libelle_pays": _libelle_pays(int(code))})
        bilan["dim_pays"] = len(codes)

        # --- 2. Table de faits (apres les dimensions : elle en depend) ---
        suivre(50, "Chargement de fait_commande...")
        total = len(df)
        charges = 0
        for i, r in enumerate(df.to_dict("records"), start=1):
            ligne = {
                "id_commande": _python(r["id_commande"]),
                "temps_key": dim_temps.lookup({"date_complete": r["date_complete"]}),
                "fournisseur_key": dim_fournisseur.lookup(
                    {"nom_fournisseur": r["NomFournisseur"]}),
                "pays_fournisseur_key": dim_pays.lookup(
                    {"code_pays": int(r["code_pays_fournisseur"])}),
                "pays_livraison_key": dim_pays.lookup(
                    {"code_pays": int(r["code_pays_livraison"])}),
                "qte": _python(r["qte"]),
                "prix_commande": _python(r["prix_commande"]),
                "temps_livraison_min": _python(r["temps_livraison_min"]),
            }
            # Une cle introuvable = commande rejetee et journalisee
            if None in (ligne["temps_key"], ligne["fournisseur_key"],
                        ligne["pays_fournisseur_key"], ligne["pays_livraison_key"]):
                bilan["erreurs"].append(
                    "Commande %s rejetee : dimension introuvable" % ligne["id_commande"])
                continue
            fait.insert(ligne)
            charges += 1
            if i % 500 == 0:
                suivre(50 + int(45 * i / total), "Faits charges : %d / %d" % (i, total))
        bilan["fait_commande"] = charges

        cw.commit()
        suivre(100, "Chargement termine.")
    except Exception:
        conn.rollback()   # en cas d'erreur, on annule tout : pas de DW a moitie rempli
        raise
    finally:
        conn.close()

    bilan["duree_secondes"] = round(time.time() - debut, 2)
    return bilan


# ---------------------------------------------------------------
# Fonctions utilisees par l'interface Streamlit
# ---------------------------------------------------------------
HISTORIQUE = "historique_etl.csv"


def lire_apercu(chemin_csv):
    """Lit n'importe quel CSV (separateur detecte automatiquement) pour l'apercu."""
    if not os.path.isfile(chemin_csv):
        raise FileNotFoundError("Fichier introuvable : %s" % chemin_csv)
    try:
        try:
            return pd.read_csv(chemin_csv, sep=None, engine="python",
                               dtype=str, encoding="utf-8")
        except UnicodeDecodeError:
            return pd.read_csv(chemin_csv, sep=None, engine="python",
                               dtype=str, encoding="latin-1")
    except (pd.errors.EmptyDataError, pd.errors.ParserError) as e:
        raise ValueError("Fichier illisible ou vide : %s" % e)


def executer_etl(chemin_csv, params, progression=None, journal=None):
    """Enchaine extraction, transformation et chargement. Renvoie un bilan complet.

    progression : fonction(pourcentage, message) ; journal : fonction(message).
    Les erreurs (fichier manquant, connexion refusee...) sont levees : c'est
    l'interface qui les affiche proprement.
    """
    def log(message):
        if journal:
            journal(message)

    def suivre(pct, message):
        if progression:
            progression(pct, message)

    debut = time.time()

    suivre(0, "Extraction...")
    log("EXTRACTION : lecture de %s" % chemin_csv)
    brut = extraire(chemin_csv)
    log("  %d lignes et %d colonnes lues" % brut.shape)

    suivre(10, "Transformation...")
    log("TRANSFORMATION : nettoyage des donnees")
    propre, bilan_t = transformer(brut)
    log("  lignes vides supprimees      : %d" % bilan_t["lignes_vides_supprimees"])
    log("  doublons supprimes           : %d" % bilan_t["doublons_supprimes"])
    log("  pays inconnus supprimes      : %d" % bilan_t.get("pays_inconnus_supprimes", 0))
    log("  temps de livraison aberrants : %d (mis a NULL)" % bilan_t["temps_livraison_aberrants"])
    log("  commandes pretes a charger   : %d" % bilan_t["lignes_finales"])

    log("CHARGEMENT : dimensions puis table de faits")

    def suivi_chargement(pct, message):
        suivre(20 + int(pct * 0.8), message)
        log("  " + message)

    bilan_c = charger(propre, params, progression=suivi_chargement)

    bilan = dict(bilan_t)
    bilan.update(bilan_c)
    bilan["fichier"] = chemin_csv
    bilan["duree_secondes"] = round(time.time() - debut, 2)
    log("Termine en %s s : %d commandes chargees, %d erreur(s)."
        % (bilan["duree_secondes"], bilan["fait_commande"], len(bilan["erreurs"])))
    return bilan


def enregistrer_historique(fichier, statut, bilan=None, message="", chemin=HISTORIQUE):
    """Ajoute une ligne au fichier d'historique des executions de l'ETL."""
    bilan = bilan or {}
    ligne = {
        "date": time.strftime("%Y-%m-%d %H:%M:%S"),
        "fichier": os.path.basename(fichier),
        "statut": statut,
        "lignes_lues": bilan.get("lignes_lues", ""),
        "commandes_chargees": bilan.get("fait_commande", ""),
        "erreurs": len(bilan.get("erreurs", [])) if bilan else "",
        "duree_secondes": bilan.get("duree_secondes", ""),
        "message": message,
    }
    try:
        pd.DataFrame([ligne]).to_csv(
            chemin, mode="a", header=not os.path.isfile(chemin),
            index=False, encoding="utf-8")
    except OSError:
        pass   # l'historique est un bonus : on ne fait jamais planter l'ETL pour lui


def lire_historique(chemin=HISTORIQUE):
    """Renvoie l'historique sous forme de DataFrame (vide s'il n'existe pas)."""
    if not os.path.isfile(chemin):
        return pd.DataFrame()
    try:
        return pd.read_csv(chemin, encoding="utf-8")
    except (OSError, pd.errors.ParserError, pd.errors.EmptyDataError):
        return pd.DataFrame()


# ---------------------------------------------------------------
# Test : python etl.py            (extraction + transformation seulement)
#        python etl.py --charger  (+ chargement dans PostgreSQL)
# ---------------------------------------------------------------
if __name__ == "__main__":
    import sys

    CHEMIN = os.path.join("data", "Projet3.csv")
    try:
        brut = extraire(CHEMIN)
        propre, bilan = transformer(brut)
    except (FileNotFoundError, ValueError) as erreur:
        print("ERREUR :", erreur)
        raise SystemExit(1)

    print("=== BILAN DU NETTOYAGE ===")
    for cle, valeur in bilan.items():
        print(f"{cle:28s}: {valeur}")
    print("\n=== CONTROLES ===")
    print("Commandes (id uniques)   :", propre["id_commande"].nunique())
    print("Fournisseurs distincts   :", propre["NomFournisseur"].nunique())
    pays = set(propre["code_pays_fournisseur"]) | set(propre["code_pays_livraison"])
    print("Pays distincts           :", len(pays))
    print("Jours distincts          :", propre["date_complete"].nunique())

    if "--charger" in sys.argv:
        import getpass
        params = {
            "host": "localhost", "port": 5432, "dbname": "dw_commandes",
            "user": "postgres",
            "password": getpass.getpass("Mot de passe PostgreSQL : "),
        }
        ok, message = tester_connexion(params)
        print("\n" + message)
        if not ok:
            raise SystemExit(1)

        def afficher(pct, msg):
            print(f"[{pct:3d}%] {msg}")

        try:
            resultat = charger(propre, params, progression=afficher)
        except Exception as e:
            print("ERREUR PENDANT LE CHARGEMENT :", e)
            raise SystemExit(1)

        print("\n=== BILAN DU CHARGEMENT ===")
        for cle, valeur in resultat.items():
            print(f"{cle:18s}: {valeur}")
