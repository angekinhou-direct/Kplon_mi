import { useEffect, useState } from "react";
import { useAuth } from "@/context/AuthContext";
import { errMsg } from "@/api/format";
import { Alert, Loading, Tabs } from "@/components/Ui";
import { AdminView } from "../Dashboard/Dashboard";
import type { DashAdmin } from "../Dashboard/Dashboard.types";
import { loadDashboard } from "../Dashboard/Dashboard.utils";
import type { AdminTab } from "./Admin.types";
import GroupsTab from "./GroupsTab";
import HubTab from "./HubTab";
import QuizTab from "./QuizTab";
import UsersTab from "./UsersTab";
import "./Admin.css";

export default function Admin() {
  const { user } = useAuth();
  const [tab, setTab] = useState<AdminTab>("overview");
  const [dash, setDash] = useState<DashAdmin | null>(null);
  const [err, setErr] = useState("");

  useEffect(() => {
    if (tab !== "overview") return;
    setErr("");
    loadDashboard().then((r) => r.data.role === "admin" && setDash(r.data)).catch((e) => setErr(errMsg(e)));
  }, [tab]);

  return (
    <div className="container page stack">
      <div className="page-head"><div><h1>Espace administrateur</h1><p className="muted mb-0">Tu peux intervenir partout : groupes, hubs, questionnaires.</p></div></div>
      <Tabs value={tab} onChange={setTab} tabs={[
        { id: "overview", label: "📊 Vue d'ensemble" }, { id: "users", label: "👤 Utilisateurs" }, { id: "groups", label: "👥 Groupes" },
        { id: "hub", label: "📚 Hubs & documents" }, { id: "quiz", label: "📝 Questionnaires" },
      ]} />
      {tab === "overview" && (err ? <Alert>{err}</Alert> : dash ? <AdminView d={dash} /> : <Loading variant="stats" />)}
      {tab === "users" && user && <UsersTab meId={user.id} />}
      {tab === "groups" && <GroupsTab />}
      {tab === "hub" && <HubTab />}
      {tab === "quiz" && <QuizTab />}
    </div>
  );
}
