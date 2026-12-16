import React, { useEffect, useState } from 'react';
import Sidebar from './components/Sidebar';
import TopBar from './components/TopBar';
import BatchDetailModal from './components/BatchDetailModal';
import AuthPage from './pages/AuthPage';
import DashboardPage from './pages/DashboardPage';
import NewAnalysisPage from './pages/NewAnalysisPage';
import HistoryPage from './pages/HistoryPage';
import AnalyticsPage from './pages/AnalyticsPage';
import SettingsPage from './pages/SettingsPage';
import { api } from './api/client';

const TOKEN_KEY = 'printtrace_token';

export default function App() {
  const [authUser, setAuthUser] = useState(null);
  const [authError, setAuthError] = useState('');
  const [checkingAuth, setCheckingAuth] = useState(true);
  const [activeTab, setActiveTab] = useState('dashboard');
  const [dashboardData, setDashboardData] = useState(null);
  const [searchQuery, setSearchQuery] = useState('');
  const [operatorName, setOperatorName] = useState('Bhavadharani');
  const [isAnalyzing, setIsAnalyzing] = useState(false);
  const [selectedBatch, setSelectedBatch] = useState(null);

  const loadDashboard = async () => {
    try {
      const data = await api.getDashboard();
      setDashboardData(data);
    } catch (err) {
      console.error('Failed to load dashboard:', err);
    }
  };

  useEffect(() => {
    // Handle real Google / GitHub OAuth callback query params
    const urlParams = new URLSearchParams(window.location.search);
    const oauthToken = urlParams.get('auth_token');
    const oauthError = urlParams.get('auth_error');

    if (oauthToken) {
      localStorage.setItem(TOKEN_KEY, oauthToken);
      window.history.replaceState({}, document.title, window.location.pathname);
    } else if (oauthError) {
      setAuthError(oauthError);
      window.history.replaceState({}, document.title, window.location.pathname);
    }

    const savedToken =
      oauthToken || localStorage.getItem(TOKEN_KEY) || sessionStorage.getItem(TOKEN_KEY);

    if (!savedToken) {
      setCheckingAuth(false);
      return;
    }

    api
      .getMe(savedToken)
      .then((res) => {
        setAuthUser(res.user);
        if (res.user?.full_name) {
          setOperatorName(res.user.full_name);
        }
      })
      .catch(() => {
        localStorage.removeItem(TOKEN_KEY);
        sessionStorage.removeItem(TOKEN_KEY);
      })
      .finally(() => setCheckingAuth(false));
  }, []);

  useEffect(() => {
    if (!authUser) return;
    loadDashboard();
  }, [authUser]);

  const handleAuthenticated = ({ token, user }, rememberMe) => {
    if (rememberMe) {
      localStorage.setItem(TOKEN_KEY, token);
      sessionStorage.removeItem(TOKEN_KEY);
    } else {
      sessionStorage.setItem(TOKEN_KEY, token);
      localStorage.removeItem(TOKEN_KEY);
    }
    setAuthError('');
    setAuthUser(user);
    if (user?.full_name) setOperatorName(user.full_name);
    setActiveTab('dashboard');
  };

  const handleLogout = () => {
    localStorage.removeItem(TOKEN_KEY);
    sessionStorage.removeItem(TOKEN_KEY);
    setAuthUser(null);
    setSelectedBatch(null);
    setActiveTab('dashboard');
  };

  const handleAnalyzeFile = async (file) => {
    setIsAnalyzing(true);
    try {
      const latest = dashboardData?.latestInspection;
      const formData = new FormData();
      formData.append('image', file);
      formData.append('operator_name', operatorName);
      formData.append('ink_type', latest?.ink_type || 'Reactive Ink');
      formData.append('fabric_type', latest?.fabric_type || 'Cotton');
      formData.append('temperature_c', String(latest?.temperature_c ?? 160));
      formData.append('curing_time_sec', String(latest?.curing_time_sec ?? 60));
      formData.append('printing_pressure_bar', String(latest?.printing_pressure_bar ?? 2.5));

      await api.analyzeInspection(formData);
      await loadDashboard();
    } catch (err) {
      alert(err.message);
    } finally {
      setIsAnalyzing(false);
    }
  };

  const handleAnalyzeSample = async (sample) => {
    setIsAnalyzing(true);
    try {
      const formData = new FormData();
      formData.append('sampleImage', sample.id);
      formData.append('operator_name', operatorName);
      Object.entries(sample.preset || {}).forEach(([k, v]) => {
        formData.append(k, String(v));
      });

      await api.analyzeInspection(formData);
      await loadDashboard();
    } catch (err) {
      alert(err.message);
    } finally {
      setIsAnalyzing(false);
    }
  };

  const handleInspectBatchById = async (id) => {
    try {
      const res = await api.getBatchById(id);
      setSelectedBatch(res.batch);
    } catch (err) {
      alert(err.message);
    }
  };

  if (checkingAuth) {
    return (
      <div className="min-h-screen bg-[#ECEAF9] flex items-center justify-center text-sm font-medium text-slate-600">
        Loading PrintTrace AI...
      </div>
    );
  }

  if (!authUser) {
    return <AuthPage onAuthenticated={handleAuthenticated} initialError={authError} />;
  }

  return (
    <div className="min-h-screen flex bg-[#F3F4FA]">
      <Sidebar
        activeTab={activeTab}
        onSelectTab={setActiveTab}
        onResetDemo={handleLogout}
      />

      <div className="flex-1 flex flex-col min-w-0">
        <TopBar
          searchQuery={searchQuery}
          onSearchChange={setSearchQuery}
          onSearchSubmit={() => setActiveTab('history')}
          notifications={dashboardData?.notifications || []}
          operatorName={operatorName}
          avatarUrl={authUser?.avatar_url}
          onInspectNotification={handleInspectBatchById}
        />

        <main className="flex-1 p-5 md:p-6 max-w-[1440px] w-full mx-auto">
          {activeTab === 'dashboard' && (
            <DashboardPage
              dashboardData={dashboardData}
              isAnalyzing={isAnalyzing}
              onAnalyzeFile={handleAnalyzeFile}
              onAnalyzeSample={handleAnalyzeSample}
              onViewDetails={(insp) => handleInspectBatchById(insp.id)}
              onNavigate={setActiveTab}
            />
          )}

          {activeTab === 'new-analysis' && (
            <NewAnalysisPage
              operatorName={operatorName}
              onAnalysisComplete={() => loadDashboard()}
            />
          )}

          {activeTab === 'history' && (
            <HistoryPage
              globalSearch={searchQuery}
              onInspectBatch={handleInspectBatchById}
            />
          )}

          {activeTab === 'analytics' && <AnalyticsPage />}

          {activeTab === 'settings' && (
            <SettingsPage
              onSettingsSaved={(s) => {
                if (s?.operatorName) setOperatorName(s.operatorName);
              }}
            />
          )}
        </main>
      </div>

      {selectedBatch && (
        <BatchDetailModal
          batch={selectedBatch}
          onClose={() => setSelectedBatch(null)}
          onUpdated={() => {
            loadDashboard();
          }}
        />
      )}
    </div>
  );
}
