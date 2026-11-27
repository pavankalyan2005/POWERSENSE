#!/usr/bin/env node
/**
 * PowerSense Unified Dev Server Runner
 * Automatically starts the FastAPI backend and React frontend.
 * - Prevents duplicate backend processes on port 8000
 * - Ensures the backend is ready before launching the frontend
 * - Manages both processes and cleans up child processes on exit
 */

import { spawn, execSync } from 'child_process';
import path from 'path';
import fs from 'fs';
import { fileURLToPath } from 'url';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);

// Locate project root and PowerSense directory
let powerSenseDir = path.resolve(__dirname, '..');
if (!fs.existsSync(path.join(powerSenseDir, 'backend', 'main.py'))) {
  if (fs.existsSync(path.join(powerSenseDir, 'PowerSense', 'backend', 'main.py'))) {
    powerSenseDir = path.join(powerSenseDir, 'PowerSense');
  }
}

const frontendDir = path.join(powerSenseDir, 'frontend');
const backendDir = path.join(powerSenseDir, 'backend');

const BACKEND_PORT = 8000;
const FRONTEND_PORT = 5173;

// Terminal colors
const cyan = (text) => `\x1b[36m${text}\x1b[0m`;
const magenta = (text) => `\x1b[35m${text}\x1b[0m`;
const blue = (text) => `\x1b[34m${text}\x1b[0m`;
const green = (text) => `\x1b[32m${text}\x1b[0m`;
const yellow = (text) => `\x1b[33m${text}\x1b[0m`;
const red = (text) => `\x1b[31m${text}\x1b[0m`;

console.log(cyan('==============================================================='));
console.log(cyan('  PowerSense: Smart Household Energy Intelligence System       '));
console.log(cyan('  Starting Unified Full-Stack Development Environment...       '));
console.log(cyan('==============================================================='));
console.log(`[PowerSense] Root directory: ${powerSenseDir}`);

let backendProcess = null;
let frontendProcess = null;
let isShuttingDown = false;

// 1. Check and clean up duplicate processes on port 8000
function cleanPort(port) {
  try {
    if (process.platform === 'win32') {
      const output = execSync(`netstat -ano -p tcp`, { encoding: 'utf8' });
      const lines = output.split('\n');
      for (const line of lines) {
        if (line.includes(`:${port}`) && line.includes('LISTENING')) {
          const parts = line.trim().split(/\s+/);
          const pid = parts[parts.length - 1];
          if (pid && pid !== '0' && pid !== `${process.pid}`) {
            console.log(yellow(`[PowerSense] Found existing process ${pid} on port ${port}. Terminating to prevent conflict...`));
            try {
              execSync(`taskkill /F /PID ${pid} /T`, { stdio: 'ignore' });
            } catch (e) {
              // Ignore if already gone
            }
          }
        }
      }
    } else {
      const pid = execSync(`lsof -t -i:${port}`, { encoding: 'utf8' }).trim();
      if (pid) {
        console.log(yellow(`[PowerSense] Terminating existing process ${pid} on port ${port}...`));
        execSync(`kill -9 ${pid}`, { stdio: 'ignore' });
      }
    }
  } catch (err) {
    // Port is free or command exited non-zero
  }
}

// 2. Poll Backend Health
async function waitForBackend(maxAttempts = 60, intervalMs = 1000) {
  const url = `http://127.0.0.1:${BACKEND_PORT}/api/health`;
  for (let i = 1; i <= maxAttempts; i++) {
    if (isShuttingDown) return false;
    try {
      const res = await fetch(url, { signal: AbortSignal.timeout(2000) });
      if (res.ok) {
        const data = await res.json();
        console.log(green(`\n[PowerSense] FastAPI Backend is healthy! (Records: ${data.total_records || 'ready'}, Status: ${data.status || 'OK'})`));
        return true;
      }
    } catch (e) {
      process.stdout.write(yellow('.'));
    }
    await new Promise((r) => setTimeout(r, intervalMs));
  }
  return false;
}

// 3. Start Backend Process
function startBackend() {
  cleanPort(BACKEND_PORT);

  console.log(magenta(`[Backend] Starting FastAPI server on port ${BACKEND_PORT}...`));
  const pythonCmd = process.platform === 'win32' ? 'python' : 'python3';
  
  const env = {
    ...process.env,
    PYTHONPATH: powerSenseDir + (process.env.PYTHONPATH ? path.delimiter + process.env.PYTHONPATH : ''),
    PYTHONUNBUFFERED: '1',
  };

  backendProcess = spawn(
    pythonCmd,
    ['-m', 'uvicorn', 'backend.main:app', '--host', '127.0.0.1', '--port', `${BACKEND_PORT}`, '--reload'],
    {
      cwd: powerSenseDir,
      env,
      stdio: ['ignore', 'pipe', 'pipe'],
      shell: false,
    }
  );

  backendProcess.stdout.on('data', (data) => {
    const lines = data.toString().trim().split('\n');
    lines.forEach((l) => {
      if (l.trim()) console.log(`${magenta('[Backend]')} ${l}`);
    });
  });

  backendProcess.stderr.on('data', (data) => {
    const lines = data.toString().trim().split('\n');
    lines.forEach((l) => {
      if (l.trim()) {
        if (l.includes('ERROR') || l.includes('Traceback')) {
          console.error(`${red('[Backend ERROR]')} ${l}`);
        } else {
          console.log(`${magenta('[Backend]')} ${l}`);
        }
      }
    });
  });

  backendProcess.on('exit', (code, signal) => {
    if (!isShuttingDown) {
      console.error(red(`[Backend] Process exited unexpectedly with code ${code || signal}`));
      cleanupAndExit(code || 1);
    }
  });

  backendProcess.on('error', (err) => {
    console.error(red(`[Backend] Failed to start backend: ${err.message}`));
    console.error(yellow(`[Backend] Ensure Python 3.10+ is installed and 'uvicorn' is available.`));
    cleanupAndExit(1);
  });
}

// 4. Start Frontend Process
function startFrontend() {
  console.log(blue(`[Frontend] Starting React Vite dev server on port ${FRONTEND_PORT}...`));
  
  const npmCmd = process.platform === 'win32' ? 'npm.cmd' : 'npm';

  frontendProcess = spawn(
    npmCmd,
    ['run', 'dev', '--', '--port', `${FRONTEND_PORT}`, '--host'],
    {
      cwd: frontendDir,
      stdio: ['ignore', 'pipe', 'pipe'],
      shell: true,
    }
  );

  frontendProcess.stdout.on('data', (data) => {
    const lines = data.toString().trim().split('\n');
    lines.forEach((l) => {
      if (l.trim()) console.log(`${blue('[Frontend]')} ${l}`);
    });
  });

  frontendProcess.stderr.on('data', (data) => {
    const lines = data.toString().trim().split('\n');
    lines.forEach((l) => {
      if (l.trim()) console.log(`${blue('[Frontend]')} ${l}`);
    });
  });

  frontendProcess.on('exit', (code, signal) => {
    if (!isShuttingDown) {
      console.log(yellow(`[Frontend] Exited with code ${code || signal}`));
      cleanupAndExit(code || 0);
    }
  });
}

// 5. Graceful Cleanup
function cleanupAndExit(code = 0) {
  if (isShuttingDown) return;
  isShuttingDown = true;
  console.log(yellow('\n[PowerSense] Shutting down services cleanly...'));

  if (backendProcess && !backendProcess.killed) {
    if (process.platform === 'win32') {
      try {
        execSync(`taskkill /F /PID ${backendProcess.pid} /T`, { stdio: 'ignore' });
      } catch (e) {}
    } else {
      backendProcess.kill('SIGTERM');
    }
  }

  if (frontendProcess && !frontendProcess.killed) {
    if (process.platform === 'win32') {
      try {
        execSync(`taskkill /F /PID ${frontendProcess.pid} /T`, { stdio: 'ignore' });
      } catch (e) {}
    } else {
      frontendProcess.kill('SIGTERM');
    }
  }

  setTimeout(() => process.exit(code), 500);
}

process.on('SIGINT', () => cleanupAndExit(0));
process.on('SIGTERM', () => cleanupAndExit(0));

// Execution pipeline
async function main() {
  startBackend();
  process.stdout.write(cyan('[PowerSense] Waiting for backend initialization'));
  const ready = await waitForBackend();
  if (!ready) {
    console.error(red('\n[PowerSense] Backend health check timed out. Could not start frontend.'));
    cleanupAndExit(1);
    return;
  }

  startFrontend();
  console.log(green('\n==============================================================='));
  console.log(green('  PowerSense Dashboard is LIVE!                                '));
  console.log(green(`  Frontend URL: http://localhost:${FRONTEND_PORT}                      `));
  console.log(green(`  Backend API:  http://127.0.0.1:${BACKEND_PORT}                      `));
  console.log(green(`  API Docs:     http://127.0.0.1:${BACKEND_PORT}/docs                 `));
  console.log(green(`  WebSocket:    ws://127.0.0.1:${BACKEND_PORT}/ws/live                `));
  console.log(green('===============================================================\n'));
}

main().catch((err) => {
  console.error(red(`[PowerSense] Fatal initialization error: ${err.message}`));
  cleanupAndExit(1);
});
