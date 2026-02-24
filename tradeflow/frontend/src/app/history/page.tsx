'use client';

import { useEffect, useState } from 'react';
import { api } from '@/lib/api';
import type { Trade } from '@/lib/types';
import { ChevronDown, ChevronUp, Download } from 'lucide-react';

type SortField = 'opened_at' | 'symbol' | 'pnl' | 'pnl_pct';
type SortDir = 'asc' | 'desc';

export default function HistoryPage() {
  const [trades, setTrades] = useState<Trade[]>([]);
  const [loading, setLoading] = useState(true);
  const [filter, setFilter] = useState<'all' | 'wins' | 'losses'>('all');
  const [symbolFilter, setSymbolFilter] = useState('');
  const [sortField, setSortField] = useState<SortField>('opened_at');
  const [sortDir, setSortDir] = useState<SortDir>('desc');

  useEffect(() => {
    api.getTrades('CLOSED')
      .then(setTrades)
      .catch(() => {})
      .finally(() => setLoading(false));
  }, []);

  const filtered = trades
    .filter((t) => {
      if (filter === 'wins') return (t.pnl ?? 0) >= 0;
      if (filter === 'losses') return (t.pnl ?? 0) < 0;
      return true;
    })
    .filter((t) =>
      symbolFilter ? t.symbol.toLowerCase().includes(symbolFilter.toLowerCase()) : true
    )
    .sort((a, b) => {
      let av: number | string = 0, bv: number | string = 0;
      if (sortField === 'opened_at') { av = a.opened_at; bv = b.opened_at; }
      if (sortField === 'symbol') { av = a.symbol; bv = b.symbol; }
      if (sortField === 'pnl') { av = a.pnl ?? 0; bv = b.pnl ?? 0; }
      if (sortField === 'pnl_pct') { av = a.pnl_pct ?? 0; bv = b.pnl_pct ?? 0; }
      const cmp = av < bv ? -1 : av > bv ? 1 : 0;
      return sortDir === 'asc' ? cmp : -cmp;
    });

  const toggleSort = (field: SortField) => {
    if (sortField === field) {
      setSortDir((d) => (d === 'asc' ? 'desc' : 'asc'));
    } else {
      setSortField(field);
      setSortDir('desc');
    }
  };

  const exportCSV = () => {
    const headers = ['Date', 'Symbol', 'Direction', 'Entry', 'PnL', 'PnL%', 'Leverage', 'Tag'];
    const rows = filtered.map((t) => [
      t.opened_at,
      t.symbol,
      t.direction,
      t.entry_price_avg ?? '',
      t.pnl ?? '',
      t.pnl_pct ?? '',
      t.leverage ?? '',
      t.tag ?? '',
    ]);
    const csv = [headers, ...rows].map((r) => r.join(',')).join('\n');
    const blob = new Blob([csv], { type: 'text/csv' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = 'tradeflow-history.csv';
    a.click();
  };

  const SortIcon = ({ field }: { field: SortField }) =>
    sortField === field ? (
      sortDir === 'asc' ? <ChevronUp className="h-3 w-3 inline" /> : <ChevronDown className="h-3 w-3 inline" />
    ) : null;

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-bold">Trade History</h1>
        <button
          onClick={exportCSV}
          className="flex items-center gap-2 px-3 py-1.5 text-sm bg-secondary rounded-lg hover:bg-secondary/80 transition-colors"
        >
          <Download className="h-4 w-4" />
          Export CSV
        </button>
      </div>

      {/* Filters */}
      <div className="flex gap-3 flex-wrap">
        <div className="flex rounded-lg border border-border overflow-hidden">
          {(['all', 'wins', 'losses'] as const).map((f) => (
            <button
              key={f}
              onClick={() => setFilter(f)}
              className={`px-3 py-1.5 text-sm capitalize ${
                filter === f
                  ? 'bg-primary text-primary-foreground'
                  : 'text-muted-foreground hover:text-foreground'
              }`}
            >
              {f}
            </button>
          ))}
        </div>
        <input
          type="text"
          placeholder="Filter by symbol..."
          value={symbolFilter}
          onChange={(e) => setSymbolFilter(e.target.value)}
          className="px-3 py-1.5 text-sm bg-secondary border border-border rounded-lg focus:outline-none focus:ring-1 focus:ring-primary"
        />
      </div>

      {loading ? (
        <div className="text-muted-foreground">Loading...</div>
      ) : (
        <div className="bg-card border border-border rounded-lg overflow-hidden">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-border bg-secondary/20">
                <th
                  className="text-left px-4 py-3 text-muted-foreground font-medium cursor-pointer hover:text-foreground"
                  onClick={() => toggleSort('opened_at')}
                >
                  Date <SortIcon field="opened_at" />
                </th>
                <th
                  className="text-left px-4 py-3 text-muted-foreground font-medium cursor-pointer hover:text-foreground"
                  onClick={() => toggleSort('symbol')}
                >
                  Symbol <SortIcon field="symbol" />
                </th>
                <th className="text-left px-4 py-3 text-muted-foreground font-medium">Dir</th>
                <th className="text-right px-4 py-3 text-muted-foreground font-medium">Entry</th>
                <th
                  className="text-right px-4 py-3 text-muted-foreground font-medium cursor-pointer hover:text-foreground"
                  onClick={() => toggleSort('pnl')}
                >
                  PnL <SortIcon field="pnl" />
                </th>
                <th
                  className="text-right px-4 py-3 text-muted-foreground font-medium cursor-pointer hover:text-foreground"
                  onClick={() => toggleSort('pnl_pct')}
                >
                  PnL% <SortIcon field="pnl_pct" />
                </th>
                <th className="text-right px-4 py-3 text-muted-foreground font-medium">Lev</th>
                <th className="text-left px-4 py-3 text-muted-foreground font-medium">Tag</th>
              </tr>
            </thead>
            <tbody>
              {filtered.map((trade) => (
                <tr key={trade.id} className="border-b border-border last:border-0 hover:bg-secondary/20">
                  <td className="px-4 py-3 text-muted-foreground text-xs whitespace-nowrap">
                    {new Date(trade.opened_at).toLocaleDateString()}
                  </td>
                  <td className="px-4 py-3 font-mono font-medium">{trade.symbol}</td>
                  <td className="px-4 py-3">
                    <span className={trade.direction === 'LONG' ? 'text-green-400' : 'text-red-400'}>
                      {trade.direction}
                    </span>
                  </td>
                  <td className="px-4 py-3 text-right font-mono text-muted-foreground">
                    {trade.entry_price_avg?.toFixed(6) ?? '—'}
                  </td>
                  <td className={`px-4 py-3 text-right font-mono ${
                    (trade.pnl ?? 0) >= 0 ? 'text-green-400' : 'text-red-400'
                  }`}>
                    {trade.pnl != null ? `$${trade.pnl.toFixed(2)}` : '—'}
                  </td>
                  <td className={`px-4 py-3 text-right font-mono ${
                    (trade.pnl_pct ?? 0) >= 0 ? 'text-green-400' : 'text-red-400'
                  }`}>
                    {trade.pnl_pct != null ? `${trade.pnl_pct.toFixed(2)}%` : '—'}
                  </td>
                  <td className="px-4 py-3 text-right text-muted-foreground">
                    {trade.leverage ? `${trade.leverage}x` : '—'}
                  </td>
                  <td className="px-4 py-3 text-xs text-primary">{trade.tag ?? '—'}</td>
                </tr>
              ))}
              {filtered.length === 0 && (
                <tr>
                  <td colSpan={8} className="px-4 py-8 text-center text-muted-foreground">
                    No trades found
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
