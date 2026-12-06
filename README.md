# Analyse des vols et des retards aéroportuaires

Projet Python et Streamlit issu de G2-team3.

## 2. Description du projet
Ce projet vise à analyser les données des vols afin d'étudier les retards aériens, de comparer les performances des compagnies aériennes et des aéroports, et d'identifier les tendances et les anomalies.

## 3. Technologies utilisées
- Python
- Pandas
- MongoDB
- Streamlit
- Matplotlib et ReportLab
- scikit-learn pour la détection d’anomalies avec Isolation Forest

## 4. Données utilisées
Le projet utilise trois fichiers CSV, placés dans le dossier `data/` :

- `flights_sample.csv` : informations sur les vols, les dates, les horaires et les retards.
- `airlines.csv` : informations sur les compagnies aériennes.
- `airports.csv` : informations sur les aéroports.

## 5. Architecture
Sources de données → ETL → MongoDB → Pandas → Analyse → Dashboard Streamlit.

```
Analyse-des-vols-et-retards/
├── backend/
│   ├── etl.py
│   ├── database.py
│   ├── analysis.py
│   ├── report.py
│   ├── prediction.py
│   ├── anomaly_ai.py
│   └── email_alert.py
├── frontend/
│   ├── app.py
│   ├── chart.py
│   ├── flight_form.py
│   └── bonuses.py
├── data/
│   ├── flights_sample.csv
│   ├── airlines.csv
│   └── airports.csv
├── .streamlit/config.toml
├── requirements.txt
└── README.md
```

| Fichier | Rôle |
|---|---|
| `backend/etl.py` | Extraction, nettoyage Pandas, chargement MongoDB sans doublons |
| `backend/database.py` | Connexion, index (dont un index unique), agrégations MongoDB |
| `backend/analysis.py` | Préparation Pandas, KPI, taux par aéroport, anomalies (IQR) |
| `backend/report.py` | Rapport PDF |
| `frontend/app.py` | Tableau de bord Streamlit (KPI, filtres, graphiques, alerte, cache) |
| `frontend/chart.py` | Fonctions graphiques auxiliaires. Le tableau de bord utilise actuellement les fonctions définies dans `app.py` |
| `frontend/bonuses.py` | Affichage des prévisions, des résultats Isolation Forest et de l’alerte e-mail |
| `backend/prediction.py` | Prévision sur sept jours et évaluation chronologique |
| `backend/anomaly_ai.py` | Détection des journées atypiques avec Isolation Forest |
| `backend/email_alert.py` | Envoi SMTP et journalisation des tentatives pour éviter les doublons |
| `frontend/flight_form.py` | Ajout, modification et suppression d'un vol, avec validation |
| `.streamlit/config.toml` | Thème de l'interface |

## 6. Traitement des données
Les données sont collectées à partir de fichiers CSV, nettoyées et préparées avec Pandas, puis stockées dans MongoDB.

- Les lignes dont la clé du vol ou les indicateurs annulé et dérouté sont invalides sont supprimées, car un vol sans clé complète ne peut pas être identifié.
- Les doublons sur la clé du vol sont supprimés.
- Un retard manquant est conservé comme valeur manquante. Les vols sans retard d’arrivée connu sont exclus du calcul du taux.

L'import affiche le nombre de lignes lues, invalides et dupliquées.

## 7. Analyses réalisées
- Calcul du nombre total de vols, du taux de retard et du retard moyen.
- Comparaison des retards entre les compagnies aériennes.
- Analyse de l'évolution des retards dans le temps.
- Étude des retards selon les aéroports et les horaires.
- Détection des tendances et des anomalies.

## 8. Convention de calcul
- Le retard est exprimé en **minutes** (une valeur négative indique une arrivée en avance).
- Les taux sont exprimés en **pourcentage** (de 0 à 100).
- Un vol est **en retard** lorsque son retard à l'arrivée atteint **15 minutes** ou plus.
- Seuls les vols **évaluables** entrent dans les taux : ni annulés, ni déroutés, avec un retard à l'arrivée connu.

## 9. Fonctionnalités
- 3 KPI : vols enregistrés, taux de retard, retard moyen à l'arrivée
- Graphiques : évolution mensuelle, compagnies, aéroports, heures, histogramme
- Filtres : période, compagnies, aéroports de départ, bouton de réinitialisation
- Anomalies : journées dont le taux dépasse Q3 + 1,5 x écart interquartile
- Cache : la lecture des vols est mise en cache avec `st.cache_data` (10 minutes) et un spinner ; le cache est vidé après chaque ajout, modification ou suppression
- Ajouter un vol : validation des champs obligatoires, date non future, numéro de vol entre 1 et 9999, retard entre -180 et 3000 minutes, aéroports différents, index unique contre les doublons
- Modifier un vol : correction du retard à l'arrivée et du statut annulé ou dérouté, avec contrôles de cohérence
- Supprimer un vol : suppression avec case de confirmation
- Modifier ou supprimer : le sélecteur propose les 50 vols aux dates les plus récentes
- Alerte visuelle et téléchargement du rapport PDF
- Bonus supplémentaires : prévision à sept jours, Isolation Forest et alerte e-mail sur configuration

## 10. Lancement
Depuis la racine du projet, avec Python 3.14 installé, crée l’environnement si nécessaire.

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m backend.etl
.\.venv\Scripts\python.exe -m streamlit run frontend/app.py
```

MongoDB doit être démarré. URI par défaut : `mongodb://127.0.0.1:27017/` (modifiable avec la variable d'environnement `MONGODB_URI`).

## Version finale et fonctionnalités bonus

Ce dossier utilise la base MongoDB locale `g2_team3_projet_finale`. Lance les
commandes depuis la racine de cette copie. Le premier import alimente cette base
avec les CSV du dossier `data`.

- **Prévision à sept jours**. La moyenne mobile utilise les sept derniers jours
  consécutifs évaluables. Elle est comparée au taux de la veille sur la fin de la
  série, avec une erreur absolue moyenne mesurée à un jour. La projection
  réutilise ensuite ses propres estimations. Sur l'échantillon complet de 2015,
  les dates projetées sont du 1er au 7 janvier 2016.
- **Isolation Forest**. Le modèle compare le nombre de vols évaluables, leur
  taux de retard et leur écart moyen à l'arrivée. Il examine les jours ayant
  au moins 20 vols évaluables et exige au moins 20 jours de ce type.
  Le paramètre de contamination est de 5 %. Le tableau statistique IQR reste
  disponible.
- **Alerte e-mail**. Dans le terminal où tu lances Streamlit, renseigne les
  variables `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`,
  `SMTP_FROM` et `SMTP_TO`. Le serveur doit accepter STARTTLS et
  l'authentification SMTP. Utilise un seul destinataire et garde les
  identifiants en dehors du dépôt.

Dans Streamlit, coche **Activer les alertes e-mail pour cette session**.
L'application tente automatiquement l'envoi lorsque le taux de la sélection
atteint le seuil affiché. La collection `email_alerts` journalise une tentative
par destinataire, filtres et seuil. Après un échec ou un envoi incertain,
contrôle le journal avant de réarmer cette alerte. L'envoi se fait pendant
l'utilisation du tableau de bord.
