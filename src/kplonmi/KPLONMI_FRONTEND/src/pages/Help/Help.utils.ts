import type { HelpSection } from "./Help.types";

export const HELP: HelpSection[] = [
  { id: "compte", icon: "👤", title: "Créer un compte", body: [
    "Choisis ton rôle : bachelier (tu rejoins un groupe) ou mentor (tu animes un groupe).",
    "À l'inscription, la liste des mentors et groupes disponibles s'affiche. Tu vois leur nom d'utilisateur, leur photo, leur filière et les membres déjà inscrits.",
    "Si aucun groupe n'est disponible, tu peux en créer un en lui donnant un nom.",
    "Garde bien tes deux phrases secrètes : elles servent à récupérer ton compte si tu oublies ton mot de passe (page « Mot de passe oublié »)." ] },
  { id: "profil", icon: "🕶️", title: "Profil et anonymat", body: [
    "Les autres membres ne voient que ton nom d'utilisateur, ta photo, ta filière et ton rôle.",
    "Ton nom, ton email et ton téléphone ne sont visibles que par toi et l'administrateur.",
    "Va dans Profil puis « Modifier » pour changer ta photo, ton nom d'utilisateur ou ton mot de passe." ] },
  { id: "conversations", icon: "💬", title: "Conversations et groupes", body: [
    "Tu écris uniquement dans les groupes dont tu fais partie. Chaque groupe a deux parties : la discussion et le hub (documents du groupe).",
    "Tout le monde peut écrire à l'administrateur. Pour parler à quelqu'un d'autre, cherche son nom d'utilisateur.",
    "Si ta connexion coupe, tes messages sont gardés et renvoyés automatiquement au retour du réseau.",
    "Quitter une conversation la ferme pour l'autre personne ; elle est supprimée quand les deux sont partis." ] },
  { id: "hub", icon: "📚", title: "Hubs et documents", body: [
    "Le hub public rassemble des ressources ouvertes à tous : tout le monde peut les voir et y publier.",
    "Le hub d'un groupe n'est visible et modifiable que par ses membres et l'administrateur. Une communauté suit la même règle pour tous ses membres.",
    "Chaque conversation a un onglet « Hub » (groupes) ou « Fichiers » (messages privés) qui rassemble les fichiers échangés.",
    "Les fichiers gardent leur nom d'origine : clique sur « Télécharger »." ] },
  { id: "questionnaires", icon: "📝", title: "Questionnaires anonymes", body: [
    "Personne ne peut savoir qui a donné quelle réponse : le serveur n'enregistre aucun lien entre toi et tes réponses.",
    "Les résultats ne s'affichent qu'à partir de 3 réponses, pour qu'on ne puisse pas deviner qui a répondu.",
    "Un mentor crée un questionnaire pour son groupe ; l'administrateur peut en créer pour un groupe ou pour tous." ] },
  { id: "securite", icon: "🔐", title: "Sécurité", body: [
    "Ta session se renouvelle automatiquement ; si elle expire pour de bon, tu es invité à te reconnecter.",
    "Sur un ordinateur partagé, décoche « Rester connecté » à la connexion.",
    "Dans ton profil, tu peux changer ton mot de passe, changer une phrase secrète ou revoir la question d'une phrase (en donnant ton mot de passe et cette phrase).",
    "Tu peux supprimer ton compte depuis ton profil : il est anonymisé (tes anciens messages restent, sous « Utilisateur supprimé »)." ] },
];
