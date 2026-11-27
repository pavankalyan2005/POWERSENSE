/**
 * PowerSense API Client
 * Connects frontend to the FastAPI backend.
 */

import axios from 'axios';

const getApiBaseUrl = () => {
  if (typeof window !== 'undefined' && window.location) {
    const proto = window.location.protocol; // 'http:' or 'https:'
    const host = window.location.hostname || 'localhost';
    const port = window.location.port;
    const isLocalDev = (host === 'localhost' || host === '127.0.0.1') && (port === '5173' || port === '5174' || port === '3000');
    
    // In local development with Vite dev server, connect to local FastAPI backend on 8000
    if (isLocalDev) {
      if (import.meta.env?.VITE_API_BASE_URL) {
        return import.meta.env.VITE_API_BASE_URL;
      }
      const apiPort = import.meta.env?.VITE_API_PORT || '8000';
      return `${proto}//${host}:${apiPort}`;
    }

    // In production (Railway, Docker, or deployed web origin), always use same origin
    return window.location.origin;
  }
  return '';
};

const API_BASE_URL = getApiBaseUrl();

const client = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    'Content-Type': 'application/json',
  },
  timeout: 30000,
});

// Development Console Logging Interceptors
client.interceptors.request.use(
  (config) => {
    if (import.meta.env.DEV) {
      console.log(`[PowerSense API Req] ${config.method?.toUpperCase()} ${config.url}`, config.params || '');
    }
    return config;
  },
  (error) => {
    console.error('[PowerSense API Request Error]', error);
    return Promise.reject(error);
  }
);

client.interceptors.response.use(
  (response) => {
    if (import.meta.env.DEV) {
      const dataLen = Array.isArray(response.data?.data) ? response.data.data.length : (Array.isArray(response.data) ? response.data.length : 'obj');
      console.log(`[PowerSense API 200] ${response.config.method?.toUpperCase()} ${response.config.url} (items: ${dataLen})`);
    }
    return response;
  },
  (error) => {
    console.error(
      `[PowerSense API FAILED] ${error.config?.method?.toUpperCase()} ${error.config?.url}:`,
      error.message,
      error.response?.status,
      error.response?.data || 'Server unreachable at http://localhost:8000'
    );
    return Promise.reject(error);
  }
);

export const api = {
  // Health & Service Readiness
  getHealth: () => client.get('/api/health'),

  // Readings & IoT Smart Meter
  submitReading: (data) => client.post('/api/readings', data),
  getReadings: (params) => client.get('/api/readings', { params }),
  getLatestReading: () => client.get('/api/readings/latest'),
  getHouseholds: (limit = 100) => client.get('/api/readings/households', { params: { limit } }),

  // Forecasting
  getForecast: (params) => client.get('/api/forecast', { params }),

  // Anomalies
  getAnomalies: (params) => client.get('/api/anomalies', { params }),
  acknowledgeAnomaly: (id) => client.post(`/api/anomalies/${id}/acknowledge`),

  // Alerts
  getAlerts: (params) => client.get('/api/alerts', { params }),
  getAlertsSummary: () => client.get('/api/alerts/summary'),
  acknowledgeAlert: (id) => client.post(`/api/alerts/${id}/acknowledge`),
  acknowledgeAllAlerts: () => client.post('/api/alerts/acknowledge-all'),
  generateAlerts: () => client.post('/api/alerts/generate'),

  // Dataset
  getDatasetStatus: () => client.get('/api/dataset/status'),
  revalidateDataset: () => client.post('/api/dataset/revalidate'),
  downloadDataset: () => client.post('/api/dataset/revalidate'),
  preprocessDataset: () => client.post('/api/dataset/revalidate'),
  uploadDatasetFile: (formData) => client.post('/api/dataset/upload', formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
  }),
  previewDataset: (type = 'readings', limit = 15) => client.get('/api/dataset/preview', { params: { type, limit } }),

  // Models
  getModelStatus: () => client.get('/api/models/status'),
  trainModels: (data) => client.post('/api/models/train', data),
  getModelMetrics: () => client.get('/api/models/metrics'),

  // Analytics
  getAnalytics: (timeframe = 'weekly', params = {}) => client.get('/api/analytics', { params: { timeframe, ...params } }),

  // Replay
  getReplayStatus: () => client.get('/api/replay/status'),
  startReplay: (speed = 1.0, startIndex = 0) => client.post('/api/replay/start', { speed, start_index: startIndex }),
  pauseReplay: () => client.post('/api/replay/pause'),
  resumeReplay: () => client.post('/api/replay/resume'),
  stopReplay: () => client.post('/api/replay/stop'),
  setReplaySpeed: (speed) => client.post('/api/replay/speed', null, { params: { speed } }),

  // Settings
  getSettings: () => client.get('/api/settings'),
  updateSettings: (data) => client.post('/api/settings', data),

  // Dedicated Charts Endpoints
  // Module 1: Forecasting Charts
  getForecastHistoryChart: (params) => client.get('/api/charts/forecast/history', { params }),
  getForecastComparisonChart: (params) => client.get('/api/charts/forecast/comparison', { params }),
  getFutureForecastChart: (params) => client.get('/api/charts/forecast/future', { params }),
  getForecastHouseholdsChart: (params) => client.get('/api/charts/forecast/households', { params }),
  getForecastErrorChart: (params) => client.get('/api/charts/forecast/error', { params }),
  getForecastPerformanceChart: () => client.get('/api/charts/forecast/performance'),

  // Module 2: Anomaly Charts
  getAnomaliesDistributionChart: (params) => client.get('/api/charts/anomalies/distribution', { params }),
  getAnomaliesScatterChart: (params) => client.get('/api/charts/anomalies/scatter', { params }),
  getAnomaliesHistogramChart: () => client.get('/api/charts/anomalies/reconstruction-histogram'),
  getAnomaliesTimelineChart: (params) => client.get('/api/charts/anomalies/reconstruction-timeline', { params }),
  getAnomaliesHouseholdsChart: (params) => client.get('/api/charts/anomalies/households', { params }),
  getAnomaliesDailyTrendChart: () => client.get('/api/charts/anomalies/daily-trend'),

  // Module 3: Alert Charts
  getAlertsSeverityChart: (params) => client.get('/api/charts/alerts/severity', { params }),
  getAlertsTrendChart: () => client.get('/api/charts/alerts/trend'),
  getAlertsHouseholdsChart: (params) => client.get('/api/charts/alerts/households', { params }),
  getAlertsCategoriesChart: () => client.get('/api/charts/alerts/categories'),
  getAlertsPeakComparisonChart: (params) => client.get('/api/charts/alerts/peak-comparison', { params }),
  getAlertsStatusChart: () => client.get('/api/charts/alerts/status'),

  // Module 4: Analytics Charts
  getAnalyticsDistributionChart: (params) => client.get('/api/charts/analytics/distribution', { params }),
  getAnalyticsDailyChart: () => client.get('/api/charts/analytics/daily'),
  getAnalyticsHouseholdsChart: (params) => client.get('/api/charts/analytics/households', { params }),
  getAnalyticsAcComparisonChart: () => client.get('/api/charts/analytics/ac-comparison'),
  getAnalyticsHouseholdSizeChart: () => client.get('/api/charts/analytics/household-size'),
  getAnalyticsTemperatureChart: () => client.get('/api/charts/analytics/temperature'),
  getAnalyticsPeakAnalysisChart: () => client.get('/api/charts/analytics/peak-analysis'),
  getModelPerformanceChart: () => client.get('/api/charts/models/performance'),

  // Main Dashboard Overview Charts & Summary
  getDashboardSummary: () => client.get('/api/dashboard/summary'),
  getDashboardOverviewCharts: () => client.get('/api/charts/dashboard/overview'),

  // Direct REST Endpoints (Step 3 specification)
  getDailyAnalytics: () => client.get('/api/analytics/daily'),
  getHouseholdAnalytics: (params) => client.get('/api/analytics/households', { params }),
  getAcComparisonAnalytics: () => client.get('/api/analytics/ac-comparison'),
  getTemperatureAnalytics: () => client.get('/api/analytics/temperature'),
  getPeakHoursAnalytics: () => client.get('/api/analytics/peak-hours'),
  getForecastHistory: (params) => client.get('/api/forecast/history', { params }),
  getForecastComparison: (params) => client.get('/api/forecast/comparison', { params }),
  getAnomaliesDistribution: (params) => client.get('/api/anomalies/distribution', { params }),
  getAnomaliesReconstruction: () => client.get('/api/anomalies/reconstruction'),
  getAlertsSeverity: (params) => client.get('/api/alerts/severity', { params }),
  getAlertsTrend: () => client.get('/api/alerts/trend'),
};

export default api;
