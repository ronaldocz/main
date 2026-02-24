'use client';

import type { SignalLogItem } from '@/lib/types';
import { api } from '@/lib/api';
import { useState } from 'react';

interface SignalLogTableProps {
  items: SignalLogItem[];
  onRefresh?: () => void;
}

const INTENT_COLORS: Record<string, string> = {
  NEW_TRADE: 'text-green-400 bg-green-400/10',
  UPDATE_SL: 'text-blue-400 bg-blue-400/10',
  UPDATE_TP: 'text-blue-400 bg-blue-400/10',
  DCA: 'text-purple-400 bg-purple-400/10',
  CLOSE_TRADE: 'text-red-400 bg-red-400/10',
  PARTIAL_CLOSE: 'text-orange-400 bg-orange-400/10',
  IRRELEVANT: 'text-muted-foreground bg-muted',
  LOW_CONFIDENCE: 'text-yellow-400 bg-yellow-400/10',
  DISMISSED: 'text-muted-foreground bg-muted',
};

export function SignalLogTable({ items, onRefresh }: SignalLogTableProps) {
  const [actioning, setActioning] = useState<string | null>(null);

  const handleExecute = async (id: string) => {
    setActioning(id);
    try {
      await api.executeSignal(id);
      onRefresh?.();
    } catch (e) {
      alert('Failed to execute signal');
    } finally {
      setActioning(null);
    }
  };

  const handleDismiss = async (id: string) => {
    setActioning(id);
    try {
      await api.dismissSignal(id);
      onRefresh?.();
    } catch (e) {
      alert('Failed to dismiss signal');
    } finally {
      setActioning(null);
    }
  };

  return (
    <div className="bg-card border border-border rounded-lg overflow-hidden">
      <table className="w-full text-sm">
        <thead>
          <tr className="border-b border-border bg-secondary/30">
            <th className="text-left px-4 py-3 text-muted-foreground font-medium">Time</th>
            <th className="text-left px-4 py-3 text-muted-foreground font-medium">Intent</th>
            <th className="text-left px-4 py-3 text-muted-foreground font-medium">Confidence</th>
            <th className="text-left px-4 py-3 text-muted-foreground font-medium">Message</th>
            <th className="text-left px-4 py-3 text-muted-foreground font-medium">Status</th>
            <th className="px-4 py-3"></th>
          </tr>
        </thead>
        <tbody>
          {items.map((item) => (
            <tr
              key={item.id}
              className={`border-b border-border last:border-0 hover:bg-secondary/20 ${
                item.parsed_intent === 'LOW_CONFIDENCE' ? 'bg-yellow-400/5' : ''
              }`}
            >
              <td className="px-4 py-3 text-muted-foreground whitespace-nowrap">
                {new Date(item.received_at).toLocaleTimeString()}
              </td>
              <td className="px-4 py-3">
                <span
                  className={`px-2 py-0.5 rounded text-xs font-medium ${
                    INTENT_COLORS[item.parsed_intent || ''] || 'text-muted-foreground bg-muted'
                  }`}
                >
                  {item.parsed_intent || '—'}
                </span>
                {item.is_edit && (
                  <span className="ml-1 text-xs text-muted-foreground">(edit)</span>
                )}
              </td>
              <td className="px-4 py-3">
                {item.confidence != null ? (
                  <span
                    className={`text-xs ${
                      item.confidence >= 0.7 ? 'text-green-400' : 'text-yellow-400'
                    }`}
                  >
                    {(item.confidence * 100).toFixed(0)}%
                  </span>
                ) : (
                  '—'
                )}
              </td>
              <td className="px-4 py-3 max-w-xs">
                <p className="truncate text-muted-foreground font-mono text-xs">
                  {item.raw_text}
                </p>
              </td>
              <td className="px-4 py-3">
                {item.error ? (
                  <span className="text-xs text-red-400">Error</span>
                ) : item.processed ? (
                  <span className="text-xs text-green-400">Processed</span>
                ) : (
                  <span className="text-xs text-muted-foreground">Pending</span>
                )}
              </td>
              <td className="px-4 py-3">
                {item.parsed_intent === 'LOW_CONFIDENCE' && !item.processed && (
                  <div className="flex gap-1">
                    <button
                      onClick={() => handleExecute(item.id)}
                      disabled={actioning === item.id}
                      className="px-2 py-1 text-xs bg-primary/10 text-primary rounded hover:bg-primary/20 transition-colors"
                    >
                      Execute
                    </button>
                    <button
                      onClick={() => handleDismiss(item.id)}
                      disabled={actioning === item.id}
                      className="px-2 py-1 text-xs bg-muted text-muted-foreground rounded hover:bg-secondary transition-colors"
                    >
                      Dismiss
                    </button>
                  </div>
                )}
              </td>
            </tr>
          ))}
          {items.length === 0 && (
            <tr>
              <td colSpan={6} className="px-4 py-8 text-center text-muted-foreground">
                No signals yet
              </td>
            </tr>
          )}
        </tbody>
      </table>
    </div>
  );
}
