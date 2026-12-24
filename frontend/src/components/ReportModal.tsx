import { useEffect, useState } from "react";
import type { FormEvent } from "react";
import type {
  ActivityFilters,
  GanttMode,
  ReportDataset,
  Selection,
} from "../types";
import { api } from "../api";
import type { ReportFormat } from "../api";
import { Modal } from "./Modal";
import { StatusBadge } from "./StatusBadge";
import { AlertIcon, DownloadIcon, InfoIcon } from "./icons";

type ToastTone = "success" | "error" | "info";

interface ReportModalProps {
  selection: Selection;
  filters: ActivityFilters;
  ganttMode: GanttMode;
  onClose: () => void;
  onToast: (tone: ToastTone, message: string) => void;
}

const GROUP_LABELS: Record<GanttMode, string> = {
  service_company: "By Service Company",
  clients: "By Clients",
  rigs: "By Rigs",
  country: "By Country",
};

function errorText(error: unknown): string {
  if (error instanceof Error && error.message) return error.message;
  return "Could not build the report. Please try again.";
}

function verificationText(row: {
  is_manually_verified: boolean;
}): string {
  return row.is_manually_verified
    ? "Locally verified"
    : "Not manually verified";
}

export function ReportModal({
  selection,
  filters,
  ganttMode,
  onClose,
  onToast,
}: ReportModalProps) {
  const [dataset, setDataset] = useState<ReportDataset | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [periodStart, setPeriodStart] = useState("");
  const [periodEnd, setPeriodEnd] = useState("");
  const [applied, setApplied] = useState({ start: "", end: "" });
  const [reloadToken, setReloadToken] = useState(0);
  const [exporting, setExporting] = useState<ReportFormat | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    api
      .report(
        {
          selection,
          filters,
          groupBy: ganttMode,
          start: applied.start,
          end: applied.end,
        },
        controller.signal,
      )
      .then((data) => {
        if (controller.signal.aborted) return;
        setDataset(data);
        setError(null);
      })
      .catch((reason: unknown) => {
        if (
          reason instanceof DOMException &&
          reason.name === "AbortError"
        ) {
          return;
        }
        if (controller.signal.aborted) return;
        setDataset(null);
        setError(errorText(reason));
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });
    return () => controller.abort();
  }, [selection, filters, ganttMode, applied, reloadToken]);

  function applyPeriod(event: FormEvent): void {
    event.preventDefault();
    setDataset(null);
    setError(null);
    setLoading(true);
    setApplied({ start: periodStart.trim(), end: periodEnd.trim() });
  }

  function retryPreview(): void {
    setDataset(null);
    setError(null);
    setLoading(true);
    setReloadToken((token) => token + 1);
  }

  async function download(format: ReportFormat): Promise<void> {
    setExporting(format);
    try {
      const { blob, filename } = await api.downloadReport(
        {
          selection,
          filters,
          groupBy: ganttMode,
          start: applied.start,
          end: applied.end,
        },
        format,
      );
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = filename;
      link.rel = "noopener";
      document.body.appendChild(link);
      link.click();
      link.remove();
      window.setTimeout(() => URL.revokeObjectURL(url), 2000);
      onToast("success", `Exported ${filename}`);
    } catch (reason: unknown) {
      onToast("error", `Report export failed: ${errorText(reason)}`);
    } finally {
      setExporting(null);
    }
  }

  const exportDisabled = loading || exporting !== null || !dataset;

  return (
    <Modal
      open
      wide
      title="Activity report"
      eyebrow="Reporting and export"
      description="Preview and export the current Gantt scope from the same shared Activity records. Filters, grouping and search are applied server-side."
      onClose={onClose}
      footer={
        <>
          <span className="report-foot-note">
            PDF: A3 landscape with detail register. Excel: Summary, Gantt Data,
            Activities and Monthly Timeline sheets.
          </span>
          <div className="modal-foot-actions">
            <button
              type="button"
              className="button button-subtle"
              onClick={onClose}
            >
              Close
            </button>
          </div>
        </>
      }
    >
      <form className="report-controls" onSubmit={applyPeriod}>
        <div className="report-scope">
          <span className="eyebrow">Inherited Gantt scope</span>
          <strong>{GROUP_LABELS[ganttMode]}</strong>
          <p>
            {selection.path.join(" / ")}. Current search, status, company and
            service type filters are included in the preview and both exports.
          </p>
        </div>
        <div className="report-period-fields">
          <label className="field">
            <span>Period start (optional)</span>
            <input
              type="date"
              aria-label="Report period start"
              value={periodStart}
              onChange={(event) => setPeriodStart(event.target.value)}
            />
          </label>
          <label className="field">
            <span>Period end (optional)</span>
            <input
              type="date"
              aria-label="Report period end"
              value={periodEnd}
              onChange={(event) => setPeriodEnd(event.target.value)}
            />
          </label>
          <button
            type="submit"
            className="button button-primary report-update"
            disabled={loading}
          >
            Update preview
          </button>
        </div>
      </form>

      <div className="report-actions">
        <button
          type="button"
          className="button button-primary"
          onClick={() => void download("pdf")}
          disabled={exportDisabled}
        >
          <DownloadIcon width={16} height={16} />
          {exporting === "pdf" ? "Preparing PDF..." : "Download PDF"}
        </button>
        <button
          type="button"
          className="button button-subtle"
          onClick={() => void download("xlsx")}
          disabled={exportDisabled}
        >
          <DownloadIcon width={16} height={16} />
          {exporting === "xlsx" ? "Preparing Excel..." : "Download Excel"}
        </button>
        {dataset && (
          <span className="report-actions-note">
            Exports use the previewed period: {dataset.period_start} to{" "}
            {dataset.period_end}
          </span>
        )}
      </div>

      {error && (
        <div className="report-error" role="alert">
          <AlertIcon width={17} height={17} />
          <div>
            <strong>Could not build the report preview</strong>
            <span>{error}</span>
          </div>
          <button
            type="button"
            className="button button-subtle"
            onClick={retryPreview}
          >
            Retry
          </button>
        </div>
      )}

      {loading && (
        <div className="report-loading" role="status" aria-live="polite">
          <span className="spinner" aria-hidden="true" />
          Building report preview from shared Activity records...
        </div>
      )}

      {dataset && !loading && (
        <div className="report-preview" data-report-group-by={dataset.group_by}>
          <div className="report-summary" aria-label="Report totals">
            <div>
              <span>Grouping</span>
              <strong>{dataset.group_by_label}</strong>
            </div>
            <div>
              <span>Period</span>
              <strong>
                {dataset.period_start} to {dataset.period_end}
              </strong>
            </div>
            <div>
              <span>Unique activities</span>
              <strong>{dataset.totals.activity_count}</strong>
            </div>
            <div>
              <span>Grouped bars</span>
              <strong>{dataset.totals.bar_count}</strong>
            </div>
            <div>
              <span>Groups</span>
              <strong>{dataset.totals.group_count}</strong>
            </div>
            <div>
              <span>Report date</span>
              <strong>{dataset.report_date}</strong>
            </div>
          </div>

          <div className="report-note" role="note">
            <InfoIcon width={17} height={17} />
            <div>
              <strong>Source and verification</strong>
              <p>{dataset.data_note}</p>
            </div>
          </div>

          <div className="report-filters" aria-label="Report scope details">
            {dataset.filter_summary.map((item) => (
              <span className="report-filter-chip" key={item}>
                {item}
              </span>
            ))}
          </div>

          <div className="report-legend" aria-label="Report company legend">
            <span className="report-section-label">Company legend</span>
            {dataset.company_legend.map((entry) => (
              <span className="legend-item" key={entry.id}>
                <span
                  className="legend-swatch"
                  style={{
                    background: entry.color,
                    boxShadow: `inset 0 0 0 2px ${entry.accent_color}`,
                  }}
                />
                <span>{entry.name}</span>
                <b>{entry.count}</b>
                {!entry.is_active && (
                  <span className="inactive-chip">inactive</span>
                )}
              </span>
            ))}
          </div>

          <div className="report-status-totals" aria-label="Status totals">
            {Object.entries(dataset.totals.status_labels).map(
              ([key, label]) => (
                <span className="report-status-total" key={key}>
                  {label}: <b>{dataset.totals.status_counts[key] ?? 0}</b>
                </span>
              ),
            )}
          </div>

          <div className="report-groups" aria-label="Report preview groups">
            {dataset.groups.length === 0 && (
              <p className="report-empty">
                No activity windows match this report scope.
              </p>
            )}
            {dataset.groups.map((group) => (
              <article className="report-group" key={group.key}>
                <header
                  className="report-group-head"
                  style={{
                    borderLeftColor: group.color,
                    background: `${group.color}12`,
                  }}
                >
                  <span
                    className="report-group-dot"
                    style={{
                      background: group.color,
                      boxShadow: `0 0 0 3px ${group.accent_color}55`,
                    }}
                  />
                  <div className="report-group-copy">
                    <strong>{group.label}</strong>
                    {group.meta && <span>{group.meta}</span>}
                  </div>
                  <span className="report-group-count">
                    {group.bars} bar{group.bars === 1 ? "" : "s"}
                  </span>
                  {group.is_inactive && (
                    <span className="inactive-chip">inactive</span>
                  )}
                </header>
                <ul className="report-group-list">
                  {group.activities.map((row) => (
                    <li
                      className="report-row"
                      key={`${group.key}-${row.id}-${row.role ?? ""}`}
                      data-activity-id={row.id}
                    >
                      <div className="report-row-top">
                        <div className="report-row-title">
                          <strong>{row.title}</strong>
                          <span>
                            {row.gad_activity_id} | {row.start_date} to{" "}
                            {row.end_date}
                          </span>
                        </div>
                        <div className="report-row-badges">
                          <StatusBadge status={row.status} />
                          {row.role && (
                            <span
                              className={`report-pill report-role-${row.role.toLowerCase()}`}
                            >
                              {row.role}
                            </span>
                          )}
                          <span
                            className={`report-pill ${
                              row.is_manually_verified
                                ? "report-verified"
                                : "report-unverified"
                            }`}
                          >
                            {verificationText(row)}
                          </span>
                        </div>
                      </div>
                      <div className="report-row-meta">
                        <span>
                          <b>Customer:</b> {row.customer ?? "Unassigned"}
                          {row.customer_verification
                            ? ` (${row.customer_verification})`
                            : ""}
                        </span>
                        <span>
                          <b>Rig:</b> {row.rig} ({row.rig_verification}) |{" "}
                          <b>Well:</b> {row.well}
                        </span>
                        <span>
                          <b>Company:</b>{" "}
                          {row.company_roles
                            .map((item) => `${item.name} (${item.role})`)
                            .join(", ")}
                        </span>
                        {row.service_types.length > 0 && (
                          <span>
                            <b>Service types:</b>{" "}
                            {row.service_types.join(", ")}
                          </span>
                        )}
                        <span>
                          <b>Source:</b> {row.source_system} |{" "}
                          <b>Sync:</b> {row.sync_status_label} |{" "}
                          {verificationText(row)}
                          {row.field_override_count > 0
                            ? ` | ${row.field_override_count} local override${
                                row.field_override_count === 1 ? "" : "s"
                              }`
                            : ""}
                        </span>
                        {row.source_status && (
                          <span>
                            <b>Source status:</b> {row.source_status}
                          </span>
                        )}
                        <span>
                          <b>Master verification:</b> Customer{" "}
                          {row.customer_verification ?? "n/a"} | Rig{" "}
                          {row.rig_verification}
                          {row.rig_owner_verification
                            ? ` | Rig owner ${row.rig_owner_verification}`
                            : ""}{" "}
                          | Company {row.primary_company_verification}
                        </span>
                        {row.source_url && (
                          <span>
                            <b>Source URL:</b>{" "}
                            <a
                              href={row.source_url}
                              target="_blank"
                              rel="noreferrer"
                            >
                              {row.source_url}
                            </a>
                          </span>
                        )}
                      </div>
                    </li>
                  ))}
                </ul>
              </article>
            ))}
          </div>
        </div>
      )}
    </Modal>
  );
}
