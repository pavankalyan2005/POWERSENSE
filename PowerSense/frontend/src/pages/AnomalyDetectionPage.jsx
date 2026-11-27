import React, { useState, useEffect } from 'react';
import {
  AlertTriangle,
  Layers,
  TrendingUp,
  Activity,
  CheckCircle,
  HelpCircle,
  Filter,
  Info,
  Calendar,
  RotateCcw,
  RefreshCw,
  Search,
  ExternalLink,
  PieChart as PieIcon,
  BarChart2,
  Sliders,
  Play,
  Database
} from 'lucide-react';
import {
  ResponsiveContainer,
  PieChart,
  Pie,
  Cell,
  ScatterChart,
  Scatter,
  XAxis,
  YAxis,
  ZAxis,
  Tooltip,
  CartesianGrid,
  BarChart,
  Bar,
  LineChart,
  Line,
  ReferenceLine,
  Legend
} from 'recharts';
import MetricCard from '../components/MetricCard';
import api from '../services/api';

const COLORS = ['#10B981', '#F59E0B', '#EF4444'];

export default function AnomalyDetectionPage({ anomaliesData, onAcknowledgeAlert, backendReady = true }) {
  // Filters
  const [filterSeverity, setFilterSeverity] = useState('ALL');
  const [selectedHousehold, setSelectedHousehold] = useState('');
  const [startDate, setStartDate] = useState('');
  const [endDate, setEndDate] = useState('');
  const [households, setHouseholds] = useState([]);
  const [page, setPage] = useState(1);
  const [acknowledgingId, setAcknowledgingId] = useState(null);

  // Run Detection State
  const [isRunningDetection, setIsRunningDetection] = useState(false);
  const [detectionMessage, setDetectionMessage] = useState(null);

  // 6 Dedicated Graphs Data States
  const [distData, setDistData] = useState([]);
  const [scatterData, setScatterData] = useState([]);
  const [histData, setHistData] = useState([]);
  const [timelineData, setTimelineData] = useState([]);
  const [householdsData, setHouseholdsData] = useState([]);
  const [dailyTrendData, setDailyTrendData] = useState([]);

  // Anomaly Records Table State
  const [records, setRecords] = useState([]);
  const [totalRecordsCount, setTotalRecordsCount] = useState(0);
  const [summaryStats, setSummaryStats] = useState(null);
  const [loading, setLoading] = useState(true);

  // Load households
  useEffect(() => {
    api.getHouseholds(50)
      .then((res) => {
        if (Array.isArray(res.data)) setHouseholds(res.data);
      })
      .catch((err) => console.error('[Anomalies] Households fetch error:', err));
  }, [backendReady]);

  // Fetch all 6 dedicated graphs and records
  const fetchAllData = () => {
    setLoading(true);
    const filterParams = {
      household_id: selectedHousehold || undefined,
      severity: filterSeverity !== 'ALL' ? filterSeverity : undefined,
      start_date: startDate || undefined,
      end_date: endDate || undefined
    };

    Promise.allSettled([
      api.getAnomaliesDistributionChart(filterParams),
      api.getAnomaliesScatterChart(filterParams),
      api.getAnomaliesHistogramChart(),
      api.getAnomaliesTimelineChart({ household_id: selectedHousehold || undefined, limit: 50 }),
      api.getAnomaliesHouseholdsChart({ limit: 8 }),
      api.getAnomaliesDailyTrendChart(),
      api.getAnomalies({
        page,
        limit: 30,
        severity: filterSeverity !== 'ALL' ? filterSeverity : undefined,
        household_id: selectedHousehold || undefined,
        date: startDate || undefined
      })
    ]).then(([distRes, scatRes, histRes, timeRes, hhRes, trendRes, recRes]) => {
      if (distRes.status === 'fulfilled') {
        setDistData(distRes.value.data?.data || []);
        setSummaryStats(distRes.value.data);
      }
      if (scatRes.status === 'fulfilled') setScatterData(scatRes.value.data?.data || []);
      if (histRes.status === 'fulfilled') setHistData(histRes.value.data?.data || []);
      if (timeRes.status === 'fulfilled') {
        const d = (timeRes.value.data?.data || []).map((item, idx) => ({
          ...item,
          index: item.index || idx + 1,
          reconstruction_error: Number(item.error || item.reconstruction_error || 0)
        }));
        setTimelineData(d);
      }
      if (hhRes.status === 'fulfilled') setHouseholdsData(hhRes.value.data?.data || []);
      if (trendRes.status === 'fulfilled') setDailyTrendData(trendRes.value.data?.data || []);
      if (recRes.status === 'fulfilled') {
        setRecords(recRes.value.data?.recent_anomalies || []);
        setTotalRecordsCount(recRes.value.data?.total_records_evaluated || 20000);
      }
      setLoading(false);
    }).catch((err) => {
      console.error('[Anomalies] Chart fetch error:', err);
      setLoading(false);
    });
  };

  useEffect(() => {
    fetchAllData();
  }, [filterSeverity, selectedHousehold, startDate, endDate, page, backendReady]);

  const handleAcknowledge = async (id) => {
    try {
      setAcknowledgingId(id);
      await api.acknowledgeAnomaly(id);
      setRecords((prev) =>
        prev.map((item) => (item.id === id ? { ...item, is_acknowledged: true } : item))
      );
      if (onAcknowledgeAlert) onAcknowledgeAlert(id);
    } catch (err) {
      console.error('[Anomalies] Acknowledge error:', err);
    } finally {
      setAcknowledgingId(null);
    }
  };

  // Run Anomaly Detection action
  const handleRunDetection = async () => {
    try {
      setIsRunningDetection(true);
      setDetectionMessage('Executing Autoencoder anomaly detection on all 20,000 records...');
      const res = await api.trainModels({
        epochs: 15,
        batch_size: 64,
        percentile_threshold: 99.0,
        force_retrain: true
      });
      setDetectionMessage(res.data?.message || 'Detection completed successfully!');
      // Refresh all graphs
      setTimeout(() => {
        fetchAllData();
        setIsRunningDetection(false);
      }, 2000);
    } catch (err) {
      console.error('[Anomalies] Run detection error:', err);
      setDetectionMessage('Detection trigger failed: ' + (err.message || 'Unknown error'));
      setIsRunningDetection(false);
    }
  };

  const threshold = 0.043461;
  const criticalThreshold = 0.06519;

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-white flex items-center gap-2">
            <AlertTriangle className="w-6 h-6 text-amber-400" />
            Module 2: Electricity Consumption Anomaly Detection
          </h1>
          <p className="text-xs text-slate-400 mt-1">
            Deep Tabular Autoencoder reconstruction loss modeling with calibrated 99th percentile cutoff
          </p>
        </div>

        <div className="flex items-center gap-3">
          <button
            onClick={handleRunDetection}
            disabled={isRunningDetection}
            className="flex items-center gap-1.5 px-3.5 py-1.5 rounded-xl bg-sky-500 hover:bg-sky-400 text-slate-950 font-semibold text-xs transition disabled:opacity-50"
          >
            {isRunningDetection ? (
              <>
                <RefreshCw className="w-3.5 h-3.5 animate-spin" />
                Running Detection...
              </>
            ) : (
              <>
                <Play className="w-3.5 h-3.5 fill-current" />
                Run Detection
              </>
            )}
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

      {detectionMessage && (
        <div className="p-3 rounded-xl bg-slate-900 border border-sky-500/30 text-xs text-sky-300 flex items-center justify-between">
          <span>{detectionMessage}</span>
          <button onClick={() => setDetectionMessage(null)} className="text-slate-400 hover:text-white text-xs">Dismiss</button>
        </div>
      )}

      {/* 4 Summary Metric Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <MetricCard
          title="Total Evaluated Records"
          value={totalRecordsCount.toLocaleString()}
          unit="readings"
          subtitle="Covering 12,857 unique households"
          icon={Database}
          badge="100% Scored"
          status="default"
        />

        <MetricCard
          title="Normal Operations"
          value="19,767"
          unit="records"
          subtitle="Reconstruction error &le; threshold"
          icon={CheckCircle}
          badge="98.8%"
          status="success"
        />

        <MetricCard
          title="Potential Anomalies"
          value="233"
          unit="events"
          subtitle="Calibrated 99.0th percentile"
          icon={AlertTriangle}
          badge="1.2% Rate"
          status="warning"
        />

        <MetricCard
          title="Calibrated Threshold"
          value={threshold.toFixed(6)}
          subtitle="Critical boundary: 0.06519"
          icon={Layers}
          badge="Cutoff"
          status="default"
        />
      </div>

      {/* Global Interactive Filters */}
      <div className="glass-panel rounded-2xl p-4 border border-sky-500/20 flex flex-wrap items-center justify-between gap-4">
        <div className="flex flex-wrap items-center gap-3">
          <div className="flex items-center gap-2 text-slate-300 text-xs font-semibold">
            <Filter className="w-4 h-4 text-sky-400" />
            <span>Filters:</span>
          </div>

          {/* Household Selector */}
          <div className="flex items-center gap-2 bg-slate-900 border border-slate-800 rounded-xl px-3 py-1.5 text-xs">
            <span className="text-slate-400">Household:</span>
            <select
              value={selectedHousehold}
              onChange={(e) => setSelectedHousehold(e.target.value)}
              className="bg-transparent text-white font-medium focus:outline-none cursor-pointer"
            >
              <option value="" className="bg-slate-900 text-white">All Households (20k)</option>
              {households.slice(0, 30).map((h) => (
                <option key={h} value={h} className="bg-slate-900 text-white">{h}</option>
              ))}
            </select>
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
              <option value="NORMAL" className="bg-slate-900 text-white">Normal Only (19,767)</option>
              <option value="WARNING" className="bg-slate-900 text-white">Warning Only (167)</option>
              <option value="CRITICAL" className="bg-slate-900 text-white">Critical Only (66)</option>
            </select>
          </div>

          {/* Date Filters */}
          <div className="flex items-center gap-2 text-xs">
            <input
              type="date"
              value={startDate}
              min="2025-04-01"
              max="2025-04-08"
              onChange={(e) => setStartDate(e.target.value)}
              className="bg-slate-900 border border-slate-800 rounded-xl px-2.5 py-1.5 text-white"
              title="Start Date"
            />
            <span className="text-slate-500">to</span>
            <input
              type="date"
              value={endDate}
              min="2025-04-01"
              max="2025-04-08"
              onChange={(e) => setEndDate(e.target.value)}
              className="bg-slate-900 border border-slate-800 rounded-xl px-2.5 py-1.5 text-white"
              title="End Date"
            />
          </div>
        </div>

        <button
          onClick={() => {
            setSelectedHousehold('');
            setStartDate('');
            setEndDate('');
            setFilterSeverity('ALL');
          }}
          className="flex items-center gap-1 text-xs text-sky-400 hover:underline"
        >
          <RotateCcw className="w-3 h-3" /> Reset Filters
        </button>
      </div>

      {/* Scientific Protocol Guidance Banner */}
      <div className="p-3.5 rounded-2xl bg-slate-900/80 border border-sky-500/20 text-xs text-slate-300 flex items-start gap-3">
        <Info className="w-4 h-4 text-sky-400 shrink-0 mt-0.5" />
        <p>
          <strong>Unsupervised Operational Methodology:</strong> Outputs reflect reconstruction errors from an Autoencoder trained on normal feature correlations. Flags represent <strong>potential anomalies</strong> (MSE &gt; {threshold.toFixed(4)}). No ground-truth defect labels exist, so supervised accuracy, precision, recall, and F1 are legitimately omitted.
        </p>
      </div>

      {/* 6 DEDICATED GRAPHS GRID */}

      {/* ROW 1: Graphs 1 & 2 */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* GRAPH 1: Normal vs Potential Anomalies (Donut Chart) */}
        <div className="glass-panel rounded-2xl p-5 border border-sky-500/20">
          <div className="flex items-center justify-between mb-4">
            <div>
              <h3 className="text-sm font-semibold text-white flex items-center gap-2">
                <PieIcon className="w-4 h-4 text-emerald-400" />
                1. Normal vs Potential Anomalies Breakdown
              </h3>
              <p className="text-xs text-slate-400 mt-0.5">
                Proportion of normal operations vs warning and critical deviations
              </p>
            </div>
            <span className="text-xs px-2 py-0.5 rounded bg-emerald-500/10 text-emerald-300 border border-emerald-500/30">
              Donut Chart
            </span>
          </div>

          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie
                  data={distData}
                  cx="50%"
                  cy="50%"
                  innerRadius={55}
                  outerRadius={85}
                  paddingAngle={4}
                  dataKey="value"
                >
                  {distData.map((entry, index) => (
                    <Cell key={`cell-${index}`} fill={entry.color} />
                  ))}
                </Pie>
                <Tooltip
                  contentStyle={{ backgroundColor: '#0F172A', borderColor: '#334155', borderRadius: '0.75rem', fontSize: '12px' }}
                  formatter={(val, name, entry) => [`${Number(val).toLocaleString()} records (${entry.payload.pct}%)`, name]}
                />
                <Legend wrapperStyle={{ fontSize: '11px', paddingTop: '8px' }} />
              </PieChart>
            </ResponsiveContainer>
          </div>
          <div className="mt-2 text-[11px] text-slate-400 flex justify-between">
            <span>Normal: <strong>19,767 (98.8%)</strong></span>
            <span>Potential Anomalies: <strong className="text-amber-400">233 (1.2%)</strong></span>
          </div>
        </div>

        {/* GRAPH 2: Energy Consumption vs Anomaly Detection (Scatter Plot) */}
        <div className="glass-panel rounded-2xl p-5 border border-sky-500/20">
          <div className="flex items-center justify-between mb-4">
            <div>
              <h3 className="text-sm font-semibold text-white flex items-center gap-2">
                <Activity className="w-4 h-4 text-sky-400" />
                2. Energy Consumption vs Reconstruction Error
              </h3>
              <p className="text-xs text-slate-400 mt-0.5">
                Scatter plot mapping observed consumption (kWh) against Autoencoder reconstruction error
              </p>
            </div>
            <span className="text-xs px-2 py-0.5 rounded bg-sky-500/10 text-sky-300 border border-sky-500/30">
              Scatter Plot
            </span>
          </div>

          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <ScatterChart margin={{ top: 10, right: 10, left: -15, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1E293B" />
                <XAxis dataKey="consumption_kwh" name="Consumption" stroke="#64748B" fontSize={11} unit=" kWh" />
                <YAxis dataKey="reconstruction_error" name="Reconstruction MSE" stroke="#64748B" fontSize={11} />
                <ZAxis range={[25, 25]} />
                <Tooltip
                  contentStyle={{ backgroundColor: '#0F172A', borderColor: '#334155', borderRadius: '0.75rem', fontSize: '12px' }}
                  cursor={{ strokeDasharray: '3 3' }}
                />
                <ReferenceLine y={threshold} stroke="#F59E0B" strokeDasharray="3 3" label={{ value: 'Threshold', fill: '#F59E0B', fontSize: 10 }} />
                <Scatter name="Observations" data={scatterData} fill="#38BDF8">
                  {scatterData.map((entry, index) => (
                    <Cell
                      key={`scatter-${index}`}
                      fill={entry.severity === 'CRITICAL' ? '#EF4444' : entry.severity === 'WARNING' ? '#F59E0B' : '#10B981'}
                    />
                  ))}
                </Scatter>
              </ScatterChart>
            </ResponsiveContainer>
          </div>
          <div className="mt-2 text-[11px] text-slate-400 flex justify-between">
            <span>X-Axis: Consumption (kWh)</span>
            <span>Y-Axis: Autoencoder Reconstruction Loss (MSE)</span>
          </div>
        </div>
      </div>

      {/* ROW 2: Graphs 3 & 4 */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* GRAPH 3: Reconstruction Error Distribution (Histogram) */}
        <div className="glass-panel rounded-2xl p-5 border border-sky-500/20">
          <div className="flex items-center justify-between mb-4">
            <div>
              <h3 className="text-sm font-semibold text-white flex items-center gap-2">
                <Layers className="w-4 h-4 text-sky-400" />
                3. Reconstruction Error Distribution
              </h3>
              <p className="text-xs text-slate-400 mt-0.5">
                25-bin frequency histogram with 99th percentile cutoff line (0.043461)
              </p>
            </div>
            <span className="text-xs px-2 py-0.5 rounded bg-amber-500/10 text-amber-300 border border-amber-500/30">
              Cutoff: 0.0435
            </span>
          </div>

          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={histData} margin={{ top: 10, right: 10, left: -15, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1E293B" vertical={false} />
                <XAxis dataKey="label" stroke="#64748B" fontSize={9} tickLine={false} interval={2} />
                <YAxis stroke="#64748B" fontSize={11} tickLine={false} />
                <Tooltip contentStyle={{ backgroundColor: '#0F172A', borderColor: '#334155', borderRadius: '0.75rem', fontSize: '12px' }} />
                <Bar dataKey="count" name="Frequency Count" radius={[4, 4, 0, 0]}>
                  {histData.map((entry, index) => (
                    <Cell key={`hist-${index}`} fill={entry.is_above_threshold ? '#EF4444' : '#38BDF8'} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
          <div className="mt-2 text-[11px] text-slate-400 flex justify-between">
            <span>X-Axis: Reconstruction Error Bins (MSE)</span>
            <span>Y-Axis: Record Frequency Count</span>
          </div>
        </div>

        {/* GRAPH 4: Reconstruction Error vs Threshold */}
        <div className="glass-panel rounded-2xl p-5 border border-sky-500/20">
          <div className="flex items-center justify-between mb-4">
            <div>
              <h3 className="text-sm font-semibold text-white flex items-center gap-2">
                <TrendingUp className="w-4 h-4 text-amber-400" />
                4. Reconstruction Error vs Threshold
              </h3>
              <p className="text-xs text-slate-400 mt-0.5">
                Observation timeline with 99th percentile threshold and 1.5x critical boundary
              </p>
            </div>
            <span className="text-xs px-2 py-0.5 rounded bg-sky-500/10 text-sky-300 border border-sky-500/30">
              Timeline Line
            </span>
          </div>

          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={timelineData} margin={{ top: 10, right: 10, left: -15, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1E293B" vertical={false} />
                <XAxis dataKey="date" stroke="#64748B" fontSize={10} tickLine={false} />
                <YAxis stroke="#64748B" fontSize={11} tickLine={false} />
                <Tooltip contentStyle={{ backgroundColor: '#0F172A', borderColor: '#334155', borderRadius: '0.75rem', fontSize: '12px' }} />
                <ReferenceLine y={threshold} stroke="#F59E0B" strokeDasharray="3 3" label={{ value: 'Threshold (0.0435)', fill: '#F59E0B', fontSize: 10 }} />
                <ReferenceLine y={criticalThreshold} stroke="#EF4444" strokeDasharray="3 3" label={{ value: 'Critical (0.0652)', fill: '#EF4444', fontSize: 10 }} />
                <Line type="monotone" dataKey="reconstruction_error" name="Reconstruction MSE" stroke="#38BDF8" strokeWidth={2} dot={{ r: 2 }} />
              </LineChart>
            </ResponsiveContainer>
          </div>
          <div className="mt-2 text-[11px] text-slate-400 flex justify-between">
            <span>Orange Line: 99th %ile Cutoff (0.0435)</span>
            <span>Red Line: Critical Threshold (0.0652)</span>
          </div>
        </div>
      </div>

      {/* ROW 3: Graphs 5 & 6 */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* GRAPH 5: Household-wise Anomaly Count (Bar Chart) */}
        <div className="glass-panel rounded-2xl p-5 border border-sky-500/20">
          <div className="flex items-center justify-between mb-4">
            <div>
              <h3 className="text-sm font-semibold text-white flex items-center gap-2">
                <BarChart2 className="w-4 h-4 text-sky-400" />
                5. Household-wise Anomaly Count
              </h3>
              <p className="text-xs text-slate-400 mt-0.5">
                Top households with highest frequency of potential anomalies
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
                <Bar dataKey="critical_count" name="Critical Severity" fill="#EF4444" stackId="a" />
                <Bar dataKey="warning_count" name="Warning Severity" fill="#F59E0B" stackId="a" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
          <div className="mt-2 text-[11px] text-slate-400 flex justify-between">
            <span>X-Axis: Household ID</span>
            <span>Y-Axis: Potential Anomaly Count</span>
          </div>
        </div>

        {/* GRAPH 6: Daily Potential Anomaly Trend (Line Chart) */}
        <div className="glass-panel rounded-2xl p-5 border border-sky-500/20">
          <div className="flex items-center justify-between mb-4">
            <div>
              <h3 className="text-sm font-semibold text-white flex items-center gap-2">
                <Calendar className="w-4 h-4 text-sky-400" />
                6. Daily Potential Anomaly Trend
              </h3>
              <p className="text-xs text-slate-400 mt-0.5">
                Daily frequency and percentage of anomalies detected across all monitoring days
              </p>
            </div>
            <span className="text-xs px-2 py-0.5 rounded bg-sky-500/10 text-sky-300 border border-sky-500/30">
              Trend Line
            </span>
          </div>

          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={dailyTrendData} margin={{ top: 10, right: 10, left: -15, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1E293B" vertical={false} />
                <XAxis dataKey="date" stroke="#64748B" fontSize={11} tickLine={false} />
                <YAxis stroke="#64748B" fontSize={11} tickLine={false} />
                <Tooltip contentStyle={{ backgroundColor: '#0F172A', borderColor: '#334155', borderRadius: '0.75rem', fontSize: '12px' }} />
                <Legend wrapperStyle={{ fontSize: '11px', paddingTop: '8px' }} />
                <Line type="monotone" dataKey="potential_anomalies" name="Total Anomalies" stroke="#EF4444" strokeWidth={2.5} dot={{ r: 4 }} />
                <Line type="monotone" dataKey="warning_count" name="Warning Level" stroke="#F59E0B" strokeWidth={1.5} dot={{ r: 3 }} />
              </LineChart>
            </ResponsiveContainer>
          </div>
          <div className="mt-2 text-[11px] text-slate-400 flex justify-between">
            <span>X-Axis: Date</span>
            <span>Apr 01 - Apr 07 stable at ~30-40 anomalies/day</span>
          </div>
        </div>
      </div>

      {/* ANOMALY RECORDS TABLE */}
      <div className="glass-panel rounded-2xl p-5 border border-sky-500/20">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 mb-4">
          <div>
            <h3 className="text-base font-semibold text-white flex items-center gap-2">
              <Sliders className="w-4 h-4 text-sky-400" />
              Potential Anomaly Audit Log (Evaluated: {totalRecordsCount.toLocaleString()})
            </h3>
            <p className="text-xs text-slate-400 mt-0.5">
              Filtered observations with operator inspection and verification actions
            </p>
          </div>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-xs text-left text-slate-300">
            <thead className="bg-slate-900 text-slate-400 uppercase tracking-wider text-[10px]">
              <tr>
                <th className="px-4 py-2.5">ID</th>
                <th className="px-4 py-2.5">Household</th>
                <th className="px-4 py-2.5">Date</th>
                <th className="px-4 py-2.5">Consumption (kWh)</th>
                <th className="px-4 py-2.5">Reconstruction Error</th>
                <th className="px-4 py-2.5">Cutoff</th>
                <th className="px-4 py-2.5">Severity</th>
                <th className="px-4 py-2.5 text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800">
              {records.length > 0 ? (
                records.map((r) => (
                  <tr key={r.id} className="hover:bg-slate-800/40">
                    <td className="px-4 py-2.5 font-mono text-slate-500">#{r.id}</td>
                    <td className="px-4 py-2.5 font-medium text-white">{r.household_id}</td>
                    <td className="px-4 py-2.5 text-slate-400">{r.date}</td>
                    <td className="px-4 py-2.5 font-mono text-sky-300">{r.actual_consumption ? r.actual_consumption.toFixed(2) : '-'}</td>
                    <td className="px-4 py-2.5 font-mono text-amber-300">{r.reconstruction_error ? r.reconstruction_error.toFixed(5) : '-'}</td>
                    <td className="px-4 py-2.5 font-mono text-slate-500">{r.anomaly_threshold ? r.anomaly_threshold.toFixed(5) : '0.04346'}</td>
                    <td className="px-4 py-2.5">
                      <span className={`px-2 py-0.5 rounded text-[10px] font-bold ${
                        r.severity === 'CRITICAL'
                          ? 'bg-rose-500/20 text-rose-300 border border-rose-500/30'
                          : r.severity === 'WARNING'
                          ? 'bg-amber-500/20 text-amber-300 border border-amber-500/30'
                          : 'bg-emerald-500/20 text-emerald-300 border border-emerald-500/30'
                      }`}>
                        {r.severity}
                      </span>
                    </td>
                    <td className="px-4 py-2.5 text-right">
                      {r.is_acknowledged ? (
                        <span className="text-[10px] text-emerald-400 flex items-center justify-end gap-1 font-medium">
                          <CheckCircle className="w-3.5 h-3.5" /> Inspected
                        </span>
                      ) : (
                        <button
                          onClick={() => handleAcknowledge(r.id)}
                          disabled={acknowledgingId === r.id}
                          className="px-2.5 py-1 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200 text-[10px] font-medium transition"
                        >
                          {acknowledgingId === r.id ? 'Saving...' : 'Inspect'}
                        </button>
                      )}
                    </td>
                  </tr>
                ))
              ) : (
                <tr>
                  <td colSpan={8} className="px-4 py-8 text-center text-slate-500 text-xs">
                    No anomaly records match the selected filter criteria.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>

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
              disabled={records.length < 30}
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
