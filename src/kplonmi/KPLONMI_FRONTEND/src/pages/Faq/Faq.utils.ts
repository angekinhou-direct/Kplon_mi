import type { FaqItem } from "./Faq.types";

export const FAQ: FaqItem[] = [
  { q: "Qui peut devenir mentor ?", a: "Un étudiant qui a déjà validé sa première année dans la filière concernée. Les mentors ne sont pas encore vérifiés automatiquement : l'administrateur suit leur activité." },
  { q: "Combien y a-t-il de bacheliers par groupe ?", a: "Un groupe accueille jusqu'à 7 bacheliers autour d'un mentor. Un groupe plein n'apparaît plus dans la liste d'inscription." },
  { q: "Un mentor peut-il animer plusieurs groupes ?", a: "Par défaut, un seul groupe de mentorat par mentor. Les communautés (espaces ouverts par rôle) ne comptent pas dans cette limite." },
  { q: "Qui voit mon vrai nom ?", a: "Seulement toi et l'administrateur. Pour les autres, tu es ton nom d'utilisateur avec ta photo." },
  { q: "Les questionnaires sont-ils vraiment anonymes ?", a: "Oui, par construction : une réponse est enregistrée sans lien avec ton compte, et sans date précise. Le serveur note seulement que tu as répondu, pour éviter le double vote." },
  { q: "Pourquoi je ne vois pas les résultats de mon questionnaire ?", a: "Ils s'affichent à partir de 3 réponses, afin de protéger l'anonymat des répondants." },
  { q: "J'ai perdu ma connexion en écrivant un message.", a: "Le message reste en attente et part automatiquement dès que la connexion revient. Un voyant dans la conversation indique l'état du réseau." },
  { q: "J'ai oublié mon mot de passe.", a: "Sur la page de connexion, choisis « Mot de passe oublié » et donne tes deux phrases secrètes. Tu peux aussi y retrouver la question d'une phrase secrète." },
  { q: "Qui peut publier et télécharger dans les hubs ?", a: "Le hub public est ouvert à tous. Le hub d'un groupe est réservé à ses membres et à l'administrateur ; celui d'une communauté à tous ses membres. Les fichiers d'une conversation privée ne sont accessibles qu'aux deux personnes." },
  { q: "Que devient mon compte si je le supprime ?", a: "Il est anonymisé : tes données personnelles sont effacées, ton nom d'utilisateur est libéré, et tes anciens messages apparaissent sous « Utilisateur supprimé »." },
  { q: "Comment changer de thème ?", a: "Dans le menu de ton profil (en haut à droite), ou avec la touche T. Six thèmes sont disponibles, dont un à contraste élevé." },
];
