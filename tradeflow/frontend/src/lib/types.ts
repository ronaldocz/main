export type TradeStatus = 'OPEN' | 'CLOSED' | 'CANCELLED';
export type TradeDirection = 'LONG' | 'SHORT';

export interface TradeTarget {
  id: string;
  level: number;
  price: number;
  allocation_pct: number;
  quantity: number | null;
  bybit_order_id: string | null;
  status: 'PENDING' | 'FILLED' | 'CANCELLED';
  filled_at: string | null;
}

export interface TradeUpdate {
  id: string;
  update_type: string;
  details: Record<string, unknown> | null;
  raw_message: string | null;
  processed_at: string;
}

export interface Trade {
  id: string;
  symbol: string;
  direction: TradeDirection;
  entry_price_avg: number | null;
  total_quantity: number | null;
  stop_loss: number | null;
  leverage: number | null;
  status: TradeStatus;
  tag: string | null;
  pnl: number | null;
  pnl_pct: number | null;
  entry_filled: boolean;
  opened_at: string;
  closed_at: string | null;
}

export interface TradeDetail extends Trade {
  targets: TradeTarget[];
  updates: TradeUpdate[];
  raw_message: string | null;
}

export interface DashboardSummary {
  total_pnl: number;
  win_rate: number;
  wins: number;
  losses: number;
  total_closed: number;
  active_trades: number;
}

export interface PnLDataPoint {
  date: string;
  daily_pnl: number;
  cumulative_pnl: number;
  trade_count: number;
}

export interface MonthlyStats {
  month: string;
  pnl: number;
  total_trades: number;
  wins: number;
  losses: number;
}

export interface TagStats {
  tag: string;
  total_pnl: number;
  total_trades: number;
  avg_pnl_pct: number;
}

export interface UserSettings {
  id: string;
  bybit_testnet: boolean;
  telegram_channel_id: number | null;
  max_allocation_pct: number;
  max_concurrent_trades: number;
  max_daily_loss_pct: number;
  auto_breakeven: boolean;
  tp_distribution: number[];
  entry_strategy: string;
  trading_enabled: boolean;
  paper_trading: boolean;
}

export interface SignalLogItem {
  id: string;
  telegram_message_id: number | null;
  raw_text: string;
  parsed_intent: string | null;
  confidence: number | null;
  is_edit: boolean;
  processed: boolean;
  error: string | null;
  received_at: string;
}

export interface SignalListResponse {
  total: number;
  page: number;
  page_size: number;
  items: SignalLogItem[];
}
