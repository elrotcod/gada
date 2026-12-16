import type { ActivityStatus } from "../types";

const STATUS_LABELS: Record<ActivityStatus, string> = {
  CONFIRMED: "Confirmed",
  PLANNED: "Planned",
  PROPOSED: "Proposed",
  WATCHLIST: "Watchlist",
};

export function StatusBadge({ status }: { status: ActivityStatus }) {
  return (
    <span className={`status-badge status-${status.toLowerCase()}`}>
      <span className="status-dot" />
      {STATUS_LABELS[status]}
    </span>
  );
}

export function statusLabel(status: ActivityStatus): string {
  return STATUS_LABELS[status];
}
