# Pourquoi la politique « accès seul » : résumé du choix et des arbitrages

Note interne au groupe (ne fait pas partie du rendu). Mise à jour du 30 novembre : elle remplace la version 6 / 4 à
trois critères (accès, enfants, revenu). Chiffres tirés de `analysis.py` (Table F1, lignes [F] de
`output/results.txt`). Périmètre : site de Lausanne uniquement (consigne du professeur) ; Sion reste le site de
comparaison.

## 1. La politique retenue

- **Un seul critère : l'accès aux transports publics.**
- **Tarif réduit, 4 CHF/jour (inchangé)** pour les employés des communes mal desservies (Bottens, Corcelles-le-Jorat,
  Cugy, Froideville, Ropraz, Savigny, Servion, Vulliens) : 134 employés, 115 automobilistes.
- **Tarif standard pour tous les autres : 6 CHF en 2026, puis 8 CHF en 2027.** Les deux étapes sont annoncées dès le
  départ, pour laisser à chacun le temps de s'adapter.
- **Toute la recette supplémentaire** finance des **bons TL/CFF nominatifs** pour les 134 employés mal desservis,
  qu'ils conduisent ou non : environ 275 CHF par personne en 2026 et 520 CHF en 2027.

Règle en une phrase : *même prix pour tous ceux qui ont une alternative, aucune hausse pour ceux qui n'en ont pas, et
chaque franc supplémentaire aide ceux pour qui les TP sont le plus difficiles.*

## 2. Ce que les données nous ont appris

1. **Le prix marche.** Le doublement 2 → 4 CHF a réduit la part voiture de 13.0 points net de Sion (IC 95 % : 9.8 à
   16.2). Élasticité des jours voiture par employé : -0.47, dont 78 % via ceux qui arrêtent de conduire.
2. **Mais seulement là où il y a une alternative, quel que soit le revenu.** Variation de la part voiture 2024 → 2025 :
   accès Good -12.4 pts, Medium -10.4 pts, Poor -1.5 pt. Avec un bon accès, les bas revenus sont ceux qui ont le plus
   réagi (36.2 % → 20.8 %, soit -15.4 pts).
3. **Rendements décroissants** au-delà de 6 CHF, et **8 CHF est au bord de la plage observée** (un doublement).

## 3. Pourquoi on a abandonné les critères enfants et revenu

- **Enfants (2 ou plus).** Le saut entre 1 et 2 enfants est difficile à défendre (« ton premier enfant ne compte
  pas »), le résultat statistique est fragile, et le critère sert peu : sans lui, la baisse passe de -7.6 % à -7.9 %
  en 2026. Les parents des communes mal desservies restent protégés par le critère d'accès.
- **Revenu (tercile bas).** Un manager et un concierge qui partent tous les deux de Renens ont la même alternative
  (5 minutes de train). Les exempter supprimait l'incitation dans le groupe qui réagit le plus au prix.
- **Ciblage.** L'ancienne version exemptait 410 employés sur 800 (51 %) ; la nouvelle, 134 (17 %).

## 4. Les options comparées (Table F1 = Table 1 du mémo)

| Option | Tarif (CHF/jour) | Jours voiture / employé | Variation | Voitures / jour | Automobilistes qui paient plus | Hausse moyenne (CHF/an) | Charge mal desservis | Recette en plus (CHF/an) |
|---|---|---|---|---|---|---|---|---|
| A. Statu quo 2025 | 4 | 1.51 | | 242 | 0 | | 0.80 % | |
| B. Uniforme | 6 | 1.34 | -11.3 % | 215 | 351 | 294 | 1.18 % | 74'000 |
| C. Uniforme | 8 | 1.24 | -18.0 % | 199 | 351 | 587 | 1.55 % | 143'000 |
| D. Ancienne version 2026 (3 critères) | 6 / 4 | 1.40 | -7.6 % | 224 | 143 | 255 | 0.80 % | 16'000 |
| E. Ancienne version 2027 (3 critères) | 8 / 4 | 1.33 | -11.9 % | 213 | 143 | 503 | 0.80 % | 29'000 |
| **F. Recommandé 2026** | **6 / 4** | **1.36** | **-10.2 %** | **218** | **236** | **272** | **0.80 %** | **37'000** |
| **G. Recommandé 2027** | **8 / 4** | **1.27** | **-16.1 %** | **203** | **236** | **543** | **0.80 %** | **70'000** |

Charge : dépense annuelle de parking en % du revenu brut observé, moyenne sur les automobilistes restants du groupe.

## 5. Pourquoi pas les autres options

- **Uniforme 6 CHF (B) :** effet proche en 2026, mais les 115 automobilistes sans alternative paient plus (charge
  0.80 % → 1.18 %) sans presque changer de mode.
- **Uniforme 8 CHF (C) :** la plus efficace (-18 %), mais la charge des mal desservis monte à 1.55 % et 204
  automobilistes perdent plus de 500 CHF par an.
- **Ancienne version à 3 critères (D, E) :** moins efficace (-8 % puis -12 %), recette deux fois plus faible, et des
  critères difficiles à défendre (voir point 3).

## 6. Les arbitrages assumés

- **Les bas revenus et les familles bien desservis qui gardent la voiture paient plus.** Charge des automobilistes du
  tercile bas : 0.97 % (2025) → 1.22 % (2026) → 1.44 % (2027). On l'accepte : ils ont une alternative réaliste et
  paient le même prix que leurs collègues pour la même place.
- **Le repère de 1 % du revenu** n'est pas dans la consigne ; c'est un repère du groupe. Avec la nouvelle politique,
  33 % des automobilistes restants le dépassent en 2026.
- **Effet de seuil** à la limite de la liste des communes mal desservies (par exemple Corcelles-le-Jorat, score 50.6,
  et Romanel, 50.9). Atténué par une révision annuelle et un réexamen sur la base du temps de trajet TP documenté.
- **Les bons ne dépendent pas du choix de mode**, pour ne pas récompenser ceux qui auraient changé de toute façon.
  Leur effet n'est pas dans les projections.

## 7. Suivi

1. **Jours voiture par employé** (badges du parking), suivi mensuel. Attendu : 1.36 en 2026. Si déjà ≤ 1.27 à la
   revue d'octobre 2026, l'étape 2 peut être reportée.
2. **Part voiture des employés bien desservis** (enquête annuelle, Sion en comparaison). Attendu : 23.6 % en 2026
   (28.9 % en 2025). Au-dessus de 26 % : renforcer les alternatives avec l'étape 2.
3. **Charge des mal desservis et des bas revenus** (paie et parking). Attendu : 0.80 % et 1.22 %. Au-dessus : revoir la
   liste des communes ou les bons.

Le responsable mobilité compte aussi les voitures garées dans les rues voisines, pour détecter un report.

## 8. Limites

- Un seul changement de tarif, sur un an, avec Sion comme contrefactuel.
- Petites cellules pour les élasticités par groupe (41 employés mal desservis avec 2 enfants ou plus).
- Selon la méthode, la baisse va de -10 % à -12 % en 2026 et de -16 % à -20 % en 2027 : nos chiffres sont prudents.
- Rien sur le bien-être, le coût des TP ou le CO2 (non observés), donc rien n'est affirmé à ce sujet.
