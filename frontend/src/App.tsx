import { Routes, Route } from "react-router-dom";
import { AppLayout } from "./components/layout/AppLayout";
import { Dashboard } from "./pages/Dashboard";
import { JDPage } from "./pages/JDPage";
import { ResumePage } from "./pages/ResumePage";
import { MatchPage } from "./pages/MatchPage";
import { HistoryPage } from "./pages/HistoryPage";
import { ComparisonPage } from "./pages/ComparisonPage";
import { SettingsPage } from "./pages/SettingsPage";

export default function App() {
  return (
    <Routes>
      <Route element={<AppLayout />}>
        <Route path="/" element={<Dashboard />} />
        <Route path="/jds" element={<JDPage />} />
        <Route path="/resumes" element={<ResumePage />} />
        <Route path="/match" element={<MatchPage />} />
        <Route path="/history" element={<HistoryPage />} />
        <Route path="/comparison" element={<ComparisonPage />} />
        <Route path="/settings" element={<SettingsPage />} />
      </Route>
    </Routes>
  );
}
