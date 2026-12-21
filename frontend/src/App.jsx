import { useCallback, useEffect, useMemo, useState } from "react";
import {
  Activity,
  AlertCircle,
  ArrowRight,
  ArrowUpRight,
  Check,
  CheckCircle2,
  CircleHelp,
  Clock3,
  Code2,
  FileText,
  FlaskConical,
  Gauge,
  Home,
  LoaderCircle,
  Menu,
  Play,
  Plus,
  RefreshCw,
  Server,
  Settings,
  Sparkles,
  X,
  Zap,
} from "lucide-react";

const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL || "").replace(
  /\/+$/,
  "",
);

async function apiRequest(path, options = {}) {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...options,
    credentials: "same-origin",
    headers: {
      ...(options.body ? { "Content-Type": "application/json" } : {}),
      ...options.headers,
    },
  });

  const data = await response.json().catch(() => ({}));

  if (!response.ok) {
    const message =
      typeof data.detail === "string"
        ? data.detail
        : `Request failed (${response.status})`;

    throw new Error(message);
  }

  return data;
}

const navigation = [
  { label: "Dashboard", icon: Home },
  { label: "Runs", icon: Play },
  { label: "API Explorer", icon: Code2 },
  { label: "QA Reports", icon: FileText },
];

function formatDate(value) {
  if (!value) return "—";
  return new Date(value).toLocaleString([], {
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

function formatDuration(value) {
  if (value == null || !Number.isFinite(Number(value))) return "—";
  return `${Math.round(Number(value))} ms`;
}

function statusColor(status) {
  const value = String(status || "").toUpperCase();
  if (value === "COMPLETED" || value === "PASSED" || value === "SUCCESS") {
    return "text-emerald-400 bg-emerald-400/10 border-emerald-400/20";
  }
  if (value === "FAILED" || value === "ERROR") {
    return "text-rose-400 bg-rose-400/10 border-rose-400/20";
  }
  if (value === "RUNNING" || value === "PENDING") {
    return "text-amber-300 bg-amber-300/10 border-amber-300/20";
  }
  return "text-slate-400 bg-slate-400/10 border-slate-400/20";
}

function StatusBadge({ status }) {
  return (
    <span
      className={`inline-flex items-center rounded-md border px-2 py-1 text-[10px] font-semibold tracking-wide ${statusColor(status)}`}
    >
      {status || "UNKNOWN"}
    </span>
  );
}

function Sidebar({ page, onNavigate, mobileOpen, onClose }) {
  return (
    <>
      {mobileOpen && (
        <button
          aria-label="Close navigation"
          onClick={onClose}
          className="fixed inset-0 z-30 bg-black/60 lg:hidden"
        />
      )}
      <aside
        className={`fixed inset-y-0 left-0 z-40 flex w-[218px] flex-col border-r border-[#252631] bg-[#14151d] transition-transform lg:static lg:translate-x-0 ${
          mobileOpen ? "translate-x-0" : "-translate-x-full"
        }`}
      >
        <div className="flex h-[68px] items-center gap-3 border-b border-white/[0.06] px-5">
          <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-violet-600 text-white shadow-lg shadow-violet-950/30">
            <FlaskConical size={17} />
          </div>
          <span className="text-[16px] font-semibold tracking-tight text-white">
            TestSmith
          </span>
          <button
            onClick={onClose}
            className="ml-auto text-slate-500 lg:hidden"
          >
            <X size={18} />
          </button>
        </div>

        <div className="px-3 pt-7">
          <p className="mb-3 px-3 text-[10px] font-semibold uppercase tracking-[.15em] text-slate-500">
            Workspace
          </p>
          <nav className="space-y-1">
            {navigation.map(({ label, icon: Icon }) => (
              <button
                key={label}
                onClick={() => {
                  onNavigate(label);
                  onClose();
                }}
                className={`flex h-9 w-full items-center gap-3 rounded-md px-3 text-[12px] transition ${
                  page === label
                    ? "border border-violet-500/20 bg-violet-600/20 font-medium text-violet-200"
                    : "text-slate-400 hover:bg-white/[0.05] hover:text-slate-100"
                }`}
              >
                <Icon size={16} strokeWidth={1.8} />
                {label}
                {page === label && (
                  <span className="ml-auto h-1.5 w-1.5 rounded-full bg-violet-400" />
                )}
              </button>
            ))}
          </nav>
        </div>

        <div className="px-3 pt-8">
          <p className="mb-3 px-3 text-[10px] font-semibold uppercase tracking-[.15em] text-slate-500">
            Preferences
          </p>
          <button className="flex h-9 w-full items-center gap-3 rounded-md px-3 text-[12px] text-slate-400 hover:bg-white/[0.05] hover:text-white">
            <Settings size={16} /> Settings
          </button>
          <button className="flex h-9 w-full items-center gap-3 rounded-md px-3 text-[12px] text-slate-400 hover:bg-white/[0.05] hover:text-white">
            <CircleHelp size={16} /> Help & Support
          </button>
        </div>

        <div className="mt-auto border-t border-white/[0.06] p-4">
          <div className="rounded-lg border border-white/[0.07] bg-white/[0.025] p-3">
            <div className="flex items-center gap-2">
              <Sparkles size={14} className="text-violet-400" />
              <span className="text-[11px] font-semibold text-slate-200">
                AI workflow
              </span>
            </div>
            <p className="mt-1.5 text-[10px] leading-4 text-slate-500">
              Five specialized agents, one coordinated workflow.
            </p>
          </div>
          <p className="mt-4 text-[10px] text-slate-600">TestSmith · v0.1.0</p>
        </div>
      </aside>
    </>
  );
}

function Topbar({ page, health, onRefresh, loading, onMenu, onLogout }) {
  return (
    <header className="flex h-[64px] shrink-0 items-center justify-between border-b border-[#252631] bg-[#101117] px-5 sm:px-7">
      <div className="flex items-center gap-3">
        <button onClick={onMenu} className="text-slate-400 lg:hidden">
          <Menu size={19} />
        </button>
        <div className="flex items-center gap-2 text-[11px] text-slate-500">
          <span>TestSmith</span>
          <span>/</span>
          <span className="font-medium text-slate-200">{page}</span>
        </div>
      </div>
      <div className="flex items-center gap-3">
        <div
          className={`hidden items-center gap-2 rounded-md border px-2.5 py-1.5 sm:flex ${
            health === "ok"
              ? "border-emerald-500/20 bg-emerald-500/[0.07] text-emerald-400"
              : health === "error"
                ? "border-rose-500/20 bg-rose-500/[0.07] text-rose-400"
                : "border-amber-500/20 bg-amber-500/[0.07] text-amber-300"
          }`}
        >
          <span
            className={`h-1.5 w-1.5 rounded-full ${
              health === "ok"
                ? "bg-emerald-400"
                : health === "error"
                  ? "bg-rose-400"
                  : "bg-amber-300"
            }`}
          />
          <span className="text-[10px] font-medium">
            {health === "ok"
              ? "API Online"
              : health === "error"
                ? "API Offline"
                : "Checking API"}
          </span>
        </div>
        <button
          aria-label="Refresh dashboard"
          onClick={onRefresh}
          disabled={loading}
          className="rounded-md p-2 text-slate-400 transition hover:bg-white/[0.06] hover:text-white disabled:opacity-50"
        >
          <RefreshCw size={16} className={loading ? "animate-spin" : ""} />
        </button>
        <button
          onClick={onLogout}
          className="rounded-md border border-[#343541] px-3 py-2 text-xs font-medium text-slate-400 transition hover:border-rose-500/40 hover:bg-rose-500/[0.06] hover:text-rose-300"
        >
          Logout
        </button>
        <div className="flex h-8 w-8 items-center justify-center rounded-full border border-white/10 bg-[#252735] text-[10px] font-semibold text-slate-200">
          TS
        </div>
      </div>
    </header>
  );
}

function Panel({ title, subtitle, action, children, className = "" }) {
  return (
    <section
      className={`overflow-hidden rounded-lg border border-[#292b37] bg-[#171922] ${className}`}
    >
      <div className="flex min-h-[57px] items-center justify-between border-b border-[#292b37] px-4 py-3">
        <div>
          <h2 className="text-[12px] font-semibold text-slate-100">{title}</h2>
          {subtitle && (
            <p className="mt-1 text-[10px] text-slate-500">{subtitle}</p>
          )}
        </div>
        {action}
      </div>
      {children}
    </section>
  );
}

function MetricCard({ title, value, caption, icon: Icon, color }) {
  return (
    <div className="rounded-lg border border-[#292b37] bg-[#171922] p-4 transition hover:border-[#414355]">
      <div className="flex items-center justify-between">
        <p className="text-[11px] font-medium text-slate-400">{title}</p>
        <div
          className={`flex h-8 w-8 items-center justify-center rounded-lg ${color}`}
        >
          <Icon size={17} />
        </div>
      </div>
      <p className="mt-4 text-[25px] font-semibold tracking-tight text-white">
        {value}
      </p>
      <p className="mt-1 text-[10px] text-slate-500">{caption}</p>
    </div>
  );
}

function ResponseChart({ points }) {
  const chartWidth = 720;
  const chartHeight = 190;
  const left = 42;
  const right = 12;
  const top = 12;
  const bottom = 28;
  const plotWidth = chartWidth - left - right;
  const plotHeight = chartHeight - top - bottom;
  const values = points.map((point) => point.value);
  const maxValue = Math.max(100, ...values) * 1.2;

  const coordinates = points.map((point, index) => ({
    x:
      left +
      (points.length <= 1
        ? plotWidth / 2
        : (index / (points.length - 1)) * plotWidth),
    y: top + plotHeight - (point.value / maxValue) * plotHeight,
  }));

  const line = coordinates
    .map((point, index) => `${index === 0 ? "M" : "L"} ${point.x} ${point.y}`)
    .join(" ");
  const area = coordinates.length
    ? `${line} L ${coordinates.at(-1).x} ${top + plotHeight} L ${coordinates[0].x} ${top + plotHeight} Z`
    : "";

  return (
    <div className="px-3 pb-3 pt-2">
      {points.length === 0 ? (
        <div className="flex h-[190px] flex-col items-center justify-center text-center">
          <Activity size={22} className="text-slate-600" />
          <p className="mt-3 text-[11px] font-medium text-slate-400">
            No response-time data yet
          </p>
          <p className="mt-1 text-[10px] text-slate-600">
            Run an API test to populate this chart.
          </p>
        </div>
      ) : (
        <svg
          viewBox={`0 0 ${chartWidth} ${chartHeight}`}
          className="h-[190px] w-full"
          role="img"
          aria-label="API response time chart"
        >
          <defs>
            <linearGradient id="responseFill" x1="0" x2="0" y1="0" y2="1">
              <stop offset="0%" stopColor="#8b5cf6" stopOpacity=".24" />
              <stop offset="100%" stopColor="#8b5cf6" stopOpacity="0" />
            </linearGradient>
          </defs>
          {[0, 1, 2, 3].map((tick) => {
            const y = top + (plotHeight / 3) * tick;
            return (
              <g key={tick}>
                <line
                  x1={left}
                  x2={chartWidth - right}
                  y1={y}
                  y2={y}
                  stroke="#30313e"
                  strokeDasharray="3 5"
                />
                <text
                  x={left - 8}
                  y={y + 3}
                  textAnchor="end"
                  fill="#737789"
                  fontSize="9"
                >
                  {Math.round(maxValue * (1 - tick / 3))}
                </text>
              </g>
            );
          })}
          {area && <path d={area} fill="url(#responseFill)" />}
          {line && (
            <path
              d={line}
              fill="none"
              stroke="#9b72ff"
              strokeWidth="2.5"
              strokeLinecap="round"
              strokeLinejoin="round"
            />
          )}
          {coordinates.map((point, index) => (
            <circle
              key={index}
              cx={point.x}
              cy={point.y}
              r="3"
              fill="#b49aff"
              stroke="#171922"
              strokeWidth="2"
            />
          ))}
          <text x={left} y={chartHeight - 7} fill="#737789" fontSize="9">
            Earlier tests
          </text>
          <text
            x={chartWidth - right}
            y={chartHeight - 7}
            textAnchor="end"
            fill="#737789"
            fontSize="9"
          >
            Latest tests
          </text>
        </svg>
      )}
      <div className="mt-1 flex items-center justify-between px-1">
        <span className="flex items-center gap-2 text-[10px] text-slate-500">
          <span className="h-2 w-2 rounded-full bg-violet-400" />
          Response time
        </span>
        <span className="text-[10px] text-slate-500">
          Milliseconds · recent executions
        </span>
      </div>
    </div>
  );
}

function EmptyState({ icon: Icon, title, description, action }) {
  return (
    <div className="flex min-h-[190px] flex-col items-center justify-center px-5 text-center">
      <div className="flex h-10 w-10 items-center justify-center rounded-lg border border-[#303241] bg-[#20222e] text-slate-400">
        <Icon size={18} />
      </div>
      <p className="mt-3 text-[12px] font-medium text-slate-300">{title}</p>
      <p className="mt-1 max-w-xs text-[10px] leading-5 text-slate-500">
        {description}
      </p>
      {action}
    </div>
  );
}

function Dashboard({ data, onNavigate, onSelectRun, onNewRun }) {
  const { runs, details, health } = data;

  const stats = useMemo(() => {
    const totalTests = runs.reduce(
      (sum, run) => sum + (run.total_tests || 0),
      0,
    );
    const passed = runs.reduce((sum, run) => sum + (run.passed_tests || 0), 0);
    const timings = details.flatMap((detail) =>
      (detail.test_cases || []).flatMap((test) =>
        (test.results || [])
          .filter((result) => result.response_time_ms != null)
          .map((result) => Number(result.response_time_ms)),
      ),
    );
    const average = timings.length
      ? timings.reduce((sum, value) => sum + value, 0) / timings.length
      : null;

    return {
      totalRuns: runs.length,
      totalTests,
      passRate: totalTests ? (passed / totalTests) * 100 : null,
      average,
      timings,
    };
  }, [runs, details]);

  const chartPoints = useMemo(() => {
    const results = details.flatMap((detail) =>
      (detail.test_cases || []).flatMap((test) =>
        (test.results || [])
          .filter((result) => result.response_time_ms != null)
          .map((result) => ({
            value: Number(result.response_time_ms),
            date: result.executed_at,
          })),
      ),
    );
    return results
      .sort((a, b) => new Date(a.date) - new Date(b.date))
      .slice(-24);
  }, [details]);

  const latest = runs[0];
  const latestDetail = latest
    ? details.find((item) => item.id === latest.id)
    : null;
  const latestAgents = latestDetail?.agent_activities || [];

  return (
    <div className="mx-auto max-w-[1600px] space-y-5 px-5 py-6 sm:px-7">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
        <div>
          <p className="text-[10px] font-semibold uppercase tracking-[.16em] text-violet-400">
            Workspace
          </p>
          <h1 className="mt-1 text-[26px] font-semibold tracking-tight text-white">
            Dashboard
          </h1>
          <p className="mt-1 text-[12px] text-slate-400">
            Monitor API quality and test execution at a glance.
          </p>
        </div>
        <button
          onClick={onNewRun}
          className="inline-flex h-9 items-center justify-center gap-2 rounded-md bg-violet-600 px-4 text-[11px] font-semibold text-white transition hover:bg-violet-500"
        >
          <Plus size={15} /> New test run
        </button>
      </div>

      <section className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-4">
        <MetricCard
          title="Runs loaded"
          value={stats.totalRuns}
          caption="Latest 20 records"
          icon={Zap}
          color="bg-violet-500/10 text-violet-400"
        />
        <MetricCard
          title="Tests executed"
          value={stats.totalTests}
          caption="Across loaded run history"
          icon={Activity}
          color="bg-sky-500/10 text-sky-400"
        />
        <MetricCard
          title="Pass rate"
          value={stats.passRate == null ? "—" : `${stats.passRate.toFixed(1)}%`}
          caption="Passed / total tests in loaded runs"
          icon={CheckCircle2}
          color="bg-emerald-500/10 text-emerald-400"
        />
        <MetricCard
          title="Avg. response time"
          value={stats.average == null ? "—" : formatDuration(stats.average)}
          caption="From retrieved test results"
          icon={Gauge}
          color="bg-amber-500/10 text-amber-300"
        />
      </section>

      <section className="grid gap-4 xl:grid-cols-[1.85fr_1fr]">
        <Panel
          title="API response time"
          subtitle="Measured response times from recent test executions"
          action={
            <span className="rounded-md border border-[#343545] px-2 py-1 text-[9px] text-slate-500">
              RECENT RESULTS
            </span>
          }
        >
          <ResponseChart points={chartPoints} />
        </Panel>

        <Panel
          title="Latest test run"
          subtitle="Most recently created execution"
          action={latest && <StatusBadge status={latest.status} />}
        >
          {latest ? (
            <div className="p-4">
              <p className="text-[10px] text-slate-500">API / project</p>
              <p className="mt-1 truncate text-[13px] font-semibold text-slate-100">
                {latest.api_name}
              </p>
              <p className="mt-1 truncate text-[10px] text-slate-500">
                {latest.base_url}
              </p>
              <div className="mt-5 grid grid-cols-3 gap-2 border-y border-[#2b2d39] py-4">
                <div>
                  <p className="text-[9px] text-slate-500">Total</p>
                  <p className="mt-1 text-lg font-semibold text-white">
                    {latest.total_tests}
                  </p>
                </div>
                <div>
                  <p className="text-[9px] text-slate-500">Passed</p>
                  <p className="mt-1 text-lg font-semibold text-emerald-400">
                    {latest.passed_tests}
                  </p>
                </div>
                <div>
                  <p className="text-[9px] text-slate-500">Failed</p>
                  <p className="mt-1 text-lg font-semibold text-rose-400">
                    {latest.failed_tests}
                  </p>
                </div>
              </div>
              <div className="mt-3 flex items-center justify-between text-[10px] text-slate-500">
                <span>{formatDate(latest.created_at)}</span>
                <button
                  onClick={() => onSelectRun(latest.id)}
                  className="flex items-center gap-1 font-semibold text-violet-400 hover:text-violet-300"
                >
                  View run <ArrowRight size={12} />
                </button>
              </div>
            </div>
          ) : (
            <EmptyState
              icon={Play}
              title="No test runs yet"
              description="Create your first run to see execution details here."
              action={
                <button
                  onClick={onNewRun}
                  className="mt-3 text-[10px] font-semibold text-violet-400"
                >
                  Create a test run →
                </button>
              }
            />
          )}
        </Panel>
      </section>

      <section className="grid gap-4 xl:grid-cols-[1.2fr_0.8fr_1.2fr]">
        <Panel title="System health" subtitle="Backend health endpoint">
          <div className="space-y-3 p-4">
            <div className="flex items-center gap-3">
              <div className="flex h-8 w-8 items-center justify-center rounded-md bg-sky-500/10 text-sky-400">
                <Server size={16} />
              </div>
              <div className="min-w-0 flex-1">
                <p className="text-[11px] font-medium text-slate-200">
                  FastAPI backend
                </p>
                <p className="text-[10px] text-slate-500">GET /api/health</p>
              </div>
              <span
                className={`text-[10px] font-semibold ${health === "ok" ? "text-emerald-400" : "text-rose-400"}`}
              >
                {health === "ok"
                  ? "Healthy"
                  : health === "error"
                    ? "Unreachable"
                    : "Checking"}
              </span>
            </div>
            <div className="flex items-center gap-3 border-t border-[#2b2d39] pt-3">
              <div className="flex h-8 w-8 items-center justify-center rounded-md bg-violet-500/10 text-violet-400">
                <Activity size={16} />
              </div>
              <div className="min-w-0 flex-1">
                <p className="text-[11px] font-medium text-slate-200">
                  Neon database
                </p>
                <p className="text-[10px] text-slate-500">
                  Not independently checked
                </p>
              </div>
              <span className="text-[10px] text-slate-500">Unknown</span>
            </div>
            <p className="border-t border-[#2b2d39] pt-3 text-[9px] leading-4 text-slate-600">
              The current health endpoint verifies the API process only. It does
              not verify database connectivity.
            </p>
          </div>
        </Panel>

        <Panel
          title="AI agent workflow"
          subtitle="Agents recorded for latest run"
        >
          {latestAgents.length ? (
            <div className="divide-y divide-[#2b2d39] px-4">
              {latestAgents.map((agent) => (
                <div
                  key={agent.id}
                  className="flex items-center gap-2.5 py-2.5"
                >
                  <div className="flex h-7 w-7 items-center justify-center rounded-md bg-violet-500/10 text-violet-400">
                    <Sparkles size={13} />
                  </div>
                  <div className="min-w-0 flex-1">
                    <p className="text-[10px] font-semibold text-slate-200">
                      {agent.agent_name}
                    </p>
                    <p className="truncate text-[9px] text-slate-500">
                      {agent.activity_message}
                    </p>
                  </div>
                  <StatusBadge status={agent.status} />
                </div>
              ))}
            </div>
          ) : (
            <div className="px-4 py-6 text-center">
              <Sparkles size={19} className="mx-auto text-slate-600" />
              <p className="mt-2 text-[10px] text-slate-500">
                Agent activity appears after a run completes.
              </p>
            </div>
          )}
        </Panel>

        <Panel
          title="Recent runs"
          subtitle="Latest persisted executions"
          action={
            <button
              onClick={() => onNavigate("Runs")}
              className="text-[10px] font-semibold text-violet-400 hover:text-violet-300"
            >
              View all →
            </button>
          }
        >
          {runs.length ? (
            <div className="divide-y divide-[#2b2d39]">
              {runs.slice(0, 5).map((run) => (
                <button
                  key={run.id}
                  onClick={() => onSelectRun(run.id)}
                  className="grid w-full grid-cols-[1fr_auto] items-center gap-3 px-4 py-3 text-left transition hover:bg-white/[0.025]"
                >
                  <div className="min-w-0">
                    <p className="truncate text-[11px] font-medium text-slate-200">
                      {run.api_name}
                    </p>
                    <p className="mt-1 text-[9px] text-slate-500">
                      {formatDate(run.created_at)} · {run.total_tests} tests
                    </p>
                  </div>
                  <StatusBadge status={run.status} />
                </button>
              ))}
            </div>
          ) : (
            <EmptyState
              icon={Clock3}
              title="No run history"
              description="Completed and failed runs will appear here."
            />
          )}
        </Panel>
      </section>
    </div>
  );
}

function RunsPage({ runs, onSelectRun, onNewRun }) {
  return (
    <div className="mx-auto max-w-[1500px] space-y-5 px-5 py-7 sm:px-7">
      <div className="flex items-end justify-between gap-3">
        <div>
          <h1 className="text-[24px] font-semibold text-white">Test runs</h1>
          <p className="mt-1 text-[11px] text-slate-500">
            Execution history stored in your database.
          </p>
        </div>
        <button
          onClick={onNewRun}
          className="flex h-9 items-center gap-2 rounded-md bg-violet-600 px-3 text-[11px] font-semibold text-white hover:bg-violet-500"
        >
          <Plus size={14} /> New run
        </button>
      </div>
      <Panel
        title="Run history"
        subtitle={`${runs.length} recent records loaded`}
      >
        {runs.length ? (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[650px] text-left">
              <thead className="bg-[#1c1e29] text-[10px] text-slate-500">
                <tr>
                  <th className="px-4 py-3 font-medium">API / Project</th>
                  <th className="px-4 py-3 font-medium">Created</th>
                  <th className="px-4 py-3 font-medium">Tests</th>
                  <th className="px-4 py-3 font-medium">Passed</th>
                  <th className="px-4 py-3 font-medium">Failed</th>
                  <th className="px-4 py-3 font-medium">Status</th>
                  <th className="px-4 py-3" />
                </tr>
              </thead>
              <tbody className="divide-y divide-[#292b37]">
                {runs.map((run) => (
                  <tr
                    key={run.id}
                    className="text-[11px] text-slate-300 hover:bg-white/[0.02]"
                  >
                    <td className="max-w-[230px] px-4 py-3">
                      <p className="truncate font-medium text-slate-200">
                        {run.api_name}
                      </p>
                      <p className="mt-1 truncate text-[9px] text-slate-500">
                        {run.base_url}
                      </p>
                    </td>
                    <td className="whitespace-nowrap px-4 py-3 text-slate-400">
                      {formatDate(run.created_at)}
                    </td>
                    <td className="px-4 py-3">{run.total_tests}</td>
                    <td className="px-4 py-3 text-emerald-400">
                      {run.passed_tests}
                    </td>
                    <td className="px-4 py-3 text-rose-400">
                      {run.failed_tests + (run.error_tests || 0)}
                    </td>
                    <td className="px-4 py-3">
                      <StatusBadge status={run.status} />
                    </td>
                    <td className="px-4 py-3">
                      <button
                        onClick={() => onSelectRun(run.id)}
                        className="text-violet-400 hover:text-violet-300"
                      >
                        <ArrowUpRight size={15} />
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <EmptyState
            icon={FlaskConical}
            title="No test runs found"
            description="Start a test run and it will be saved here."
          />
        )}
      </Panel>
    </div>
  );
}

function NewRunPage({ onBack, onCreated }) {
  const [targetUrl, setTargetUrl] = useState("");
  const [spec, setSpec] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [validation, setValidation] = useState(null);

  function validateSpec() {
    try {
      const parsed = JSON.parse(spec);
      if (!parsed.openapi || !String(parsed.openapi).startsWith("3.")) {
        throw new Error("The document must declare an OpenAPI 3.x version.");
      }
      if (!parsed.paths || typeof parsed.paths !== "object") {
        throw new Error("The OpenAPI document must contain a paths object.");
      }
      setValidation({
        title: parsed.info?.title || "Untitled API",
        paths: Object.keys(parsed.paths).length,
      });
      setError("");
      return true;
    } catch (err) {
      setValidation(null);
      setError(
        err instanceof SyntaxError
          ? "The OpenAPI document is not valid JSON."
          : err.message,
      );
      return false;
    }
  }

  async function submit(event) {
    event.preventDefault();
    setError("");
    if (!validateSpec()) return;
    setBusy(true);

    try {
      const result = await apiRequest("/api/runs", {
        method: "POST",
        body: JSON.stringify({
          raw_openapi_json: spec,
          target_url: targetUrl.trim(),
        }),
      });
      await onCreated(result);
    } catch (err) {
      setError(err.message || "Could not create the test run.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="mx-auto max-w-[1050px] space-y-5 px-5 py-7 sm:px-7">
      <div>
        <button
          onClick={onBack}
          className="mb-3 text-[10px] text-slate-500 hover:text-violet-400"
        >
          ← Back to dashboard
        </button>
        <h1 className="text-[24px] font-semibold text-white">
          Create test run
        </h1>
        <p className="mt-1 text-[11px] text-slate-500">
          Provide an OpenAPI 3.x JSON specification and an approved API target.
        </p>
      </div>

      <form onSubmit={submit} className="space-y-4">
        <Panel
          title="API target"
          subtitle="The base URL must match a server declared in your OpenAPI specification."
        >
          <div className="p-4">
            <label
              className="mb-2 block text-[11px] font-medium text-slate-300"
              htmlFor="targetUrl"
            >
              Target base URL
            </label>
            <input
              id="targetUrl"
              required
              type="url"
              value={targetUrl}
              onChange={(event) => setTargetUrl(event.target.value)}
              placeholder="https://api.example.com"
              className="h-10 w-full rounded-md border border-[#343645] bg-[#10121a] px-3 text-[12px] text-slate-100 outline-none placeholder:text-slate-600 focus:border-violet-500"
            />
            <p className="mt-2 text-[10px] leading-5 text-slate-500">
              Only approved public HTTPS targets are supported. Private, local,
              and metadata addresses are blocked by the backend.
            </p>
          </div>
        </Panel>

        <Panel
          title="OpenAPI specification"
          subtitle="Paste the raw JSON document. OpenAPI 3.x JSON is supported."
        >
          <div className="p-4">
            <textarea
              required
              value={spec}
              onChange={(event) => {
                setSpec(event.target.value);
                setValidation(null);
              }}
              rows={16}
              spellCheck="false"
              placeholder={
                '{\n  "openapi": "3.0.0",\n  "info": {\n    "title": "My API",\n    "version": "1.0.0"\n  },\n  "servers": [\n    { "url": "https://api.example.com" }\n  ],\n  "paths": {}\n}'
              }
              className="w-full resize-y rounded-md border border-[#343645] bg-[#10121a] p-3 font-mono text-[11px] leading-5 text-slate-300 outline-none placeholder:text-slate-700 focus:border-violet-500"
            />
            <div className="mt-3 flex flex-wrap items-center justify-between gap-3">
              <button
                type="button"
                onClick={validateSpec}
                className="rounded-md border border-[#393b4a] px-3 py-2 text-[10px] font-medium text-slate-300 hover:bg-white/[0.04]"
              >
                Validate JSON
              </button>
              {validation && (
                <span className="flex items-center gap-2 text-[10px] text-emerald-400">
                  <Check size={13} /> {validation.title} · {validation.paths}{" "}
                  paths detected
                </span>
              )}
            </div>
          </div>
        </Panel>

        {error && (
          <div className="flex items-start gap-2 rounded-md border border-rose-500/20 bg-rose-500/[0.07] p-3 text-[11px] text-rose-300">
            <AlertCircle size={15} className="mt-0.5 shrink-0" /> {error}
          </div>
        )}

        <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-amber-500/20 bg-amber-500/[0.04] p-3">
          <p className="max-w-xl text-[10px] leading-5 text-amber-200/80">
            Starting a run sends real GET/HEAD requests to the target API. Only
            test systems you own or are authorized to assess.
          </p>
          <button
            disabled={busy || !targetUrl.trim() || !spec.trim()}
            type="submit"
            className="flex h-9 items-center gap-2 rounded-md bg-violet-600 px-4 text-[11px] font-semibold text-white hover:bg-violet-500 disabled:cursor-not-allowed disabled:opacity-50"
          >
            {busy ? (
              <>
                <LoaderCircle size={14} className="animate-spin" /> Running
                workflow...
              </>
            ) : (
              <>
                <Play size={14} /> Start test run
              </>
            )}
          </button>
        </div>
      </form>
    </div>
  );
}

function RunDetailPage({ run, report, loading, onBack, onLoadReport }) {
  if (loading || !run) {
    return (
      <div className="flex min-h-[60vh] items-center justify-center gap-3 text-[12px] text-slate-400">
        <LoaderCircle size={18} className="animate-spin" /> Loading run
        details...
      </div>
    );
  }

  const results = run.test_cases.flatMap((test) =>
    test.results.map((result) => ({ ...result, test })),
  );

  return (
    <div className="mx-auto max-w-[1450px] space-y-5 px-5 py-7 sm:px-7">
      <button
        onClick={onBack}
        className="text-[10px] text-slate-500 hover:text-violet-400"
      >
        ← Back to runs
      </button>
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 className="text-[23px] font-semibold text-white">
            {run.api_name}
          </h1>
          <p className="mt-1 break-all text-[10px] text-slate-500">
            {run.base_url}
          </p>
          <p className="mt-2 text-[10px] text-slate-500">Run ID: {run.id}</p>
        </div>
        <div className="flex items-center gap-2">
          <StatusBadge status={run.status} />
          <button
            onClick={onLoadReport}
            className="flex h-8 items-center gap-2 rounded-md border border-[#393b4a] px-3 text-[10px] text-slate-300 hover:bg-white/[0.04]"
          >
            <FileText size={13} /> Load QA report
          </button>
        </div>
      </div>

      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <MetricCard
          title="Total tests"
          value={run.total_tests}
          caption="Generated test cases"
          icon={FlaskConical}
          color="bg-violet-500/10 text-violet-400"
        />
        <MetricCard
          title="Passed"
          value={run.passed_tests}
          caption="Successful tests"
          icon={CheckCircle2}
          color="bg-emerald-500/10 text-emerald-400"
        />
        <MetricCard
          title="Failed"
          value={run.failed_tests}
          caption="Unsuccessful assertions or status"
          icon={AlertCircle}
          color="bg-rose-500/10 text-rose-400"
        />
        <MetricCard
          title="Execution results"
          value={results.length}
          caption="Persisted HTTP results"
          icon={Activity}
          color="bg-sky-500/10 text-sky-400"
        />
      </div>

      <Panel title="Test results" subtitle="Deterministic execution evidence">
        {results.length ? (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[750px] text-left">
              <thead className="bg-[#1c1e29] text-[10px] text-slate-500">
                <tr>
                  <th className="px-4 py-3 font-medium">Test / Endpoint</th>
                  <th className="px-4 py-3 font-medium">Method</th>
                  <th className="px-4 py-3 font-medium">Expected</th>
                  <th className="px-4 py-3 font-medium">Actual</th>
                  <th className="px-4 py-3 font-medium">Duration</th>
                  <th className="px-4 py-3 font-medium">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#292b37]">
                {results.map(({ test, ...result }) => (
                  <tr key={result.id} className="text-[10px] text-slate-300">
                    <td className="max-w-[260px] px-4 py-3">
                      <p className="font-medium text-slate-200">
                        {test.scenario}
                      </p>
                      <p className="mt-1 truncate text-slate-500">
                        {test.endpoint}
                      </p>
                    </td>
                    <td className="px-4 py-3 font-mono">{test.method}</td>
                    <td className="px-4 py-3">{test.expected_status ?? "—"}</td>
                    <td className="px-4 py-3">
                      {result.actual_status_code ?? "—"}
                    </td>
                    <td className="px-4 py-3">
                      {formatDuration(result.response_time_ms)}
                    </td>
                    <td className="px-4 py-3">
                      <StatusBadge status={result.status} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <EmptyState
            icon={Activity}
            title="No execution results"
            description="This run has no persisted test results."
          />
        )}
      </Panel>

      <Panel title="Agent activity" subtitle="Recorded workflow activities">
        {run.agent_activities.length ? (
          <div className="grid gap-2 p-4 sm:grid-cols-2 lg:grid-cols-3">
            {run.agent_activities.map((agent) => (
              <div
                key={agent.id}
                className="rounded-md border border-[#303241] bg-[#12141c] p-3"
              >
                <div className="flex items-center justify-between">
                  <p className="text-[11px] font-semibold text-slate-200">
                    {agent.agent_name}
                  </p>
                  <StatusBadge status={agent.status} />
                </div>
                <p className="mt-2 text-[10px] leading-5 text-slate-500">
                  {agent.activity_message}
                </p>
                <p className="mt-2 text-[9px] text-slate-600">
                  {formatDate(agent.created_at)}
                </p>
              </div>
            ))}
          </div>
        ) : (
          <EmptyState
            icon={Sparkles}
            title="No agent activities"
            description="No agent activity records were returned for this run."
          />
        )}
      </Panel>

      {report && (
        <Panel
          title="QA report"
          subtitle={`${report.api_name} · ${report.api_version}`}
        >
          <div className="space-y-4 p-4">
            <p className="text-[12px] leading-6 text-slate-300">
              {report.executive_summary}
            </p>
            {report.important_observations?.length > 0 && (
              <div>
                <h3 className="mb-2 text-[11px] font-semibold text-slate-200">
                  Important observations
                </h3>
                <ul className="list-inside list-disc space-y-1 text-[10px] leading-5 text-slate-400">
                  {report.important_observations.map((item, index) => (
                    <li key={index}>{item}</li>
                  ))}
                </ul>
              </div>
            )}
            {report.recommendations?.length > 0 && (
              <div>
                <h3 className="mb-2 text-[11px] font-semibold text-slate-200">
                  Recommendations
                </h3>
                <ul className="list-inside list-disc space-y-1 text-[10px] leading-5 text-slate-400">
                  {report.recommendations.map((item, index) => (
                    <li key={index}>{item}</li>
                  ))}
                </ul>
              </div>
            )}
            {report.failure_analysis?.length > 0 && (
              <div>
                <h3 className="mb-2 text-[11px] font-semibold text-slate-200">
                  Failure analysis
                </h3>
                {report.failure_analysis.map((finding, index) => (
                  <div
                    key={index}
                    className="mb-2 rounded-md border border-rose-500/15 bg-rose-500/[0.04] p-3"
                  >
                    <p className="text-[11px] font-medium text-rose-300">
                      {finding.method} {finding.endpoint} · {finding.status}
                    </p>
                    <p className="mt-2 text-[10px] leading-5 text-slate-400">
                      {finding.possible_explanation}
                    </p>
                    <p className="mt-1 text-[10px] leading-5 text-slate-500">
                      Recommendation: {finding.recommendation}
                    </p>
                  </div>
                ))}
              </div>
            )}
          </div>
        </Panel>
      )}

      {run.error && (
        <div className="rounded-md border border-rose-500/20 bg-rose-500/[0.06] p-3 text-[11px] text-rose-300">
          {run.error}
        </div>
      )}
    </div>
  );
}

function SimplePage({ page, onBack }) {
  return (
    <div className="flex min-h-[65vh] flex-col items-center justify-center px-6 text-center">
      <div className="flex h-11 w-11 items-center justify-center rounded-xl border border-[#303241] bg-[#171922] text-violet-400">
        {page === "API Explorer" ? <Code2 size={20} /> : <FileText size={20} />}
      </div>
      <h1 className="mt-4 text-lg font-semibold text-white">{page}</h1>
      <p className="mt-2 max-w-sm text-[11px] leading-5 text-slate-500">
        This section will be built on top of the existing TestSmith API
        contracts.
      </p>
      <button
        onClick={onBack}
        className="mt-4 text-[10px] font-semibold text-violet-400 hover:text-violet-300"
      >
        Return to dashboard
      </button>
    </div>
  );
}

function LoginPage({ password, setPassword, error, busy, onSubmit }) {
  return (
    <div className="flex min-h-screen items-center justify-center bg-[#0c0d12] px-5 text-slate-200">
      <div className="w-full max-w-md rounded-2xl border border-[#292a36] bg-[#14151d] p-8 shadow-2xl">
        <div className="mb-8 flex items-center gap-3">
          <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-violet-500/15 text-violet-300">
            <FlaskConical size={23} />
          </div>
          <div>
            <h1 className="text-xl font-semibold tracking-tight text-white">
              TestSmith
            </h1>
            <p className="text-xs text-slate-500">
              API Testing & Quality Assurance
            </p>
          </div>
        </div>

        <h2 className="text-2xl font-semibold text-white">Welcome back</h2>
        <p className="mt-2 text-sm text-slate-400">
          Sign in to access your testing workspace.
        </p>

        <form onSubmit={onSubmit} className="mt-8 space-y-5">
          <div>
            <label
              htmlFor="owner-password"
              className="mb-2 block text-xs font-medium text-slate-300"
            >
              Owner password
            </label>
            <input
              id="owner-password"
              type="password"
              autoComplete="current-password"
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              placeholder="Enter your password"
              required
              disabled={busy}
              className="w-full rounded-lg border border-[#343541] bg-[#0c0d12] px-4 py-3 text-sm text-white outline-none transition placeholder:text-slate-600 focus:border-violet-500"
            />
          </div>

          {error && (
            <div className="flex items-center gap-2 rounded-lg border border-rose-500/20 bg-rose-500/[0.06] p-3 text-xs text-rose-300">
              <AlertCircle size={15} />
              {error}
            </div>
          )}

          <button
            type="submit"
            disabled={busy || !password}
            className="flex w-full items-center justify-center gap-2 rounded-lg bg-violet-600 px-4 py-3 text-sm font-semibold text-white transition hover:bg-violet-500 disabled:cursor-not-allowed disabled:opacity-50"
          >
            {busy ? (
              <>
                <LoaderCircle size={16} className="animate-spin" />
                Signing in...
              </>
            ) : (
              <>
                Sign in
                <ArrowRight size={16} />
              </>
            )}
          </button>
        </form>

        <p className="mt-8 text-center text-[11px] text-slate-600">
          Private workspace · Authorized owner access only
        </p>
      </div>
    </div>
  );
}

export default function App() {
  const [authenticated, setAuthenticated] = useState(false);
  const [authChecking, setAuthChecking] = useState(true);
  const [authPassword, setAuthPassword] = useState("");
  const [authError, setAuthError] = useState("");
  const [authBusy, setAuthBusy] = useState(false);
  useEffect(() => {
    let cancelled = false;

    async function checkSession() {
      try {
        await apiRequest("/api/auth/me");
        if (!cancelled) setAuthenticated(true);
      } catch {
        if (!cancelled) setAuthenticated(false);
      } finally {
        if (!cancelled) setAuthChecking(false);
      }
    }

    checkSession();

    return () => {
      cancelled = true;
    };
  }, []);

  const [page, setPage] = useState("Dashboard");
  const [mobileOpen, setMobileOpen] = useState(false);
  const [health, setHealth] = useState("checking");
  const [runs, setRuns] = useState([]);
  const [details, setDetails] = useState([]);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState("");
  const [selectedRunId, setSelectedRunId] = useState(null);
  const [selectedRun, setSelectedRun] = useState(null);
  const [selectedReport, setSelectedReport] = useState(null);
  const [detailLoading, setDetailLoading] = useState(false);

  const loadDashboard = useCallback(async () => {
    setLoading(true);
    setLoadError("");

    const healthPromise = apiRequest("/api/health")
      .then((result) => setHealth(result.status === "ok" ? "ok" : "error"))
      .catch(() => setHealth("error"));

    try {
      const history = await apiRequest("/api/runs?limit=20&offset=0");
      setRuns(history);

      const detailResults = await Promise.all(
        history
          .slice(0, 10)
          .map((run) => apiRequest(`/api/runs/${run.id}`).catch(() => null)),
      );
      setDetails(detailResults.filter(Boolean));
    } catch (error) {
      setLoadError(error.message);
      setRuns([]);
      setDetails([]);
    } finally {
      await healthPromise;
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    let cancelled = false;

    async function initializeDashboard() {
      if (cancelled) return;

      await loadDashboard();
    }

    const timeoutId = setTimeout(initializeDashboard, 0);

    return () => {
      cancelled = true;
      clearTimeout(timeoutId);
    };
  }, [loadDashboard]);

  async function handleLogin(event) {
    event.preventDefault();
    setAuthBusy(true);
    setAuthError("");

    try {
      await apiRequest("/api/auth/login", {
        method: "POST",
        body: JSON.stringify({ password: authPassword }),
      });

      setAuthPassword("");
      setAuthenticated(true);
    } catch (error) {
      setAuthError(error.message);
    } finally {
      setAuthBusy(false);
    }
  }

  async function handleLogout() {
    try {
      await apiRequest("/api/auth/logout", {
        method: "POST",
      });
    } finally {
      setAuthenticated(false);
      setAuthPassword("");
      setPage("Dashboard");
      setRuns([]);
      setDetails([]);
      setSelectedRun(null);
      setSelectedReport(null);
      setSelectedRunId(null);
    }
  }

  const openRun = useCallback(async (id) => {
    setPage("Run details");
    setSelectedRunId(id);
    setSelectedRun(null);
    setSelectedReport(null);
    setDetailLoading(true);

    try {
      const detail = await apiRequest(`/api/runs/${id}`);
      setSelectedRun(detail);
    } catch (error) {
      setLoadError(error.message);
    } finally {
      setDetailLoading(false);
    }
  }, []);

  async function loadReport() {
    if (!selectedRunId) return;
    try {
      const result = await apiRequest(`/api/runs/${selectedRunId}/report`);
      setSelectedReport(result);
    } catch (error) {
      setLoadError(error.message);
    }
  }

  async function handleCreated(result) {
    await loadDashboard();
    if (result?.id) {
      await openRun(result.id);
    } else {
      setPage("Runs");
    }
  }

  function navigate(nextPage) {
    setPage(nextPage);
    setSelectedRunId(null);
    setSelectedRun(null);
    setSelectedReport(null);
    setLoadError("");
  }

  if (authChecking) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-[#0c0d12] text-slate-400">
        <LoaderCircle size={24} className="animate-spin" />
        <span className="ml-3 text-sm">Checking your session...</span>
      </div>
    );
  }

  if (!authenticated) {
    return (
      <LoginPage
        password={authPassword}
        setPassword={setAuthPassword}
        error={authError}
        busy={authBusy}
        onSubmit={handleLogin}
      />
    );
  }

  return (
    <div className="flex min-h-screen bg-[#0c0d12] text-slate-200">
      <Sidebar
        page={page}
        onNavigate={navigate}
        mobileOpen={mobileOpen}
        onClose={() => setMobileOpen(false)}
      />
      <div className="flex min-h-screen min-w-0 flex-1 flex-col">
        <Topbar
          page={page}
          health={health}
          onRefresh={loadDashboard}
          loading={loading}
          onMenu={() => setMobileOpen(true)}
          onLogout={handleLogout}
        />

        <main className="min-w-0 flex-1">
          {loadError && (
            <div className="mx-5 mt-4 flex items-start gap-2 rounded-md border border-rose-500/20 bg-rose-500/[0.06] p-3 text-[11px] text-rose-300 sm:mx-7">
              <AlertCircle size={15} className="mt-0.5 shrink-0" />
              <span className="flex-1">{loadError}</span>
              <button
                onClick={() => setLoadError("")}
                aria-label="Dismiss error"
              >
                <X size={14} />
              </button>
            </div>
          )}

          {page === "Dashboard" && (
            <Dashboard
              data={{ runs, details, health }}
              onNavigate={navigate}
              onSelectRun={openRun}
              onNewRun={() => navigate("New test run")}
            />
          )}

          {page === "Runs" && (
            <RunsPage
              runs={runs}
              onSelectRun={openRun}
              onNewRun={() => navigate("New test run")}
            />
          )}

          {page === "New test run" && (
            <NewRunPage
              onBack={() => navigate("Dashboard")}
              onCreated={handleCreated}
            />
          )}

          {page === "Run details" && (
            <RunDetailPage
              run={selectedRun}
              report={selectedReport}
              loading={detailLoading}
              onBack={() => navigate("Runs")}
              onLoadReport={loadReport}
            />
          )}

          {(page === "API Explorer" || page === "QA Reports") && (
            <SimplePage page={page} onBack={() => navigate("Dashboard")} />
          )}
        </main>

        <footer className="border-t border-[#252631] bg-[#101117] px-5 py-3 text-center text-[9px] text-slate-600">
          TestSmith · Autonomous API Testing & Quality Assurance
        </footer>
      </div>
    </div>
  );
}
