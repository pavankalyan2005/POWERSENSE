/**
 * PowerSense WebSocket Service
 * Subscribes to real-time live telemetry, predictions, and alerts at ws://<host>:<port>/ws/live
 * Implements a reliable 5-state lifecycle:
 * - CONNECTING
 * - CONNECTED
 * - DISCONNECTED
 * - RECONNECTING
 * - ERROR
 *
 * Features:
 * - Automatic reconnection with exponential backoff and maximum delay cap (never stops after 10 attempts)
 * - Automatic reset of retry counters upon successful connection
 * - Guard against duplicate connections
 * - Heartbeat ping-pong monitoring
 * - Tracks last successful connection time and last message time
 * - Clean teardown on unmount
 */

export const WS_STATUS = {
  CONNECTING: 'CONNECTING',
  CONNECTED: 'CONNECTED',
  DISCONNECTED: 'DISCONNECTED',
  RECONNECTING: 'RECONNECTING',
  ERROR: 'ERROR',
};

class WebSocketService {
  constructor() {
    this.ws = null;
    this.listeners = new Set();
    this.statusListeners = new Set();
    this.status = WS_STATUS.DISCONNECTED;
    this.lastConnectedTime = null;
    this.lastMessageTime = null;
    this.lastError = null;
    this.retryCount = 0;
    this.baseDelay = 1000;   // 1s
    this.maxDelay = 10000;   // 10s max backoff delay
    this.reconnectTimer = null;
    this.heartbeatTimer = null;
    this.isExplicitDisconnect = false;
  }

  getWsUrl() {
    // 1. Explicit full WS URL from env
    if (import.meta.env?.VITE_WS_URL) {
      return import.meta.env.VITE_WS_URL;
    }

    // 2. Base WS URL from env (e.g. ws://localhost:8000)
    if (import.meta.env?.VITE_WS_BASE_URL) {
      const base = import.meta.env.VITE_WS_BASE_URL.replace(/\/+$/, '');
      return `${base}/ws/live`;
    }

    // 3. Fallback derived from VITE_API_BASE_URL
    if (import.meta.env?.VITE_API_BASE_URL) {
      const apiUrl = import.meta.env.VITE_API_BASE_URL.replace(/\/+$/, '');
      const wsUrl = apiUrl.replace(/^http:/i, 'ws:').replace(/^https:/i, 'wss:');
      return `${wsUrl}/ws/live`;
    }

    // 4. Dynamic derivation from window.location for local dev & production
    if (typeof window !== 'undefined' && window.location) {
      const isSecure = window.location.protocol === 'https:';
      const wsProto = isSecure ? 'wss:' : 'ws:';
      const hostname = window.location.hostname || 'localhost';
      const port = window.location.port;

      // If local dev server (port 5173, 5174, 3000), backend is on port 8000
      if (port === '5173' || port === '5174' || port === '3000' || !port) {
        const wsPort = import.meta.env?.VITE_WS_PORT || '8000';
        return `${wsProto}//${hostname}:${wsPort}/ws/live`;
      }

      // Production deployment where frontend & backend share host/proxy
      return `${wsProto}//${window.location.host}/ws/live`;
    }

    return 'ws://localhost:8000/ws/live';
  }

  connect() {
    // Avoid creating multiple or overlapping connections
    if (this.ws && (this.ws.readyState === WebSocket.OPEN || this.ws.readyState === WebSocket.CONNECTING)) {
      console.log('[PowerSense WebSocket] Connection already active or in progress.');
      return;
    }

    // Clear any pending reconnect timer
    if (this.reconnectTimer) {
      clearTimeout(this.reconnectTimer);
      this.reconnectTimer = null;
    }

    this.isExplicitDisconnect = false;
    const url = this.getWsUrl();

    // Set state: RECONNECTING if retrying, else CONNECTING
    if (this.retryCount > 0) {
      this.status = WS_STATUS.RECONNECTING;
    } else {
      this.status = WS_STATUS.CONNECTING;
      this.lastError = null;
    }
    this.notifyStatus();

    console.log(`[PowerSense WebSocket] Connecting to ${url} (status: ${this.status}, retry: #${this.retryCount})`);

    try {
      this.ws = new WebSocket(url);

      this.ws.onopen = () => {
        // Crucial: Only display CONNECTED when onopen actually fires
        this.status = WS_STATUS.CONNECTED;
        this.retryCount = 0;
        this.lastConnectedTime = new Date();
        this.lastError = null;
        console.log(`[PowerSense WebSocket] Connection successfully established with ${url}`);
        this.notifyStatus();
        this.startHeartbeat();
      };

      this.ws.onmessage = (event) => {
        try {
          const payload = JSON.parse(event.data);
          this.lastMessageTime = new Date();

          // Handle server PONG frames
          if (payload.type === 'PONG') {
            return;
          }

          this.notifyListeners(payload);
          this.notifyStatus();
        } catch (e) {
          console.warn('[PowerSense WebSocket] Failed to parse message frame:', e);
        }
      };

      this.ws.onclose = (event) => {
        console.log(`[PowerSense WebSocket] Closed (code: ${event.code}, reason: ${event.reason || 'none'}, clean: ${event.wasClean})`);
        this.stopHeartbeat();
        this.ws = null;

        if (this.isExplicitDisconnect) {
          this.status = WS_STATUS.DISCONNECTED;
          this.notifyStatus();
          return;
        }

        // Automatic persistent reconnection: continues retrying while app is active
        this.status = WS_STATUS.RECONNECTING;
        this.lastError = `Live stream disconnected (code: ${event.code}). Auto-reconnecting attempt #${this.retryCount + 1}...`;
        this.notifyStatus();
        this.scheduleReconnect();
      };

      this.ws.onerror = (err) => {
        const errMsg = `WebSocket connection error on ${url}. Verify backend server is running on port 8000.`;
        this.lastError = errMsg;
        this.status = WS_STATUS.ERROR;
        console.warn('[PowerSense WebSocket] Error event:', errMsg);
        this.notifyStatus();
      };
    } catch (e) {
      this.lastError = `Socket instantiation error: ${e.message}`;
      this.status = WS_STATUS.ERROR;
      console.warn('[PowerSense WebSocket] Connection exception:', e);
      this.notifyStatus();
      this.scheduleReconnect();
    }
  }

  scheduleReconnect() {
    if (this.reconnectTimer || this.isExplicitDisconnect) return;

    this.retryCount += 1;
    // Exponential backoff capped at maxDelay (10s)
    const delay = Math.min(
      this.baseDelay * Math.pow(1.5, Math.min(this.retryCount - 1, 8)),
      this.maxDelay
    );

    console.log(`[PowerSense WebSocket] Scheduling auto-reconnect attempt #${this.retryCount} in ${Math.round(delay)}ms...`);

    this.reconnectTimer = setTimeout(() => {
      this.reconnectTimer = null;
      this.connect();
    }, delay);
  }

  startHeartbeat() {
    this.stopHeartbeat();
    this.heartbeatTimer = setInterval(() => {
      if (this.ws && this.ws.readyState === WebSocket.OPEN) {
        try {
          this.ws.send(JSON.stringify({ type: 'PING', timestamp: Date.now() }));
        } catch (e) {
          console.warn('[PowerSense WebSocket] Heartbeat transmit error:', e);
        }
      }
    }, 25000); // 25s keepalive
  }

  stopHeartbeat() {
    if (this.heartbeatTimer) {
      clearInterval(this.heartbeatTimer);
      this.heartbeatTimer = null;
    }
  }

  subscribe(callback) {
    this.listeners.add(callback);
    return () => this.listeners.delete(callback);
  }

  subscribeStatus(callback) {
    this.statusListeners.add(callback);
    // Immediately notify with current state
    const state = this.getState();
    callback(state.isConnected, state);
    return () => this.statusListeners.delete(callback);
  }

  getState() {
    return {
      status: this.status,
      isConnected: this.status === WS_STATUS.CONNECTED,
      lastConnectedTime: this.lastConnectedTime,
      lastMessageTime: this.lastMessageTime,
      lastError: this.lastError,
      retryCount: this.retryCount,
      url: this.getWsUrl()
    };
  }

  notifyListeners(data) {
    this.listeners.forEach((cb) => {
      try {
        cb(data);
      } catch (e) {
        console.error('Error in WS message callback:', e);
      }
    });
  }

  notifyStatus() {
    const state = this.getState();
    this.statusListeners.forEach((cb) => {
      try {
        cb(state.isConnected, state);
      } catch (e) {
        console.error('Error in WS status callback:', e);
      }
    });
  }

  disconnect() {
    this.isExplicitDisconnect = true;
    this.stopHeartbeat();
    if (this.reconnectTimer) {
      clearTimeout(this.reconnectTimer);
      this.reconnectTimer = null;
    }
    if (this.ws) {
      try {
        this.ws.close();
      } catch (e) {}
      this.ws = null;
    }
    this.status = WS_STATUS.DISCONNECTED;
    this.notifyStatus();
    console.log('[PowerSense WebSocket] Disconnected and resources cleaned up.');
  }
}

export const wsService = new WebSocketService();
export default wsService;
