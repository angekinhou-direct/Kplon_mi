# Design — KPLON MI (refonte sobre)

**Intention** : un outil d'études, calme et lisible, qui ressemble à l'association et pas à un modèle de site. L'image de marque vient du logo : le vert, l'encre presque noire, la main tendue.

## Règles
- **Couleurs** : vert du logo `#2e7d32` (une seule couleur d'accent), fonds blanc cassé neutres, texte `#1b201c` (jamais de noir ou blanc purs). Trois thèmes seulement : clair, sombre, contraste élevé.
- **À plat** : aucun dégradé, halo, flou ni ombre décorative. Les bordures fines font la hiérarchie. Une seule ombre, pour les menus et fenêtres.
- **Formes** : angles de 4 à 8 px, partout pareil (`--radius*` dans `indice.css`).
- **Typographie** : Barlow Semi Condensed pour les titres (proche des lettres du logo), Public Sans pour le texte. Pas d'étiquettes en capitales espacées.
- **Pas d'emoji ni de pictogrammes décoratifs** : les actions sont écrites en toutes lettres.
- **Pas de chiffres inventés** : aucune statistique, note ou témoignage sans source réelle.
- **Mises en page** : texte aligné à gauche, listes et filets plutôt que grilles de cartes identiques ; l'image de l'accueil est celle du logo.
- **Mouvement** : transitions courtes (150 ms) en décélération douce, jamais de rebond. `prefers-reduced-motion` respecté.
- **Accessibilité** : contraste 4,5:1 minimum, zones tactiles 44 px, focus visible.

## Fichiers
- Couleurs, formes, thèmes : `src/styles/indice.css` (sections 1 et 2).
- Logos : `public/logo-mark.png`, `logo-wordmark(-dark).png`, `logo-lockup(-dark).png`, icônes PWA dans `public/icons/`.
- Contrôle automatique : `npx impeccable detect src` (aucune alerte).
