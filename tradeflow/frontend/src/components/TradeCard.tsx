'use client';

import { Trade, TradeTarget } from '@/lib/types';
import { TrendingUp, TrendingDown, X } from 'lucide-react';
import { api } from '@/lib/api';
import { useState } from 'react';

interface TradeCardProps {
  trade: Trade;
  targets?: TradeTarget[];
  onClose?: () => void;
}

export function TradeCard({ trade, targets = [], onClose }: TradeCardProps) {
  const [closing, setClosing] = useState(false);
  const isLong = trade.direction === 'LONG';

  const handleClose = async () => {
    if (!confirm(`Close ${trade.symbol} ${trade.direction}?`)) return;
    setClosing(true);
    try {
      await api.closeTrade(trade.id);
      onClose?.();
    } catch (e) {
      alert('Failed to close trade');
    } finally {
      setClosing(false);
    }
  };

  const filledTPs = targets.filter((t) => t.status === 'FILLED').length;
  const totalTPs = targets.length;

  return (
    <div className="bg-card border border-border rounded-lg p-4 space-y-3">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          <span className="font-bold text-lg">{trade.symbol}</span>
          <span
            className={`flex items-center gap-1 px-2 py-0.5 rounded text-xs font-medium ${
              isLong
                ? 'bg-green-400/10 text-green-400'
                : 'bg-red-400/10 text-red-400'
            }`}
          >
            {isLong ? <TrendingUp className="h-3 w-3" /> : <TrendingDown className="h-3 w-3" />}
            {trade.direction}
          </span>
          {trade.leverage && (
            <span className="px-2 py-0.5 bg-secondary rounded text-xs text-muted-foreground">
              {trade.leverage}x
            </span>
          )}
          {trade.tag && (
            <span className="text-xs text-primary">{trade.tag}</span>
          )}
        </div>
        <button
          onClick={handleClose}
          disabled={closing}
          className="flex items-center gap-1 px-2 py-1 text-xs bg-destructive/10 text-destructive rounded hover:bg-destructive/20 transition-colors"
        >
          <X className="h-3 w-3" />
          {closing ? 'Closing...' : 'Close'}
        </button>
      </div>

      {/* Prices */}
      <div className="grid grid-cols-3 gap-3 text-sm">
        <div>
          <p className="text-muted-foreground text-xs mb-1">Entry</p>
          <p className="font-mono">{trade.entry_price_avg?.toFixed(6) ?? '—'}</p>
        </div>
        <div>
          <p className="text-muted-foreground text-xs mb-1">Stop Loss</p>
          <p className="font-mono text-red-400">{trade.stop_loss?.toFixed(6) ?? '—'}</p>
        </div>
        <div>
          <p className="text-muted-foreground text-xs mb-1">Qty</p>
          <p className="font-mono">{trade.total_quantity?.toFixed(2) ?? '—'}</p>
        </div>
      </div>

      {/* TP Progress */}
      {totalTPs > 0 && (
        <div>
          <div className="flex items-center justify-between text-xs text-muted-foreground mb-1">
            <span>Take Profits</span>
            <span>{filledTPs}/{totalTPs} hit</span>
          </div>
          <div className="flex gap-1">
            {targets.map((t) => (
              <div
                key={t.id}
                className={`flex-1 h-1.5 rounded-full ${
                  t.status === 'FILLED'
                    ? 'bg-green-400'
                    : t.status === 'CANCELLED'
                    ? 'bg-muted'
                    : 'bg-border'
                }`}
                title={`TP${t.level}: ${t.price}`}
              />
            ))}
          </div>
          <div className="flex justify-between text-xs text-muted-foreground mt-1">
            {targets.map((t) => (
              <span key={t.id} className="font-mono">
                {t.price.toFixed(4)}
              </span>
            ))}
          </div>
        </div>
      )}

      {/* Footer */}
      <div className="flex items-center justify-between text-xs text-muted-foreground pt-1 border-t border-border">
        <span>Opened {new Date(trade.opened_at).toLocaleString()}</span>
        {!trade.entry_filled && (
          <span className="text-yellow-400">Pending fill</span>
        )}
      </div>
    </div>
  );
}
