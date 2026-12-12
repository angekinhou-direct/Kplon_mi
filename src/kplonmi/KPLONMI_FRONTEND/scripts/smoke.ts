// Prérequis : backend lancé avec une base VIDE, variables ADMIN_KEY (clé admin du .env) et EXPIRED (token expiré de "eleve1").
// Test de bout en bout de la couche réseau du front contre l'API réelle (npx tsx scripts/smoke.ts)
const mem = () => { const m = new Map<string, string>(); return { getItem: (k: string) => m.get(k) ?? null, setItem: (k: string, v: string) => void m.set(k, v), removeItem: (k: string) => void m.delete(k) }; };
(globalThis as any).localStorage = mem(); (globalThis as any).sessionStorage = mem();
(globalThis as any).window = { setInterval, clearInterval, setTimeout, clearTimeout, addEventListener() {}, removeEventListener() {}, dispatchEvent() { return true; }, location: { protocol: "http:", host: "x" } };
(globalThis as any).document = { addEventListener() {}, removeEventListener() {}, visibilityState: "visible", title: "" };
const realFetch = globalThis.fetch;
globalThis.fetch = (async (u: any, i: any) => u === "/config.json"
  ? new Response(JSON.stringify({ projectName: "Test", apiUrl: "http://127.0.0.1", apiPort: 8099 }), { headers: { "content-type": "application/json" } })
  : realFetch(u, i)) as any;

const ok = (c: boolean, m: string) => { console.log(c ? "  ✅" : "  ❌", m); if (!c) process.exitCode = 1; };
const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms));

const { loadConfig, apiBase, wsBase } = await import("../src/config/config");
const { setToken, getToken, core, tokenExpiry, clearSession } = await import("../src/api/session");
const { fetchPost, ApiError } = await import("../src/api/http");
const S = await import("../src/pages/Signup/Signup.utils");
const L = await import("../src/pages/Login/Login.utils");
const P = await import("../src/pages/Profile/Profile.utils");
const C = await import("../src/pages/Conversations/Conversations.utils");
const Q = await import("../src/pages/QuestionnaireCreate/QuestionnaireCreate.utils");
const QA = await import("../src/pages/Questionnaires/Questionnaires.utils");
const { Realtime } = await import("../src/realtime/socket");
const { displayName, parseDate } = await import("../src/api/format");
const D = await import("../src/pages/Dashboard/Dashboard.utils");
const A = await import("../src/pages/Admin/Admin.utils");

await loadConfig();
console.log("Config / URL"); ok(apiBase() === "http://127.0.0.1:8099/api", `apiBase = ${apiBase()}`); ok(wsBase() === "ws://127.0.0.1:8099/api", `wsBase = ${wsBase()}`);
ok(parseDate("2026-11-07T10:00:00")!.toISOString() === "2026-11-07T10:00:00.000Z", "date sans fuseau lue comme UTC");

const acc = (u: string) => ({ ...S.EMPTY_ACCOUNT, username: u, nom: "N", prenom: "P", email: `${u}@x.com`, telephone: `01${Math.floor(Math.random() * 1e8)}`, filiere: "Info", password: "Passw0rd!", password2: "Passw0rd!" });
const sec = { secret: "a", secretQuestion: "", secret2: "b", secretQuestion2: "" };

console.log("Statut / inscription");
const st = await S.getApiStatus(); ok(st.data.admin_exists === false, "aucun admin au départ");
const ad = await S.createAccount("admin", acc("root"), sec, null, null, process.env.ADMIN_KEY);
ok(ad.success && !!ad.token, "admin créé");
const m = await S.createAccount("mentor", acc("mentor1"), sec, { kind: "new", name: "Groupe INFO" }, null);
ok(m.success, "mentor créé avec son groupe");
const opts = (await S.getSignupOptions()).data;
ok(opts.mentors.length === 1 && opts.mentors[0].groups[0].rest === 7, "liste des mentors disponibles (7 places)");
ok(!JSON.stringify(opts).includes("@x.com") && !JSON.stringify(opts).includes("secret"), "aucune donnée privée dans les options d'inscription");
const gid = opts.mentors[0].groups[0].id, mid = opts.mentors[0].mentor_id;
const e1 = await S.createAccount("mentoré", acc("eleve1"), sec, { kind: "group", groupId: gid, mentorId: mid }, null);
ok(e1.success, "bachelier inscrit dans le groupe du mentor");
const e0 = await S.createAccount("mentoré", acc("eleve0"), sec, { kind: "new", name: "x" }, null);
ok(!e0.success && e0.code === "GroupsAvailable", "création de groupe refusée s'il en existe un (GroupsAvailable)");

console.log("Connexion / refresh");
const login = async (u: string, admin?: string) => L.login({ username: u, identifier: `${u}@x.com`, password: "Passw0rd!", adminPassword: admin });
const bad = await L.login({ username: "eleve1", identifier: "eleve1@x.com", password: "mauvais" }); ok(!bad.success, "mauvais mot de passe refusé");
const adm = await login("root", process.env.ADMIN_KEY); ok(adm.success, "login admin (avec mot de passe admin)");
const noadm = await login("root"); ok(!noadm.success && L.needsAdminPassword(noadm.message), "login admin sans clé : message détecté par le front");
const tokMentor = (await login("mentor1")).token!, tokAdmin = adm.token!, tokE1 = (await login("eleve1")).token!;
ok(tokenExpiry(tokE1)! - Date.now() / 1000 <= 3600 && tokenExpiry(tokE1)! - Date.now() / 1000 > 3500, "durée du token = 1 h (et non 60 h)");

setToken(process.env.EXPIRED!); // token EXPIRÉ de eleve1
const me = await core.post("user/me");
ok(me.data.username === "eleve1" && getToken() !== process.env.EXPIRED, "token expiré rechargé automatiquement par callApi");

console.log("Profil");
const up = await P.updateProfile({ filiere: "Réseaux", username: "eleve_un" }); ok(up.success && !!up.token, "username modifié -> nouveau token");
const { setToken: st2 } = await import("../src/api/session"); st2(up.token!);
ok((await core.post("user/me")).data.username === "eleve_un", "session toujours valide après le changement");
const dup = await P.updateProfile({ username: "mentor1" }); ok(!dup.success, "username déjà pris refusé");
const pw = await P.changePassword("Passw0rd!", "NouveauMdp1"); ok(pw.success, "mot de passe changé");
const priv = (await core.post("user/get", { user_id: mid })).data; ok(!("nom" in priv) && !("email" in priv), "profil d'un autre : ni nom, ni email (anonymat)");

console.log("Groupes / recherche");
const mine = (await C.listGroups()).data; ok(mine.length === 1 && mine[0].id === gid, "group/mine");
const det = (await C.groupDetail(gid)).data; ok(det.mentor?.username === "mentor1" && det.members.length === 1, "détail du groupe (mentor + membres)");
const se = (await C.searchUsers("ment")).data; ok(se.some((u) => u.username === "mentor1"), "recherche partielle d'utilisateurs");
const conv = (await C.openConversation(mid)).data; ok(!!conv.id, "conversation privée créée");

console.log("WebSocket");
const events: any[] = [], statuses: string[] = [];
const rt = new Realtime("group", (e) => events.push(e), (s) => statuses.push(s)); rt.start();
for (let i = 0; i < 40 && !rt.isOpen; i++) await sleep(100);
ok(rt.isOpen, "WebSocket du bachelier connectée (ticket)");
// le mentor écrit via une socket brute
const ticketM = (await fetchPost<any>("/core/ws_ticket", {}, { headers: { Authorization: `Bearer ${tokMentor}` } })).data.ticket;
const wsM = new WebSocket(`${wsBase()}/ws/group?ticket=${ticketM}`); await new Promise((r) => (wsM.onopen = r));
const mentorId = mid; wsM.send(JSON.stringify({ type: "message", group_id: gid, sender_id: mentorId, content: "Bienvenue !", client_id: "m1" })); await sleep(600);
ok(events.some((e) => e.type === "message" && e.data.content === "Bienvenue !"), "le bachelier reçoit le message du mentor en direct");
rt.send({ type: "message", group_id: gid, sender_id: me.data.id, content: "Merci !", client_id: "c1" }); await sleep(600);
ok(events.some((e) => e.type === "ack" && e.client_id === "c1"), "accusé de réception avec client_id");
const msgs = await C.fetchMessages({ kind: "group", id: gid }); ok(msgs.some((x) => x.content === "Merci !"), "historique des messages relu");
const after = await C.fetchMessages({ kind: "group", id: gid }, msgs[0].id); ok(after.length === msgs.length - 1, "rattrapage after_id");
rt.stop(); wsM.close();

console.log("Fichiers / hub");
const f = new File(["bonjour"], "mon cours.txt", { type: "text/plain" });
await C.uploadGroupHub(gid, [f]); const hub = (await C.listGroupHub(gid)).data;
ok(hub.length === 1 && displayName(hub[0].path) === "mon_cours.txt", `hub de groupe, nom conservé : ${displayName(hub[0]?.path)}`);
const blob = await core.blob("download", { name: hub[0].path, for_: "group_hub", download: false }); ok((await blob.text()) === "bonjour", "téléchargement protégé (blob)");
await C.sendFiles({ kind: "group", id: gid }, [f], [mid]); await sleep(300);
ok((await C.fetchMessages({ kind: "group", id: gid })).some((x) => x.is_file), "fichier envoyé dans la discussion");

console.log("Hub public / droits");
const PH = await import("../src/pages/PublicHub/PublicHub.utils");
const pubUp = await PH.uploadPublicDocs([f]); ok(pubUp.success, "un bachelier publie dans le hub public (ouvert à tous)");
ok((await PH.listPublicDocs()).data.length === 1, "hub public lisible");
let other = false; try { await core.post("hub/list", { group_id: 9999, source: "group" }); } catch (e) { other = true; } ok(other, "hub d'un groupe étranger refusé");
const files = await C.listFileMessages({ kind: "group", id: gid }); ok(files.length === 1 && files[0].is_file, "onglet Fichiers : messages-fichiers du groupe");
let badCreate = false; try { await core.post("hub/create", { path: "../x", source: "public" }); } catch (e) { badCreate = e instanceof ApiError && e.status === 422; } ok(badCreate, "hub/create refuse un chemin invalide");

console.log("Secrets");
const AS = await import("../src/api/accountSecrets");
const idn = { username: "eleve_un", identifier: "eleve1@x.com" };
ok((await AS.getSecretQuestion(idn, 1, "NouveauMdp1", "a")).success, "question secrète retrouvée (mot de passe + phrase)");
ok(!(await AS.getSecretQuestion(idn, 1, "NouveauMdp1", "faux")).success, "mauvaise phrase : question refusée");
ok((await AS.changeSecret(idn, 1, "NouveauMdp1", "b", "nouvelle")).success, "phrase secrète changée (mot de passe + l'autre phrase)");
ok((await AS.resetPassword(idn, "nouvelle", "b", "EncoreUnMdp1")).success, "mot de passe oublié : réinitialisé avec les 2 phrases");

console.log("Questionnaires");
clearSession(); setToken(tokMentor);
const qn = await Q.createQuestionnaire("Satisfaction", Q.monthlyTemplate(), String(gid), Q.currentPeriod()); ok(qn.success, "questionnaire créé par le mentor pour son groupe");
const pub = await Q.createQuestionnaire("Public", Q.monthlyTemplate(), "public", "").catch((e) => e); ok(pub instanceof ApiError && pub.status === 403, "mentor : questionnaire public refusé");
const dm = (await D.loadDashboard()).data as any; ok(dm.role === "mentor" && dm.groups[0].members.length === 2, "dashboard mentor");
setToken(me.data && up.token!); // bachelier (ancien mot de passe pour login mais token encore valide)
const av = (await QA.listAvailable()).data; ok(av.length === 1 && av[0].can_answer && !av[0].has_responded, "questionnaire à remplir visible");
const full = (await QA.getQuestion(av[0].id)).data;
const sub = await QA.submitResponse(av[0].id, full.content!.items, { q1: 4, q2: 5, q3: "Chaque semaine" }); ok(sub.success, "réponse anonyme envoyée");
ok((await QA.listAvailable()).data[0].has_responded, "has_responded = true");

console.log("Admin");
clearSession(); setToken(tokAdmin);
const ds = (await D.loadDashboard()).data as any; ok(ds.role === "admin" && ds.stats.users["mentoré"] === 1 && ds.stats.users.mentor === 1, "dashboard admin (stats)");
const users = (await A.listUsers()).data; ok(users.length === 3 && users.every((u) => "email" in u), "admin : liste complète avec identités");
const g2 = (await A.createGroup("Communauté mentors", "mentors", null)).data; ok(!!g2.id, "admin crée une communauté");
const stats2 = (await C.listGroups()).data; ok(stats2.length === 2, "admin voit tous les groupes");
await A.addMentor(gid, mid, true).catch(() => {});
const hubAll = (await A.listAllHub()).data.find((d) => d.source === "group")!;
const adminBlob = await core.blob("download", { name: hubAll.path, for_: "group_hub", download: false }); ok((await adminBlob.text()) === "bonjour", "admin télécharge le hub d'un groupe");
const all = (await A.listAllQuestions()).data; ok(all.length === 1 && all[0].n_responses === 1, "admin : questionnaires + nombre de réponses");
await A.deleteQuestion(all[0].id); ok((await A.listAllQuestions()).data.length === 0, "admin supprime le questionnaire d'un mentor");
const del = users.find((u) => u.username === "eleve_un")!; await A.deleteUser(del.id); ok(!(await A.listUsers()).data.some((u) => u.username === "eleve_un"), "admin supprime un utilisateur");
await A.deleteGroup(g2.id); ok((await C.listGroups()).data.length === 1, "admin supprime un groupe");
console.log(process.exitCode ? "\nÉCHECS" : "\nTOUT PASSE ✅"); process.exit(process.exitCode ?? 0);
