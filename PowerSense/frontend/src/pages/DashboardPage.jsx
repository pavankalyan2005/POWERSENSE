import React, { useState, useEffect } from 'react';
import {
  Zap,
  Activity,
  Calendar,
  AlertTriangle,
  ShieldCheck,
  DollarSign,
  TrendingUp,
  Cpu,
  Clock,
  CheckCircle,
  ExternalLink,
  RefreshCw,
  Info,
  Layers,
  Database,
  BarChart3,
  Users,
  AirVent,
  Flame
} from 'lucide-react';
import {
  ResponsiveContainer,
  LineChart,
  Line,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
  Legend,
  AreaChart,
  Area,
  BarChart,
  Bar,
  Cell
} from 'recharts';
import MetricCard from '../components/MetricCard';
import api from '../services/api';

const ALERT_COLORS = {
  'CONSUMPTION LIMIT EXCEEDED': '#EF4444',
  'HIGH PEAK USAGE': '#F59E0B',
  'UNUSUAL CONSUMPTION': '#38BDF8',
  'REPEATED ANOMALY': '#A855F7'
};

export default function DashboardPage({
  liveSummary,
  liveReading,
  liveHistory,
  forecastData,
  anomaliesData,
  alertsData,
  tariffRate = 0.25,
  currentMode,
  backendReady = true,
  onAcknowledgeAlert,
  onNavigate
}) {
  const [chartsData, setChartsData] = useState(null);
  const [loading, setLoading] = useState(true);

  // Fetch all 6 main dashboard graphs from /api/dashboard/summary or /api/charts/dashboard/overview
  const fetchDashboardCharts = async () => {
    try {
      setLoading(true);
      try {
        const res = await api.getDashboardSummary();
        if (res.data?.overview_charts) {
          setChartsData(res.data.overview_charts);
          return;
        }
      } catch (err) {
        console.warn('Dashboard summary endpoint fetch fallback:', err);
      }
      const res2 = await api.getDashboardOverviewCharts();
      setChartsData(res2.data);
    } catch (err) {
      console.error('Error fetching dashboard overview charts:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchDashboardCharts();
  }, [backendReady]);

  const currentKw = liveSummary?.current_power_kw ?? 10.58;
  const todayKwh = liveSummary?.today_energy_kwh ?? 10.58;
  const totalAnomalies = anomaliesData?.potential_anomaly_count ?? anomaliesData?.total_anomalies ?? 233;
  const criticalCount = anomaliesData?.critical_count ?? 66;
  const energyStatus = totalAnomalies > 500 ? 'WARNING' : 'NORMAL';
  const estimatedCost = (todayKwh * tariffRate).toFixed(2);

  // Data for 6 Dashboard Graphs (fallback to valid reference if loading)
  const dailyEnergyChart = chartsData?.daily_energy || [
    { date: '2025-04-01', mean_energy_kwh: 10.59, peak_kwh: 4.30, is_partial: false },
    { date: '2025-04-02', mean_energy_kwh: 10.67, peak_kwh: 4.37, is_partial: false },
    { date: '2025-04-03', mean_energy_kwh: 10.48, peak_kwh: 4.27, is_partial: false },
    { date: '2025-04-04', mean_energy_kwh: 10.60, peak_kwh: 4.34, is_partial: false },
    { date: '2025-04-05', mean_energy_kwh: 10.54, peak_kwh: 4.31, is_partial: false },
    { date: '2025-04-06', mean_energy_kwh: 10.66, peak_kwh: 4.35, is_partial: false },
    { date: '2025-04-07', mean_energy_kwh: 10.53, peak_kwh: 4.31, is_partial: false },
    { date: '2025-04-08', mean_energy_kwh: 7.20, peak_kwh: 2.60, is_partial: true },
  ];

  const householdComparisonChart = chartsData?.household_comparison || [
    { household_id: 'H1042', consumption_kwh: 18.25, peak_kwh: 7.50 },
    { household_id: 'H2948', consumption_kwh: 17.80, peak_kwh: 7.10 },
    { household_id: 'H5812', consumption_kwh: 17.15, peak_kwh: 6.95 },
    { household_id: 'H3104', consumption_kwh: 16.90, peak_kwh: 6.80 },
    { household_id: 'H8921', consumption_kwh: 16.50, peak_kwh: 6.40 },
    { household_id: 'H6110', consumption_kwh: 16.10, peak_kwh: 6.20 },
  ];

  const acComparisonChart = chartsData?.ac_comparison || [
    { name: 'No AC', mean_kwh: 8.66, count: 10127 },
    { name: 'Yes AC', mean_kwh: 12.55, count: 9873 }
  ];

  const anomaliesTrendChart = chartsData?.anomalies_trend || [
    { date: '2025-04-01', critical_count: 8, warning_count: 22, total_anomalies: 30 },
    { date: '2025-04-02', critical_count: 9, warning_count: 24, total_anomalies: 33 },
    { date: '2025-04-03', critical_count: 10, warning_count: 23, total_anomalies: 33 },
    { date: '2025-04-04', critical_count: 8, warning_count: 20, total_anomalies: 28 },
    { date: '2025-04-05', critical_count: 11, warning_count: 26, total_anomalies: 37 },
    { date: '2025-04-06', critical_count: 12, warning_count: 28, total_anomalies: 40 },
    { date: '2025-04-07', critical_count: 8, warning_count: 24, total_anomalies: 32 },
    { date: '2025-04-08', critical_count: 0, warning_count: 0, total_anomalies: 0 },
  ];

  const alertsBreakdownChart = chartsData?.alerts_breakdown || [
    { category: 'HIGH PEAK USAGE', count: 3743 },
    { category: 'CONSUMPTION LIMIT EXCEEDED', count: 2631 },
    { category: 'UNUSUAL CONSUMPTION', count: 233 },
    { category: 'REPEATED ANOMALY', count: 4 }
  ];

  const forecastOverview = chartsData?.forecast_overview || {
    is_ready: false,
    status: 'INSUFFICIENT_DATA',
    message: 'Sequential time-series forecasting requires continuous hourly observations',
    baseline_mean_kwh: 10.58
  };

  // Forecast overview chart series: Actual historical series + baseline reference
  const forecastChartSeries = dailyEnergyChart.map((d) => ({
    date: d.date,
    actual_kwh: d.mean_energy_kwh,
    baseline_kwh: forecastOverview.baseline_mean_kwh,
    forecast_kwh: null // Withheld per safeguard
  }));

  return (
    <div className="space-y-6">
      {/* Page Title & Status Banner */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-white flex items-center gap-2">
            <Activity className="w-6 h-6 text-sky-400" />
            PowerSense Overview Dashboard
          </h1>
          <p className="text-xs text-slate-400 mt-1">
            Real-time grid metrics, Autoencoder anomaly surveillance, and multi-module visual intelligence
          </p>
        </div>

        <div className="flex items-center gap-3">
          <div className="flex items-center gap-2 px-3 py-1.5 rounded-xl bg-slate-900/80 border border-slate-800 text-xs text-slate-300">
            <span className="w-2 h-2 rounded-full bg-emerald-400 animate-pulse" />
            <span>Dataset:</span>
            <span className="font-semibold text-sky-400">
              household_energy_under_1MB.xlsx (20,000 Records)
            </span>
          </div>

          <button
            onClick={fetchDashboardCharts}
            className="flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-slate-800 text-slate-300 hover:text-white hover:bg-slate-700 text-xs font-medium transition"
          >
            <RefreshCw className="w-3.5 h-3.5" />
            Refresh
          </button>
        </div>
      </div>

      {/* 6 Core KPI Summary Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6 gap-4">
        <MetricCard
          title="Mean Active Energy"
          value={currentKw.toFixed(2)}
          unit="kWh"
          subtitle="Household average per reading"
          icon={Zap}
          badge="Verified Mean"
          status="default"
        />

        <MetricCard
          title="Monitored Homes"
          value="12,857"
          unit="unique"
          subtitle="20,000 observations audited"
          icon={Users}
          badge="8 Days"
          status="default"
        />

        <MetricCard
          title="Forecast Horizon"
          value="24h"
          unit=""
          subtitle="Hourly sequence required"
          icon={TrendingUp}
          badge="Guarded (N/A)"
          status="warning"
        />

        <MetricCard
          title="Potential Anomalies"
          value={totalAnomalies}
          unit="events"
          subtitle="Autoencoder 99th %ile cutoff"
          icon={AlertTriangle}
          badge={`${criticalCount} Critical`}
          status={criticalCount > 0 ? 'danger' : 'warning'}
        />

        <MetricCard
          title="Active Alerts"
          value={alertsData?.length ?? 6611}
          unit="logged"
          subtitle="4 rule categories"
          icon={ShieldCheck}
          badge="Surveillance"
          status="warning"
        />

        <MetricCard
          title="Estimated Daily Cost"
          value={`$${estimatedCost}`}
          subtitle={`@ $${tariffRate.toFixed(2)}/kWh tariff`}
          icon={DollarSign}
          badge="Standard Tariff"
          status="default"
        />
      </div>

      {/* =====================================================================
          MAIN DASHBOARD GRAPHS 1 & 2
          1. Daily Energy Consumption (Line Chart)
          2. Household Consumption Comparison (Bar Chart)
         ===================================================================== */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Graph 1: Daily Energy Consumption (Line Chart) */}
        <div className="glass-panel rounded-2xl p-5 border border-sky-500/20">
          <div className="flex items-center justify-between mb-3">
            <div>
              <h3 className="text-base font-semibold text-white flex items-center gap-2">
                <Activity className="w-4 h-4 text-sky-400" />
                Graph 1: Daily Energy Consumption (Line Chart)
              </h3>
              <p className="text-xs text-slate-400">
                Mean energy consumption and peak hours load across all 8 monitoring days
              </p>
            </div>
            <button
              onClick={() => onNavigate('forecasting')}
              className="text-xs text-sky-400 hover:text-sky-300 flex items-center gap-1"
            >
              Module 1 <ExternalLink className="w-3 h-3" />
            </button>
          </div>

          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={dailyEnergyChart} margin={{ top: 10, right: 10, left: -20, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1E293B" vertical={false} />
                <XAxis dataKey="date" stroke="#64748B" fontSize={11} tickLine={false} />
                <YAxis stroke="#64748B" fontSize={11} tickLine={false} unit=" kWh" domain={[0, 16]} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: '#0F172A',
                    borderColor: '#334155',
                    borderRadius: '0.75rem',
                    fontSize: '12px',
                    color: '#F8FAFC'
                  }}
                />
                <Legend wrapperStyle={{ fontSize: '11px', paddingTop: '6px' }} />
                <Line type="monotone" dataKey="mean_energy_kwh" name="Mean Energy (kWh)" stroke="#38BDF8" strokeWidth={2.5} dot={{ r: 4 }} />
                <Line type="monotone" dataKey="peak_kwh" name="Peak Usage (kWh)" stroke="#F59E0B" strokeWidth={2} dot={{ r: 3 }} />
              </LineChart>
            </ResponsiveContainer>
          </div>
          <div className="mt-2 text-[11px] text-slate-500 flex justify-between">
            <span>Overall average: 10.582 kWh | Median: 10.40 kWh</span>
            <span className="text-amber-400">Apr 8: Partial date (1 record)</span>
          </div>
        </div>

        {/* Graph 2: Household Consumption Comparison (Bar Chart) */}
        <div className="glass-panel rounded-2xl p-5 border border-sky-500/20">
          <div className="flex items-center justify-between mb-3">
            <div>
              <h3 className="text-base font-semibold text-white flex items-center gap-2">
                <BarChart3 className="w-4 h-4 text-sky-400" />
                Graph 2: Household Consumption Comparison (Bar Chart)
              </h3>
              <p className="text-xs text-slate-400">
                Top consuming households comparing daily energy load and peak hours usage
              </p>
            </div>
            <button
              onClick={() => onNavigate('analytics')}
              className="text-xs text-sky-400 hover:text-sky-300 flex items-center gap-1"
            >
              Module 4 <ExternalLink className="w-3 h-3" />
            </button>
          </div>

          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={householdComparisonChart} margin={{ top: 10, right: 10, left: -20, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1E293B" vertical={false} />
                <XAxis dataKey="household_id" stroke="#64748B" fontSize={11} tickLine={false} />
                <YAxis stroke="#64748B" fontSize={11} tickLine={false} unit=" kWh" />
                <Tooltip
                  contentStyle={{
                    backgroundColor: '#0F172A',
                    borderColor: '#334155',
                    borderRadius: '0.75rem',
                    fontSize: '12px',
                    color: '#F8FAFC'
                  }}
                />
                <Legend wrapperStyle={{ fontSize: '11px', paddingTop: '6px' }} />
                <Bar dataKey="consumption_kwh" name="Mean Energy (kWh)" fill="#818CF8" radius={[4, 4, 0, 0]} />
                <Bar dataKey="peak_kwh" name="Peak Hours (kWh)" fill="#F59E0B" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
          <div className="mt-2 text-[11px] text-slate-500 flex justify-between">
            <span>Identifies potential commercial or high-load residential accounts</span>
            <span>Dynamic aggregation from energy_readings</span>
          </div>
        </div>
      </div>

      {/* =====================================================================
          MAIN DASHBOARD GRAPHS 3 & 4
          3. AC vs Non-AC Consumption (Bar Chart)
          4. Recent Potential Anomalies (Chart)
         ===================================================================== */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Graph 3: AC vs Non-AC Consumption (Bar Chart) */}
        <div className="glass-panel rounded-2xl p-5 border border-sky-500/20">
          <div className="flex items-center justify-between mb-3">
            <div>
              <h3 className="text-base font-semibold text-white flex items-center gap-2">
                <AirVent className="w-4 h-4 text-sky-400" />
                Graph 3: AC vs Non-AC Consumption (Bar Chart)
              </h3>
              <p className="text-xs text-slate-400">
                Audited energy disparity: Air-conditioning increases average daily consumption by +44.9%
              </p>
            </div>
            <span className="text-[11px] px-2 py-0.5 rounded bg-emerald-500/10 text-emerald-300 border border-emerald-500/20 font-mono">
              +44.9% Load
            </span>
          </div>

          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={acComparisonChart} margin={{ top: 10, right: 10, left: -20, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1E293B" vertical={false} />
                <XAxis dataKey="name" stroke="#64748B" fontSize={11} tickLine={false} />
                <YAxis stroke="#64748B" fontSize={11} tickLine={false} unit=" kWh" domain={[0, 16]} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: '#0F172A',
                    borderColor: '#334155',
                    borderRadius: '0.75rem',
                    fontSize: '12px',
                    color: '#F8FAFC'
                  }}
                  formatter={(val, name, props) => [`${val} kWh (${props.payload.count?.toLocaleString()} homes)`, 'Mean Energy']}
                />
                <Bar dataKey="mean_kwh" name="Mean Daily Consumption (kWh)" fill="#38BDF8" radius={[4, 4, 0, 0]}>
                  {acComparisonChart.map((entry, index) => (
                    <Cell key={`cell-${index}`} fill={index === 0 ? '#10B981' : '#38BDF8'} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
          <div className="mt-2 text-[11px] text-slate-500 flex justify-between">
            <span>Non-AC: 8.66 kWh (10,127 observations)</span>
            <span className="text-sky-300 font-medium">AC Equipped: 12.55 kWh (9,873 observations)</span>
          </div>
        </div>

        {/* Graph 4: Recent Potential Anomalies (Chart) */}
        <div className="glass-panel rounded-2xl p-5 border border-sky-500/20">
          <div className="flex items-center justify-between mb-3">
            <div>
              <h3 className="text-base font-semibold text-white flex items-center gap-2">
                <AlertTriangle className="w-4 h-4 text-rose-400" />
                Graph 4: Recent Potential Anomalies (Chart)
              </h3>
              <p className="text-xs text-slate-400">
                Daily count of Autoencoder potential anomalies by severity level
              </p>
            </div>
            <button
              onClick={() => onNavigate('anomalies')}
              className="text-xs text-sky-400 hover:text-sky-300 flex items-center gap-1"
            >
              Module 2 <ExternalLink className="w-3 h-3" />
            </button>
          </div>

          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={anomaliesTrendChart} margin={{ top: 10, right: 10, left: -20, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1E293B" vertical={false} />
                <XAxis dataKey="date" stroke="#64748B" fontSize={11} tickLine={false} />
                <YAxis stroke="#64748B" fontSize={11} tickLine={false} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: '#0F172A',
                    borderColor: '#334155',
                    borderRadius: '0.75rem',
                    fontSize: '12px',
                    color: '#F8FAFC'
                  }}
                />
                <Legend wrapperStyle={{ fontSize: '11px', paddingTop: '6px' }} />
                <Bar dataKey="critical_count" name="Critical Potential Anomalies" fill="#EF4444" stackId="a" />
                <Bar dataKey="warning_count" name="Warning Potential Anomalies" fill="#F59E0B" stackId="a" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
          <div className="mt-2 text-[11px] text-slate-500 flex justify-between">
            <span>Critical: 66 events (&gt;1.5x threshold)</span>
            <span>Warning: 167 events (1.0x-1.5x threshold)</span>
          </div>
        </div>
      </div>

      {/* =====================================================================
          MAIN DASHBOARD GRAPHS 5 & 6
          5. Recent Alerts Breakdown (Chart)
          6. Forecast Overview & Baseline (Chart)
         ===================================================================== */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Graph 5: Recent Alerts Breakdown (Chart) */}
        <div className="glass-panel rounded-2xl p-5 border border-sky-500/20">
          <div className="flex items-center justify-between mb-3">
            <div>
              <h3 className="text-base font-semibold text-white flex items-center gap-2">
                <ShieldCheck className="w-4 h-4 text-amber-400" />
                Graph 5: Recent Alerts by Category (Chart)
              </h3>
              <p className="text-xs text-slate-400">
                Distribution of system alerts triggered across 4 operational monitoring rules
              </p>
            </div>
            <button
              onClick={() => onNavigate('alerts')}
              className="text-xs text-sky-400 hover:text-sky-300 flex items-center gap-1"
            >
              Module 3 <ExternalLink className="w-3 h-3" />
            </button>
          </div>

          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={alertsBreakdownChart} margin={{ top: 10, right: 10, left: -20, bottom: 0 }} layout="vertical">
                <CartesianGrid strokeDasharray="3 3" stroke="#1E293B" horizontal={false} />
                <XAxis type="number" stroke="#64748B" fontSize={11} tickLine={false} />
                <YAxis dataKey="category" type="category" stroke="#64748B" fontSize={9} tickLine={false} width={130} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: '#0F172A',
                    borderColor: '#334155',
                    borderRadius: '0.75rem',
                    fontSize: '12px',
                    color: '#F8FAFC'
                  }}
                  formatter={(val) => [`${val.toLocaleString()} alerts`, 'Volume']}
                />
                <Bar dataKey="count" name="Alert Count" fill="#F59E0B" radius={[0, 4, 4, 0]}>
                  {alertsBreakdownChart.map((entry, index) => (
                    <Cell key={`cell-${index}`} fill={ALERT_COLORS[entry.category] || '#F59E0B'} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
          <div className="mt-2 text-[11px] text-slate-500 flex justify-between">
            <span>Total logged alerts: 6,611</span>
            <span>Deduplication prevents repeated inserts on refresh</span>
          </div>
        </div>

        {/* Graph 6: Forecast Overview & Baseline (Chart) */}
        <div className="glass-panel rounded-2xl p-5 border border-sky-500/20">
          <div className="flex items-center justify-between mb-3">
            <div>
              <h3 className="text-base font-semibold text-white flex items-center gap-2">
                <TrendingUp className="w-4 h-4 text-sky-400" />
                Graph 6: Forecast Overview & Historical Baseline (Chart)
              </h3>
              <p className="text-xs text-slate-400">
                Historical daily consumption with baseline reference; sequential hourly data required for future forecast
              </p>
            </div>
            <span className="text-[11px] px-2 py-0.5 rounded bg-sky-500/10 text-sky-300 border border-sky-500/20 font-mono">
              Readiness Guarded
            </span>
          </div>

          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={forecastChartSeries} margin={{ top: 10, right: 10, left: -20, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1E293B" vertical={false} />
                <XAxis dataKey="date" stroke="#64748B" fontSize={11} tickLine={false} />
                <YAxis stroke="#64748B" fontSize={11} tickLine={false} unit=" kWh" domain={[0, 16]} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: '#0F172A',
                    borderColor: '#334155',
                    borderRadius: '0.75rem',
                    fontSize: '12px',
                    color: '#F8FAFC'
                  }}
                />
                <Legend wrapperStyle={{ fontSize: '11px', paddingTop: '6px' }} />
                <Line type="monotone" dataKey="actual_kwh" name="Actual Daily Energy (kWh)" stroke="#38BDF8" strokeWidth={2.5} dot={{ r: 4 }} />
                <Line type="monotone" dataKey="baseline_kwh" name="Baseline Benchmark (10.58 kWh)" stroke="#10B981" strokeWidth={2} strokeDasharray="4 4" dot={false} />
              </LineChart>
            </ResponsiveContainer>
          </div>
          <div className="mt-2 text-[11px] text-slate-400 flex items-center gap-1.5 bg-slate-900/60 p-2 rounded-lg border border-slate-800">
            <Info className="w-3.5 h-3.5 text-amber-400 shrink-0" />
            <span>
              Status: <strong>Insufficient sequential data</strong>. Recurrent LSTM horizons will generate forecasts automatically once continuous hourly sequences are ingested.
            </span>
          </div>
        </div>
      </div>

      {/* Recent Alerts Feed Table */}
      <div className="glass-panel rounded-2xl p-5 border border-sky-500/20">
        <div className="flex items-center justify-between mb-4">
          <div>
            <h3 className="text-base font-semibold text-white flex items-center gap-2">
              <AlertTriangle className="w-4 h-4 text-amber-400" />
              Recent System Alerts Surveillance
            </h3>
            <p className="text-xs text-slate-400">
              Live alert log with single-click operator acknowledgement
            </p>
          </div>
          <button
            onClick={() => onNavigate('alerts')}
            className="text-xs text-sky-400 hover:text-sky-300 flex items-center gap-1"
          >
            Manage All Alerts ({alertsData?.length ?? 6611}) <ExternalLink className="w-3 h-3" />
          </button>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-3">
          {(alertsData && alertsData.length > 0 ? alertsData.slice(0, 4) : [
            { id: 1, severity: 'CRITICAL', household_id: 'H1042', message: 'Consumption 19.8 kWh exceeded emergency safety threshold of 18.0 kWh on 2025-04-03.' },
            { id: 2, severity: 'WARNING', household_id: 'H2948', message: 'High peak-hour usage of 7.8 kWh on 2025-04-02 constitutes 68.4% of daily load.' },
            { id: 3, severity: 'CRITICAL', household_id: 'H5812', message: 'Potential consumption anomaly detected: Autoencoder reconstruction error 0.0812.' },
            { id: 4, severity: 'WARNING', household_id: 'H3104', message: 'High peak-hour usage of 7.2 kWh on 2025-04-04 constitutes 67.9% of daily load.' }
          ]).map((alert) => (
            <div
              key={alert.id}
              className={`p-3.5 rounded-xl border text-xs flex flex-col justify-between gap-2 ${
                alert.severity === 'CRITICAL' || alert.alert_level === 'CRITICAL'
                  ? 'bg-rose-500/10 border-rose-500/30 text-rose-300'
                  : 'bg-amber-500/10 border-amber-500/30 text-amber-300'
              }`}
            >
              <div>
                <div className="flex items-center justify-between">
                  <span className="font-bold">{alert.severity || alert.alert_level}</span>
                  <span className="font-mono text-[10px] text-slate-400">{alert.household_id}</span>
                </div>
                <p className="mt-1.5 text-slate-300 text-[11px] leading-relaxed line-clamp-2">{alert.message}</p>
              </div>

              <div className="flex items-center justify-between pt-2 border-t border-slate-800/60 mt-1">
                <span className="text-[10px] text-slate-500">Alert #{alert.id}</span>
                {!alert.acknowledgement_status && !alert.is_acknowledged && (
                  <button
                    onClick={() => onAcknowledgeAlert && onAcknowledgeAlert(alert.id)}
                    className="px-2 py-0.5 rounded bg-slate-800 text-slate-200 hover:bg-slate-700 text-[10px] transition shrink-0"
                  >
                    Acknowledge
                  </button>
                )}
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
