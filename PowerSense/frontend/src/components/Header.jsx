import React, { useState } from 'react';
import {
  Play,
  Pause,
  Square,
  FastForward,
  Activity,
  Zap,
  DollarSign,
  Layers,
  Flame,
  CheckCircle2,
  AlertCircle
} from 'lucide-react';
import api from '../services/api';

export default function Header({ currentMode, setCurrentMode, replayStatus, setReplayStatus, tariffRate }) {
  const [speed, setSpeed] = useState(replayStatus?.speed || 1.0);
  const [loadingAction, setLoadingAction] = useState(false);

  const handleStartReplay = async () => {
    try {
      setLoadingAction(true);
      const res = await api.startReplay(speed);
      setReplayStatus(res.data);
      setCurrentMode('REPLAY');
    } catch (err) {
      console.error(err);
    } finally {
      setLoadingAction(false);
    }
  };

  const handlePauseReplay = async () => {
    try {
      setLoadingAction(true);
      const res = await api.pauseReplay();
      setReplayStatus(res.data);
    } catch (err) {
      console.error(err);
    } finally {
      setLoadingAction(false);
    }
  };

  const handleResumeReplay = async () => {
    try {
      setLoadingAction(true);
      const res = await api.resumeReplay();
      setReplayStatus(res.data);
    } catch (err) {
      console.error(err);
    } finally {
      setLoadingAction(false);
    }
  };

  const handleStopReplay = async () => {
    try {
      setLoadingAction(true);
      const res = await api.stopReplay();
      setReplayStatus(res.data);
    } catch (err) {
      console.error(err);
    } finally {
      setLoadingAction(false);
    }
  };

  const handleSpeedChange = async (newSpeed) => {
    setSpeed(newSpeed);
    if (replayStatus?.is_running) {
      try {
        const res = await api.setReplaySpeed(newSpeed);
        setReplayStatus(res.data);
      } catch (e) {
        console.error(e);
      }
    }
  };

  return (
    <header className="glass-panel border-b border-sky-500/20 px-6 py-3 sticky top-0 z-20 flex flex-wrap items-center justify-between gap-4">
      {/* Title & Mode Badges */}
      <div>
        <div className="flex items-center gap-3">
          <h2 className="text-lg font-bold text-white tracking-tight">PowerSense</h2>
          <span className="text-xs px-2.5 py-0.5 rounded-full font-medium bg-sky-500/10 text-sky-400 border border-sky-500/30">
            {currentMode === 'REPLAY' && 'MODE 2: HISTORICAL REPLAY'}
            {currentMode === 'SMART_METER' && 'MODE 3: LIVE SMART METER'}
            {currentMode === 'HISTORICAL' && 'MODE 1: HISTORICAL DATA'}
          </span>
        </div>
        <p className="text-xs text-slate-400 hidden sm:block">
          Smart Household Energy Intelligence System • Deep Learning Analytics
        </p>
      </div>

      {/* Mode Switcher Tabs */}
      <div className="flex items-center bg-slate-900/90 p-1 rounded-xl border border-slate-800">
        <button
          onClick={() => setCurrentMode('HISTORICAL')}
          className={`px-3 py-1.5 rounded-lg text-xs font-medium transition-all ${
            currentMode === 'HISTORICAL'
              ? 'bg-sky-500 text-white shadow-sm'
              : 'text-slate-400 hover:text-white'
          }`}
        >
          Historical (20k Records)
        </button>
        <button
          onClick={() => setCurrentMode('REPLAY')}
          className={`px-3 py-1.5 rounded-lg text-xs font-medium transition-all ${
            currentMode === 'REPLAY'
              ? 'bg-sky-500 text-white shadow-sm'
              : 'text-slate-400 hover:text-white'
          }`}
        >
          Live Replay
        </button>
        <button
          onClick={() => setCurrentMode('SMART_METER')}
          className={`px-3 py-1.5 rounded-lg text-xs font-medium transition-all ${
            currentMode === 'SMART_METER'
              ? 'bg-sky-500 text-white shadow-sm'
              : 'text-slate-400 hover:text-white'
          }`}
        >
          Smart Meter API
        </button>
      </div>

      {/* Replay Controls & Tariff Pill */}
      <div className="flex items-center gap-3">
        {/* Replay Speed & Buttons */}
        <div className="flex items-center gap-1.5 bg-slate-900/80 px-2.5 py-1 rounded-xl border border-sky-500/20">
          <span className="text-[11px] text-slate-400 font-medium mr-1 flex items-center gap-1">
            <FastForward className="w-3 h-3 text-sky-400" />
            Replay:
          </span>

          {!replayStatus?.is_running ? (
            <button
              onClick={handleStartReplay}
              disabled={loadingAction}
              className="p-1.5 rounded-lg bg-emerald-500/20 text-emerald-400 hover:bg-emerald-500/30 transition border border-emerald-500/30"
              title="Start Historical Stream Replay"
            >
              <Play className="w-3.5 h-3.5 fill-current" />
            </button>
          ) : replayStatus.is_paused ? (
            <button
              onClick={handleResumeReplay}
              disabled={loadingAction}
              className="p-1.5 rounded-lg bg-emerald-500/20 text-emerald-400 hover:bg-emerald-500/30 transition border border-emerald-500/30"
              title="Resume Replay"
            >
              <Play className="w-3.5 h-3.5 fill-current" />
            </button>
          ) : (
            <button
              onClick={handlePauseReplay}
              disabled={loadingAction}
              className="p-1.5 rounded-lg bg-amber-500/20 text-amber-400 hover:bg-amber-500/30 transition border border-amber-500/30"
              title="Pause Replay"
            >
              <Pause className="w-3.5 h-3.5 fill-current" />
            </button>
          )}

          {replayStatus?.is_running && (
            <button
              onClick={handleStopReplay}
              disabled={loadingAction}
              className="p-1.5 rounded-lg bg-rose-500/20 text-rose-400 hover:bg-rose-500/30 transition border border-rose-500/30"
              title="Stop Replay"
            >
              <Square className="w-3.5 h-3.5 fill-current" />
            </button>
          )}

          {/* Speed Selector */}
          <div className="flex items-center gap-1 ml-1 pl-1 border-l border-slate-800">
            {[1, 5, 20].map((s) => (
              <button
                key={s}
                onClick={() => handleSpeedChange(s)}
                className={`text-[10px] px-1.5 py-0.5 rounded font-mono font-medium transition ${
                  speed === s
                    ? 'bg-sky-500 text-white'
                    : 'text-slate-400 hover:text-slate-200 bg-slate-800/60'
                }`}
              >
                {s}x
              </button>
            ))}
          </div>
        </div>

        {/* Tariff indicator */}
        <div className="hidden lg:flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-slate-900/80 border border-slate-800 text-xs">
          <DollarSign className="w-3.5 h-3.5 text-emerald-400" />
          <span className="text-slate-400">Tariff:</span>
          <span className="font-semibold text-emerald-400">${tariffRate.toFixed(2)}/kWh</span>
        </div>
      </div>
    </header>
  );
}
