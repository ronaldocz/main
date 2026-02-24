import { ReactNode } from 'react';

interface SummaryCardProps {
  title: string;
  value: string | number;
  subValue?: string;
  icon?: ReactNode;
  positive?: boolean;
  negative?: boolean;
  neutral?: boolean;
}

export function SummaryCard({
  title,
  value,
  subValue,
  icon,
  positive,
  negative,
  neutral,
}: SummaryCardProps) {
  const valueColor = positive
    ? 'text-green-400'
    : negative
    ? 'text-red-400'
    : 'text-foreground';

  return (
    <div className="bg-card border border-border rounded-lg p-4">
      <div className="flex items-center justify-between mb-2">
        <p className="text-sm text-muted-foreground">{title}</p>
        {icon && <div className="text-muted-foreground">{icon}</div>}
      </div>
      <p className={`text-2xl font-bold ${valueColor}`}>{value}</p>
      {subValue && (
        <p className="text-xs text-muted-foreground mt-1">{subValue}</p>
      )}
    </div>
  );
}
