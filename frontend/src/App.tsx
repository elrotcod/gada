import { useCallback, useEffect, useRef, useState } from "react";
import type {
  Activity,
  ActivityFilters,
  Bootstrap,
  GanttMode,
  Selection,
  ViewMode,
} from "./types";
import { api } from "./api";
import { VIEW_CONFIG } from "./ganttUtils";
import { ActivityModal } from "./components/ActivityModal";
import { CompanyManager } from "./components/CompanyManager";
import { MasterDataManager } from "./components/MasterDataManager";
import { ReportModal } from "./components/ReportModal";
import { GanttChart } from "./components/GanttChart";
import { Header } from "./components/Header";
import { Sidebar } from "./components/Sidebar";
import { Toolbar } from "./components/Toolbar";
import {
  AlertIcon,
  CheckIcon,
  CloseIcon,
  InfoIcon,
  ResetIcon,
} from "./components/icons";

type ToastTone = "success" | "error" | "info";

interface Toast {
  id: number;
  tone: ToastTone;
  message: string;
}

const INITIAL_SELECTION: Selection = {
  level: "all",
  id: null,
  label: "All regions",
  path: ["Global"],
};

const INITIAL_FILTERS: ActivityFilters = {
  q: "",
  status: "",
  companyId: null,
  serviceTypeId: null,
};

function errorText(error: unknown): string {
  if (error instanceof Error && error.message) return error.message;
  return "Something went wrong. Please try again.";
}

interface ToastStackProps {
  toasts: Toast[];
  onDismiss: (id: number) => void;
}

function ToastStack({ toasts, onDismiss }: ToastStackProps) {
  return (
    <div className="toast-stack" aria-live="polite">
      {toasts.map((toast) => (
        <div
          key={toast.id}
          className={`toast toast-${toast.tone}`}
          role="status"
        >
          <span className="toast-icon" aria-hidden="true">
            {toast.tone === "success" ? (
              <CheckIcon width={16} height={16} />
            ) : toast.tone === "error" ? (
              <AlertIcon width={16} height={16} />
            ) : (
              <InfoIcon width={16} height={16} />
            )}
          </span>
          <span className="toast-message">{toast.message}</span>
          <button
            type="button"
            className="toast-close"
            aria-label="Dismiss notification"
            onClick={() => onDismiss(toast.id)}
          >
            <CloseIcon width={14} height={14} />
          </button>
        </div>
      ))}
    </div>
  );
}

function BootScreen() {
  return (
    <div className="boot-screen">
      <div className="boot-card">
        <div className="boot-mark" aria-hidden="true">
          <span className="brand-bar brand-bar-1" />
          <span className="brand-bar brand-bar-2" />
          <span className="brand-bar brand-bar-3" />
        </div>
        <span className="eyebrow">Global Aurvin Drilling Activity</span>
        <h1>Loading the operational plan</h1>
        <p>Connecting to the shared PostgreSQL workspace…</p>
        <span className="spinner spinner-lg" aria-label="Loading" />
      </div>
    </div>
  );
}

interface BootErrorProps {
  message: string;
  onRetry: () => void;
}

function BootError({ message, onRetry }: BootErrorProps) {
  return (
    <div className="boot-screen">
      <div className="boot-card boot-card-error">
        <span className="boot-error-icon">
          <AlertIcon width={26} height={26} />
        </span>
        <span className="eyebrow">Connection problem</span>
        <h1>GADA could not reach the workspace</h1>
        <p>{message}</p>
        <p className="boot-hint">
          Confirm PostgreSQL is running and the FastAPI service is available on
          the expected API URL.
        </p>
        <button type="button" className="button button-primary" onClick={onRetry}>
          <ResetIcon width={16} height={16} />
          Retry connection
        </button>
      </div>
    </div>
  );
}

function App() {
  const [bootstrap, setBootstrap] = useState<Bootstrap | null>(null);
  const [bootstrapLoading, setBootstrapLoading] = useState(true);
  const [bootstrapError, setBootstrapError] = useState<string | null>(null);

  const [activities, setActivities] = useState<Activity[]>([]);
  const [activitiesLoading, setActivitiesLoading] = useState(true);
  const [activitiesError, setActivitiesError] = useState<string | null>(null);

  const [selection, setSelection] = useState<Selection>(INITIAL_SELECTION);
  const [filters, setFilters] = useState<ActivityFilters>(INITIAL_FILTERS);
  const [searchInput, setSearchInput] = useState("");
  const [view, setView] = useState<ViewMode>("month");
  const [ganttMode, setGanttMode] = useState<GanttMode>("service_company");
  const [zoom, setZoom] = useState(1);
  const [sidebarOpen, setSidebarOpen] = useState(false);

  const [activityEditor, setActivityEditor] = useState<{
    open: boolean;
    activity: Activity | null;
  }>({ open: false, activity: null });
  const [companyManagerOpen, setCompanyManagerOpen] = useState(false);
  const [masterDataOpen, setMasterDataOpen] = useState(false);
  const [reportOpen, setReportOpen] = useState(false);

  const [toasts, setToasts] = useState<Toast[]>([]);
  const [refreshToken, setRefreshToken] = useState(0);

  const toastSeq = useRef(0);
  const requestSeq = useRef(0);
  const mutationVersion = useRef(0);

  const pushToast = useCallback((tone: ToastTone, message: string) => {
    const id = toastSeq.current + 1;
    toastSeq.current = id;
    setToasts((previous) => [
      ...previous.slice(-2),
      { id, tone, message },
    ]);
    window.setTimeout(() => {
      setToasts((previous) => previous.filter((toast) => toast.id !== id));
    }, 4800);
  }, []);

  const dismissToast = useCallback((id: number) => {
    setToasts((previous) => previous.filter((toast) => toast.id !== id));
  }, []);

  const loadBootstrap = useCallback(
    async (silent = false) => {
      if (!silent) setBootstrapLoading(true);
      try {
        const data = await api.bootstrap();
        setBootstrap(data);
        setBootstrapError(null);
      } catch (error) {
        const message = errorText(error);
        if (silent) {
          pushToast("error", `Workspace refresh failed: ${message}`);
        } else {
          setBootstrapError(message);
        }
      } finally {
        if (!silent) setBootstrapLoading(false);
      }
    },
    [pushToast],
  );

  useEffect(() => {
    void loadBootstrap();
  }, [loadBootstrap]);

  useEffect(() => {
    if (!bootstrap) return;
    const requestId = requestSeq.current + 1;
    requestSeq.current = requestId;
    const startedMutationVersion = mutationVersion.current;
    const controller = new AbortController();
    setActivitiesLoading(true);
    setActivitiesError(null);

    api
      .activities(selection, filters, controller.signal)
      .then((data) => {
        // A stale list response must not overwrite an optimistic local edit.
        if (
          requestSeq.current === requestId &&
          mutationVersion.current === startedMutationVersion
        ) {
          setActivities(data);
        }
      })
      .catch((error: unknown) => {
        if (
          error instanceof DOMException &&
          error.name === "AbortError"
        ) {
          return;
        }
        if (requestSeq.current === requestId) {
          setActivitiesError(errorText(error));
          setActivities([]);
        }
      })
      .finally(() => {
        if (requestSeq.current === requestId) setActivitiesLoading(false);
      });

    return () => controller.abort();
  }, [bootstrap, selection, filters, refreshToken]);

  useEffect(() => {
    const handle = window.setTimeout(() => {
      const q = searchInput.trim();
      setFilters((previous) =>
        previous.q === q ? previous : { ...previous, q },
      );
    }, 280);
    return () => window.clearTimeout(handle);
  }, [searchInput]);

  const refreshAfterMutation = useCallback(() => {
    setRefreshToken((token) => token + 1);
    void loadBootstrap(true);
  }, [loadBootstrap]);

  const handleSelect = useCallback((next: Selection) => {
    setSelection(next);
    setSidebarOpen(false);
  }, []);

  const handleViewChange = useCallback((next: ViewMode) => {
    setView(next);
    setZoom(1);
  }, []);

  const handleZoomIn = useCallback(() => {
    const config = VIEW_CONFIG[view];
    setZoom((current) =>
      Math.min(config.zoomMax, Math.round((current + 0.15) * 100) / 100),
    );
  }, [view]);

  const handleZoomOut = useCallback(() => {
    const config = VIEW_CONFIG[view];
    setZoom((current) =>
      Math.max(config.zoomMin, Math.round((current - 0.15) * 100) / 100),
    );
  }, [view]);

  const handleZoomReset = useCallback(() => setZoom(1), []);

  const openNewActivity = useCallback(() => {
    setActivityEditor({ open: true, activity: null });
  }, []);

  const openReport = useCallback(() => {
    const q = searchInput.trim();
    setFilters((previous) =>
      previous.q === q ? previous : { ...previous, q },
    );
    setReportOpen(true);
  }, [searchInput]);

  const openEditActivity = useCallback((activity: Activity) => {
    setActivityEditor({ open: true, activity });
  }, []);

  const closeActivityEditor = useCallback(() => {
    setActivityEditor((current) => ({ ...current, open: false }));
  }, []);

  const handleActivitySaved = useCallback(
    (saved: Activity, mode: "create" | "edit") => {
      setActivityEditor({ open: false, activity: null });
      setActivities((previous) =>
        mode === "create"
          ? [...previous, saved]
          : previous.map((activity) =>
              activity.id === saved.id ? saved : activity,
            ),
      );
      refreshAfterMutation();
    },
    [refreshAfterMutation],
  );

  const handleActivityDeleted = useCallback(
    (deleted: Activity) => {
      setActivityEditor({ open: false, activity: null });
      setActivities((previous) =>
        previous.filter((activity) => activity.id !== deleted.id),
      );
      refreshAfterMutation();
    },
    [refreshAfterMutation],
  );

  const handleDatesChange = useCallback(
    async (activity: Activity, start: string, end: string) => {
      mutationVersion.current += 1;
      setActivities((previous) =>
        previous.map((item) =>
          item.id === activity.id
            ? { ...item, start_date: start, end_date: end }
            : item,
        ),
      );
      try {
        const updated = await api.updateActivity(activity.id, {
          start_date: start,
          end_date: end,
        });
        setActivities((previous) =>
          previous.map((item) =>
            item.id === updated.id ? updated : item,
          ),
        );
        const overridden =
          updated.sync_status === "OVERRIDDEN" &&
          activity.sync_status !== "OVERRIDDEN";
        pushToast(
          "success",
          overridden
            ? `${updated.gad_activity_id} rescheduled · local override recorded`
            : `${updated.gad_activity_id} rescheduled`,
        );
      } catch (error) {
        setActivities((previous) =>
          previous.map((item) =>
            item.id === activity.id ? activity : item,
          ),
        );
        pushToast("error", `Could not reschedule: ${errorText(error)}`);
      } finally {
        // Reconcile with the server after the optimistic edit settles.
        setRefreshToken((token) => token + 1);
      }
    },
    [pushToast],
  );

  if (bootstrapLoading && !bootstrap) {
    return <BootScreen />;
  }

  if (!bootstrap) {
    return (
      <BootError
        message={bootstrapError ?? "Unknown workspace error."}
        onRetry={() => void loadBootstrap()}
      />
    );
  }

  return (
    <div className="app">
      <Header
        onNewActivity={openNewActivity}
        onManageCompanies={() => setCompanyManagerOpen(true)}
        onManageMasterData={() => setMasterDataOpen(true)}
        onOpenReport={openReport}
        onToggleSidebar={() => setSidebarOpen(true)}
      />

      <div className="app-body">
        <Sidebar
          tree={bootstrap.hierarchy.regions}
          selection={selection}
          open={sidebarOpen}
          onSelect={handleSelect}
          onClose={() => setSidebarOpen(false)}
        />

        <main className="app-main">
          <Toolbar
            bootstrap={bootstrap}
            selection={selection}
            filters={filters}
            searchInput={searchInput}
            activityCount={activities.length}
            loading={activitiesLoading}
            view={view}
            zoom={zoom}
            ganttMode={ganttMode}
            onSearchChange={setSearchInput}
            onFiltersChange={setFilters}
            onViewChange={handleViewChange}
            onGanttModeChange={setGanttMode}
            onZoomIn={handleZoomIn}
            onZoomOut={handleZoomOut}
            onZoomReset={handleZoomReset}
          />

          {activitiesError && (
            <div className="data-alert" role="alert">
              <span className="data-alert-icon">
                <AlertIcon width={18} height={18} />
              </span>
              <div>
                <strong>Could not load activity windows</strong>
                <span>{activitiesError}</span>
              </div>
              <button
                type="button"
                className="button button-subtle"
                onClick={() => setRefreshToken((token) => token + 1)}
              >
                <ResetIcon width={15} height={15} />
                Retry
              </button>
            </div>
          )}

          <GanttChart
            activities={activities}
            companies={bootstrap.companies}
            view={view}
            ganttMode={ganttMode}
            zoom={zoom}
            loading={activitiesLoading}
            onEdit={openEditActivity}
            onDatesChange={handleDatesChange}
          />

          <footer className="app-footer">
            <span>
              <span className="footer-dot" />
              Local-first · shared PostgreSQL workspace
            </span>
            <span>
              Australia master data verified · ADI integration prepared, not
              connected
            </span>
          </footer>
        </main>
      </div>

      <ActivityModal
        open={activityEditor.open}
        activity={activityEditor.activity}
        bootstrap={bootstrap}
        selection={selection}
        onClose={closeActivityEditor}
        onSaved={handleActivitySaved}
        onDeleted={handleActivityDeleted}
        onToast={pushToast}
        onMasterChanged={refreshAfterMutation}
      />

      <CompanyManager
        open={companyManagerOpen}
        bootstrap={bootstrap}
        onClose={() => setCompanyManagerOpen(false)}
        onChanged={refreshAfterMutation}
        onToast={pushToast}
      />

      <MasterDataManager
        open={masterDataOpen}
        bootstrap={bootstrap}
        onClose={() => setMasterDataOpen(false)}
        onChanged={refreshAfterMutation}
        onToast={pushToast}
      />

      {reportOpen && (
        <ReportModal
          selection={selection}
          filters={filters}
          ganttMode={ganttMode}
          onClose={() => setReportOpen(false)}
          onToast={pushToast}
        />
      )}

      <ToastStack toasts={toasts} onDismiss={dismissToast} />
    </div>
  );
}

export default App;
