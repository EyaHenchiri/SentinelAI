# Notes jury (Person 1, IA/ML)

Tous les chiffres viennent de `models/*.json` et `models/v2/*.json`. Les tableaux complets sont
dans `docs/v2_results.md`, généré par `python -m ml.report`. Les travaux v2 ont été
**développés après avoir observé les résultats test de v1** : nous le disons nous-mêmes.

---

## 1. LOAO et LOFO : mesurer la généralisation sans toucher au test

**Problème.** La validation est saturée (F1 0.999) parce qu'elle vient de la même distribution que
l'entraînement. Elle ne dit rien sur les attaques jamais vues, alors que KDDTest+ contient 17 types
absents de l'entraînement (F1 tombe à 0.791).

**Fonctionnement.**
- **LOAO** (Leave-One-Attack-Type-Out) : pour chacun des 22 types d'attaque de KDDTrain+, on
  réentraîne la recette v1 *sans* ce type, puis on mesure combien de ses lignes sont encore détectées.
- **LOFO** (Leave-One-Family-Out) : on retire une famille entière (DoS, Probe, R2L, U2R).
- Le seuil est figé à 0.4. La FPR est mesurée sur les normaux de validation. L'IC est le
  Clopper-Pearson exact à 95 %.

**Pourquoi ce choix.** C'est le seul moyen honnête de simuler des « attaques nouvelles » sans utiliser
KDDTest+. Ça nous donne aussi un terrain légitime pour juger le détecteur d'anomalies.

**Résultats réels.**
- **LOAO :** un type déjà vu est détecté à ~1.0. Une fois retiré de l'entraînement :
  back 0.000, smurf 0.000, warezclient 0.000, guess_passwd 0.019, neptune 0.715.
  Par famille (poolé) : DoS 0.665, Probe 0.923, R2L **0.037**, U2R 0.519 (n = 52 seulement).
- **LOFO :** DoS 0.484, Probe 0.390, R2L **0.018**, U2R 0.173. La FPR reste ≤ 0.1 % dans tous les plis.
- **Conclusion :** le classifieur supervisé reconnaît surtout ce qu'il a déjà vu. C'est exactement
  ce qu'on observe sur KDDTest+.

**Limites.**
- Pour LOAO, les autres types de la même famille restent dans l'entraînement : on mesure
  « une variante nouvelle d'une famille connue », pas une famille inconnue.
- Les types rares (spy n = 2, perl n = 3, phf n = 4) ont des IC énormes. On ne conclut rien sur eux.

**Question difficile.** *« Pourquoi pas une validation croisée classique ? »*
→ Une validation croisée classique mélange les mêmes types d'attaques dans tous les plis. Elle
mesure donc la mémorisation, pas la généralisation. LOAO/LOFO retirent volontairement un type ou
une famille pour imiter le scénario réel d'une attaque nouvelle, sans jamais regarder le test.

---

## 2. SHAP : expliquer chaque décision du modèle

**Problème.** Un analyste SOC ne peut pas agir sur un simple « Attack 0.99 ». Il doit savoir *quelles
caractéristiques* ont poussé le modèle.

**Fonctionnement.**
- On utilise TreeSHAP sur le XGBoost v1 figé, calculé par l'implémentation intégrée de XGBoost
  (`pred_contribs`).
- Les colonnes one-hot sont re-sommées vers les 41 features d'origine, ce qui est exact grâce à
  l'additivité de SHAP.
- Pour chaque ligne, on donne le top 5 avec la direction (vers Attack / vers Normal) et une phrase
  en langage sécurité.
- L'importance globale est calculée sur 2 000 lignes de validation.

**Pourquoi ce choix.** Pour les arbres, TreeSHAP est **exact** (pas une approximation). Il est aussi
rapide : **14.9 ms par ligne, 1 378 lignes/s en lot**.

**Résultats réels.**
- **Vérification :** base + somme des contributions = score servi, à 1e-6 près. Nous avons testé le
  paquet `shap` 0.46 : il donnait jusqu'à 1e-3 d'écart avec le score servi. Nous avons donc choisi
  l'implémentation d'XGBoost, et le test d'additivité tourne dans `pytest`.
- **Top global :** src_bytes, service, dst_host_srv_count, count, dst_bytes.

**Limites.**
- Les valeurs sont en **log-odds**, pas en probabilités.
- SHAP explique **le modèle, pas la cause réelle** de l'attaque.
- Les phrases restent prudentes (« souvent observé dans… »).

**Question difficile.** *« SHAP prouve-t-il que c'est une attaque SYN flood ? »*
→ Non. SHAP dit que le modèle s'est appuyé sur `serror_rate` élevé, qui est *typique* d'un SYN flood.
C'est une aide à l'investigation, pas une preuve. L'analyste confirme avec les logs.

---

## 3. Isolation Forest : moteur hybride pour les attaques inconnues

**Problème.** LOAO/LOFO montrent que le classifieur rate les attaques qu'il n'a jamais vues.

**Fonctionnement.**
- Une Isolation Forest est entraînée **uniquement sur le trafic normal** du split d'entraînement.
- Règle d'alerte : alerte si XGBoost ≥ 0.4 **OU** si le score de nouveauté dépasse un seuil.
- Le seuil est choisi sur une moitié A des normaux de validation, avec un budget de FPR totale de
  **1 %**, le même que v1. La FPR est mesurée sur une moitié B jamais utilisée pour choisir.
- Le protocole et la règle de décision ont été écrits et commités **avant** l'expérience
  (`docs/v2_test_protocol.md`, commit `3bb2f9c`).

**Pourquoi ce choix.** Une détection d'anomalie n'a pas besoin d'exemples d'attaques. C'est le
complément naturel d'un modèle supervisé. L'Isolation Forest est simple, rapide (0.7 s
d'entraînement) et facile à expliquer.

**Résultats réels.**

*Dans KDDTrain+, budget officiel 1 % :*
- Gain macro **LOAO +11.2 points**, **LOFO +19.9 points**. FPR moitié B **0.99 %**.
  La règle pré-enregistrée est respectée, donc l'intégration est recommandée.
- Gains par type : guess_passwd 0.019 → 0.962, neptune 0.715 → 0.999, land 0.167 → 1.000.
- Restent à ~0 : back, smurf, warezclient.

*KDDTest+, une seule exécution :*

| | Recall | F1 | FPR | Types inconnus |
|---|---|---|---|---|
| XGB seul | 0.668 | 0.791 | 2.81 % | 0.415 |
| Hybride | **0.724** | **0.829** | **3.05 %** | **0.600** |

- L'Isolation Forest seule fait moins bien (F1 0.724).

*KDDTest-21 :* F1 0.706 → 0.763, FPR 12.6 % → 13.7 %.

**Limites.**
- Le R2L reste très faible (0.064 → 0.070). Ces attaques ressemblent au trafic normal sur ces
  41 features.
- La FPR de validation (≤ 1 %) ne se transfère pas au test (3.05 %), comme pour v1.
- 0.5 % et 2 % sont une analyse de sensibilité, jamais déployée.

**Question difficile.** *« Vous avez développé l'hybride après avoir vu le test de v1 : n'est-ce pas
du sur-apprentissage sur le test ? »*
→ Nous l'assumons et l'étiquetons. Mais aucun choix n'utilise KDDTest+ :
- les seuils viennent de la validation ;
- la décision vient de LOAO/LOFO avec une règle commitée avant l'expérience ;
- le test v2 a été exécuté une seule fois, et le script refuse une seconde exécution.
v1 reste figé et sert de référence.

---

## 4. Statut « Activité inconnue suspecte » (produit)

**Problème.** Forcer chaque connexion en Normal/Attack cache l'incertitude. Une connexion inhabituelle
que le classifieur juge normale mérite un regard humain, pas une étiquette inventée.

**Fonctionnement.** Il y a trois statuts :

| Statut | Condition |
|---|---|
| **Detected Attack** | XGBoost ≥ 0.4 |
| **Suspicious Unknown Activity – Requires Manual Review** | XGBoost dit Normal, mais l'Isolation Forest signale une anomalie |
| **Normal Activity** | sinon |

Pour chaque ligne, on donne aussi :
- la source de détection (xgboost / isolation_forest / both) ;
- la famille, **seulement** pour une attaque détectée et seulement si le modèle multiclasse ne dit pas
  « normal » ;
- une action défensive générale ;
- l'explication SHAP.

**Résultats réels (KDDTest+).**
- 739 connexions sont « suspectes », dont **96.9 % sont réellement des attaques**.
- 8 849 sont « détectées », dont 96.9 % sont des attaques.
- Le statut Normal contient encore 27.3 % d'attaques. C'est la limite principale.

**Limites.** Une anomalie n'est pas forcément une attaque, ni forcément un type nouveau. On ne lui
attribue jamais de famille. Les actions recommandées sont des conseils généraux, pas une
remédiation automatique.

**Question difficile.** *« Pourquoi ne pas dire directement Attack ? »*
→ Parce que l'Isolation Forest mesure « inhabituel », pas « malveillant ». Sur le test, 96.9 % des
suspects étaient des attaques, mais en production un changement légitime (nouveau service) déclencherait
aussi ce statut. La revue humaine est la réponse professionnelle.

---

## 5. Classification multiclasse (identification de famille)

**Fonctionnement.** Il s'agit d'un XGBoost 5 classes (normal, DoS, Probe, R2L, U2R) avec des poids
racine-carrée par famille, calculés sur le split d'entraînement. Il sert **seulement à identifier la
famille** d'une attaque déjà détectée par v1, jamais à décider Attack/Normal.

**Résultats réels.**
- **Validation :** R2L précision/rappel 0.985/0.985 ; U2R précision 0.714 (n = 10).
- **KDDTest+ :** DoS 0.964/0.845, Probe 0.845/0.625, R2L 0.992/**0.089**, U2R 0.625/**0.050**,
  macro-F1 0.535.
- Selon McNemar, il **n'améliore pas** la détection binaire (p = 1.000).

**Limites.** Le rappel d'identification (multiclasse) n'est pas le rappel de détection binaire par
famille. Sur le test, R2L et U2R sont rarement identifiés.

**Question difficile.** *« Votre modèle multiclasse est-il meilleur ? »*
→ Pour la détection, non : la différence n'est pas significative. Son intérêt est de dire à l'analyste
*quel type* d'attaque investiguer, avec des métriques par famille affichées honnêtement.
