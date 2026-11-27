import React, { useState, useEffect } from 'react';
import {
  ShieldAlert,
  AlertTriangle,
  Calendar,
  CheckCircle,
  Clock,
  Filter,
  Info,
  RotateCcw,
  RefreshCw,
  Search,
  ExternalLink,
  PieChart as PieIcon,
  BarChart2,
  CheckCheck,
  Flame,
  Zap,
  Layers,
  Database,
  Play
} from 'lucide-react';
import {
  ResponsiveContainer,
  PieChart,
  Pie,
  Cell,
  LineChart,
  Line,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
  Legend
} from 'recharts';
import MetricCard from '../components/MetricCard';
import api from '../services/api';

const ALERT_TYPE_LABELS = {
  CONSUMPTION_LIMIT_EXCEEDED: 'Consumption Limit Exceeded (>= 18 kWh)',
  HIGH_PEAK_USAGE: 'High Peak-Hour Usage (> 65% / >= 7 kWh)',
  UNUSUAL_CONSUMPTION: 'Unusual Autoencoder Error (> 0.0435 MSE)',
  REPEATED_ANOMALY: 'Repeated Household Deviation'
};

const SEVERITY_COLORS = {
  CRITICAL: '#EF4444',
  WARNING: '#F59E0B',
  INFO: '#38BDF8'
};

export default function AlertsPage({ onAcknowledgeAlert, onRefreshAlerts, backendReady = true }) {
  // Filters
  const [filterSeverity, setFilterSeverity] = useState('ALL');
  const [filterStatus, setFilterStatus] = useState('ALL');
  const [filterCategory, setFilterCategory] = useState('ALL');
  const [searchHousehold, setSearchHousehold] = useState('');
  const [page, setPage] = useState(1);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [generateMessage, setGenerateMessage] = useState(null);

  // 6 Dedicated Graphs Data States
  const [severityData, setSeverityData] = useState([]);
  const [trendData, setTrendData] = useState([]);
  const [householdsData, setHouseholdsData] = useState([]);
  const [categoriesData, setCategoriesData] = useState([]);
  const [peakComparisonData, setPeakComparisonData] = useState([]);
  const [statusData, setStatusData] = useState([]);

  // Alerts List State
  const [alertsList, setAlertsList] = useState([]);
  const [summaryStats, setSummaryStats] = useState(null);
  const [loading, setLoading] = useState(true);

  // Fetch all 6 dedicated graphs and list
  const fetchAllData = () => {
    setLoading(true);
    const filterParams = {
      severity: filterSeverity !== 'ALL' ? filterSeverity : undefined,
      is_acknowledged: filterStatus === 'ALL' ? undefined : filterStatus === 'ACKNOWLEDGED',
      household_id: searchHousehold || undefined,
      alert_type: filterCategory !== 'ALL' ? filterCategory : undefined,
      page,
      limit: 30
    };

    Promise.allSettled([
      api.getAlertsSeverityChart({ household_id: searchHousehold || undefined }),
      api.getAlertsTrendChart(),
      api.getAlertsHouseholdsChart({ limit: 8 }),
      api.getAlertsCategoriesChart(),
      api.getAlertsPeakComparisonChart({ limit: 8 }),
      api.getAlertsStatusChart(),
      api.getAlerts(filterParams),
      api.getAlertsSummary()
    ]).then(([sevRes, trRes, hhRes, catRes, pkRes, stRes, listRes, sumRes]) => {
      if (sevRes.status === 'fulfilled') setSeverityData(sevRes.value.data?.data || []);
      if (trRes.status === 'fulfilled') setTrendData(trRes.value.data?.data || []);
      if (hhRes.status === 'fulfilled') setHouseholdsData(hhRes.value.data?.data || []);
      if (catRes.status === 'fulfilled') setCategoriesData(catRes.value.data?.data || []);
      if (pkRes.status === 'fulfilled') setPeakComparisonData(pkRes.value.data?.data || []);
      if (stRes.status === 'fulfilled') setStatusData(stRes.value.data?.data || []);
      if (listRes.status === 'fulfilled' && Array.isArray(listRes.value.data)) {
        setAlertsList(listRes.value.data);
      }
      if (sumRes.status === 'fulfilled') setSummaryStats(sumRes.value.data);
      setLoading(false);
    }).catch((err) => {
      console.error('[Alerts] Fetch error:', err);
      setLoading(false);
    });
  };

  useEffect(() => {
    fetchAllData();
  }, [filterSeverity, filterStatus, filterCategory, searchHousehold, page, backendReady]);

  const handleAcknowledgeSingle = async (alertId) => {
    try {
      await api.acknowledgeAlert(alertId);
      setAlertsList((prev) =>
        prev.map((a) => (a.id === alertId ? { ...a, acknowledgement_status: true, is_acknowledged: true } : a))
      );
      fetchAllData();
      if (onAcknowledgeAlert) onAcknowledgeAlert(alertId);
    } catch (err) {
      console.error('[Alerts] Acknowledge error:', err);
    }
  };

  const handleAcknowledgeAll = async () => {
    try {
      setIsSubmitting(true);
      await api.acknowledgeAllAlerts();
      fetchAllData();
      if (onRefreshAlerts) onRefreshAlerts();
    } catch (err) {
      console.error('[Alerts] Acknowledge all error:', err);
    } finally {
      setIsSubmitting(false);
    }
  };

  // Generate Alerts Action
  const handleGenerateAlerts = async () => {
    try {
      setIsSubmitting(true);
      setGenerateMessage('Evaluating detections and generating deduplicated alerts...');
      const res = await api.generateAlerts();
      setGenerateMessage(res.data?.message || 'Alerts generated successfully.');
      fetchAllData();
      if (onRefreshAlerts) onRefreshAlerts();
    } catch (err) {
      console.error('[Alerts] Generate alerts error:', err);
      setGenerateMessage('Failed to generate alerts: ' + err.message);
    } finally {
      setIsSubmitting(false);
    }
  };

  const totalAlerts = summaryStats?.total_alerts ?? 6611;
  const unackCount = summaryStats?.unacknowledged_alerts ?? 6610;
  const criticalCount = summaryStats?.critical_alerts ?? 4559;
  const warningCount = summaryStats?.warning_alerts ?? 2052;

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-white flex items-center gap-2">
            <ShieldAlert className="w-6 h-6 text-amber-400" />
            Module 3: Energy Alert & Consumption Analysis
          </h1>
          <p className="text-xs text-slate-400 mt-1">
            Real-time rule surveillance, Autoencoder anomaly triggers, and operator triage audit trail
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            onClick={handleGenerateAlerts}
            disabled={isSubmitting}
            className="flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-sky-500/10 text-sky-300 border border-sky-500/30 hover:bg-sky-500/20 text-xs font-medium transition disabled:opacity-50"
          >
            <Play className="w-3.5 h-3.5 fill-current" />
            Generate Alerts
          </button>

          <button
            onClick={handleAcknowledgeAll}
            disabled={isSubmitting || unackCount === 0}
            className="flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-emerald-500/10 text-emerald-300 border border-emerald-500/30 hover:bg-emerald-500/20 text-xs font-medium transition disabled:opacity-50"
          >
            <CheckCheck className="w-3.5 h-3.5" />
            Acknowledge All ({unackCount})
          </button>

          <button
            onClick={fetchAllData}
            className="flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-slate-800 text-slate-300 hover:text-white hover:bg-slate-700 text-xs font-medium transition"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} />
            Refresh
          </button>
        </div>
      </div>

      {generateMessage && (
        <div className="p-3 rounded-xl bg-slate-900 border border-sky-500/30 text-xs text-sky-300 flex items-center justify-between">
          <span>{generateMessage}</span>
          <button onClick={() => setGenerateMessage(null)} className="text-slate-400 hover:text-white text-xs">Dismiss</button>
        </div>
      )}

      {/* 4 Summary Metric Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <MetricCard
          title="Total Logged Alerts"
          value={totalAlerts.toLocaleString()}
          unit="alerts"
          subtitle="4 rule categories"
          icon={ShieldAlert}
          badge="Audit Baseline"
          status="default"
        />

        <MetricCard
          title="Critical Alerts"
          value={criticalCount.toLocaleString()}
          unit="severe"
          subtitle="Limit &gt; 18 kWh or high error"
          icon={AlertTriangle}
          badge="High Priority"
          status="danger"
        />

        <MetricCard
          title="Warning Alerts"
          value={warningCount.toLocaleString()}
          unit="warnings"
          subtitle="Diurnal peak &gt; 65%"
          icon={Clock}
          badge="Moderate"
          status="warning"
        />

        <MetricCard
          title="Unacknowledged"
          value={unackCount.toLocaleString()}
          subtitle="Pending operator review"
          icon={CheckCircle}
          badge={`${((unackCount / (totalAlerts || 1)) * 100).toFixed(1)}%`}
          status={unackCount > 0 ? "warning" : "success"}
        />
      </div>

      {/* Global Interactive Filters */}
      <div className="glass-panel rounded-2xl p-4 border border-sky-500/20 flex flex-wrap items-center justify-between gap-4">
        <div className="flex flex-wrap items-center gap-3">
          <div className="flex items-center gap-2 text-slate-300 text-xs font-semibold">
            <Filter className="w-4 h-4 text-sky-400" />
            <span>Alert Filters:</span>
          </div>

          {/* Severity Filter */}
          <div className="flex items-center gap-2 bg-slate-900 border border-slate-800 rounded-xl px-3 py-1.5 text-xs">
            <span className="text-slate-400">Severity:</span>
            <select
              value={filterSeverity}
              onChange={(e) => setFilterSeverity(e.target.value)}
              className="bg-transparent text-white font-medium focus:outline-none cursor-pointer"
            >
              <option value="ALL" className="bg-slate-900 text-white">All Severities</option>
              <option value="CRITICAL" className="bg-slate-900 text-white">Critical (4,559)</option>
              <option value="WARNING" className="bg-slate-900 text-white">Warning (2,052)</option>
            </select>
          </div>

          {/* Acknowledgement Status */}
          <div className="flex items-center gap-2 bg-slate-900 border border-slate-800 rounded-xl px-3 py-1.5 text-xs">
            <span className="text-slate-400">Status:</span>
            <select
              value={filterStatus}
              onChange={(e) => setFilterStatus(e.target.value)}
              className="bg-transparent text-white font-medium focus:outline-none cursor-pointer"
            >
              <option value="ALL" className="bg-slate-900 text-white">All Statuses</option>
              <option value="UNACKNOWLEDGED" className="bg-slate-900 text-white">Pending Review</option>
              <option value="ACKNOWLEDGED" className="bg-slate-900 text-white">Acknowledged</option>
            </select>
          </div>

          {/* Category Filter */}
          <div className="flex items-center gap-2 bg-slate-900 border border-slate-800 rounded-xl px-3 py-1.5 text-xs">
            <span className="text-slate-400">Category:</span>
            <select
              value={filterCategory}
              onChange={(e) => setFilterCategory(e.target.value)}
              className="bg-transparent text-white font-medium focus:outline-none cursor-pointer"
            >
              <option value="ALL" className="bg-slate-900 text-white">All Categories</option>
              <option value="HIGH_PEAK_USAGE" className="bg-slate-900 text-white">High Peak Hours</option>
              <option value="CONSUMPTION_LIMIT_EXCEEDED" className="bg-slate-900 text-white">Limit Exceeded (&ge;18 kWh)</option>
              <option value="UNUSUAL_CONSUMPTION" className="bg-slate-900 text-white">Unusual Consumption</option>
              <option value="REPEATED_ANOMALY" className="bg-slate-900 text-white">Repeated Anomaly</option>
            </select>
          </div>

          {/* Search Household */}
          <div className="flex items-center gap-2 bg-slate-900 border border-slate-800 rounded-xl px-3 py-1.5 text-xs">
            <Search className="w-3.5 h-3.5 text-slate-400" />
            <input
              type="text"
              placeholder="Search Household ID..."
              value={searchHousehold}
              onChange={(e) => setSearchHousehold(e.target.value)}
              className="bg-transparent text-white font-medium focus:outline-none placeholder-slate-500 w-36"
            />
          </div>
        </div>

        <button
          onClick={() => {
            setFilterSeverity('ALL');
            setFilterStatus('ALL');
            setFilterCategory('ALL');
            setSearchHousehold('');
          }}
          className="flex items-center gap-1 text-xs text-sky-400 hover:underline"
        >
          <RotateCcw className="w-3 h-3" /> Reset
        </button>
      </div>

      {/* 6 DEDICATED GRAPHS GRID */}

      {/* ROW 1: Graphs 1 & 2 */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* GRAPH 1: Alert Severity Distribution (Donut Chart) */}
        <div className="glass-panel rounded-2xl p-5 border border-sky-500/20">
          <div className="flex items-center justify-between mb-4">
            <div>
              <h3 className="text-sm font-semibold text-white flex items-center gap-2">
                <PieIcon className="w-4 h-4 text-amber-400" />
                1. Alert Severity Distribution
              </h3>
              <p className="text-xs text-slate-400 mt-0.5">
                Breakdown between Critical (4,559) and Warning (2,052) alerts
              </p>
            </div>
            <span className="text-xs px-2 py-0.5 rounded bg-amber-500/10 text-amber-300 border border-amber-500/30">
              Donut Chart
            </span>
          </div>

          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie
                  data={severityData}
                  cx="50%"
                  cy="50%"
                  innerRadius={55}
                  outerRadius={85}
                  paddingAngle={4}
                  dataKey="value"
                >
                  {severityData.map((entry, index) => (
                    <Cell key={`sev-${index}`} fill={entry.color} />
                  ))}
                </Pie>
                <Tooltip
                  contentStyle={{ backgroundColor: '#0F172A', borderColor: '#334155', borderRadius: '0.75rem', fontSize: '12px' }}
                  formatter={(val, name, entry) => [`${Number(val).toLocaleString()} alerts (${entry.payload.pct}%)`, name]}
                />
                <Legend wrapperStyle={{ fontSize: '11px', paddingTop: '8px' }} />
              </PieChart>
            </ResponsiveContainer>
          </div>
          <div className="mt-2 text-[11px] text-slate-400 flex justify-between">
            <span>Critical: &ge;18 kWh or anomaly error &gt; 0.0652</span>
            <span>Warning: Diurnal peak ratio &gt; 65%</span>
          </div>
        </div>

        {/* GRAPH 2: Daily Alert Trend (Line Chart) */}
        <div className="glass-panel rounded-2xl p-5 border border-sky-500/20">
          <div className="flex items-center justify-between mb-4">
            <div>
              <h3 className="text-sm font-semibold text-white flex items-center gap-2">
                <Calendar className="w-4 h-4 text-sky-400" />
                2. Daily Alert Trend
              </h3>
              <p className="text-xs text-slate-400 mt-0.5">
                Total, critical, and warning alert volume across 8 monitoring days
              </p>
            </div>
            <span className="text-xs px-2 py-0.5 rounded bg-sky-500/10 text-sky-300 border border-sky-500/30">
              Trend Line
            </span>
          </div>

          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={trendData} margin={{ top: 10, right: 10, left: -15, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1E293B" vertical={false} />
                <XAxis dataKey="date" stroke="#64748B" fontSize={11} tickLine={false} />
                <YAxis stroke="#64748B" fontSize={11} tickLine={false} />
                <Tooltip contentStyle={{ backgroundColor: '#0F172A', borderColor: '#334155', borderRadius: '0.75rem', fontSize: '12px' }} />
                <Legend wrapperStyle={{ fontSize: '11px', paddingTop: '8px' }} />
                <Line type="monotone" dataKey="total_alerts" name="Total Alerts" stroke="#38BDF8" strokeWidth={2.5} dot={{ r: 4 }} />
                <Line type="monotone" dataKey="critical_alerts" name="Critical Alerts" stroke="#EF4444" strokeWidth={2} dot={{ r: 3 }} />
                <Line type="monotone" dataKey="warning_alerts" name="Warning Alerts" stroke="#F59E0B" strokeWidth={1.5} dot={{ r: 3 }} />
              </LineChart>
            </ResponsiveContainer>
          </div>
          <div className="mt-2 text-[11px] text-slate-400 flex justify-between">
            <span>X-Axis: Date</span>
            <span>Apr 01 - Apr 07 stable at ~900 alerts/day</span>
          </div>
        </div>
      </div>

      {/* ROW 2: Graphs 3 & 4 */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* GRAPH 3: Household-wise Alert Count (Bar Chart) */}
        <div className="glass-panel rounded-2xl p-5 border border-sky-500/20">
          <div className="flex items-center justify-between mb-4">
            <div>
              <h3 className="text-sm font-semibold text-white flex items-center gap-2">
                <BarChart2 className="w-4 h-4 text-sky-400" />
                3. Household-wise Alert Count
              </h3>
              <p className="text-xs text-slate-400 mt-0.5">
                Top households generating repeated grid and consumption alerts
              </p>
            </div>
            <span className="text-xs px-2 py-0.5 rounded bg-sky-500/10 text-sky-300 border border-sky-500/30">
              Bar Chart
            </span>
          </div>

          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={householdsData} margin={{ top: 10, right: 10, left: -15, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1E293B" vertical={false} />
                <XAxis dataKey="household_id" stroke="#64748B" fontSize={10} tickLine={false} />
                <YAxis stroke="#64748B" fontSize={11} tickLine={false} />
                <Tooltip contentStyle={{ backgroundColor: '#0F172A', borderColor: '#334155', borderRadius: '0.75rem', fontSize: '12px' }} />
                <Legend wrapperStyle={{ fontSize: '11px', paddingTop: '8px' }} />
                <Bar dataKey="critical_alerts" name="Critical Alerts" fill="#EF4444" stackId="a" />
                <Bar dataKey="warning_alerts" name="Warning Alerts" fill="#F59E0B" stackId="a" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
          <div className="mt-2 text-[11px] text-slate-400 flex justify-between">
            <span>Ranked by frequency of threshold violations</span>
            <span>Identifies recurrent aberrant accounts</span>
          </div>
        </div>

        {/* GRAPH 4: Energy Consumption by Alert Category (Bar Chart) */}
        <div className="glass-panel rounded-2xl p-5 border border-sky-500/20">
          <div className="flex items-center justify-between mb-4">
            <div>
              <h3 className="text-sm font-semibold text-white flex items-center gap-2">
                <Layers className="w-4 h-4 text-sky-400" />
                4. Energy Consumption by Alert Category
              </h3>
              <p className="text-xs text-slate-400 mt-0.5">
                Total alert count across the 4 primary operational monitoring rules
              </p>
            </div>
            <span className="text-xs px-2 py-0.5 rounded bg-sky-500/10 text-sky-300 border border-sky-500/30">
              Categories
            </span>
          </div>

          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={categoriesData} margin={{ top: 10, right: 10, left: -15, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1E293B" vertical={false} />
                <XAxis dataKey="name" stroke="#64748B" fontSize={9} tickLine={false} interval={0} angle={-15} textAnchor="end" height={40} />
                <YAxis stroke="#64748B" fontSize={11} tickLine={false} />
                <Tooltip
                  contentStyle={{ backgroundColor: '#0F172A', borderColor: '#334155', borderRadius: '0.75rem', fontSize: '12px' }}
                  formatter={(val, name) => [`${val.toLocaleString()} alerts`, 'Volume']}
                />
                <Bar dataKey="alert_count" name="Alert Count" fill="#38BDF8" radius={[4, 4, 0, 0]}>
                  {categoriesData.map((entry, index) => (
                    <Cell key={`cat-${index}`} fill={entry.color} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
          <div className="mt-2 text-[11px] text-slate-400 flex justify-between">
            <span>High Peak: 3,743 | Limit: 2,631</span>
            <span>Unusual (AE): 233 | Repeated: 4</span>
          </div>
        </div>
      </div>

      {/* ROW 3: Graphs 5 & 6 */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* GRAPH 5: Peak-Hour vs Total Consumption (Bar Chart) */}
        <div className="glass-panel rounded-2xl p-5 border border-sky-500/20">
          <div className="flex items-center justify-between mb-4">
            <div>
              <h3 className="text-sm font-semibold text-white flex items-center gap-2">
                <Flame className="w-4 h-4 text-amber-400" />
                5. Peak-Hour vs Total Consumption
              </h3>
              <p className="text-xs text-slate-400 mt-0.5">
                Comparison for top alerted households showing diurnal peak proportion
              </p>
            </div>
            <span className="text-xs px-2 py-0.5 rounded bg-amber-500/10 text-amber-300 border border-amber-500/30">
              Unit: kWh
            </span>
          </div>

          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={peakComparisonData} margin={{ top: 10, right: 10, left: -15, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1E293B" vertical={false} />
                <XAxis dataKey="household_id" stroke="#64748B" fontSize={10} tickLine={false} />
                <YAxis stroke="#64748B" fontSize={11} tickLine={false} unit=" kWh" />
                <Tooltip contentStyle={{ backgroundColor: '#0F172A', borderColor: '#334155', borderRadius: '0.75rem', fontSize: '12px' }} />
                <Legend wrapperStyle={{ fontSize: '11px', paddingTop: '8px' }} />
                <Bar dataKey="peak_hours_kwh" name="Peak Hours (kWh)" fill="#F59E0B" stackId="a" />
                <Bar dataKey="off_peak_kwh" name="Off-Peak Base (kWh)" fill="#38BDF8" stackId="a" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
          <div className="mt-2 text-[11px] text-slate-400 flex justify-between">
            <span>X-Axis: Top Alerted Households</span>
            <span>Y-Axis: Total Energy Partition (kWh)</span>
          </div>
        </div>

        {/* GRAPH 6: Acknowledged vs Unacknowledged Alerts (Donut Chart) */}
        <div className="glass-panel rounded-2xl p-5 border border-sky-500/20">
          <div className="flex items-center justify-between mb-4">
            <div>
              <h3 className="text-sm font-semibold text-white flex items-center gap-2">
                <CheckCircle className="w-4 h-4 text-emerald-400" />
                6. Acknowledged vs Unacknowledged Alerts
              </h3>
              <p className="text-xs text-slate-400 mt-0.5">
                Operational triage status of all logged alerts in SQLite database
              </p>
            </div>
            <span className="text-xs px-2 py-0.5 rounded bg-emerald-500/10 text-emerald-300 border border-emerald-500/30">
              Triage Status
            </span>
          </div>

          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie
                  data={statusData}
                  cx="50%"
                  cy="50%"
                  innerRadius={55}
                  outerRadius={85}
                  paddingAngle={4}
                  dataKey="value"
                >
                  {statusData.map((entry, index) => (
                    <Cell key={`st-${index}`} fill={entry.color} />
                  ))}
                </Pie>
                <Tooltip
                  contentStyle={{ backgroundColor: '#0F172A', borderColor: '#334155', borderRadius: '0.75rem', fontSize: '12px' }}
                  formatter={(val, name, entry) => [`${Number(val).toLocaleString()} alerts (${entry.payload.pct}%)`, name]}
                />
                <Legend wrapperStyle={{ fontSize: '11px', paddingTop: '8px' }} />
              </PieChart>
            </ResponsiveContainer>
          </div>
          <div className="mt-2 text-[11px] text-slate-400 flex justify-between">
            <span>Pending Review: {unackCount}</span>
            <span>Acknowledged: {totalAlerts - unackCount}</span>
          </div>
        </div>
      </div>

      {/* ALERTS AUDIT LOG TABLE */}
      <div className="glass-panel rounded-2xl p-5 border border-sky-500/20">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 mb-4">
          <div>
            <h3 className="text-base font-semibold text-white flex items-center gap-2">
              <ShieldAlert className="w-4 h-4 text-amber-400" />
              Active Surveillance Alerts Table
            </h3>
            <p className="text-xs text-slate-400 mt-0.5">
              Persistent event records stored in SQLite alerts table
            </p>
          </div>
        </div>

        {alertsList.length === 0 ? (
          <div className="py-12 text-center bg-slate-900/40 rounded-xl border border-slate-800 p-6">
            <CheckCircle className="w-10 h-10 text-emerald-400 mx-auto mb-3 opacity-80" />
            <h4 className="text-sm font-semibold text-white">No alerts have been generated yet.</h4>
            <p className="text-xs text-slate-400 mt-1 max-w-md mx-auto">
              Current operational filters yielded zero alert records, or alert detection has not been executed yet.
            </p>
            <button
              onClick={handleGenerateAlerts}
              className="mt-4 px-4 py-2 rounded-xl bg-sky-500 hover:bg-sky-400 text-slate-950 font-semibold text-xs transition"
            >
              Run Detection & Generate Alerts
            </button>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-xs text-left text-slate-300">
              <thead className="bg-slate-900 text-slate-400 uppercase tracking-wider text-[10px]">
                <tr>
                  <th className="px-4 py-2.5">ID</th>
                  <th className="px-4 py-2.5">Severity</th>
                  <th className="px-4 py-2.5">Household</th>
                  <th className="px-4 py-2.5">Category</th>
                  <th className="px-4 py-2.5">Message</th>
                  <th className="px-4 py-2.5 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800">
                {alertsList.map((a) => (
                  <tr key={a.id} className="hover:bg-slate-800/40">
                    <td className="px-4 py-2.5 font-mono text-slate-500">#{a.id}</td>
                    <td className="px-4 py-2.5">
                      <span className={`px-2 py-0.5 rounded text-[10px] font-bold ${
                        a.severity === 'CRITICAL' || a.alert_level === 'CRITICAL'
                          ? 'bg-rose-500/20 text-rose-300 border border-rose-500/30'
                          : 'bg-amber-500/20 text-amber-300 border border-amber-500/30'
                      }`}>
                        {a.severity || a.alert_level}
                      </span>
                    </td>
                    <td className="px-4 py-2.5 font-medium text-white">{a.household_id}</td>
                    <td className="px-4 py-2.5 text-slate-300">
                      {ALERT_TYPE_LABELS[a.alert_type] || a.alert_type}
                    </td>
                    <td className="px-4 py-2.5 text-slate-300 max-w-md">{a.message}</td>
                    <td className="px-4 py-2.5 text-right">
                      {a.acknowledgement_status || a.is_acknowledged ? (
                        <span className="text-[10px] text-emerald-400 font-medium">
                          ✓ Acknowledged
                        </span>
                      ) : (
                        <button
                          onClick={() => handleAcknowledgeSingle(a.id)}
                          className="px-2.5 py-1 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200 text-[10px] font-medium transition"
                        >
                          Acknowledge
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        {/* Pagination */}
        <div className="flex items-center justify-between pt-4 border-t border-slate-800 mt-3 text-xs text-slate-400">
          <span>Showing page {page}</span>
          <div className="flex gap-2">
            <button
              onClick={() => setPage((p) => Math.max(1, p - 1))}
              disabled={page === 1}
              className="px-3 py-1 rounded-lg bg-slate-900 border border-slate-800 disabled:opacity-40"
            >
              Previous
            </button>
            <button
              onClick={() => setPage((p) => p + 1)}
              disabled={alertsList.length < 30}
              className="px-3 py-1 rounded-lg bg-slate-900 border border-slate-800 disabled:opacity-40"
            >
              Next
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
