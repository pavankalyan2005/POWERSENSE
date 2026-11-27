import React from 'react';

export default function MetricCard({
  title,
  value,
  unit = '',
  subtitle,
  icon: Icon,
  badge,
  status = 'default', // 'default', 'success', 'warning', 'danger'
  glow = false
}) {
  const statusStyles = {
    default: {
      border: 'border-sky-500/20',
      badge: 'bg-sky-500/15 text-sky-400 border-sky-500/30',
      iconBg: 'bg-sky-500/15 text-sky-400',
    },
    success: {
      border: 'border-emerald-500/30',
      badge: 'bg-emerald-500/15 text-emerald-400 border-emerald-500/30',
      iconBg: 'bg-emerald-500/15 text-emerald-400',
    },
    warning: {
      border: 'border-amber-500/30',
      badge: 'bg-amber-500/15 text-amber-400 border-amber-500/30',
      iconBg: 'bg-amber-500/15 text-amber-400',
    },
    danger: {
      border: 'border-rose-500/40',
      badge: 'bg-rose-500/15 text-rose-400 border-rose-500/30',
      iconBg: 'bg-rose-500/15 text-rose-400',
    },
  };

  const style = statusStyles[status] || statusStyles.default;

  return (
    <div
      className={`glass-panel rounded-2xl p-5 relative overflow-hidden transition-all duration-300 hover:translate-y-[-2px] ${
        style.border
      } ${glow ? 'glass-panel-glow' : ''}`}
    >
      <div className="flex items-start justify-between">
        <div>
          <span className="text-xs font-medium text-slate-400 uppercase tracking-wider">{title}</span>
          <div className="mt-2 flex items-baseline gap-1.5">
            <span className="text-2xl font-bold tracking-tight text-white font-mono">{value}</span>
            {unit && <span className="text-sm font-medium text-slate-400">{unit}</span>}
          </div>
          {subtitle && <p className="mt-1 text-xs text-slate-500">{subtitle}</p>}
        </div>

        {Icon && (
          <div className={`p-3 rounded-xl ${style.iconBg} shadow-inner`}>
            <Icon className="w-5 h-5" />
          </div>
        )}
      </div>

      {badge && (
        <div className="mt-3 flex items-center gap-2">
          <span className={`text-[11px] px-2 py-0.5 rounded-full font-medium border ${style.badge}`}>
            {badge}
          </span>
        </div>
      )}
    </div>
  );
}
