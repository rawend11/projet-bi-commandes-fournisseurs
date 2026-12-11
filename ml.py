"""
ml.py - Partie D (optionnelle) : prevision d'une mesure de la table de faits.

Idee : on transforme les commandes en une SERIE MENSUELLE (par exemple le montant
total de chaque mois), puis on apprend a predire la valeur d'un mois a partir des
mois precedents (apprentissage supervise).

Modeles compares :
  - deux references simples : "mois precedent" et "moyenne d'entrainement" ;
  - une regression lineaire ;
  - une foret aleatoire (Random Forest).
Evaluation chronologique : on entraine sur le passe, on teste sur les derniers mois.
"""
import numpy as np
import pandas as pd

# libelle -> (colonne du DataFrame du DW, fonction d'agregation mensuelle)
MESURES_ML = {
    "Montant total": ("prix_commande", "sum"),
    "Quantité totale": ("qte", "sum"),
    "Nombre de commandes": ("id_commande", "count"),
    "Délai moyen (min)": ("temps_livraison_min", "mean"),
}

NB_RETARDS = 3          # on utilise les 3 mois precedents
NB_MOIS_MIN = 24        # en dessous, la prevision n'a pas de sens


# ---------------------------------------------------------------
# 1. Serie mensuelle
# ---------------------------------------------------------------
def serie_mensuelle(df, mesure):
    """Renvoie la serie mensuelle (periode, valeur) sur le dernier bloc CONTINU de mois.

    Certaines annees n'ont aucune commande : on ne comble pas ces trous avec des
    zeros (ce serait inventer des donnees), on garde la derniere periode continue.
    """
    colonne, agregation = MESURES_ML[mesure]
    d = df.copy()
    d["periode"] = pd.to_datetime(dict(year=d["annee"].astype(int),
                                       month=d["mois"].astype(int), day=1))
    s = d.groupby("periode")[colonne].agg(agregation).sort_index()

    calendrier = pd.date_range(s.index.min(), s.index.max(), freq="MS")
    s = s.reindex(calendrier)
    vide = s.isna()
    # indice de debut du dernier bloc continu = apres le dernier mois vide
    debut = 0 if not vide.any() else int(np.where(vide.values)[0].max()) + 1
    s = s.iloc[debut:]
    return pd.DataFrame({"periode": s.index, "valeur": s.values.astype(float)})


# ---------------------------------------------------------------
# 2. Variables explicatives
# ---------------------------------------------------------------
def _ligne(passe, periode):
    """Variables pour predire le mois `periode` a partir de la liste `passe`."""
    angle = 2 * np.pi * periode.month / 12
    return [passe[-1], passe[-2], passe[-3], float(np.mean(passe[-NB_RETARDS:])),
            np.sin(angle), np.cos(angle)]


def _jeu(valeurs, periodes):
    X, y, p = [], [], []
    for i in range(NB_RETARDS, len(valeurs)):
        X.append(_ligne(valeurs[:i], periodes[i]))
        y.append(valeurs[i])
        p.append(periodes[i])
    return np.array(X), np.array(y), p


def _metriques(reel, prevu):
    from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
    return {
        "MAE": float(mean_absolute_error(reel, prevu)),
        "RMSE": float(np.sqrt(mean_squared_error(reel, prevu))),
        "R2": float(r2_score(reel, prevu)),
    }


# ---------------------------------------------------------------
# 3. Entrainement, evaluation et prevision
# ---------------------------------------------------------------
def entrainer(df, mesure, nb_test=12, horizon=6):
    """Entraine les modeles et renvoie un dictionnaire de resultats.

    nb_test : nombre de derniers mois gardes pour tester (jamais vus a l'entrainement)
    horizon : nombre de mois a prevoir apres la fin des donnees
    """
    from sklearn.ensemble import RandomForestRegressor
    from sklearn.linear_model import LinearRegression

    if mesure not in MESURES_ML:
        raise ValueError("Mesure inconnue : %s" % mesure)
    serie = serie_mensuelle(df, mesure)
    if serie["valeur"].isna().any():       # ex. un mois sans delai calculable
        serie["valeur"] = serie["valeur"].interpolate().bfill().ffill()
    if len(serie) < NB_MOIS_MIN:
        raise ValueError("Pas assez de mois consecutifs (%d) pour entrainer un modele "
                         "(minimum %d)." % (len(serie), NB_MOIS_MIN))

    valeurs, periodes = serie["valeur"].tolist(), list(serie["periode"])
    X, y, p = _jeu(valeurs, periodes)
    coupure = len(y) - nb_test
    X_ent, y_ent, X_test, y_test = X[:coupure], y[:coupure], X[coupure:], y[coupure:]
    periodes_test = p[coupure:]

    modeles = {
        "Régression linéaire": LinearRegression(),
        "Forêt aléatoire": RandomForestRegressor(
            n_estimators=200, max_depth=4, min_samples_leaf=3, random_state=42),
    }
    prevu = {
        "Référence : mois précédent": X_test[:, 0],                     # = valeur du mois d'avant
        "Référence : moyenne d'entraînement": np.full(len(y_test), y_ent.mean()),
    }
    for nom, modele in modeles.items():
        modele.fit(X_ent, y_ent)
        prevu[nom] = modele.predict(X_test)

    tableau = pd.DataFrame({nom: _metriques(y_test, pr) for nom, pr in prevu.items()}).T
    tableau["Type"] = ["Référence" if nom.startswith("Référence") else "Modèle ML"
                       for nom in tableau.index]
    tableau = tableau.sort_values("RMSE")

    ml_seulement = tableau[tableau["Type"] == "Modèle ML"]
    meilleur = ml_seulement["RMSE"].idxmin()
    refs = tableau[tableau["Type"] == "Référence"]
    # Un modele n'est "meilleur que la reference" que s'il la bat nettement :
    # RMSE reduit d'au moins 5 % ET erreur absolue moyenne plus faible.
    bat = bool(ml_seulement.loc[meilleur, "RMSE"] < 0.95 * refs["RMSE"].min()
               and ml_seulement.loc[meilleur, "MAE"] < refs["MAE"].min())
    r2 = ml_seulement.loc[meilleur, "R2"]
    # R2 <= 0 : le modele ne fait pas mieux que predire la moyenne de la periode de test
    qualite = "bonne" if (bat and r2 > 0) else ("faible" if bat else "aucune")

    # Prevision future : on reentraine le meilleur modele sur TOUT l'historique,
    # puis on predit mois apres mois en reinjectant chaque prevision.
    final = type(modeles[meilleur])(**modeles[meilleur].get_params())
    final.fit(X, y)
    passe = list(valeurs)
    futur_periodes, futur_valeurs = [], []
    for k in range(1, horizon + 1):
        periode = periodes[-1] + pd.DateOffset(months=k)
        valeur = float(final.predict(np.array([_ligne(passe, periode)]))[0])
        passe.append(valeur)
        futur_periodes.append(periode)
        futur_valeurs.append(valeur)

    return {
        "mesure": mesure,
        "serie": serie,
        "test": pd.DataFrame({"periode": periodes_test, "reel": y_test,
                              "prevu": prevu[meilleur]}),
        "futur": pd.DataFrame({"periode": futur_periodes, "prevu": futur_valeurs}),
        "metriques": tableau,
        "meilleur_modele": meilleur,
        "bat_la_reference": bat,
        "qualite": qualite,
        "nb_mois_serie": len(serie),
        "nb_mois_test": nb_test,
        "debut_serie": serie["periode"].iloc[0],
        "fin_serie": serie["periode"].iloc[-1],
    }


def _nb(x):
    """Nombre lisible : 2 decimales pour les petites valeurs, 0 pour les grandes."""
    return ("%.2f" % x) if abs(x) < 100 else ("%.0f" % x)


def conclusion(resultat):
    """Interpretation honnete des resultats : (niveau, texte) avec niveau success/warning."""
    t, m = resultat["metriques"], resultat["meilleur_modele"]
    rmse, mae, r2 = t.loc[m, "RMSE"], t.loc[m, "MAE"], t.loc[m, "R2"]
    refs = t[t["Type"] == "Référence"]
    q = resultat["qualite"]
    if q == "bonne":
        return ("success",
                "Le modèle « %s » bat nettement les références simples (RMSE %s contre "
                "%s) avec un R² positif (%.2f) : la prévision est exploitable, avec "
                "prudence." % (m, _nb(rmse), _nb(refs["RMSE"].min()), r2))
    if q == "faible":
        return ("warning",
                "Le modèle « %s » bat les références simples (RMSE %s contre %s), mais "
                "son R² est négatif (%.2f) : il reste moins bon que de prévoir la moyenne "
                "de la période de test. La prévision est peu fiable : elle donne un ordre "
                "de grandeur, pas une valeur précise." % (m, _nb(rmse), _nb(refs["RMSE"].min()), r2))
    return ("warning",
            "Aucun modèle ne bat nettement les références simples (meilleur : « %s », "
            "RMSE %s contre %s). La série ne contient pas assez de structure "
            "(tendance ou saisonnalité stable) pour être prévue de façon fiable : les "
            "prévisions indiquent seulement le niveau habituel." % (m, _nb(rmse), _nb(refs["RMSE"].min())))


# ---------------------------------------------------------------
# 4. Graphique (plotly)
# ---------------------------------------------------------------
def figure(resultat):
    """Graphique : valeurs reelles, valeurs prevues sur le test, et prevision future."""
    import plotly.graph_objects as go
    s, t, f = resultat["serie"], resultat["test"], resultat["futur"]
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=s["periode"], y=s["valeur"], mode="lines",
                             name="Valeurs réelles", line=dict(color="#8E6B8A")))
    fig.add_trace(go.Scatter(x=t["periode"], y=t["prevu"], mode="lines+markers",
                             name="Prévu (période de test)", line=dict(color="#F2B544", dash="dot")))
    if len(t):
        raccord = pd.DataFrame({"periode": [s["periode"].iloc[-1]] + list(f["periode"]),
                                "prevu": [s["valeur"].iloc[-1]] + list(f["prevu"])})
        fig.add_trace(go.Scatter(x=raccord["periode"], y=raccord["prevu"], mode="lines+markers",
                                 name="Prévision future", line=dict(color="#E0708F", dash="dash")))
    fig.update_layout(paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                      font=dict(color="#3B2A3E"),
                      title="%s : valeurs réelles, prévues et prévision future" % resultat["mesure"],
                      xaxis_title="Mois", yaxis_title=resultat["mesure"],
                      legend=dict(orientation="h", y=-0.2))
    return fig
