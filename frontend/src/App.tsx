import { Routes, Route } from "react-router-dom";
import Layout from "./components/Layout";
import HomePage from "./pages/HomePage";
import ChatPage from "./pages/ChatPage";
import RegistryPage from "./pages/RegistryPage";
import SystemDetailPage from "./pages/SystemDetailPage";
import ComplaintPage from "./pages/ComplaintPage";
import AdminPage from "./pages/AdminPage";
import AboutPage from "./pages/AboutPage";
import FRIAWizardPage from "./pages/FRIAWizardPage";
import { ToastProvider } from "./components/Toast";

function NotFound() {
  return (
    <div className="min-h-screen flex items-center justify-center">
      <div className="text-center">
        <h1 className="text-4xl font-bold text-primary mb-4">404</h1>
        <p className="text-gray-600 mb-6">Sivua ei löydy.</p>
        <a
          href="/"
          className="inline-block px-6 py-3 bg-primary text-white rounded-lg font-medium hover:bg-primary-light transition-colors"
        >
          Takaisin etusivulle
        </a>
      </div>
    </div>
  );
}

export default function App() {
  return (
    <ToastProvider>
      <Routes>
        <Route element={<Layout />}>
          <Route path="/" element={<HomePage />} />
          <Route path="/chat" element={<ChatPage />} />
          <Route path="/chat/:municipalityId" element={<ChatPage />} />
          <Route path="/registry" element={<RegistryPage />} />
          <Route path="/registry/:municipalityId" element={<RegistryPage />} />
          <Route
            path="/registry/:municipalityId/system/:systemId"
            element={<SystemDetailPage />}
          />
          <Route path="/complaint" element={<ComplaintPage />} />
          <Route path="/complaint/:referenceCode" element={<ComplaintPage />} />
          <Route path="/admin" element={<AdminPage />} />
          <Route path="/admin/fria-wizard" element={<FRIAWizardPage />} />
          <Route path="/admin/fria-wizard/:systemId" element={<FRIAWizardPage />} />
          <Route path="/about" element={<AboutPage />} />
          <Route path="*" element={<NotFound />} />
        </Route>
      </Routes>
    </ToastProvider>
  );
}
