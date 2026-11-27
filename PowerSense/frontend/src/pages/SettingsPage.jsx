import React, { useState, useEffect } from 'react';
import {
  Settings,
  DollarSign,
  Zap,
  Sliders,
  Send,
  Code,
  CheckCircle,
  Copy,
  Radio,
  Cpu
} from 'lucide-react';
import api from '../services/api';

export default function SettingsPage({ tariffRate, setTariffRate }) {
  const [tariffInput, setTariffInput] = useState(tariffRate.toString());
  const [replaySpeed, setReplaySpeed] = useState(1.0);
  const [criticalRatio, setCriticalRatio] = useState(1.5);
  const [saveMessage, setSaveMessage] = useState(null);

  // Smart Meter Simulator Form State
  const [meterPower, setMeterPower] = useState('2.45');
  const [meterVoltage, setMeterVoltage] = useState('230.5');
  const [meterCurrent, setMeterCurrent] = useState('10.6');
  const [meterSub1, setMeterSub1] = useState('0.0');
  const [meterSub2, setMeterSub2] = useState('15.0');
  const [meterSub3, setMeterSub3] = useState('32.0');
  const [meterDeviceId, setMeterDeviceId] = useState('SMART_METER_LAB_01');
  const [meterResponse, setMeterResponse] = useState(null);
  const [isSubmittingMeter, setIsSubmittingMeter] = useState(false);

  useEffect(() => {
    api.getSettings()
      .then((res) => {
        if (res.data) {
          setTariffInput(String(res.data.tariff_rate || 0.25));
          setReplaySpeed(res.data.default_replay_speed || 1.0);
          setCriticalRatio(res.data.critical_threshold_ratio || 1.5);
        }
      })
      .catch((err) => console.error(err));
  }, []);

  const handleSaveSettings = async (e) => {
    e.preventDefault();
    try {
      const parsedTariff = parseFloat(tariffInput);
      const res = await api.updateSettings({
        tariff_rate: parsedTariff,
        default_replay_speed: parseFloat(replaySpeed),
        critical_threshold_ratio: parseFloat(criticalRatio)
      });
      setTariffRate(parsedTariff);
      setSaveMessage('System settings updated successfully.');
      setTimeout(() => setSaveMessage(null), 4000);
    } catch (err) {
      setSaveMessage('Error updating settings: ' + err.message);
    }
  };

  const handleSimulateSmartMeter = async (e) => {
    e.preventDefault();
    setIsSubmittingMeter(true);
    try {
      const payload = {
        device_id: meterDeviceId,
        timestamp: new Date().toISOString(),
        active_power: parseFloat(meterPower),
        voltage: parseFloat(meterVoltage),
        current: parseFloat(meterCurrent),
        sub_metering_1: parseFloat(meterSub1),
        sub_metering_2: parseFloat(meterSub2),
        sub_metering_3: parseFloat(meterSub3)
      };

      const res = await api.submitReading(payload);
      setMeterResponse(res.data);
    } catch (err) {
      setMeterResponse({ error: err.message });
    } finally {
      setIsSubmittingMeter(false);
    }
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-white flex items-center gap-2">
          <Settings className="w-6 h-6 text-sky-400" />
          System Settings & IoT Device Connectivity
        </h1>
        <p className="text-xs text-slate-400 mt-1">
          Configure financial tariffs, notification sensitivities, and integrate external smart meter hardware
        </p>
      </div>

      {saveMessage && (
        <div className="p-3.5 rounded-xl bg-emerald-500/10 border border-emerald-500/30 text-xs text-emerald-300 flex items-center justify-between">
          <span>{saveMessage}</span>
          <button onClick={() => setSaveMessage(null)} className="text-slate-400 hover:text-white">✕</button>
        </div>
      )}

      {/* Settings Grid */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Tariff & General System Config */}
        <div className="glass-panel rounded-2xl p-5 border border-sky-500/20">
          <h3 className="text-base font-semibold text-white mb-1 flex items-center gap-2">
            <DollarSign className="w-4 h-4 text-emerald-400" />
            Tariff & Threshold Configuration
          </h3>
          <p className="text-xs text-slate-400 mb-5">
            Parameters controlling energy cost estimation and anomaly alerts
          </p>

          <form onSubmit={handleSaveSettings} className="space-y-4 text-xs">
            <div>
              <label className="block text-slate-300 font-medium mb-1.5">
                Electricity Tariff Rate ($ per kWh)
              </label>
              <div className="relative">
                <span className="absolute left-3 top-2.5 text-slate-500 font-bold">$</span>
                <input
                  type="number"
                  step="0.01"
                  min="0.01"
                  max="5.00"
                  value={tariffInput}
                  onChange={(e) => setTariffInput(e.target.value)}
                  className="w-full bg-slate-900 border border-slate-800 rounded-xl pl-8 pr-3 py-2 text-white font-mono focus:outline-none focus:border-sky-500"
                />
              </div>
              <p className="mt-1 text-[11px] text-slate-500">
                Applied to integrated active energy (kWh) across dashboards. Note: Estimates are mathematical and not official bills.
              </p>
            </div>

            <div>
              <label className="block text-slate-300 font-medium mb-1.5">
                Critical Anomaly Multiplier (Ratio over threshold)
              </label>
              <input
                type="number"
                step="0.1"
                min="1.1"
                max="5.0"
                value={criticalRatio}
                onChange={(e) => setCriticalRatio(Number(e.target.value))}
                className="w-full bg-slate-900 border border-slate-800 rounded-xl px-3 py-2 text-white font-mono focus:outline-none focus:border-sky-500"
              />
              <p className="mt-1 text-[11px] text-slate-500">
                Reconstruction error exceeding threshold × {criticalRatio} escalates from WARNING to CRITICAL alert.
              </p>
            </div>

            <button
              type="submit"
              className="px-4 py-2 rounded-xl bg-sky-500 hover:bg-sky-400 text-white font-semibold transition"
            >
              Save Configuration
            </button>
          </form>
        </div>

        {/* MODE 3: Smart Meter IoT Simulator */}
        <div className="glass-panel rounded-2xl p-5 border border-sky-500/20">
          <div className="flex items-center justify-between mb-1">
            <h3 className="text-base font-semibold text-white flex items-center gap-2">
              <Radio className="w-4 h-4 text-sky-400" />
              MODE 3: Smart Meter IoT Simulator
            </h3>
            <span className="text-[10px] px-2 py-0.5 rounded-full bg-sky-500/10 text-sky-400 border border-sky-500/30">
              POST /api/readings
            </span>
          </div>
          <p className="text-xs text-slate-400 mb-4">
            Simulate an external smart meter pushing live physical readings to the backend
          </p>

          <form onSubmit={handleSimulateSmartMeter} className="space-y-3 text-xs">
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-slate-400 mb-1">Device ID</label>
                <input
                  type="text"
                  value={meterDeviceId}
                  onChange={(e) => setMeterDeviceId(e.target.value)}
                  className="w-full bg-slate-900 border border-slate-800 rounded-lg px-2.5 py-1.5 text-white font-mono"
                />
              </div>

              <div>
                <label className="block text-slate-400 mb-1">Active Power (kW)</label>
                <input
                  type="number"
                  step="0.01"
                  value={meterPower}
                  onChange={(e) => setMeterPower(e.target.value)}
                  className="w-full bg-slate-900 border border-slate-800 rounded-lg px-2.5 py-1.5 text-white font-mono"
                />
              </div>
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-slate-400 mb-1">Voltage (V)</label>
                <input
                  type="number"
                  step="0.1"
                  value={meterVoltage}
                  onChange={(e) => setMeterVoltage(e.target.value)}
                  className="w-full bg-slate-900 border border-slate-800 rounded-lg px-2.5 py-1.5 text-white font-mono"
                />
              </div>

              <div>
                <label className="block text-slate-400 mb-1">Current (A)</label>
                <input
                  type="number"
                  step="0.1"
                  value={meterCurrent}
                  onChange={(e) => setMeterCurrent(e.target.value)}
                  className="w-full bg-slate-900 border border-slate-800 rounded-lg px-2.5 py-1.5 text-white font-mono"
                />
              </div>
            </div>

            <div className="grid grid-cols-3 gap-2">
              <div>
                <label className="block text-slate-400 mb-1">Sub 1: Kitchen</label>
                <input
                  type="number"
                  value={meterSub1}
                  onChange={(e) => setMeterSub1(e.target.value)}
                  className="w-full bg-slate-900 border border-slate-800 rounded-lg px-2 py-1 text-white font-mono text-[11px]"
                />
              </div>
              <div>
                <label className="block text-slate-400 mb-1">Sub 2: Laundry</label>
                <input
                  type="number"
                  value={meterSub2}
                  onChange={(e) => setMeterSub2(e.target.value)}
                  className="w-full bg-slate-900 border border-slate-800 rounded-lg px-2 py-1 text-white font-mono text-[11px]"
                />
              </div>
              <div>
                <label className="block text-slate-400 mb-1">Sub 3: Climate</label>
                <input
                  type="number"
                  value={meterSub3}
                  onChange={(e) => setMeterSub3(e.target.value)}
                  className="w-full bg-slate-900 border border-slate-800 rounded-lg px-2 py-1 text-white font-mono text-[11px]"
                />
              </div>
            </div>

            <button
              type="submit"
              disabled={isSubmittingMeter}
              className="w-full py-2 rounded-xl bg-emerald-500/20 hover:bg-emerald-500/30 text-emerald-300 border border-emerald-500/30 font-semibold transition flex items-center justify-center gap-2"
            >
              <Send className="w-3.5 h-3.5" />
              Transmit Live Meter Reading (POST)
            </button>
          </form>

          {meterResponse && (
            <div className="mt-3 p-2.5 rounded-lg bg-slate-900/90 border border-slate-800 text-[11px] font-mono text-slate-300 max-h-28 overflow-y-auto">
              <pre>{JSON.stringify(meterResponse, null, 2)}</pre>
            </div>
          )}
        </div>
      </div>

      {/* IoT Integration Code Reference */}
      <div className="glass-panel rounded-2xl p-5 border border-sky-500/20">
        <h3 className="text-base font-semibold text-white mb-2 flex items-center gap-2">
          <Code className="w-4 h-4 text-sky-400" />
          IoT Smart Meter Integration Guide (cURL & Python)
        </h3>
        <p className="text-xs text-slate-400 mb-3">
          Configure physical smart meters, edge microcontrollers (ESP32 / Raspberry Pi), or home energy gateways to stream telemetry:
        </p>

        <div className="bg-slate-950 p-4 rounded-xl border border-slate-800 text-xs font-mono text-sky-300 overflow-x-auto">
          <code>{`curl -X POST http://localhost:8000/api/readings \\
  -H "Content-Type: application/json" \\
  -d '{
    "device_id": "SMART_METER_01",
    "timestamp": "${new Date().toISOString()}",
    "active_power": 2.45,
    "reactive_power": 0.12,
    "voltage": 230.5,
    "current": 10.6,
    "sub_metering_1": 0.0,
    "sub_metering_2": 15.0,
    "sub_metering_3": 32.0
  }'`}</code>
        </div>
      </div>
    </div>
  );
}
