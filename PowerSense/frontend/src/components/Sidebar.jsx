import React from 'react';
import {
  LayoutDashboard,
  TrendingUp,
  AlertTriangle,
  Bell,
  BarChart3,
  Database,
  Cpu,
  Settings,
  Zap,
  Activity,
  Radio
} from 'lucide-react';

export default function Sidebar({ currentPage, setCurrentPage, wsConnected, wsState, mode, alertCount, backendReady = true }) {
  const status = !backendReady ? 'WAITING' : (wsState?.status || (wsConnected ? 'CONNECTED' : 'DISCONNECTED'));
  const lastTime = wsState?.lastMessageTime ? new Date(wsState.lastMessageTime).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' }) : null;
  const lastConnected = wsState?.lastConnectedTime ? new Date(wsState.lastConnectedTime).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' }) : null;

  // Determine badge styling and label per WebSocket lifecycle requirements
  let badgeLabel = 'DISCONNECTED';
  let badgeColor = 'text-slate-400';
  let dotColor = 'bg-slate-500';

  if (!backendReady || status === 'WAITING') {
    badgeLabel = 'WAITING FOR BACKEND';
    badgeColor = 'text-amber-300';
    dotColor = 'bg-amber-400 animate-pulse';
  } else if (status === 'CONNECTED') {
    badgeLabel = 'CONNECTED';
    badgeColor = 'text-emerald-400';
    dotColor = 'bg-emerald-400 animate-ping';
  } else if (status === 'CONNECTING') {
    badgeLabel = 'CONNECTING';
    badgeColor = 'text-sky-400';
    dotColor = 'bg-sky-400 animate-pulse';
  } else if (status === 'RECONNECTING') {
    const retryNum = wsState?.retryCount ? ` (#${wsState.retryCount})` : '';
    badgeLabel = `RECONNECTING${retryNum}`;
    badgeColor = 'text-amber-400';
    dotColor = 'bg-amber-400 animate-pulse';
  } else if (status === 'ERROR') {
    badgeLabel = 'ERROR';
    badgeColor = 'text-rose-400';
    dotColor = 'bg-rose-500';
  } else {
    badgeLabel = 'DISCONNECTED';
    badgeColor = 'text-slate-400';
    dotColor = 'bg-slate-500';
  }

  const navItems = [
    { id: 'dashboard', label: 'Dashboard', icon: LayoutDashboard },
    { id: 'forecasting', label: 'Energy Forecasting', icon: TrendingUp },
    { id: 'anomalies', label: 'Anomaly Detection', icon: AlertTriangle },
    { id: 'alerts', label: 'Alerts & History', icon: Bell, badge: alertCount > 0 ? alertCount : null },
    { id: 'analytics', label: 'Energy Analytics', icon: BarChart3 },
    { id: 'dataset', label: 'Data Management', icon: Database },
    { id: 'models', label: 'Model Performance', icon: Cpu },
    { id: 'settings', label: 'Settings', icon: Settings },
  ];

  return (
    <aside className="w-64 glass-panel border-r border-sky-500/20 flex flex-col justify-between h-screen sticky top-0 z-30 select-none">
      <div>
        {/* Brand Logo & Name */}
        <div className="p-5 flex items-center gap-3 border-b border-sky-500/15">
          <div className="w-10 h-10 rounded-xl bg-gradient-to-tr from-sky-500 to-blue-600 flex items-center justify-center shadow-lg shadow-sky-500/30">
            <Zap className="w-6 h-6 text-white" />
          </div>
          <div>
            <h1 className="text-xl font-bold tracking-tight text-white flex items-center gap-1.5">
              Power<span className="text-sky-400">Sense</span>
            </h1>
            <p className="text-[10px] text-sky-400/80 font-medium uppercase tracking-wider">
              Smart Energy AI
            </p>
          </div>
        </div>

        {/* Navigation Links */}
        <nav className="p-3 space-y-1 mt-2">
          {navItems.map((item) => {
            const Icon = item.icon;
            const isActive = currentPage === item.id;
            return (
              <button
                key={item.id}
                onClick={() => setCurrentPage(item.id)}
                className={`w-full flex items-center justify-between px-3.5 py-2.5 rounded-xl font-medium text-sm transition-all duration-200 ${
                  isActive
                    ? 'bg-sky-500/20 text-sky-300 border border-sky-500/40 shadow-md shadow-sky-500/10'
                    : 'text-slate-400 hover:text-slate-200 hover:bg-slate-800/50'
                }`}
              >
                <div className="flex items-center gap-3">
                  <Icon className={`w-4 h-4 ${isActive ? 'text-sky-400' : 'text-slate-400'}`} />
                  <span>{item.label}</span>
                </div>
                {item.badge && (
                  <span className="px-2 py-0.5 text-xs font-semibold rounded-full bg-rose-500/20 text-rose-400 border border-rose-500/30 animate-pulse">
                    {item.badge}
                  </span>
                )}
              </button>
            );
          })}
        </nav>
      </div>

      {/* Footer Info & Connection Pill */}
      <div className="p-4 border-t border-sky-500/15 space-y-2 bg-slate-950/40">
        <div className="flex flex-col gap-1 text-xs px-2 py-1.5 rounded-lg bg-slate-900/80 border border-slate-800">
          <div className="flex items-center justify-between">
            <span className="text-slate-400 flex items-center gap-1.5">
              <Radio className="w-3.5 h-3.5 text-sky-400" />
              Live Stream
            </span>
            <span className={`flex items-center gap-1.5 font-medium ${badgeColor}`}>
              <span className={`w-2 h-2 rounded-full ${dotColor}`} />
              {badgeLabel}
            </span>
          </div>

          <div className="flex items-center justify-between text-[10px] text-slate-400 pt-0.5 border-t border-slate-800/60">
            <span>
              {status === 'CONNECTED'
                ? (lastTime ? `Last tick: ${lastTime}` : `Conn: ${lastConnected || 'Active'}`)
                : (lastConnected ? `Last Conn: ${lastConnected}` : 'Standby (REST Active)')}
            </span>
            {wsState?.retryCount > 0 && status === 'RECONNECTING' && (
              <span className="text-amber-400 font-mono">Attempt #{wsState.retryCount}</span>
            )}
          </div>

          {wsState?.lastError && status !== 'CONNECTED' && (
            <div className="text-[9px] text-rose-400/90 leading-tight pt-0.5 font-mono line-clamp-1" title={wsState.lastError}>
              {wsState.lastError}
            </div>
          )}
        </div>

        <div className="px-2 text-[10px] text-slate-400 flex flex-col gap-0.5 border-t border-slate-800/80 pt-2">
          <div className="flex justify-between font-medium text-slate-300">
            <span>household_energy_under_1MB.xlsx</span>
            <span className="text-sky-400 font-mono">20,000</span>
          </div>
          <div className="flex justify-between text-[9px] text-slate-500">
            <span>12,857 Homes • Apr 01 - 08</span>
            <span className="text-emerald-400">Validated</span>
          </div>
        </div>
      </div>
    </aside>
  );
}
