import { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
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

const VALID_TABS: AdminTab[] = ["overview", "users", "groups", "hub", "quiz"];

export default function Admin() {
  const { user } = useAuth();
  const [params, setParams] = useSearchParams();
  const urlTab = params.get("tab") as AdminTab | null;
  const initialTab: AdminTab = urlTab && VALID_TABS.includes(urlTab) ? urlTab : "overview";

  const [tab, setTab] = useState<AdminTab>(initialTab);
  const [manageGroupId, setManageGroupId] = useState<number | null>(() => {
    const raw = params.get("manage");
    const n = raw ? Number(raw) : NaN;
    return Number.isFinite(n) && n > 0 ? n : null;
  });
  const [dash, setDash] = useState<DashAdmin | null>(null);
  const [err, setErr] = useState("");

  useEffect(() => {
    if (urlTab && VALID_TABS.includes(urlTab) && urlTab !== tab) setTab(urlTab);
  }, [urlTab, tab]);

  useEffect(() => {
    const raw = params.get("manage");
    const n = raw ? Number(raw) : NaN;
    if (Number.isFinite(n) && n > 0) setManageGroupId(n);
  }, [params]);

  useEffect(() => {
    if (tab !== "overview") return;
    setErr("");
    loadDashboard().then((r) => r.data.role === "admin" && setDash(r.data)).catch((e) => setErr(errMsg(e)));
  }, [tab]);

  const handleTabChange = (next: AdminTab) => {
    setTab(next);
    setParams(next === "overview" ? {} : { tab: next }, { replace: true });
  };

  const handleManageGroup = (groupId: number) => {
    setManageGroupId(groupId);
    setTab("groups");
    setParams({ tab: "groups", manage: String(groupId) }, { replace: true });
  };

  const handleManagedGroupOpened = () => {
    setManageGroupId(null);
    setParams({ tab: "groups" }, { replace: true });
  };

  return (
    <div className="container page stack">
      <div className="page-head"><div><h1>Espace administrateur</h1><p className="muted mb-0">Tu peux intervenir partout : groupes, hubs, questionnaires.</p></div></div>
      <Tabs value={tab} onChange={handleTabChange} tabs={[
        { id: "overview", label: "Vue d'ensemble" }, { id: "users", label: "Utilisateurs" }, { id: "groups", label: "Groupes" },
        { id: "hub", label: "Hubs & documents" }, { id: "quiz", label: "Questionnaires" },
      ]} />
      {tab === "overview" && (err ? <Alert>{err}</Alert> : dash ? <AdminView d={dash} onManageGroup={handleManageGroup} /> : <Loading variant="stats" />)}
      {tab === "users" && user && <UsersTab meId={user.id} />}
      {tab === "groups" && <GroupsTab initialManageGroupId={manageGroupId} onManagedGroupOpened={handleManagedGroupOpened} />}
      {tab === "hub" && <HubTab />}
      {tab === "quiz" && <QuizTab />}
    </div>
  );
}
