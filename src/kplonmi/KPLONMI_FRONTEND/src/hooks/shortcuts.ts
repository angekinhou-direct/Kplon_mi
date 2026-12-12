/** Liste unique des raccourcis (affichée dans la fenêtre « ? » et la page Aide). */
export const SHORTCUTS = [
  {
    group: "Navigation (touche g, puis…)",
    items: [
      { keys: ["g", "h"], label: "Accueil" },
      { keys: ["g", "c"], label: "Conversations" },
      { keys: ["g", "p"], label: "Hub public" },
      { keys: ["g", "q"], label: "Questionnaires" },
      { keys: ["g", "n"], label: "Nouveau questionnaire" },
      { keys: ["g", "d"], label: "Tableau de bord" },
      { keys: ["g", "u"], label: "Mon profil" },
      { keys: ["g", "a"], label: "Espace admin" },
      { keys: ["g", "i"], label: "Aide" },
      { keys: ["g", "f"], label: "FAQ" },
    ],
  },
  {
    group: "Partout",
    items: [
      { keys: ["?"], label: "Afficher / masquer les raccourcis" },
      { keys: ["t"], label: "Changer de thème" },
      { keys: ["/"], label: "Aller à la recherche de la page" },
      { keys: ["Échap"], label: "Fermer une fenêtre" },
    ],
  },
  {
    group: "Conversations",
    items: [
      { keys: ["Entrée"], label: "Envoyer le message" },
      { keys: ["Maj + Entrée"], label: "Saut de ligne" },
      { keys: ["Alt + ↑"], label: "Conversation précédente" },
      { keys: ["Alt + ↓"], label: "Conversation suivante" },
      { keys: ["Alt + M"], label: "Aller au champ de message" },
      { keys: ["Alt + H"], label: "Basculer discussion / hub du groupe" },
    ],
  },
  {
    group: "Connexion",
    items: [{ keys: ["Ctrl + Maj + A"], label: "Afficher le champ administrateur" }],
  },
] as const;
