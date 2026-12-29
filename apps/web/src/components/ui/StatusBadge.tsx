type RiskLevel = 'safe' | 'suspicious' | 'malicious' | 'unknown' | 'info';

interface StatusBadgeProps {
  status: RiskLevel;
  label?: string;
}

const badgeStyles: Record<RiskLevel, string> = {
  safe: 'border-emerald-500/30 bg-emerald-500/10 text-emerald-400',
  suspicious: 'border-amber-500/30 bg-amber-500/10 text-amber-400',
  malicious: 'border-red-500/30 bg-red-500/10 text-red-400',
  unknown: 'border-slate-500/30 bg-slate-500/10 text-slate-400',
  info: 'border-sky-500/30 bg-sky-500/10 text-sky-400',
};

export function StatusBadge({ status, label }: StatusBadgeProps) {
  return (
    <span
      className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-medium capitalize ${badgeStyles[status]}`}
    >
      {label ?? status}
    </span>
  );
}
