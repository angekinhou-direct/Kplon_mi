import { Route, Routes } from "react-router-dom";
import Layout from "@/components/Layout";
import { UnreadProvider } from "@/context/UnreadContext";
import ProtectedRoute from "@/components/ProtectedRoute";
import Home from "@/pages/Home/Home";
import Login from "@/pages/Login/Login";
import Signup from "@/pages/Signup/Signup";
import Reset from "@/pages/Reset/Reset";
import AdminSetup from "@/pages/AdminSetup/AdminSetup";
import Profile from "@/pages/Profile/Profile";
import PublicHub from "@/pages/PublicHub/PublicHub";
import Conversations from "@/pages/Conversations/Conversations";
import QuestionnaireCreate from "@/pages/QuestionnaireCreate/QuestionnaireCreate";
import Questionnaires from "@/pages/Questionnaires/Questionnaires";
import Dashboard from "@/pages/Dashboard/Dashboard";
import Admin from "@/pages/Admin/Admin";
import Help from "@/pages/Help/Help";
import Faq from "@/pages/Faq/Faq";
import About from "@/pages/About/About";
import NotFound from "@/pages/NotFound/NotFound";

export default function App() {
  return (
    <Routes>
      <Route element={<UnreadProvider><Layout /></UnreadProvider>}>
        <Route path="/" element={<Home />} />
        <Route path="/login" element={<Login />} />
        <Route path="/signup" element={<Signup />} />
        <Route path="/reset" element={<Reset />} />
        <Route path="/admin/setup" element={<AdminSetup />} />
        <Route path="/help" element={<Help />} />
        <Route path="/faq" element={<Faq />} />
        <Route path="/about" element={<About />} />

        <Route path="/profile" element={<ProtectedRoute><Profile /></ProtectedRoute>} />
        <Route path="/profile/:id" element={<ProtectedRoute><Profile /></ProtectedRoute>} />
        <Route path="/public" element={<ProtectedRoute><PublicHub /></ProtectedRoute>} />
        <Route path="/conversations" element={<ProtectedRoute><Conversations /></ProtectedRoute>} />
        <Route path="/questionnaires" element={<ProtectedRoute><Questionnaires /></ProtectedRoute>} />
        <Route path="/questionnaires/new" element={<ProtectedRoute roles={["admin", "mentor"]}><QuestionnaireCreate /></ProtectedRoute>} />
        <Route path="/dashboard" element={<ProtectedRoute><Dashboard /></ProtectedRoute>} />
        <Route path="/admin" element={<ProtectedRoute roles={["admin"]}><Admin /></ProtectedRoute>} />
        <Route path="*" element={<NotFound />} />
      </Route>
    </Routes>
  );
}
