import React, { useState, useEffect } from 'react';
import { Activity, Radio, AlertTriangle } from 'lucide-react';
import Sidebar from './components/Sidebar';
import Header from './components/Header';
import DashboardPage from './pages/DashboardPage';
import ForecastingPage from './pages/ForecastingPage';
import AnomalyDetectionPage from './pages/AnomalyDetectionPage';
import AlertsPage from './pages/AlertsPage';
import AnalyticsPage from './pages/AnalyticsPage';
import DataManagementPage from './pages/DataManagementPage';
import ModelPerformancePage from './pages/ModelPerformancePage';
import SettingsPage from './pages/SettingsPage';

import api from './services/api';
import wsService from './services/websocket';

export default function App() {
  const [currentPage, setCurrentPage] = useState('dashboard');
  const [currentMode, setCurrentMode] = useState('HISTORICAL'); // 'HISTORICAL', 'REPLAY', 'SMART_METER'
  const [backendReady, setBackendReady] = useState(false);
  const [backendHealth, setBackendHealth] = useState(null);
  const [isInitializing, setIsInitializing] = useState(true);
  const [wsConnected, setWsConnected] = useState(false);
  const [wsState, setWsState] = useState({
    status: 'DISCONNECTED',
    isConnected: false,
    lastConnectedTime: null,
    lastMessageTime: null,
    lastError: null,
    retryCount: 0
  });
  const [tariffRate, setTariffRate] = useState(0.25);
  const [replayStatus, setReplayStatus] = useState(null);

  // Live state from WebSocket or polling
  const [liveReading, setLiveReading] = useState(null);
  const [liveSummary, setLiveSummary] = useState({
    current_power_kw: 10.58,
    today_energy_kwh: 10.58,
    predicted_24h_kwh: 0.0,
    total_anomalies: 233,
    energy_status: 'NORMAL',
    estimated_cost: (10.58 * 0.25).toFixed(2)
  });
  const [liveHistory, setLiveHistory] = useState([
    { time: 'Apr 01', power: 10.59 },
    { time: 'Apr 02', power: 10.67 },
    { time: 'Apr 03', power: 10.48 },
    { time: 'Apr 04', power: 10.60 },
    { time: 'Apr 05', power: 10.54 },
    { time: 'Apr 06', power: 10.66 },
    { time: 'Apr 07', power: 10.53 },
    { time: 'Apr 08', power: 7.20 },
  ]);

  const [forecastData, setForecastData] = useState(null);
  const [anomaliesData, setAnomaliesData] = useState(null);
  const [alertsData, setAlertsData] = useState([]);

  // Sequence Steps 1-9: Health -> DB -> Metadata -> Summary -> Historical -> Models -> WebSocket
  const initializeSystem = async () => {
    try {
      // STEP 1: Check backend health
      const healthRes = await api.getHealth();
      if (!healthRes.data || healthRes.data.database !== 'connected') {
        throw new Error('Backend database not connected');
      }

      setBackendReady(true);
      setBackendHealth(healthRes.data);
      console.log(`[PowerSense Init] Step 1-2: Backend healthy, Database connected (${healthRes.data.total_records} records)`);

      // STEP 3-7: Retrieve metadata, summary, historical data, and model results
      const [sumRes, fRes, aRes, alRes, sRes, repRes, lRes] = await Promise.allSettled([
        api.getDashboardSummary(),
        api.getForecast(),
        api.getAnomalies(),
        api.getAlerts(),
        api.getSettings(),
        api.getReplayStatus(),
        api.getLatestReading()
      ]);

      if (sumRes.status === 'fulfilled' && sumRes.value.data) {
        const s = sumRes.value.data;
        if (s.energy_metrics) {
          setLiveSummary({
            current_power_kw: s.energy_metrics.current_power_kw ?? 10.58,
            today_energy_kwh: s.energy_metrics.today_energy_kwh ?? 10.58,
            predicted_24h_kwh: 0.0,
            total_anomalies: s.anomalies?.total_anomalies ?? 233,
            critical_count: s.anomalies?.critical_count ?? 66,
            energy_status: s.energy_metrics.energy_status ?? 'NORMAL',
            estimated_cost: (s.energy_metrics.mean_daily_energy_kwh * (s.energy_metrics.tariff_rate || 0.25)).toFixed(2)
          });
          if (s.energy_metrics.tariff_rate) {
            setTariffRate(s.energy_metrics.tariff_rate);
          }
        }
      }

      if (fRes.status === 'fulfilled') setForecastData(fRes.value.data);
      if (aRes.status === 'fulfilled') setAnomaliesData(aRes.value.data);
      if (alRes.status === 'fulfilled') setAlertsData(alRes.value.data);
      if (sRes.status === 'fulfilled' && sRes.value.data?.tariff_rate) {
        setTariffRate(sRes.value.data.tariff_rate);
      }
      if (lRes.status === 'fulfilled' && lRes.value.data?.latest_reading) {
        const lr = lRes.value.data.latest_reading;
        setLiveReading({
          active_power: lr.energy_consumption_kwh,
          voltage: 230,
          current: lr.energy_consumption_kwh * 4.3,
          timestamp: lr.date
        });
      }
      if (repRes.status === 'fulfilled') {
        setReplayStatus(repRes.value.data);
        if (repRes.value.data?.is_running) {
          setCurrentMode('REPLAY');
        }
      }

      // STEP 8: Connect the WebSocket independently
      wsService.connect();

      setIsInitializing(false);
      return true;
    } catch (e) {
      console.warn('[PowerSense Init] Waiting for backend to become available:', e.message);
      setBackendReady(false);
      return false;
    }
  };

  useEffect(() => {
    let retryTimer = null;
    let isMounted = true;

    const runInitLoop = async () => {
      const success = await initializeSystem();
      if (!success && isMounted) {
        retryTimer = setTimeout(runInitLoop, 1500);
      }
    };

    // Begin automatic initialization immediately
    runInitLoop();

    // Heartbeat check every 15s to detect server restarts/reconnection
    const healthCheckInterval = setInterval(async () => {
      if (!isMounted) return;
      try {
        const res = await api.getHealth();
        if (res.data?.status === 'healthy') {
          if (!backendReady) {
            setBackendReady(true);
            setBackendHealth(res.data);
            initializeSystem();
          }
        }
      } catch (e) {
        setBackendReady(false);
      }
    }, 15000);

    // WebSocket status and message subscriptions
    const unsubStatus = wsService.subscribeStatus((connected, state) => {
      setWsConnected(connected);
      if (state) setWsState(state);
    });

    const unsubMessages = wsService.subscribe((payload) => {
      // STEP 9: Update live components when new readings arrive
      if (payload.type === 'LIVE_TICK') {
        if (payload.reading) {
          setLiveReading(payload.reading);
          const timeStr = payload.reading.timestamp
            ? new Date(payload.reading.timestamp).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' })
            : new Date().toLocaleTimeString();

          setLiveHistory((prev) => {
            const next = [...prev, { time: timeStr, power: payload.reading.active_power }];
            return next.slice(-40); // keep last 40 ticks
          });
        }

        if (payload.summary) {
          setLiveSummary(payload.summary);
        }

        if (payload.source === 'replay') {
          setCurrentMode('REPLAY');
        } else if (payload.source === 'smart_meter') {
          setCurrentMode('SMART_METER');
        }

        if (payload.forecast) {
          setForecastData((prev) => ({
            ...prev,
            ...payload.forecast,
            is_model_trained: true
          }));
        }

        if (payload.alert) {
          setAlertsData((prev) => [payload.alert, ...prev]);
        }
      }
    });

    return () => {
      isMounted = false;
      if (retryTimer) clearTimeout(retryTimer);
      clearInterval(healthCheckInterval);
      unsubStatus();
      unsubMessages();
      wsService.disconnect();
    };
  }, []);

  const handleAcknowledgeAlert = async (alertId) => {
    try {
      await api.acknowledgeAlert(alertId);
      setAlertsData((prev) =>
        prev.map((a) => (a.id === alertId ? { ...a, is_acknowledged: true } : a))
      );
    } catch (err) {
      console.error(err);
    }
  };

  const handleRefreshAlerts = () => {
    api.getAlerts().then((res) => setAlertsData(res.data)).catch(console.error);
  };

  const unacknowledgedAlertCount = (alertsData || []).filter((a) => !a.is_acknowledged).length;

  return (
    <div className="flex min-h-screen bg-[#070D18] text-slate-100 antialiased font-sans">
      {/* Sidebar Navigation */}
      <Sidebar
        currentPage={currentPage}
        setCurrentPage={setCurrentPage}
        wsConnected={wsConnected}
        wsState={wsState}
        mode={currentMode}
        alertCount={unacknowledgedAlertCount}
        backendReady={backendReady}
      />

      {/* Main Content Area */}
      <div className="flex-1 flex flex-col min-w-0 overflow-y-auto">
        <Header
          currentMode={currentMode}
          setCurrentMode={setCurrentMode}
          replayStatus={replayStatus}
          setReplayStatus={setReplayStatus}
          tariffRate={tariffRate}
        />

        <main className="p-6 max-w-7xl w-full mx-auto flex-1">
          {/* WAITING FOR BACKEND BANNER (Requirement 2 & 4) */}
          {!backendReady && (
            <div className="bg-amber-500/10 border border-amber-500/30 rounded-2xl p-4 mb-6 flex flex-col sm:flex-row sm:items-center justify-between gap-3 shadow-lg shadow-amber-500/5">
              <div className="flex items-center gap-3">
                <div className="p-2.5 bg-amber-500/20 text-amber-400 rounded-xl">
                  <Activity className="w-5 h-5 animate-spin" />
                </div>
                <div>
                  <h4 className="text-sm font-bold text-amber-300 tracking-wide flex items-center gap-2">
                    WAITING FOR BACKEND
                    <span className="w-2 h-2 rounded-full bg-amber-400 animate-ping" />
                  </h4>
                  <p className="text-xs text-slate-300 mt-0.5">
                    FastAPI backend service is initializing or unreachable on port 8000. Retrying connection automatically...
                  </p>
                </div>
              </div>
              <div className="flex items-center gap-2">
                <span className="text-[11px] font-mono text-amber-300 px-3 py-1 bg-amber-500/20 rounded-lg border border-amber-500/30">
                  Auto-Detecting
                </span>
              </div>
            </div>
          )}

          {currentPage === 'dashboard' && (
            <DashboardPage
              liveSummary={liveSummary}
              liveReading={liveReading}
              liveHistory={liveHistory}
              forecastData={forecastData}
              anomaliesData={anomaliesData}
              alertsData={alertsData}
              tariffRate={tariffRate}
              currentMode={currentMode}
              backendReady={backendReady}
              onAcknowledgeAlert={handleAcknowledgeAlert}
              onNavigate={(page) => setCurrentPage(page)}
            />
          )}

          {currentPage === 'forecasting' && (
            <ForecastingPage
              forecastData={forecastData}
              liveSummary={liveSummary}
              backendReady={backendReady}
            />
          )}

          {currentPage === 'anomalies' && (
            <AnomalyDetectionPage
              anomaliesData={anomaliesData}
              backendReady={backendReady}
              onAcknowledgeAlert={handleAcknowledgeAlert}
            />
          )}

          {currentPage === 'alerts' && (
            <AlertsPage
              alertsData={alertsData}
              backendReady={backendReady}
              onAcknowledgeAlert={handleAcknowledgeAlert}
              onRefreshAlerts={handleRefreshAlerts}
            />
          )}

          {currentPage === 'analytics' && (
            <AnalyticsPage
              tariffRate={tariffRate}
              backendReady={backendReady}
            />
          )}

          {currentPage === 'dataset' && (
            <DataManagementPage />
          )}

          {currentPage === 'models' && (
            <ModelPerformancePage />
          )}

          {currentPage === 'settings' && (
            <SettingsPage
              tariffRate={tariffRate}
              setTariffRate={setTariffRate}
            />
          )}
        </main>
      </div>
    </div>
  );
}
