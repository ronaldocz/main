'use client';

import { useState, useEffect } from 'react';
import { BarChart2, TrendingUp, Award, Wallet, Activity, Power } from 'lucide-react';
import { SummaryCard } from '@/components/SummaryCard';
import { PerformanceChart } from '@/components/PerformanceChart';
import { api } from '@/lib/api';
import type { DashboardSummary, PnLDataPoint, MonthlyStats, Trade } from '@/lib/types';

export default function DashboardPage() {
  const [summary, setSummary] = useState<DashboardSummary | null>(null);
  const [chartData, setChartData] = useState<PnLDataPoint[]>([]);
  const [monthly, setMonthly] = useState<MonthlyStats[]>([]);
  const [recentTrades, setRecentTrades] = useState<Trade[]>([]);
  const [chartRange, setChartRange] = useState('30D');
  const [engineRunning, setEngineRunning] = useState(false);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    loadData();
    const interval = setInterval(loadData, 30000);
    return () => clearInterval(interval);
  }, []);

  useEffect(() => {
    api.getPnLChart(chartRange).then(setChartData).catch(() => {});
  }, [chartRange]);

  async function loadData() {
    try {
      const [sum, chart, mon, trades, status] = await Promise.all([
        api.getSummary(),
        api.getPnLChart(chartRange),
        api.getMonthly(),
        api.getTrades('CLOSED'),
        api.getTradingStatus(),
      ]);
      setSummary(sum);
      setChartData(chart);
      setMonthly(mon.slice(-6));
      setRecentTrades(trades.slice(0, 10));
      setEngineRunning(status.running);
    } catch {
      // Handle auth redirect in api.ts
    } finally {
      setLoading(false);
    }
  }

  const toggleEngine = async () => {
    try {
      if (engineRunning) {
        await api.stopTrading();
        setEngineRunning(false);
      } else {
        await api.startTrading();
        setEngineRunning(true);
      }
    } catch {}
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="text-muted-foreground">Loading...</div>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-bold">Dashboard</h1>
        <button
          onClick={toggleEngine}
          className={`flex items-center gap-2 px-4 py-2 rounded-lg text-sm font-medium transition-colors ${
            engineRunning
              ? 'bg-green-400/10 text-green-400 hover:bg-green-400/20'
              : 'bg-red-400/10 text-red-400 hover:bg-red-400/20'
          }`}
        >
          <Power className="h-4 w-4" />
          {engineRunning ? 'Engine Running' : 'Engine Stopped'}
        </button>
      </div>

      {/* Summary Cards */}
      <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-5 gap-4">
        <SummaryCard
          title="Total PnL"
          value={`$${(summary?.total_pnl ?? 0).toFixed(2)}`}
          icon={<BarChart2 className="h-4 w-4" />}
          positive={(summary?.total_pnl ?? 0) > 0}
          negative={(summary?.total_pnl ?? 0) < 0}
        />
        <SummaryCard
          title="Win Rate"
          value={`${(summary?.win_rate ?? 0).toFixed(1)}%`}
          icon={<Award className="h-4 w-4" />}
          positive={(summary?.win_rate ?? 0) >= 50}
          negative={(summary?.win_rate ?? 0) < 50}
        />
        <SummaryCard
          title="Wins / Losses"
          value={`${summary?.wins ?? 0}W / ${summary?.losses ?? 0}L`}
          subValue={`${summary?.total_closed ?? 0} total trades`}
          icon={<TrendingUp className="h-4 w-4" />}
        />
        <SummaryCard
          title="Active Trades"
          value={summary?.active_trades ?? 0}
          icon={<Activity className="h-4 w-4" />}
        />
        <SummaryCard
          title="Engine"
          value={engineRunning ? 'Running' : 'Stopped'}
          icon={<Power className="h-4 w-4" />}
          positive={engineRunning}
          negative={!engineRunning}
        />
      </div>

      {/* Charts */}
      <PerformanceChart
        data={chartData}
        currentRange={chartRange}
        onRangeChange={setChartRange}
      />

      {/* Bottom panels */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Recent trades */}
        <div className="bg-card border border-border rounded-lg">
          <div className="p-4 border-b border-border">
            <h3 className="font-semibold">Recent Trades</h3>
          </div>
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-border bg-secondary/20">
                <th className="text-left px-4 py-2 text-muted-foreground font-medium">Symbol</th>
                <th className="text-left px-4 py-2 text-muted-foreground font-medium">Dir</th>
                <th className="text-right px-4 py-2 text-muted-foreground font-medium">PnL</th>
              </tr>
            </thead>
            <tbody>
              {recentTrades.map((trade) => (
                <tr key={trade.id} className="border-b border-border last:border-0">
                  <td className="px-4 py-2 font-mono">{trade.symbol}</td>
                  <td className="px-4 py-2">
                    <span className={trade.direction === 'LONG' ? 'text-green-400' : 'text-red-400'}>
                      {trade.direction}
                    </span>
                  </td>
                  <td className={`px-4 py-2 text-right font-mono ${
                    (trade.pnl ?? 0) >= 0 ? 'text-green-400' : 'text-red-400'
                  }`}>
                    {trade.pnl != null ? `$${trade.pnl.toFixed(2)}` : '—'}
                  </td>
                </tr>
              ))}
              {recentTrades.length === 0 && (
                <tr>
                  <td colSpan={3} className="px-4 py-6 text-center text-muted-foreground">
                    No trades yet
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>

        {/* Monthly breakdown */}
        <div className="bg-card border border-border rounded-lg">
          <div className="p-4 border-b border-border">
            <h3 className="font-semibold">Monthly Performance</h3>
          </div>
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-border bg-secondary/20">
                <th className="text-left px-4 py-2 text-muted-foreground font-medium">Month</th>
                <th className="text-right px-4 py-2 text-muted-foreground font-medium">Trades</th>
                <th className="text-right px-4 py-2 text-muted-foreground font-medium">W/L</th>
                <th className="text-right px-4 py-2 text-muted-foreground font-medium">PnL</th>
              </tr>
            </thead>
            <tbody>
              {monthly.map((m) => (
                <tr key={m.month} className="border-b border-border last:border-0">
                  <td className="px-4 py-2">{m.month}</td>
                  <td className="px-4 py-2 text-right">{m.total_trades}</td>
                  <td className="px-4 py-2 text-right text-muted-foreground">
                    {m.wins}W/{m.losses}L
                  </td>
                  <td className={`px-4 py-2 text-right font-mono ${
                    m.pnl >= 0 ? 'text-green-400' : 'text-red-400'
                  }`}>
                    ${m.pnl.toFixed(2)}
                  </td>
                </tr>
              ))}
              {monthly.length === 0 && (
                <tr>
                  <td colSpan={4} className="px-4 py-6 text-center text-muted-foreground">
                    No data yet
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
