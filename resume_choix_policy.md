# Pourquoi la politique 6 / 4 puis 8 / 4 : résumé du choix et des arbitrages

Note interne au groupe (ne fait pas partie du rendu). Chiffres tirés de `analysis.py` (Table F1, lignes [F] de
`output/results.txt`) et de `comparaison_tarifs.ipynb`. Périmètre : site de Lausanne uniquement (consigne du
professeur) ; Sion reste le site de comparaison.

## 1. La politique retenue

- **Tarif réduit, 4 CHF/jour (inchangé)** pour :
  (a) les communes mal desservies (Bottens, Corcelles-le-Jorat, Cugy, Froideville, Ropraz, Savigny, Servion, Vulliens) ;
  (b) les parents de 2 enfants ou plus de moins de 16 ans hors communes bien desservies ;
  (c) le tercile de revenu le plus bas (revenu / fte < 80'800 CHF).
- **Tarif standard, 6 CHF/jour en 2026**, porté à **8 CHF en 2027 seulement si** les jours voiture par employé
  restent au-dessus de 1.33 à la revue des 12 mois.
- **Toute la recette supplémentaire** finance une contribution de 100 CHF par abonnement TP ou vélo.

Règle en une phrase : *ceux qui peuvent changer de mode paient plus, et chaque franc supplémentaire finance leur
alternative.*

## 2. Ce que les données nous ont appris (et qui a guidé le choix)

1. **Le prix marche.** Le doublement 2 → 4 CHF a réduit la part voiture de 13.0 points net de Sion (IC 95 % : 9.8
   à 16.2). Élasticité des jours voiture par employé : -0.47, dont 78 % via ceux qui arrêtent de conduire.
2. **Mais seulement pour ceux qui ont une alternative.** Effet d'un doublement (B3, col. d) : -17.2 pts avec bon
   accès TP, -16.2 avec accès moyen, mais **-6.9 avec mauvais accès** et **-9.0 pour les parents de 2 enfants ou
   plus**. Les mal desservis ne partent presque pas : à 8 CHF, 113 sur 115 conduisent encore. Pour eux, une hausse
   est une **charge sur le revenu sans effet sur la circulation**.
3. **Rendements décroissants.** Automobilistes en moins par franc ajouté : environ 28 (4 → 5), 21 (5 → 6), 15
   (6 → 8), 11 (8 → 10).
4. **La fiabilité baisse au-delà de 6 CHF.** Écart entre les méthodes de prévision sur la part voiture : 3.0 pts à
   6 CHF, 5.5 à 8 CHF, 7.8 à 10 CHF. 8 CHF est au bord de la plage observée (un doublement) ; 10 CHF est une
   extrapolation.
5. **La charge est ce qui distingue le plus les options.** Avec un tarif uniforme, le tercile bas passe de 0.97 %
   du revenu brut (2025) à 1.43 % à 6 CHF et 1.89 % à 8 CHF ; à 8 CHF, 69 % des automobilistes restants dépassent
   1 % de leur revenu.

## 3. Nos critères et leur ordre

1. **Objectif :** réduire les jours voiture par employé (la demande de places).
2. **Contrainte :** aucun employé sans alternative réaliste, et aucun employé à bas revenu, ne paie plus qu'en 2025.
3. **La recette n'est pas un objectif :** elle sert à financer les alternatives.
4. Fiabilité de la prévision, faisabilité administrative (données RH existantes) et acceptabilité par la commission
   du personnel.

## 4. Les options comparées (Table F1, Lausanne, projection depuis 2025)

| Option | Tarif (CHF/jour) | Jours voiture / employé | Variation | Automobilistes qui paient plus | Perdent > 500 CHF/an | Charge mal desservis | Charge bas revenu | Recette en plus (CHF/an) |
|---|---|---|---|---|---|---|---|---|
| A. Statu quo | 4 | 1.51 | 0 % | 0 | 0 | 0.80 % | 0.97 % | 0 |
| B. Uniforme | 5 | 1.42 | -6.5 % | 351 | 0 | 0.99 % | 1.20 % | 37'565 |
| C. Uniforme | 6 | 1.34 | -11.3 % | 351 | 0 | 1.18 % | 1.44 % | 73'698 |
| D. Uniforme | 8 | 1.24 | -18.0 % | 351 | 204 | 1.55 % | 1.91 % | 142'873 |
| E. Protection « sans alternative » seule | 8 / 4 | 1.28 | -15.5 % | 190 | 64 | 0.80 % | 1.29 % | 37'950 |
| **F. Recommandé 2026** | **6 / 4** | **1.40** | **-7.6 %** | **143** | **0** | **0.80 %** | **0.97 %** | **15'790** |
| G. Étape 2, 2027 si besoin | 8 / 4 | 1.33 | -11.9 % | 143 | 52 | 0.80 % | 0.97 % | 29'069 |

Charge : dépense annuelle de parking en % du revenu brut observé, moyenne sur les automobilistes restants du groupe.

## 5. Pourquoi pas les autres options

- **Uniforme 6 CHF (C) :** plus efficace en 2026 (-11 % contre -8 %), mais les 351 automobilistes paient plus, y
  compris les mal desservis qui ne peuvent pas changer de mode (charge 1.18 %) et les bas revenus (1.44 %). Cela
  viole notre contrainte.
- **Uniforme 8 CHF (D) :** la plus efficace (-18 %), mais 204 automobilistes perdent plus de 500 CHF par an, la
  prévision est la moins fiable et la charge du tercile bas monte à 1.91 %. Difficile à faire accepter.
- **Protection des seuls « sans alternative » (E, 8 / 4) :** très efficace (-15.5 %), mais la charge des bas revenus
  monte à 1.29 %, et 64 personnes perdent plus de 500 CHF. Elle ne respecte que la moitié de la contrainte.
- **5 CHF :** effet faible et pénalise quand même tout le monde. **10 CHF :** hors de la plage crédible.
- Seules les options avec un tarif réduit à 4 CHF **qui inclut les bas revenus** gardent les groupes protégés à leur
  charge de 2025. Parmi elles, 6 / 4 puis 8 / 4 est le meilleur compromis.

## 6. Pourquoi en deux étapes (6 puis 8)

- **6 CHF d'abord** : la prévision la plus fiable, une hausse modérée (+255 CHF/an en moyenne pour ceux qui paient
  plus) et personne ne perd plus de 500 CHF.
- **8 CHF seulement si nécessaire** : avec l'étape 2, la réduction atteint -11.9 %, autant qu'un uniforme à 6 CHF,
  tout en gardant les groupes protégés à 4 CHF. Mais 8 CHF est hors de la plage observée, d'où une étape
  **conditionnelle**, déclenchée par une règle publiée à l'avance (jours voiture par employé > 1.33 après 12 mois).
  On évite ainsi l'impression d'un programme caché de hausses, et on décide avec les données de 2026.

## 7. Les arbitrages assumés

- **Moins d'efficacité contre l'équité.** Les bas revenus sont ceux qui réagissent le plus au prix : les garder à
  4 CHF coûte une partie de la réduction. On l'accepte contre la garantie qu'aucun bas revenu ne paie plus, et on
  cible sur eux la contribution aux abonnements.
- **Moins de recette.** 16'000 CHF en 2026 (29'000 avec l'étape 2) contre 74'000 pour un uniforme à 6 CHF. Cohérent
  avec le principe que la recette n'est pas un objectif.
- **Effets de seuil.** Quelqu'un juste au-dessus de 80'800 CHF par fte, ou juste hors de la liste des communes mal
  desservies, paie le plein tarif. Atténué par une révision annuelle et une demande de réexamen sur la base du temps
  de trajet TP documenté.
- **Ciblage plus large que prévu.** 410 des 800 employés (51 %) ont droit au tarif réduit, dont 208 des 351
  automobilistes. Le critère de revenu ajoute à lui seul 196 employés (47 automobilistes).

## 8. Qui paie, qui est protégé

- Les 143 automobilistes au tarif standard habitent des communes bien desservies (92) ou moyennement desservies (51)
  et appartiennent tous aux terciles moyen ou haut. Revenu brut moyen : environ 115'000 CHF, contre 92'000 CHF pour
  ceux au tarif réduit. Environ 25 d'entre eux devraient arrêter de conduire en 2026.
- Les automobilistes mal desservis et à bas revenu restent à leur charge de 2025 (0.80 % et 0.97 %).

## 9. Ce qui rend la politique faisable

- **Administration :** les trois critères reposent sur des données que les RH ont déjà (commune, allocations
  familiales, salaire / fte). Aucune déclaration n'est nécessaire, et seule la catégorie de tarif est transmise au
  système de parking.
- **Politique :** annonce conjointe par le responsable mobilité et la commission du personnel, qui codécide des
  règles d'abonnement et participe à la revue des 12 mois.

## 10. Suivi (et déclencheurs)

1. **Jours voiture par employé** (badges du parking), suivi mensuel. Valeur attendue : 1.40. Si > 1.33 après 12 mois :
   8 CHF en 2027.
2. **Part voiture des employés bien desservis** (enquête annuelle, Sion en comparaison). Valeur attendue : environ
   25 % (29 % en 2025). Si > 27 % : renforcer les alternatives avant ou avec l'étape 2.
3. **Charge des mal desservis et des bas revenus** (paie et parking). Si elle dépasse le niveau de 2025 : revoir la
   liste ou les seuils.

Le responsable mobilité compte aussi les voitures garées dans les rues voisines, pour détecter un report.

## 11. Limites à garder en tête

- Un seul changement de tarif, sur un an, avec Sion comme contrefactuel.
- Petites cellules pour les élasticités par groupe (41 employés mal desservis avec 2 enfants ou plus).
- Selon la méthode, l'étape 1 réduit les jours voiture de 7 % à 9 % (12 % à 14 % avec l'étape 2) ; un uniforme à
  6 CHF, de 11 % à 17 %. Nos chiffres sont donc plutôt prudents.
- Rien sur le bien-être, le coût des TP ou le CO2 (non observés), donc rien n'est affirmé à ce sujet.
