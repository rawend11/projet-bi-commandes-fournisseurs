-- =====================================================
-- Data Warehouse : Commandes fournisseurs (schema en etoile)
-- Projet LE&BI - Creation des tables + metadonnees
-- =====================================================

-- On supprime d'abord (faits en premier, car ils dependent des dimensions)
DROP TABLE IF EXISTS fait_commande;
DROP TABLE IF EXISTS dim_temps;
DROP TABLE IF EXISTS dim_fournisseur;
DROP TABLE IF EXISTS dim_pays;



CREATE TABLE dim_temps (
    temps_key     INTEGER     PRIMARY KEY,
    date_complete DATE        NOT NULL UNIQUE,
    jour          SMALLINT    NOT NULL,
    mois          SMALLINT    NOT NULL,
    nom_mois      VARCHAR(10) NOT NULL,
    trimestre     SMALLINT    NOT NULL,
    semestre      SMALLINT    NOT NULL,
    annee         SMALLINT    NOT NULL
);

CREATE TABLE dim_fournisseur (
    fournisseur_key INTEGER     PRIMARY KEY,
    nom_fournisseur VARCHAR(50) NOT NULL UNIQUE
);

CREATE TABLE dim_pays (
    pays_key     INTEGER     PRIMARY KEY,
    code_pays    INTEGER     NOT NULL UNIQUE,
    libelle_pays VARCHAR(50) NOT NULL
);

-- ---------- TABLE DE FAITS ----------

CREATE TABLE fait_commande (
    id_commande          INTEGER       PRIMARY KEY,
    temps_key            INTEGER       NOT NULL REFERENCES dim_temps(temps_key),
    fournisseur_key      INTEGER       NOT NULL REFERENCES dim_fournisseur(fournisseur_key),
    pays_fournisseur_key INTEGER       NOT NULL REFERENCES dim_pays(pays_key),
    pays_livraison_key   INTEGER       NOT NULL REFERENCES dim_pays(pays_key),
    qte                  NUMERIC(14,4) NOT NULL,
    prix_commande        NUMERIC(14,4) NOT NULL,
    temps_livraison_min  NUMERIC(8,2)
);

-- ---------- METADONNEES : descriptions des tables ----------

COMMENT ON TABLE dim_temps       IS 'Dimension temps : une ligne par jour de livraison. Hierarchie Annee > Trimestre > Mois > Jour.';
COMMENT ON TABLE dim_fournisseur IS 'Dimension fournisseur : une ligne par nom de fournisseur.';
COMMENT ON TABLE dim_pays        IS 'Dimension pays a roles multiples : pays du fournisseur et pays de livraison.';
COMMENT ON TABLE fait_commande   IS 'Table de faits. Granularite : une commande fournisseur livree.';

-- ---------- METADONNEES : descriptions des colonnes (avec la source) ----------

COMMENT ON COLUMN dim_temps.temps_key     IS 'Cle substitut du jour. Source : generee par l ETL.';
COMMENT ON COLUMN dim_temps.date_complete IS 'Date de livraison. Source : DateLivraison (heure supprimee).';
COMMENT ON COLUMN dim_temps.jour          IS 'Jour du mois (1-31). Derive de DateLivraison.';
COMMENT ON COLUMN dim_temps.mois          IS 'Numero du mois (1-12). Derive de DateLivraison.';
COMMENT ON COLUMN dim_temps.nom_mois      IS 'Nom du mois. Derive de DateLivraison.';
COMMENT ON COLUMN dim_temps.trimestre     IS 'Trimestre (1-4). Derive de DateLivraison.';
COMMENT ON COLUMN dim_temps.semestre      IS 'Semestre (1-2). Derive de DateLivraison.';
COMMENT ON COLUMN dim_temps.annee         IS 'Annee. Derive de DateLivraison.';

COMMENT ON COLUMN dim_fournisseur.fournisseur_key IS 'Cle substitut. Source : generee par l ETL.';
COMMENT ON COLUMN dim_fournisseur.nom_fournisseur IS 'Nom du fournisseur. Source : NomFournisseur.';

COMMENT ON COLUMN dim_pays.pays_key     IS 'Cle substitut. Source : generee par l ETL.';
COMMENT ON COLUMN dim_pays.code_pays    IS 'Code pays d origine (cle naturelle). Source : idPays et idPaysLivraison.';
COMMENT ON COLUMN dim_pays.libelle_pays IS 'Libelle du pays. Construit par l ETL (Pays n).';

COMMENT ON COLUMN fait_commande.id_commande          IS 'Numero de commande (dimension degeneree). Source : id.';
COMMENT ON COLUMN fait_commande.temps_key            IS 'FK vers dim_temps : jour de livraison.';
COMMENT ON COLUMN fait_commande.fournisseur_key      IS 'FK vers dim_fournisseur.';
COMMENT ON COLUMN fait_commande.pays_fournisseur_key IS 'FK vers dim_pays : pays du fournisseur (role 1). Source : idPays.';
COMMENT ON COLUMN fait_commande.pays_livraison_key   IS 'FK vers dim_pays : pays de livraison (role 2). Source : idPaysLivraison.';
COMMENT ON COLUMN fait_commande.qte                  IS 'Quantite commandee (mesure additive). Source : Qte.';
COMMENT ON COLUMN fait_commande.prix_commande        IS 'Montant de la commande (mesure additive). Source : PrixCommande.';
COMMENT ON COLUMN fait_commande.temps_livraison_min  IS 'Duree de livraison en minutes (mesure a moyenner). Source : TempsLivraison converti.';
