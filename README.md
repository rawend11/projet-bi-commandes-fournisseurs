# Projet BI – Data Warehouse des commandes fournisseurs

## 1. Présentation du projet

Ce projet a pour objectif de concevoir et de développer une solution décisionnelle permettant d'analyser les commandes fournisseurs.

Il consiste à construire un Data Warehouse à partir des données sources, à automatiser leur intégration et à proposer des outils d'analyse et de visualisation pour faciliter la prise de décision.

## 2. Objectifs du projet

- Concevoir un Data Warehouse selon une modélisation dimensionnelle en étoile.
- Extraire, transformer et charger les données à l'aide d'un processus ETL.
- Stocker les données dans une base PostgreSQL.
- Analyser les indicateurs à travers des tableaux de bord interactifs.
- Exploiter les données avec une approche OLAP.
- Réaliser des prévisions à l'aide de techniques de Machine Learning.

## 3. Technologies utilisées

- **Python** : développement et traitement des données.
- **Pandas** : manipulation et transformation des données.
- **PostgreSQL** : stockage du Data Warehouse.
- **pgAdmin** : administration de la base de données.
- **pygrametl** : réalisation du processus ETL.
- **Streamlit** : développement de l'application interactive.
- **Plotly** : création des visualisations.
- **Scikit-learn** : modèles de Machine Learning.
- **Atoti** : exploration et analyse OLAP.
- **Jupyter Notebook** : exécution du notebook OLAP.

## 4. Architecture du projet

Le projet est organisé autour des composants suivants :

- `app.py` : application principale Streamlit.
- `etl.py` : extraction, transformation et chargement des données.
- `dashboard.py` : indicateurs clés et visualisations.
- `ml.py` : modèles de prévision et évaluation.
- `olap.py` : fonctionnalités liées à l'analyse OLAP.
- `OLAP_Atoti.ipynb` : notebook consacré à l'analyse OLAP avec Atoti.
- `style.py` : personnalisation de l'interface.
- `sql/creation_dw.sql` : script de création du Data Warehouse.
- `data/Projet3.csv` : fichier source des données.
- `requirements.txt` : liste des bibliothèques Python utilisées.

## 5. Fonctionnalités principales

### Processus ETL
Extraction des données sources, nettoyage et transformation, puis chargement dans les tables dimensionnelles et la table de faits du Data Warehouse.

### Tableau de bord
Visualisation des indicateurs clés et analyse des commandes fournisseurs à travers des graphiques interactifs.

### Analyse OLAP
Exploration multidimensionnelle des données pour faciliter l'analyse selon différentes dimensions.

### Machine Learning
Utilisation de modèles de régression pour réaliser des prévisions et évaluer leurs performances.

## 6. Installation et exécution

### Prérequis
- Python
- Anaconda (ou une installation Python compatible)
- PostgreSQL
- pgAdmin

### Installation des bibliothèques

Ouvrir Anaconda Prompt, se placer dans le dossier du projet et exécuter :

```bash
pip install -r requirements.txt
```

### Préparation de la base de données

1. Créer une base de données PostgreSQL.
2. Ouvrir le fichier `sql/creation_dw.sql` dans pgAdmin.
3. Exécuter le script pour créer les tables du Data Warehouse.
4. Configurer les paramètres de connexion à PostgreSQL dans l'application.

### Lancement de l'application

Depuis Anaconda Prompt, dans le dossier du projet, exécuter :

```bash
streamlit run app.py
```

## 7. Analyse OLAP avec Atoti

Le fichier `OLAP_Atoti.ipynb` permet d'explorer l'analyse OLAP à l'aide d'un notebook Jupyter et de la bibliothèque Atoti.

Les dépendances et la compatibilité Java/Python peuvent nécessiter une configuration spécifique.

