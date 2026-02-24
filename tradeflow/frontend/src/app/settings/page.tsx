'use client';

import { useEffect, useState } from 'react';
import { api } from '@/lib/api';
import type { UserSettings } from '@/lib/types';
import { CheckCircle, XCircle, Loader2 } from 'lucide-react';

export default function SettingsPage() {
  const [settings, setSettings] = useState<UserSettings | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [saveMsg, setSaveMsg] = useState('');

  // Form state
  const [apiKey, setApiKey] = useState('');
  const [apiSecret, setApiSecret] = useState('');
  const [testnet, setTestnet] = useState(true);
  const [paperTrading, setPaperTrading] = useState(true);
  const [tradingEnabled, setTradingEnabled] = useState(false);
  const [maxAlloc, setMaxAlloc] = useState(10);
  const [maxConcurrent, setMaxConcurrent] = useState(5);
  const [maxDailyLoss, setMaxDailyLoss] = useState(20);
  const [autoBreakeven, setAutoBreakeven] = useState(false);
  const [entryStrategy, setEntryStrategy] = useState('SINGLE_LIMIT');
  const [tpDist, setTpDist] = useState([25, 25, 25, 25]);

  const [bybitTestResult, setBybitTestResult] = useState<{success: boolean} | null>(null);
  const [testingBybit, setTestingBybit] = useState(false);

  useEffect(() => {
    api.getSettings().then((s) => {
      setSettings(s);
      setTestnet(s.bybit_testnet);
      setPaperTrading(s.paper_trading);
      setTradingEnabled(s.trading_enabled);
      setMaxAlloc(s.max_allocation_pct);
      setMaxConcurrent(s.max_concurrent_trades);
      setMaxDailyLoss(s.max_daily_loss_pct);
      setAutoBreakeven(s.auto_breakeven);
      setEntryStrategy(s.entry_strategy);
      setTpDist(s.tp_distribution);
    }).catch(() => {}).finally(() => setLoading(false));
  }, []);

  const save = async (patch: Partial<UserSettings> & { bybit_api_key?: string; bybit_api_secret?: string }) => {
    setSaving(true);
    setSaveMsg('');
    try {
      await api.updateSettings(patch);
      setSaveMsg('Saved');
      setTimeout(() => setSaveMsg(''), 2000);
    } catch (e) {
      setSaveMsg('Error saving');
    } finally {
      setSaving(false);
    }
  };

  const testBybit = async () => {
    setTestingBybit(true);
    setBybitTestResult(null);
    try {
      const result = await api.testBybit();
      setBybitTestResult(result);
    } catch {
      setBybitTestResult({ success: false });
    } finally {
      setTestingBybit(false);
    }
  };

  const tpSum = tpDist.reduce((a, b) => a + b, 0);

  if (loading) return <div className="text-muted-foreground">Loading...</div>;

  return (
    <div className="space-y-6 max-w-2xl">
      <h1 className="text-2xl font-bold">Settings</h1>

      {saveMsg && (
        <div className={`px-4 py-2 rounded-lg text-sm ${saveMsg === 'Saved' ? 'bg-green-400/10 text-green-400' : 'bg-red-400/10 text-red-400'}`}>
          {saveMsg}
        </div>
      )}

      {/* Section 1: Bybit */}
      <section className="bg-card border border-border rounded-lg p-5 space-y-4">
        <h2 className="font-semibold text-base">Bybit Connection</h2>
        <div className="space-y-3">
          <div>
            <label className="text-sm text-muted-foreground">API Key</label>
            <input
              type="password"
              value={apiKey}
              onChange={(e) => setApiKey(e.target.value)}
              placeholder="Enter new API key..."
              className="mt-1 w-full px-3 py-2 text-sm bg-secondary border border-border rounded-lg focus:outline-none focus:ring-1 focus:ring-primary"
            />
          </div>
          <div>
            <label className="text-sm text-muted-foreground">API Secret</label>
            <input
              type="password"
              value={apiSecret}
              onChange={(e) => setApiSecret(e.target.value)}
              placeholder="Enter new API secret..."
              className="mt-1 w-full px-3 py-2 text-sm bg-secondary border border-border rounded-lg focus:outline-none focus:ring-1 focus:ring-primary"
            />
          </div>
          <div className="flex items-center justify-between">
            <label className="text-sm text-muted-foreground">Use Testnet</label>
            <button
              onClick={() => setTestnet(!testnet)}
              className={`relative w-11 h-6 rounded-full transition-colors ${testnet ? 'bg-primary' : 'bg-border'}`}
            >
              <span className={`absolute top-0.5 left-0.5 w-5 h-5 bg-white rounded-full transition-transform ${testnet ? 'translate-x-5' : 'translate-x-0'}`} />
            </button>
          </div>
        </div>
        <div className="flex gap-2">
          <button
            onClick={() => save({ bybit_api_key: apiKey || undefined, bybit_api_secret: apiSecret || undefined, bybit_testnet: testnet })}
            disabled={saving}
            className="px-4 py-2 text-sm bg-primary text-primary-foreground rounded-lg hover:bg-primary/90 disabled:opacity-50"
          >
            Save
          </button>
          <button
            onClick={testBybit}
            disabled={testingBybit}
            className="px-4 py-2 text-sm bg-secondary rounded-lg hover:bg-secondary/80"
          >
            {testingBybit ? <Loader2 className="h-4 w-4 animate-spin" /> : 'Test Connection'}
          </button>
          {bybitTestResult && (
            bybitTestResult.success
              ? <CheckCircle className="h-5 w-5 text-green-400 self-center" />
              : <XCircle className="h-5 w-5 text-red-400 self-center" />
          )}
        </div>
      </section>

      {/* Section 2: Risk Management */}
      <section className="bg-card border border-border rounded-lg p-5 space-y-4">
        <h2 className="font-semibold text-base">Risk Management</h2>
        <div className="space-y-4">
          <div>
            <div className="flex justify-between text-sm mb-1">
              <label className="text-muted-foreground">Max allocation per trade</label>
              <span className="font-medium">{maxAlloc}%</span>
            </div>
            <input type="range" min={1} max={25} value={maxAlloc}
              onChange={(e) => setMaxAlloc(Number(e.target.value))}
              className="w-full accent-primary" />
          </div>
          <div>
            <label className="text-sm text-muted-foreground">Max concurrent trades</label>
            <input
              type="number" min={1} max={20} value={maxConcurrent}
              onChange={(e) => setMaxConcurrent(Number(e.target.value))}
              className="mt-1 w-24 px-3 py-1.5 text-sm bg-secondary border border-border rounded-lg focus:outline-none focus:ring-1 focus:ring-primary"
            />
          </div>
          <div>
            <div className="flex justify-between text-sm mb-1">
              <label className="text-muted-foreground">Max daily loss</label>
              <span className="font-medium">{maxDailyLoss}%</span>
            </div>
            <input type="range" min={5} max={50} value={maxDailyLoss}
              onChange={(e) => setMaxDailyLoss(Number(e.target.value))}
              className="w-full accent-primary" />
          </div>
          <div className="flex items-center justify-between">
            <label className="text-sm text-muted-foreground">Auto breakeven after TP1</label>
            <button
              onClick={() => setAutoBreakeven(!autoBreakeven)}
              className={`relative w-11 h-6 rounded-full transition-colors ${autoBreakeven ? 'bg-primary' : 'bg-border'}`}
            >
              <span className={`absolute top-0.5 left-0.5 w-5 h-5 bg-white rounded-full transition-transform ${autoBreakeven ? 'translate-x-5' : 'translate-x-0'}`} />
            </button>
          </div>
        </div>
        <button
          onClick={() => save({ max_allocation_pct: maxAlloc, max_concurrent_trades: maxConcurrent, max_daily_loss_pct: maxDailyLoss, auto_breakeven: autoBreakeven })}
          disabled={saving}
          className="px-4 py-2 text-sm bg-primary text-primary-foreground rounded-lg hover:bg-primary/90 disabled:opacity-50"
        >
          Save
        </button>
      </section>

      {/* Section 3: Trade Execution */}
      <section className="bg-card border border-border rounded-lg p-5 space-y-4">
        <h2 className="font-semibold text-base">Trade Execution</h2>
        <div className="space-y-4">
          <div>
            <label className="text-sm text-muted-foreground">Entry strategy</label>
            <select
              value={entryStrategy}
              onChange={(e) => setEntryStrategy(e.target.value)}
              className="mt-1 w-full px-3 py-2 text-sm bg-secondary border border-border rounded-lg focus:outline-none focus:ring-1 focus:ring-primary"
            >
              <option value="SINGLE_LIMIT">Single Limit Order (midpoint)</option>
              <option value="SPLIT_RANGE">Split Range (3 orders)</option>
              <option value="MARKET_IF_IN_RANGE">Market if in Range, else Limit</option>
            </select>
          </div>

          <div>
            <label className="text-sm text-muted-foreground">TP Distribution (%)</label>
            <p className={`text-xs mt-0.5 ${tpSum === 100 ? 'text-green-400' : 'text-red-400'}`}>
              Sum: {tpSum}% {tpSum !== 100 && '(must be 100)'}
            </p>
            <div className="flex gap-2 mt-2">
              {tpDist.map((val, i) => (
                <div key={i} className="flex-1">
                  <label className="text-xs text-muted-foreground">TP{i + 1}</label>
                  <input
                    type="number" min={0} max={100} value={val}
                    onChange={(e) => {
                      const next = [...tpDist];
                      next[i] = Number(e.target.value);
                      setTpDist(next);
                    }}
                    className="mt-1 w-full px-2 py-1.5 text-sm bg-secondary border border-border rounded-lg focus:outline-none focus:ring-1 focus:ring-primary"
                  />
                </div>
              ))}
            </div>
          </div>

          <div className="flex items-center justify-between">
            <label className="text-sm text-muted-foreground">Paper Trading</label>
            <button
              onClick={() => setPaperTrading(!paperTrading)}
              className={`relative w-11 h-6 rounded-full transition-colors ${paperTrading ? 'bg-yellow-400' : 'bg-border'}`}
            >
              <span className={`absolute top-0.5 left-0.5 w-5 h-5 bg-white rounded-full transition-transform ${paperTrading ? 'translate-x-5' : 'translate-x-0'}`} />
            </button>
          </div>

          <div className="flex items-center justify-between border-t border-border pt-3">
            <div>
              <label className="text-sm font-medium">Trading Enabled</label>
              <p className="text-xs text-muted-foreground">Master switch for trade execution</p>
            </div>
            <button
              onClick={() => {
                if (!tradingEnabled && !confirm('Enable live trading? Make sure your settings are correct.')) return;
                setTradingEnabled(!tradingEnabled);
              }}
              className={`relative w-11 h-6 rounded-full transition-colors ${tradingEnabled ? 'bg-green-400' : 'bg-border'}`}
            >
              <span className={`absolute top-0.5 left-0.5 w-5 h-5 bg-white rounded-full transition-transform ${tradingEnabled ? 'translate-x-5' : 'translate-x-0'}`} />
            </button>
          </div>
        </div>
        <button
          onClick={() => save({ entry_strategy: entryStrategy, tp_distribution: tpDist, paper_trading: paperTrading, trading_enabled: tradingEnabled })}
          disabled={saving || tpSum !== 100}
          className="px-4 py-2 text-sm bg-primary text-primary-foreground rounded-lg hover:bg-primary/90 disabled:opacity-50"
        >
          Save
        </button>
      </section>
    </div>
  );
}
