'use client';

import { useEffect, useState } from 'react';
import { TradeCard } from '@/components/TradeCard';
import { api } from '@/lib/api';
import type { TradeDetail } from '@/lib/types';

export default function ActiveTradesPage() {
  const [trades, setTrades] = useState<TradeDetail[]>([]);
  const [loading, setLoading] = useState(true);

  const loadTrades = async () => {
    try {
      const active = await api.getActiveTrades();
      // Load details with targets for each trade
      const details = await Promise.all(
        active.map((t) => api.getTrade(t.id).catch(() => t as TradeDetail))
      );
      setTrades(details);
    } catch {}
    finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadTrades();
    const interval = setInterval(loadTrades, 15000);
    return () => clearInterval(interval);
  }, []);

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-bold">Active Trades</h1>
        <span className="text-sm text-muted-foreground">
          {trades.length} open position{trades.length !== 1 ? 's' : ''}
        </span>
      </div>

      {loading ? (
        <div className="text-muted-foreground">Loading...</div>
      ) : trades.length === 0 ? (
        <div className="bg-card border border-border rounded-lg p-12 text-center">
          <p className="text-muted-foreground">No active trades</p>
          <p className="text-sm text-muted-foreground mt-1">
            Open positions will appear here when signals are received
          </p>
        </div>
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
          {trades.map((trade) => (
            <TradeCard
              key={trade.id}
              trade={trade}
              targets={trade.targets}
              onClose={loadTrades}
            />
          ))}
        </div>
      )}
    </div>
  );
}
