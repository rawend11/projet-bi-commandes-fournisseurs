"""
olap.py - Analyse OLAP : cube atoti (cours, chapitre 6) avec les operations
roll-up, drill-down, slice, dice et pivot.

Les donnees viennent du Data Warehouse (dashboard.charger_donnees).
Le cube est organise ainsi :
  - hierarchie Temps : annee > trimestre > mois
  - autres dimensions : pays_livraison, pays_fournisseur, nom_fournisseur
  - mesures : montant, quantite, delai moyen, nombre de commandes, prix unitaire

Si atoti ne peut pas demarrer (Java absent, conflit de versions...), un moteur
de secours en pandas, avec exactement les memes fonctions, evite que
l'application ne plante. cube.moteur indique le moteur reellement utilise.
"""
import pandas as pd

HIERARCHIE_TEMPS = ["annee", "trimestre", "mois"]

AUTRES_DIMENSIONS = {
    "Pays de livraison": "pays_livraison",
    "Pays du fournisseur": "pays_fournisseur",
    "Fournisseur": "nom_fournisseur",
}

# libelle affiche -> nom de la mesure dans le cube atoti
MESURES = {
    "Montant total": "prix_commande.SUM",
    "Quantité totale": "qte.SUM",
    "Délai moyen (min)": "temps_livraison_min.MEAN",
    "Nombre de commandes": "contributors.COUNT",
    "Prix unitaire moyen": "Prix unitaire moyen",
}


def preparer_donnees(df):
    """Adapte le DataFrame du DW au cube.

    Dans atoti, une colonne numerique devient une MESURE. Pour que annee,
    trimestre et mois soient des NIVEAUX de dimension, on les convertit en texte.
    """
    d = df[["id_commande", "annee", "trimestre", "mois", "nom_mois",
            "nom_fournisseur", "pays_fournisseur", "pays_livraison",
            "qte", "prix_commande", "temps_livraison_min"]].copy()
    d["annee"] = d["annee"].astype(str)
    d["trimestre"] = "T" + d["trimestre"].astype(str)
    d["mois"] = d["mois"].astype(int).map("{:02d}".format) + " " + d["nom_mois"]
    return d.drop(columns="nom_mois")


def profondeur_roll_up(profondeur):
    """Roll-up : on remonte d'un niveau (minimum 1)."""
    return max(1, profondeur - 1)


def profondeur_drill_down(profondeur):
    """Drill-down : on descend d'un niveau (maximum : le dernier niveau du Temps)."""
    return min(len(HIERARCHIE_TEMPS), profondeur + 1)


# ---------------------------------------------------------------
# Operations OLAP (communes aux deux moteurs)
# ---------------------------------------------------------------
class _Cube:
    moteur = "?"
    message = ""

    def interroger(self, mesure, niveaux, filtres=None):
        raise NotImplementedError

    def fermer(self):
        pass

    @staticmethod
    def _verifier_mesure(mesure):
        if mesure not in MESURES:
            raise ValueError("Mesure inconnue : %s" % mesure)

    @staticmethod
    def niveaux(profondeur, autre=None):
        """Niveaux du Temps jusqu'a la profondeur choisie (1 a 3) + autre dimension."""
        n = HIERARCHIE_TEMPS[:profondeur]
        if autre and autre not in n:
            n = n + [autre]
        return n

    def vue(self, mesure, profondeur=1, autre=None, filtres=None):
        """Vue de base du cube : une mesure selon des niveaux, avec filtres eventuels."""
        return self.interroger(mesure, self.niveaux(profondeur, autre), filtres)

    def roll_up(self, mesure, profondeur, autre=None, filtres=None):
        """ROLL-UP : remonter d'un niveau (mois -> trimestre -> annee). Vue plus synthetique."""
        profondeur = profondeur_roll_up(profondeur)
        return profondeur, self.vue(mesure, profondeur, autre, filtres)

    def drill_down(self, mesure, profondeur, autre=None, filtres=None):
        """DRILL-DOWN : descendre d'un niveau (annee -> trimestre -> mois). Vue plus detaillee."""
        profondeur = profondeur_drill_down(profondeur)
        return profondeur, self.vue(mesure, profondeur, autre, filtres)

    def slice(self, mesure, profondeur, dimension, valeur, autre=None):
        """SLICE : fixer UNE dimension sur UNE seule valeur."""
        return self.vue(mesure, profondeur, autre, {dimension: [valeur]})

    def dice(self, mesure, profondeur, selections, autre=None):
        """DICE : restreindre PLUSIEURS dimensions a des sous-ensembles de valeurs.

        selections : {niveau: [valeurs]}, par exemple
                     {"annee": ["2004", "2005"], "pays_livraison": ["Pays 1", "Pays 2"]}
        """
        return self.vue(mesure, profondeur, autre, selections)

    @staticmethod
    def pivoter(resultat, mesure, ligne, colonne):
        """PIVOT : tableau croise (une dimension en lignes, une autre en colonnes)."""
        return resultat.pivot_table(index=ligne, columns=colonne, values=mesure,
                                    aggfunc="sum")


# ---------------------------------------------------------------
# Moteur 1 : atoti 
# ---------------------------------------------------------------
class CubeAtoti(_Cube):
    moteur = "atoti"

    def __init__(self, df):
        import atoti as tt
        self._tt = tt
        donnees = preparer_donnees(df)

        self.session = tt.Session.start()
        # atoti exige une valeur par defaut NON nulle pour les colonnes qui servent
        # de niveaux de hierarchie (elle n'est jamais utilisee ici : aucune valeur manquante)
        table = self.session.read_pandas(
            donnees, keys={"id_commande"}, table_name="Commandes",
            default_values={
                "annee": "N/A", "trimestre": "N/A", "mois": "N/A",
                "nom_fournisseur": "Inconnu", "pays_fournisseur": "Inconnu",
                "pays_livraison": "Inconnu",
            })
        self.cube = self.session.create_cube(table)
        h, l, m = self.cube.hierarchies, self.cube.levels, self.cube.measures

        # Hierarchie Temps a 3 niveaux (on supprime les hierarchies a 1 niveau
        # creees automatiquement, pour que les noms de niveaux restent uniques)
        h["Temps"] = [table[nom] for nom in HIERARCHIE_TEMPS]
        for nom in h["Temps"]:
            del h[nom]

        # Mesure calculee : prix unitaire moyen = somme des prix / somme des quantites
        m["Prix unitaire moyen"] = m["prix_commande.SUM"] / m["qte.SUM"]

    def interroger(self, mesure, niveaux, filtres=None):
        self._verifier_mesure(mesure)
        l, m = self.cube.levels, self.cube.measures

        condition = None
        for niveau, valeurs in (filtres or {}).items():
            if not valeurs:
                continue
            c = (l[niveau] == valeurs[0]) if len(valeurs) == 1 else l[niveau].isin(*valeurs)
            condition = c if condition is None else (condition & c)

        resultat = self.cube.query(
            m[MESURES[mesure]],
            levels=[l[n] for n in niveaux],
            filter=condition,
        )
        return resultat.reset_index().rename(columns={MESURES[mesure]: mesure})

    def fermer(self):
        self.session.close()


# ---------------------------------------------------------------
# Moteur 2 : pandas (secours, memes resultats)
# ---------------------------------------------------------------
class CubePandas(_Cube):
    moteur = "pandas"

    def __init__(self, df):
        self.donnees = preparer_donnees(df)

    def interroger(self, mesure, niveaux, filtres=None):
        self._verifier_mesure(mesure)
        d = self.donnees
        for niveau, valeurs in (filtres or {}).items():
            if valeurs:
                d = d[d[niveau].isin(valeurs)]
        g = d.groupby(niveaux)
        if mesure == "Montant total":
            s = g["prix_commande"].sum()
        elif mesure == "Quantité totale":
            s = g["qte"].sum()
        elif mesure == "Délai moyen (min)":
            s = g["temps_livraison_min"].mean()
        elif mesure == "Nombre de commandes":
            s = g.size()
        else:  # Prix unitaire moyen
            s = g["prix_commande"].sum() / g["qte"].sum()
        return s.rename(mesure).reset_index()


def creer_cube(df, utiliser_atoti=True):
    """Cree le cube atoti ; en cas d'echec (ou si on ne le veut pas), moteur pandas."""
    if not utiliser_atoti:
        return CubePandas(df)
    try:
        return CubeAtoti(df)
    except Exception as erreur:   # Java absent, conflit de versions, licence...
        cube = CubePandas(df)
        cube.message = ("atoti indisponible (%s : %s) - moteur pandas utilise."
                        % (type(erreur).__name__, str(erreur).strip()[:300]))
        return cube


# ---------------------------------------------------------------
# Demonstration : python olap.py
# ---------------------------------------------------------------
def demonstration(cube):
    pd.options.display.float_format = "{:,.2f}".format
    M = "Montant total"

    def afficher(titre, resultat):
        print("\n=== %s ===" % titre)
        print(resultat.to_string(index=False))

    afficher("1. Vue de depart : montant par annee (3 dernieres annees)",
             cube.vue(M, profondeur=1).tail(3))

    p, r = cube.drill_down(M, 1, filtres={"annee": ["2007"]})
    afficher("2. DRILL-DOWN annee -> trimestre (annee 2007)", r)

    p, r = cube.drill_down(M, p, filtres={"annee": ["2007"]})
    afficher("3. DRILL-DOWN trimestre -> mois (annee 2007)", r)

    p, r = cube.roll_up(M, p, filtres={"annee": ["2007"]})
    afficher("4. ROLL-UP mois -> trimestre (annee 2007)", r)

    afficher("5. SLICE : annee = 2005, par trimestre",
             cube.slice(M, 2, "annee", "2005"))

    afficher("6. DICE : annees 2004-2005 et Pays 1-2 de livraison",
             cube.dice(M, 1, {"annee": ["2004", "2005"],
                              "pays_livraison": ["Pays 1", "Pays 2"]},
                       autre="pays_livraison"))


if __name__ == "__main__":
    import getpass

    import dashboard

    params = {"host": "localhost", "port": 5432, "dbname": "dw_commandes",
              "user": "postgres",
              "password": getpass.getpass("Mot de passe PostgreSQL : ")}
    try:
        donnees = dashboard.charger_donnees(params)
    except (ConnectionError, RuntimeError, ValueError) as erreur:
        print("ERREUR :", erreur)
        raise SystemExit(1)

    cube = creer_cube(donnees)
    print("Moteur OLAP utilise :", cube.moteur)
    if cube.message:
        print("ATTENTION :", cube.message)
    demonstration(cube)
    cube.fermer()
