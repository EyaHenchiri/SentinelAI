"""English / French interface text. Every string shown by the console comes from STRINGS through t().

Owner: Person 2 (Full Stack). The language is st.session_state["lang"] ("en" by default). Contract keys,
JSON values and messages sent by the API are never translated; only the interface text around them is.
Standard technical terms stay in English in both languages: SHAP, F1, recall, FPR, threshold (with
"seuil" in brackets the first time), KDDTest+, Hybrid. tests/test_frontend.py checks that every key has
both languages and the same {placeholders}.
"""

from __future__ import annotations

LANGS = ("en", "fr")
DEFAULT_LANG = "en"

STRINGS: dict[str, dict[str, str]] = {
    # --- shell, navigation, sidebar --------------------------------------------------------
    "nav.scan": {"en": "Scan", "fr": "Analyse"},
    "nav.performance": {"en": "AI performance", "fr": "Performance de l'IA"},
    "nav.history": {"en": "History", "fr": "Historique"},
    "nav.about": {"en": "About", "fr": "À propos"},
    "side.theme": {"en": "Theme", "fr": "Thème"},
    "side.theme.dark": {"en": "Dark", "fr": "Sombre"},
    "side.theme.light": {"en": "Light", "fr": "Clair"},
    "side.lang": {"en": "Language", "fr": "Langue"},
    "side.status": {"en": "System status", "fr": "État du système"},
    "side.api": {"en": "API", "fr": "API"},
    "side.model": {"en": "Model", "fr": "Modèle"},
    "side.mode": {"en": "Mode", "fr": "Mode"},
    "side.threshold": {"en": "Threshold", "fr": "Threshold (seuil)"},
    "side.online": {"en": "Online", "fr": "En ligne"},
    "side.offline": {"en": "Offline", "fr": "Hors ligne"},
    "side.loaded": {"en": "Loaded", "fr": "Chargé"},
    "side.not_loaded": {"en": "Not loaded", "fr": "Non chargé"},
    "side.unknown": {"en": "Unknown", "fr": "Inconnu"},
    "side.after_scan": {"en": "after a scan", "fr": "après une analyse"},
    "side.model_card": {"en": "Model card", "fr": "Fiche du modèle"},
    "side.sha": {"en": "SHA-256", "fr": "SHA-256"},
    "side.evaluated": {"en": "Evaluated", "fr": "Évalué le"},
    "side.metrics": {"en": "Metrics", "fr": "Métriques"},
    "side.not_available": {"en": "not available", "fr": "non disponibles"},
    "side.not_recorded": {"en": "not recorded", "fr": "non enregistré"},
    "side.card_note": {"en": "The evaluated pipeline, from metrics.json.",
                       "fr": "Le pipeline évalué, d'après metrics.json."},
    # --- modes ------------------------------------------------------------------------------
    "mode.hybrid": {"en": "Hybrid", "fr": "Hybrid"},
    "mode.v1_only": {"en": "v1 only", "fr": "v1 seul"},
    "mode.v1_fallback": {"en": "v1 fallback", "fr": "Repli v1"},
    "mode.v1": {"en": "v1", "fr": "v1"},
    "mode.not_loaded": {"en": "Not loaded", "fr": "Non chargé"},
    "mode.unknown": {"en": "Unknown", "fr": "Inconnu"},
    "mode.pill": {"en": "Mode: {mode}", "fr": "Mode : {mode}"},
    "mode.api_offline": {"en": "API offline", "fr": "API éteinte"},
    "mode.notice_title": {"en": "Running in {mode} mode", "fr": "Fonctionnement en mode {mode}"},
    "mode.notice_body": {"en": "Labels and Detection scores are the v1 model's. Statuses, families and explanations "
                                "need the hybrid detector.",
                         "fr": "Les labels et les scores de détection sont ceux du modèle v1. Les statuts, les familles "
                               "et les explications demandent le détecteur hybride."},
    # --- statuses ------------------------------------------------------------------------------
    "status.attack": {"en": "Attack", "fr": "Attaque"},
    "status.suspicious": {"en": "Suspicious", "fr": "Suspecte"},
    "status.normal": {"en": "Normal", "fr": "Normal"},
    "status.suspicious_long": {"en": "Suspicious unknown activity – needs review",
                               "fr": "Activité inconnue suspecte – à vérifier"},
    "status.suspicious_short": {"en": "Suspicious – needs review", "fr": "Suspecte – à vérifier"},
    # --- common ---------------------------------------------------------------------------------
    "common.detection_score": {"en": "Detection score", "fr": "Score de détection"},
    "common.risk_score": {"en": "Risk score", "fr": "Score de risque"},
    "common.row": {"en": "Row", "fr": "Ligne"},
    "common.status": {"en": "Status", "fr": "Statut"},
    "common.family": {"en": "Family", "fr": "Famille"},
    "common.attack_family": {"en": "Attack family", "fr": "Famille d'attaque"},
    "common.recommended_action": {"en": "Recommended action", "fr": "Action recommandée"},
    "common.not_computed": {"en": "Not computed yet", "fr": "Pas encore calculé"},
    "common.not_identified": {"en": "Not identified", "fr": "Non identifiée"},
    "common.connections": {"en": "Connections", "fr": "Connexions"},
    "common.attack_share": {"en": "Attack share", "fr": "Part d'attaques"},
    "common.file": {"en": "File", "fr": "Fichier"},
    "common.date_utc": {"en": "Date (UTC)", "fr": "Date (UTC)"},
    "common.export_csv": {"en": "Export CSV", "fr": "Exporter en CSV"},
    "common.export_pdf": {"en": "Export PDF", "fr": "Exporter en PDF"},
    "common.export_unavailable": {"en": "Export unavailable ({reason}).", "fr": "Export indisponible ({reason})."},
    "common.threshold_mark": {"en": "threshold {value}", "fr": "seuil {value}"},
    # --- errors (the API's own message is shown as it is, in English) ----------------------------
    "err.invalid.title": {"en": "This file can't be scanned", "fr": "Ce fichier ne peut pas être analysé"},
    "err.invalid.body": {"en": "Fix these problems and upload the file again. Rows are counted from 1, after the header.",
                         "fr": "Corrigez ces problèmes puis renvoyez le fichier. Les lignes sont comptées à partir de 1, "
                               "après l'en-tête."},
    "err.too_large.title": {"en": "File too large", "fr": "Fichier trop volumineux"},
    "err.too_large.body": {"en": "Split the file, or raise MAX_UPLOAD_MB on the API.",
                           "fr": "Découpez le fichier, ou augmentez MAX_UPLOAD_MB sur l'API."},
    "err.no_model.title": {"en": "No model loaded", "fr": "Aucun modèle chargé"},
    "err.no_model.reason": {"en": "Reason given by the API:", "fr": "Raison donnée par l'API :"},
    "err.no_model.default": {"en": "The API has no model loaded.", "fr": "L'API n'a aucun modèle chargé."},
    "err.offline.title": {"en": "The API is not running", "fr": "L'API ne répond pas"},
    "err.offline.body": {"en": "Nothing answers at {url}. Start it:", "fr": "Rien ne répond à {url}. Démarrez-la :"},
    "err.timeout.title": {"en": "The API did not answer in time", "fr": "L'API n'a pas répondu à temps"},
    "err.timeout.body": {"en": "Try a smaller file, or check the API terminal for errors.",
                         "fr": "Essayez un fichier plus petit, ou regardez les erreurs dans le terminal de l'API."},
    "err.unexpected.title": {"en": "Unexpected API error", "fr": "Erreur inattendue de l'API"},
    "err.unexpected.body": {"en": "The API terminal has the full error.",
                            "fr": "Le terminal de l'API affiche l'erreur complète."},
    "err.no_details": {"en": "no details", "fr": "pas de détails"},
    # --- demo datasets (frontend/demos.py) ------------------------------------------------------
    "demo.title": {"en": "Demo datasets", "fr": "Jeux de démonstration"},
    "demo.sub": {"en": "One click sends the file to the API, like an upload. Red-edged ones are error tests.",
                 "fr": "Un clic envoie le fichier à l'API, comme un envoi. Ceux bordés de rouge sont des tests d'erreur."},
    "demo.hybrid.label": {"en": "Hybrid demo — 18 connections, 4 unknown",
                          "fr": "Démo hybride — 18 connexions, 4 inconnues"},
    "demo.hybrid.desc": {"en": "Attacks, suspicious unknown activity and normal traffic, with SHAP explanations.",
                         "fr": "Attaques, activité inconnue suspecte et trafic normal, avec les explications SHAP."},
    "demo.mixed.label": {"en": "Mixed traffic — 20 connections", "fr": "Trafic mixte — 20 connexions"},
    "demo.mixed.desc": {"en": "A small mix of normal rows and the four attack families.",
                        "fr": "Un petit mélange de lignes normales et des quatre familles d'attaques."},
    "demo.missing_column.label": {"en": "Invalid file — missing column", "fr": "Fichier invalide — colonne manquante"},
    "demo.missing_column.desc": {"en": "src_bytes is missing: the API answers 422 and names the column.",
                                 "fr": "src_bytes manque : l'API répond 422 et nomme la colonne."},
    "demo.rate_above_1.label": {"en": "Invalid file — impossible value (rate > 1)",
                                "fr": "Fichier invalide — valeur impossible (taux > 1)"},
    "demo.rate_above_1.desc": {"en": "A *_rate value above 1: 422 with the row number.",
                               "fr": "Une valeur *_rate supérieure à 1 : 422 avec le numéro de ligne."},
    "demo.infinite.label": {"en": "Invalid file — infinite value", "fr": "Fichier invalide — valeur infinie"},
    "demo.infinite.desc": {"en": "An inf value in a number column: 422, nothing is scored.",
                           "fr": "Une valeur inf dans une colonne numérique : 422, rien n'est analysé."},
    "demo.too_large.label": {"en": "Too large file — 11 MB", "fr": "Fichier trop volumineux — 11 Mo"},
    "demo.too_large.desc": {"en": "Built in memory when clicked: the API refuses it with 413.",
                            "fr": "Créé en mémoire au clic : l'API le refuse avec 413."},
    # --- Scan page --------------------------------------------------------------------------------
    "scan.title": {"en": "Scan", "fr": "Analyse"},
    "scan.intro": {"en": "Upload a CSV of NSL-KDD connection records. The model labels every row Normal or Attack.",
                   "fr": "Envoyez un CSV de connexions au format NSL-KDD. Le modèle classe chaque ligne Normal ou Attaque."},
    "scan.upload_label": {"en": "Connection records (CSV)", "fr": "Connexions (CSV)"},
    "scan.upload_help": {"en": "41 NSL-KDD feature columns with a header row, any order. label and difficulty are "
                                "ignored. Up to 10 MB and 50,000 rows.",
                         "fr": "41 colonnes NSL-KDD avec une ligne d'en-tête, dans n'importe quel ordre. label et "
                               "difficulty sont ignorées. 10 Mo et 50 000 lignes au maximum."},
    "scan.analyze": {"en": "Analyze", "fr": "Analyser"},
    "scan.sample": {"en": "Sample CSV", "fr": "CSV d'exemple"},
    "scan.sample_help": {"en": "A 20-row demo file to try the scanner.",
                         "fr": "Un fichier de démonstration de 20 lignes pour essayer l'analyse."},
    "scan.spinner": {"en": "Scoring connections...", "fr": "Analyse des connexions..."},
    "scan.empty.title": {"en": "No scan yet", "fr": "Aucune analyse pour l'instant"},
    "scan.empty.body": {"en": "Choose a file and press Analyze. Results stay here while you switch pages, until the next scan.",
                        "fr": "Choisissez un fichier puis cliquez sur Analyser. Les résultats restent affichés quand vous "
                              "changez de page, jusqu'à la prochaine analyse."},
    "scan.finding.empty": {"en": "{file} has no rows to score.", "fr": "{file} ne contient aucune ligne à analyser."},
    "scan.finding.none": {"en": "No connection in {file} reached the {threshold} threshold: all {total} look Normal.",
                          "fr": "Aucune connexion de {file} n'atteint le threshold (seuil) de {threshold} : les {total} "
                                "semblent normales."},
    "scan.finding.none_review": {"en": "No connection in {file} reached the {threshold} threshold.",
                                 "fr": "Aucune connexion de {file} n'atteint le threshold (seuil) de {threshold}."},
    "scan.finding.attacks": {"en": "{attack} of {total} connections in {file} scored at or above the {threshold} "
                                   "threshold ({pct} %).",
                             "fr": "{attack} connexions sur {total} dans {file} atteignent ou dépassent le threshold "
                                   "(seuil) de {threshold} ({pct} %)."},
    "scan.finding.review": {"en": " {n} more look unusual and need review.",
                            "fr": " {n} autres semblent inhabituelles et sont à vérifier."},
    "scan.overview": {"en": "Overview", "fr": "Vue d'ensemble"},
    "scan.overview_sub": {"en": "Scan {id} of {file}, model {model}, threshold {threshold}.",
                          "fr": "Analyse {id} de {file}, modèle {model}, threshold (seuil) {threshold}."},
    "kpi.attack_note": {"en": "at or above the threshold", "fr": "au-dessus du seuil ou égal"},
    "kpi.suspicious_note": {"en": "unusual, needs review", "fr": "inhabituelles, à vérifier"},
    "kpi.suspicious_off": {"en": "novelty detector off (v1 only)", "fr": "détecteur de nouveauté éteint (v1 seul)"},
    "kpi.suspicious_na": {"en": "needs the hybrid detector", "fr": "demande le détecteur hybride"},
    "kpi.normal_note": {"en": "below the threshold, not unusual", "fr": "sous le seuil, pas inhabituelles"},
    "kpi.normal_note_v1": {"en": "below the threshold", "fr": "sous le seuil"},
    "kpi.connections_note": {"en": "rows scored", "fr": "lignes analysées"},
    "kpi.share_note": {"en": "of all rows", "fr": "de toutes les lignes"},
    "scan.tape": {"en": "Connection tape", "fr": "Ruban des connexions"},
    "scan.tape_sub": {"en": "Every row in file order. Bar height is its Detection score.",
                      "fr": "Chaque ligne dans l'ordre du fichier. La hauteur de la barre est son score de détection."},
    "scan.dist": {"en": "Score distribution", "fr": "Répartition des scores"},
    "scan.dist_sub": {"en": "Rows per Detection score band of 0.05.", "fr": "Lignes par tranche de 0,05 du score de détection."},
    "chart.row_in_file": {"en": "Row in file", "fr": "Ligne du fichier"},
    "chart.hover_row": {"en": "row", "fr": "ligne"},
    "chart.hover_rows": {"en": "rows", "fr": "lignes"},
    "scan.surface": {"en": "Attack surface", "fr": "Surface d'attaque"},
    "scan.surface_sub": {"en": "Among the Attack rows: the family the model predicts, and the most frequent protocols, "
                                "services and flags read from your file.",
                         "fr": "Parmi les lignes Attaque : la famille prédite par le modèle, et les protocoles, services "
                               "et flags les plus fréquents de votre fichier."},
    "scan.no_attack.title": {"en": "No Attack rows", "fr": "Aucune ligne Attaque"},
    "scan.no_attack.body": {"en": "There is nothing to break down for this file.", "fr": "Il n'y a rien à détailler pour ce fichier."},
    "scan.not_available.title": {"en": "Not available", "fr": "Non disponible"},
    "scan.not_available.body": {"en": "The uploaded file could not be re-read for this view.",
                                "fr": "Le fichier envoyé n'a pas pu être relu pour cette vue."},
    "scan.protocol": {"en": "Protocol", "fr": "Protocole"},
    "scan.service": {"en": "Service", "fr": "Service"},
    "scan.flag": {"en": "Flag", "fr": "Flag"},
    "scan.table": {"en": "Connections", "fr": "Connexions"},
    "scan.table_sub": {"en": "Every scored row. Rows are counted from 1.", "fr": "Toutes les lignes analysées, comptées à partir de 1."},
    "scan.show": {"en": "Show", "fr": "Afficher"},
    "scan.sort": {"en": "Sort by", "fr": "Trier par"},
    "filter.all": {"en": "All", "fr": "Toutes"},
    "sort.score": {"en": "Highest score", "fr": "Score le plus haut"},
    "sort.row": {"en": "File order", "fr": "Ordre du fichier"},
    "scan.score_help": {"en": "Raw model score, not a calibrated probability. Attack if score >= threshold.",
                        "fr": "Score brut du modèle, pas une probabilité calibrée. Attaque si score >= seuil."},
    "scan.risk_help": {"en": "Detection score x 100, rounded.", "fr": "Score de détection x 100, arrondi."},
    "scan.rows_shown": {"en": "{shown} of {total} rows shown.", "fr": "{shown} lignes affichées sur {total}."},
    "insp.title": {"en": "Connection inspector", "fr": "Inspecteur de connexion"},
    "insp.sub": {"en": "The status, the score and the 41 values the model received for one row. Alerts also show why.",
                 "fr": "Le statut, le score et les 41 valeurs reçues par le modèle pour une ligne. Les alertes montrent "
                       "aussi pourquoi."},
    "insp.connection": {"en": "Connection", "fr": "Connexion"},
    "insp.option": {"en": "Row {row}: {status}, Detection score {score}", "fr": "Ligne {row} : {status}, score de détection {score}"},
    "insp.unusual": {"en": "Unusual values", "fr": "Valeurs inhabituelles"},
    "insp.source": {"en": "Detection source", "fr": "Source de détection"},
    "insp.family": {"en": "Predicted family", "fr": "Famille prédite"},
    "insp.family_suspicious": {"en": "— (not predicted for suspicious rows)", "fr": "— (non prédite pour les lignes suspectes)"},
    "insp.suspicious_note": {"en": "Unusual compared with normal training traffic. This is not a confirmed attack: check it "
                                   "before acting.",
                             "fr": "Inhabituelle par rapport au trafic normal d'entraînement. Ce n'est pas une attaque "
                                   "confirmée : vérifiez avant d'agir."},
    "insp.shap_title": {"en": "Top 5 contributions to the Detection score (SHAP)",
                        "fr": "Les 5 plus fortes contributions au score de détection (SHAP)"},
    "insp.shap_note": {"en": "SHAP shows the model's contributions, not proof of cause.",
                       "fr": "SHAP montre les contributions du modèle, pas une preuve de cause."},
    "insp.no_shap_title": {"en": "Contributions (SHAP)", "fr": "Contributions (SHAP)"},
    "insp.no_shap": {"en": "No explanation for this row: the API explains up to 200 alerts per scan, and only with the "
                           "hybrid detector.",
                     "fr": "Pas d'explication pour cette ligne : l'API explique jusqu'à 200 alertes par analyse, et "
                           "seulement avec le détecteur hybride."},
    "insp.towards_normal": {"en": "← towards Normal", "fr": "← vers Normal"},
    "insp.towards_attack": {"en": "towards Attack →", "fr": "vers Attaque →"},
    "insp.pushes_attack": {"en": "pushes towards Attack", "fr": "pousse vers Attaque"},
    "insp.pushes_normal": {"en": "pushes towards Normal", "fr": "pousse vers Normal"},
    "insp.marked": {"en": "<b>▲ Marked</b> values are far from the Normal rows of this file. Compared with Normal rows "
                          "in this file — not a model explanation.",
                    "fr": "<b>▲ Les valeurs marquées</b> sont loin des lignes normales de ce fichier. Comparaison avec "
                          "les lignes normales de ce fichier — pas une explication du modèle."},
    "insp.too_few": {"en": "Only {n} other Normal rows in this file: at least 5 are needed to mark unusual values.",
                     "fr": "Seulement {n} autres lignes normales dans ce fichier : il en faut au moins 5 pour marquer les "
                           "valeurs inhabituelles."},
    "insp.normal_median": {"en": "Normal median {value}", "fr": "médiane normale {value}"},
    "insp.not_seen": {"en": "not seen in Normal rows", "fr": "absente des lignes normales"},
    "group.basic": {"en": "Basic connection", "fr": "Connexion de base"},
    "group.content": {"en": "Content", "fr": "Contenu"},
    "group.traffic": {"en": "Traffic (time-based, 2 s window)", "fr": "Trafic (fenêtre de 2 s)"},
    "group.host": {"en": "Host-based (last 100 connections)", "fr": "Hôte (100 dernières connexions)"},
    "group.other": {"en": "Other", "fr": "Autres"},
    "source.xgboost": {"en": "XGBoost (v1 model)", "fr": "XGBoost (modèle v1)"},
    "source.isolation_forest": {"en": "Isolation Forest (novelty)", "fr": "Isolation Forest (nouveauté)"},
    "source.both": {"en": "XGBoost and Isolation Forest", "fr": "XGBoost et Isolation Forest"},
    # --- AI performance -------------------------------------------------------------------------
    "perf.title": {"en": "AI performance", "fr": "Performance de l'IA"},
    "perf.intro": {"en": "Results of the trained model on held-out data.",
                   "fr": "Résultats du modèle entraîné sur des données mises de côté."},
    "perf.finding": {"en": "On KDDTest+, the frozen {model} catches {recall} of attacks and flags {fpr} of normal "
                           "connections by mistake.",
                     "fr": "Sur KDDTest+, le modèle {model} gelé détecte {recall} des attaques et signale par erreur "
                           "{fpr} des connexions normales."},
    "perf.not_evaluated": {"en": "{model} has not been evaluated on the independent test set yet.",
                           "fr": "{model} n'a pas encore été évalué sur le jeu de test indépendant."},
    "perf.mismatch.title": {"en": "These results may not describe the model in use",
                            "fr": "Ces résultats ne décrivent peut-être pas le modèle utilisé"},
    "perf.mismatch.model": {"en": "The last scan used model {scan}, but these metrics describe {metrics}.",
                            "fr": "La dernière analyse a utilisé le modèle {scan}, mais ces métriques décrivent {metrics}."},
    "perf.mismatch.threshold": {"en": "The last scan used threshold {scan}, but these metrics were computed at {metrics}.",
                                "fr": "La dernière analyse a utilisé le seuil {scan}, mais ces métriques ont été calculées "
                                      "avec {metrics}."},
    "perf.mismatch.hint": {"en": "Check MODELS_DIR on the API.", "fr": "Vérifiez MODELS_DIR sur l'API."},
    "perf.no_results.title": {"en": "No results yet", "fr": "Pas encore de résultats"},
    "perf.no_results.body": {"en": "Put metrics.json next to the model files (MODELS_DIR). No number is shown until then.",
                             "fr": "Placez metrics.json à côté des fichiers du modèle (MODELS_DIR). Aucun chiffre n'est "
                                   "affiché d'ici là."},
    "perf.offline.body": {"en": "Results are served by the API. Start it:", "fr": "Les résultats sont fournis par l'API. Démarrez-la :"},
    "perf.final": {"en": "Final evaluation on {dataset}", "fr": "Évaluation finale sur {dataset}"},
    "perf.final_sub": {"en": "{n} never seen in training or selection, scored once by the frozen {model}{at}.",
                       "fr": "{n} jamais vues à l'entraînement ni à la sélection, analysées une seule fois par le "
                             "modèle {model} gelé{at}."},
    "perf.n_connections": {"en": "{n} connections", "fr": "{n} connexions"},
    "perf.connections": {"en": "Connections", "fr": "Des connexions"},
    "perf.at_threshold": {"en": " at threshold {value}", "fr": " avec un threshold (seuil) de {value}"},
    "perf.pill.test": {"en": "Independent test", "fr": "Test indépendant"},
    "perf.pill.stress": {"en": "Stress test", "fr": "Test de robustesse"},
    "perf.pill.validation": {"en": "Validation", "fr": "Validation"},
    "metric.recall": {"en": "Recall", "fr": "Recall"},
    "metric.recall_note": {"en": "attacks caught", "fr": "attaques détectées"},
    "metric.fpr": {"en": "False positive rate", "fr": "FPR (faux positifs)"},
    "metric.fpr_note": {"en": "normal rows flagged", "fr": "lignes normales signalées"},
    "metric.precision": {"en": "Precision", "fr": "Précision"},
    "metric.precision_note": {"en": "alerts that were real", "fr": "alertes réellement justifiées"},
    "metric.f1": {"en": "F1", "fr": "F1"},
    "metric.f1_note": {"en": "precision and recall together", "fr": "précision et recall réunis"},
    "metric.accuracy": {"en": "Accuracy", "fr": "Exactitude"},
    "metric.accuracy_note": {"en": "rows labeled correctly", "fr": "lignes bien classées"},
    "perf.cm_missing": {"en": "metrics.json has no complete confusion matrix.",
                        "fr": "metrics.json ne contient pas de matrice de confusion complète."},
    "perf.cm_title": {"en": "Confusion matrix", "fr": "Matrice de confusion"},
    "perf.family_title": {"en": "Recall by attack family", "fr": "Recall par famille d'attaque"},
    "perf.family_meta": {"en": "share of each family's test rows caught", "fr": "part des lignes de test détectées par famille"},
    "perf.family_rows": {"en": "{n} rows", "fr": "{n} lignes"},
    "perf.family_weak": {"en": "Below 50 % for {families}: most of these attacks were missed.",
                         "fr": "Moins de 50 % pour {families} : la plupart de ces attaques ont été ratées."},
    "perf.family_missing": {"en": "metrics.json has no family breakdown.", "fr": "metrics.json ne détaille pas les familles."},
    "perf.stress": {"en": "Stress test on KDDTest-21", "fr": "Test de robustesse sur KDDTest-21"},
    "perf.stress_sub": {"en": "{n}. Harder subset, evaluated once after freezing, never used for tuning.",
                        "fr": "{n}. Sous-ensemble plus difficile, évalué une seule fois après le gel, jamais utilisé "
                              "pour le réglage."},
    "perf.subset": {"en": "A subset", "fr": "Un sous-ensemble"},
    "perf.selection": {"en": "Model selection on the validation split", "fr": "Choix du modèle sur la validation"},
    "perf.selection_sub": {"en": "Three candidates trained on the same data; the best F1 with at most 1 % false positives won.",
                           "fr": "Trois candidats entraînés sur les mêmes données ; le meilleur F1 avec au plus 1 % de "
                                 "faux positifs a été retenu."},
    "perf.no_comparison": {"en": "metrics.json has no validation comparison.",
                           "fr": "metrics.json ne contient pas de comparaison sur la validation."},
    "perf.col.model": {"en": "Model", "fr": "Modèle"},
    "perf.col.threshold": {"en": "Threshold", "fr": "Seuil"},
    "perf.col.fpr": {"en": "False positive rate", "fr": "FPR"},
    "perf.selected": {"en": "Selected", "fr": "Retenu"},
    "perf.optimistic": {"en": "Validation comes from the same distribution as training, so these scores are optimistic. "
                              "Quote the independent test above.",
                        "fr": "La validation vient de la même distribution que l'entraînement : ces scores sont "
                              "optimistes. Citez plutôt le test indépendant ci-dessus."},
    "perf.read": {"en": "How to read these results", "fr": "Comment lire ces résultats"},
    "perf.mistakes": {"en": "Two kinds of mistakes", "fr": "Deux types d'erreurs"},
    "perf.fp": {"en": "<b>False alarm.</b> A normal connection flagged as Attack.",
                "fr": "<b>Fausse alerte.</b> Une connexion normale signalée comme Attaque."},
    "perf.fn": {"en": "<b>Missed attack.</b> An attack labeled Normal.", "fr": "<b>Attaque ratée.</b> Une attaque classée Normal."},
    "perf.fp_fact": {"en": " On KDDTest+: <b>{n}</b> of {total} normal connections.",
                     "fr": " Sur KDDTest+ : <b>{n}</b> connexions normales sur {total}."},
    "perf.fn_fact": {"en": " On KDDTest+: <b>{n}</b> of {total} attacks.", "fr": " Sur KDDTest+ : <b>{n}</b> attaques sur {total}."},
    "perf.why_recall": {"en": "<b>Recall</b> is the share of attacks caught. A missed attack goes through silently, so an "
                              "intrusion detector needs high recall.",
                        "fr": "<b>Le recall</b> est la part des attaques détectées. Une attaque ratée passe en silence : "
                              "un détecteur d'intrusion a besoin d'un recall élevé."},
    "perf.why_fpr": {"en": "<b>The false positive rate</b> is the share of normal traffic flagged. Every false alarm costs "
                           "analyst time, and too many of them bury the real alerts.",
                     "fr": "<b>Le FPR</b> (taux de faux positifs) est la part du trafic normal signalée. Chaque fausse "
                           "alerte coûte du temps à l'analyste, et trop d'alertes noient les vraies."},
    "perf.method": {"en": "Methodology", "fr": "Méthodologie"},
    "perf.method.split": {"en": "KDDTrain+ split 80/20 into train and validation, stratified by attack family, seed 42.",
                          "fr": "KDDTrain+ découpé à 80/20 en entraînement et validation, stratifié par famille "
                                "d'attaque, graine 42."},
    "perf.method.pipeline": {"en": "Preprocessing and model are one scikit-learn pipeline, fitted on the train split only.",
                             "fr": "Prétraitement et modèle forment un seul pipeline scikit-learn, ajusté sur la partie "
                                   "entraînement uniquement."},
    "perf.method.threshold": {"en": "Threshold chosen on validation: the highest F1 with a false positive rate of 1 % or less.",
                              "fr": "Threshold (seuil) choisi sur la validation : le meilleur F1 avec un FPR de 1 % ou moins."},
    "perf.method.once": {"en": "KDDTest+ was used once, after the model and the threshold were frozen.",
                         "fr": "KDDTest+ n'a été utilisé qu'une fois, après le gel du modèle et du seuil."},
    "perf.method.unseen": {"en": "KDDTest+ contains attack types absent from training, so test scores are lower than validation.",
                           "fr": "KDDTest+ contient des types d'attaques absents de l'entraînement : les scores de test "
                                 "sont plus bas que ceux de validation."},
    "perf.method.gap": {"en": "Selected model F1: <b>{val}</b> on validation, <b>{test}</b> on KDDTest+.",
                        "fr": "F1 du modèle retenu : <b>{val}</b> en validation, <b>{test}</b> sur KDDTest+."},
    "perf.evaluated_on": {"en": "Evaluated on {date}.", "fr": "Évalué le {date}."},
    "cm.actual": {"en": "Actual class", "fr": "Classe réelle"},
    "cm.predicted": {"en": "Predicted class", "fr": "Classe prédite"},
    "cm.tn": {"en": "correctly passed", "fr": "laissé passer à raison"},
    "cm.fp": {"en": "false alarm", "fr": "fausse alerte"},
    "cm.fn": {"en": "missed attack", "fr": "attaque ratée"},
    "cm.tp": {"en": "attack detected", "fr": "attaque détectée"},
    "cm.share": {"en": "{pct} % of actual {cls}", "fr": "{pct} % de la classe réelle {cls}"},
    "cm.hover": {"en": "Actual {y}, predicted {x}", "fr": "Réel {y}, prédit {x}"},
    # --- History ---------------------------------------------------------------------------------
    "hist.title": {"en": "History", "fr": "Historique"},
    "hist.intro": {"en": "Every scan the API has stored.", "fr": "Toutes les analyses enregistrées par l'API."},
    "hist.offline.body": {"en": "History is stored by the API. Start it:", "fr": "L'historique est stocké par l'API. Démarrez-la :"},
    "hist.finding.none": {"en": "No scans yet. Run one on the Scan page and it appears here.",
                          "fr": "Aucune analyse pour l'instant. Lancez-en une sur la page Analyse : elle apparaîtra ici."},
    "hist.finding": {"en": "{n} scans stored. The latest, {file}, had {attack} Attack rows of {total} ({pct} %).",
                     "fr": "{n} analyses enregistrées. La dernière, {file}, comptait {attack} lignes Attaque sur {total} "
                           "({pct} %)."},
    "hist.finding_one": {"en": "1 scan stored. The latest, {file}, had {attack} Attack rows of {total} ({pct} %).",
                         "fr": "1 analyse enregistrée. La dernière, {file}, comptait {attack} lignes Attaque sur {total} "
                               "({pct} %)."},
    "hist.empty.title": {"en": "No scans yet", "fr": "Aucune analyse pour l'instant"},
    "hist.empty.body": {"en": "Scan a file on the Scan page. Each scan is stored with its results and can be exported "
                              "here as CSV or PDF.",
                        "fr": "Analysez un fichier sur la page Analyse. Chaque analyse est enregistrée avec ses résultats "
                              "et peut être exportée ici en CSV ou en PDF."},
    "hist.trend": {"en": "Attack share per scan", "fr": "Part d'attaques par analyse"},
    "hist.trend_sub": {"en": "Oldest to newest. One point per stored scan.",
                       "fr": "De la plus ancienne à la plus récente. Un point par analyse enregistrée."},
    "hist.scan": {"en": "Scan {id}", "fr": "Analyse {id}"},
    "hist.all": {"en": "All scans", "fr": "Toutes les analyses"},
    "hist.all_sub": {"en": "Newest first. Click a row to see its summary.",
                     "fr": "Les plus récentes d'abord. Cliquez sur une ligne pour voir son résumé."},
    "hist.col.scan": {"en": "Scan", "fr": "Analyse"},
    "hist.trend_hover": {"en": "% Attack", "fr": "% Attaque"},
    # --- About ------------------------------------------------------------------------------------
    "about.title": {"en": "About", "fr": "À propos"},
    "about.intro": {"en": "SentinelAI labels network connection records Normal or Attack with a model trained on NSL-KDD. "
                          "A hackathon prototype.",
                    "fr": "SentinelAI classe des connexions réseau en Normal ou Attaque avec un modèle entraîné sur "
                          "NSL-KDD. Un prototype de hackathon."},
    "about.journey": {"en": "How a scan travels", "fr": "Le trajet d'une analyse"},
    "about.j1": {"en": "<b>You upload a CSV</b> on the Scan page. This console only talks to the API; it never loads the model.",
                 "fr": "<b>Vous envoyez un CSV</b> sur la page Analyse. Cette console ne parle qu'à l'API ; elle ne "
                       "charge jamais le modèle."},
    "about.j2": {"en": "<b>The API checks the file</b>: the 41 columns, their types, 10 MB and 50,000 rows at most.",
                 "fr": "<b>L'API vérifie le fichier</b> : les 41 colonnes, leurs types, 10 Mo et 50 000 lignes au maximum."},
    "about.j3": {"en": "<b>The hybrid detector</b> scores every row: the v1 XGBoost pipeline (Attack if the score reaches "
                       "the threshold), an Isolation Forest for unusual traffic, a family model and SHAP explanations.",
                 "fr": "<b>Le détecteur hybride</b> analyse chaque ligne : le pipeline XGBoost v1 (Attaque si le score "
                       "atteint le seuil), une Isolation Forest pour le trafic inhabituel, un modèle de familles et des "
                       "explications SHAP."},
    "about.j4": {"en": "<b>The API stores the scan</b> in SQLite: the summary and, per row, the status and the scores. "
                       "Your traffic features are not stored.",
                 "fr": "<b>L'API enregistre l'analyse</b> dans SQLite : le résumé et, pour chaque ligne, le statut et "
                       "les scores. Les données de votre trafic ne sont pas enregistrées."},
    "about.j5": {"en": "<b>You review and export</b> it on the Scan and History pages, as CSV or as a PDF report.",
                 "fr": "<b>Vous consultez et exportez</b> l'analyse sur les pages Analyse et Historique, en CSV ou en "
                       "rapport PDF."},
    "about.limits": {"en": "Limits", "fr": "Limites"},
    "about.l1": {"en": "NSL-KDD is a historical research dataset. Real networks today look different.",
                 "fr": "NSL-KDD est un jeu de données de recherche ancien. Les réseaux réels d'aujourd'hui sont différents."},
    "about.l2": {"en": "There is no live capture: only the CSV rows you upload are scored.",
                 "fr": "Il n'y a pas de capture en direct : seules les lignes du CSV envoyé sont analysées."},
    "about.l3": {"en": "The Detection score is the model's raw output, not a calibrated probability.",
                 "fr": "Le score de détection est la sortie brute du modèle, pas une probabilité calibrée."},
    "about.l4": {"en": "Suspicious rows are unusual, not confirmed attacks: they need a human review.",
                 "fr": "Les lignes suspectes sont inhabituelles, pas des attaques confirmées : un humain doit les vérifier."},
    "about.l5": {"en": "The threshold was chosen on validation data, before the final test.",
                 "fr": "Le seuil a été choisi sur les données de validation, avant le test final."},
    "about.l6": {"en": "The colour theme is shared by everyone using the same server (a Streamlit limit).",
                 "fr": "Le thème de couleurs est partagé par tous les utilisateurs du même serveur (une limite de Streamlit)."},
    "about.l7": {"en": "Fonts: Public Sans and JetBrains Mono, SIL Open Font License, served locally.",
                 "fr": "Polices : Public Sans et JetBrains Mono, licence SIL Open Font, servies en local."},
}


def current_lang() -> str:
    """The interface language from st.session_state; English outside a Streamlit run."""
    try:
        import streamlit as st

        lang = st.session_state.get("lang", DEFAULT_LANG)
    except Exception:  # no Streamlit session (plain Python, tests)
        lang = DEFAULT_LANG
    return lang if lang in LANGS else DEFAULT_LANG


def t(key: str, lang: str | None = None, **values: object) -> str:
    """Translated text for key in lang (default: the current language), with {placeholders} filled.

    An unknown key raises KeyError, so a missing translation fails loudly in tests instead of showing a key.
    """
    entry = STRINGS[key]
    text = entry.get(lang or current_lang()) or entry[DEFAULT_LANG]
    return text.format(**values) if values else text
