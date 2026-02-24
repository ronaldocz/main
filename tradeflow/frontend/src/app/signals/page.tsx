'use client';

import { useEffect, useState } from 'react';
import { SignalLogTable } from '@/components/SignalLogTable';
import { api } from '@/lib/api';
import type { SignalListResponse } from '@/lib/types';

const INTENTS = ['', 'NEW_TRADE', 'UPDATE_SL', 'DCA', 'CLOSE_TRADE', 'PARTIAL_CLOSE', 'IRRELEVANT', 'LOW_CONFIDENCE'];

export default function SignalsPage() {
  const [data, setData] = useState<SignalListResponse | null>(null);
  const [page, setPage] = useState(1);
  const [intentFilter, setIntentFilter] = useState('');
  const [loading, setLoading] = useState(true);

  const loadData = async () => {
    setLoading(true);
    try {
      const result = await api.getSignals(page, intentFilter || undefined);
      setData(result);
    } catch {}
    finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, [page, intentFilter]);

  const totalPages = data ? Math.ceil(data.total / data.page_size) : 1;

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-bold">Signal Log</h1>
        <span className="text-sm text-muted-foreground">
          {data?.total ?? 0} total signals
        </span>
      </div>

      {/* Filters */}
      <div className="flex gap-3">
        <select
          value={intentFilter}
          onChange={(e) => { setIntentFilter(e.target.value); setPage(1); }}
          className="px-3 py-1.5 text-sm bg-secondary border border-border rounded-lg focus:outline-none focus:ring-1 focus:ring-primary"
        >
          {INTENTS.map((i) => (
            <option key={i} value={i}>{i || 'All Intents'}</option>
          ))}
        </select>
      </div>

      {loading ? (
        <div className="text-muted-foreground">Loading...</div>
      ) : (
        <>
          <SignalLogTable items={data?.items ?? []} onRefresh={loadData} />

          {/* Pagination */}
          {totalPages > 1 && (
            <div className="flex items-center justify-center gap-2">
              <button
                disabled={page <= 1}
                onClick={() => setPage((p) => p - 1)}
                className="px-3 py-1.5 text-sm bg-secondary rounded disabled:opacity-50 hover:bg-secondary/80"
              >
                Previous
              </button>
              <span className="text-sm text-muted-foreground">
                Page {page} of {totalPages}
              </span>
              <button
                disabled={page >= totalPages}
                onClick={() => setPage((p) => p + 1)}
                className="px-3 py-1.5 text-sm bg-secondary rounded disabled:opacity-50 hover:bg-secondary/80"
              >
                Next
              </button>
            </div>
          )}
        </>
      )}
    </div>
  );
}
