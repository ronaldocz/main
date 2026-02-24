const API_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';

function getToken(): string | null {
  if (typeof window === 'undefined') return null;
  return localStorage.getItem('tf_token');
}

async function request<T>(
  path: string,
  options: RequestInit = {}
): Promise<T> {
  const token = getToken();
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    ...(options.headers as Record<string, string> || {}),
  };
  if (token) {
    headers['Authorization'] = `Bearer ${token}`;
  }

  const res = await fetch(`${API_URL}${path}`, { ...options, headers });

  if (res.status === 401) {
    if (typeof window !== 'undefined') {
      localStorage.removeItem('tf_token');
      window.location.href = '/login';
    }
    throw new Error('Unauthorized');
  }

  if (!res.ok) {
    const err = await res.text();
    throw new Error(err || res.statusText);
  }

  return res.json();
}

export const api = {
  // Auth
  login: (username: string, password: string) =>
    request<{ access_token: string }>(`/api/auth/login?username=${encodeURIComponent(username)}&password=${encodeURIComponent(password)}`, { method: 'POST' }),

  // Dashboard
  getSummary: () => request<import('./types').DashboardSummary>('/api/dashboard/summary'),
  getPnLChart: (range = '30D') => request<import('./types').PnLDataPoint[]>(`/api/dashboard/pnl-chart?range=${range}`),
  getMonthly: () => request<import('./types').MonthlyStats[]>('/api/dashboard/monthly'),
  getByTag: () => request<import('./types').TagStats[]>('/api/dashboard/by-tag'),

  // Trades
  getTrades: (status?: string) => request<import('./types').Trade[]>(`/api/trades${status ? `?status=${status}` : ''}`),
  getActiveTrades: () => request<import('./types').Trade[]>('/api/trades/active'),
  getTrade: (id: string) => request<import('./types').TradeDetail>(`/api/trades/${id}`),
  closeTrade: (id: string, percentage = 100) =>
    request(`/api/trades/${id}/close`, { method: 'POST', body: JSON.stringify({ percentage }) }),
  updateTradeSL: (id: string, new_sl_price: number) =>
    request(`/api/trades/${id}/sl`, { method: 'PUT', body: JSON.stringify({ new_sl_price }) }),
  cancelTrade: (id: string) => request(`/api/trades/${id}`, { method: 'DELETE' }),

  // Settings
  getSettings: () => request<import('./types').UserSettings>('/api/settings'),
  updateSettings: (data: Partial<import('./types').UserSettings> & { bybit_api_key?: string; bybit_api_secret?: string }) =>
    request<import('./types').UserSettings>('/api/settings', { method: 'PUT', body: JSON.stringify(data) }),
  testBybit: () => request<{ success: boolean; testnet: boolean }>('/api/settings/test-bybit', { method: 'POST' }),

  // Signals
  getSignals: (page = 1, intent?: string) =>
    request<import('./types').SignalListResponse>(`/api/signals?page=${page}${intent ? `&intent=${intent}` : ''}`),
  getFlaggedSignals: () => request<import('./types').SignalLogItem[]>('/api/signals/flagged'),
  executeSignal: (id: string) => request(`/api/signals/${id}/execute`, { method: 'POST' }),
  dismissSignal: (id: string) => request(`/api/signals/${id}/dismiss`, { method: 'POST' }),

  // System
  getHealth: () => request<{ status: string; database: string; engine: string }>('/api/health'),
  getTradingStatus: () => request<{ running: boolean }>('/api/trading/status'),
  startTrading: () => request('/api/trading/start', { method: 'POST' }),
  stopTrading: () => request('/api/trading/stop', { method: 'POST' }),
};
