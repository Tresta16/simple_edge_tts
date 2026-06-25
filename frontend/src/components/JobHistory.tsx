import { useMemo, useState } from "react";
import { Link } from "@tanstack/react-router";
import {
  AlertCircle,
  CheckSquare,
  Clock3,
  FileText,
  Mic2,
  Trash2,
  X
} from "lucide-react";

import type { TtsJobPublic } from "../client";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle
} from "@/components/ui/card";
import { Checkbox } from "@/components/ui/checkbox";
import { Label } from "@/components/ui/label";
import { useI18n, type UiLanguage } from "@/i18n";
import { cn } from "@/lib/utils";
import {
  useBatchDeleteTtsJobs,
  useDeleteTtsJob,
  useTtsJobs
} from "../hooks/useTtsApi";

export function JobHistory() {
  const { language, t } = useI18n();
  const jobsQuery = useTtsJobs();
  const deleteJobMutation = useDeleteTtsJob();
  const batchDeleteMutation = useBatchDeleteTtsJobs();
  const [selectedJobIds, setSelectedJobIds] = useState<Set<string>>(() => new Set());
  const [deleteSummary, setDeleteSummary] = useState("");
  const jobs = jobsQuery.data?.data ?? [];
  const deletableJobIds = useMemo(
    () => jobs.filter((job) => job.status !== "running").map((job) => job.id),
    [jobs]
  );
  const selectedCount = selectedJobIds.size;
  const isAllDeletableSelected =
    deletableJobIds.length > 0 &&
    deletableJobIds.every((jobId) => selectedJobIds.has(jobId));

  async function handleDeleteJob(jobId: string): Promise<void> {
    if (!window.confirm(t("deleteConfirm"))) {
      return;
    }

    setDeleteSummary("");
    await deleteJobMutation.mutateAsync(jobId);
    setSelectedJobIds((currentJobIds) => {
      const nextJobIds = new Set(currentJobIds);
      nextJobIds.delete(jobId);
      return nextJobIds;
    });
  }

  async function handleBatchDeleteJobs(): Promise<void> {
    const jobIds = Array.from(selectedJobIds);
    if (jobIds.length === 0) {
      return;
    }

    if (!window.confirm(t("batchDeleteConfirm", { count: jobIds.length }))) {
      return;
    }

    const result = await batchDeleteMutation.mutateAsync(jobIds);
    setSelectedJobIds(new Set());
    setDeleteSummary(formatBatchDeleteSummary(result, t));
  }

  function handleToggleJob(jobId: string, isSelected: boolean): void {
    setSelectedJobIds((currentJobIds) => {
      const nextJobIds = new Set(currentJobIds);
      if (isSelected) {
        nextJobIds.add(jobId);
      } else {
        nextJobIds.delete(jobId);
      }

      return nextJobIds;
    });
  }

  function handleToggleAll(isSelected: boolean): void {
    setSelectedJobIds(isSelected ? new Set(deletableJobIds) : new Set());
  }

  if (jobsQuery.isLoading) {
    return (
      <Card className="w-full border-slate-200 shadow-sm">
        <CardContent className="flex min-h-40 items-center justify-center p-6 text-sm text-muted-foreground">
          {t("historyLoading")}
        </CardContent>
      </Card>
    );
  }

  if (jobsQuery.error) {
    return (
      <Alert variant="destructive">
        <AlertCircle className="h-4 w-4" />
        <AlertDescription>{jobsQuery.error.message}</AlertDescription>
      </Alert>
    );
  }

  const mutationError = deleteJobMutation.error ?? batchDeleteMutation.error;

  return (
    <Card className="w-full border-slate-200 shadow-sm">
      <CardHeader className="border-b bg-white/80">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
          <div className="space-y-1">
            <CardTitle className="text-xl">{t("historyTitle")}</CardTitle>
            <CardDescription>{t("historyDescription")}</CardDescription>
          </div>
          <Badge className="w-fit" variant="secondary">
            {t("historyCount", { count: jobsQuery.data?.count ?? 0 })}
          </Badge>
        </div>
      </CardHeader>
      <CardContent className="space-y-4 bg-white p-4 sm:p-5">
        {selectedCount > 0 && (
          <SelectionToolbar
            isAllDeletableSelected={isAllDeletableSelected}
            isDeletePending={batchDeleteMutation.isPending}
            selectedCount={selectedCount}
            onBatchDelete={() => {
              void handleBatchDeleteJobs();
            }}
            onClearSelection={() => setSelectedJobIds(new Set())}
            onToggleAll={handleToggleAll}
          />
        )}

        {mutationError && (
          <Alert variant="destructive">
            <AlertCircle className="h-4 w-4" />
            <AlertDescription>{mutationError.message}</AlertDescription>
          </Alert>
        )}

        {deleteSummary && (
          <Alert>
            <AlertDescription>{deleteSummary}</AlertDescription>
          </Alert>
        )}

        {jobs.length === 0 ? (
          <EmptyHistory />
        ) : (
          <div className="space-y-2">
            <HistoryListHeader />
            {jobs.map((job) => (
              <HistoryRow
                key={job.id}
                isDeletePending={deleteJobMutation.isPending}
                isSelected={selectedJobIds.has(job.id)}
                job={job}
                uiLanguage={language}
                onDelete={() => {
                  void handleDeleteJob(job.id);
                }}
                onToggle={(isSelected) => handleToggleJob(job.id, isSelected)}
              />
            ))}
          </div>
        )}
      </CardContent>
    </Card>
  );
}

function SelectionToolbar({
  isAllDeletableSelected,
  isDeletePending,
  onBatchDelete,
  onClearSelection,
  onToggleAll,
  selectedCount
}: {
  isAllDeletableSelected: boolean;
  isDeletePending: boolean;
  onBatchDelete: () => void;
  onClearSelection: () => void;
  onToggleAll: (isSelected: boolean) => void;
  selectedCount: number;
}) {
  const { t } = useI18n();

  return (
    <div className="flex flex-col gap-3 rounded-md border border-primary/20 bg-primary/5 p-3 sm:flex-row sm:items-center sm:justify-between">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center">
        <span className="inline-flex w-fit items-center gap-2 rounded-md bg-white px-2.5 py-1 text-sm font-semibold text-primary shadow-sm">
          <CheckSquare className="h-4 w-4" />
          {t("selectedCount", { count: selectedCount })}
        </span>
        <Label className="flex items-center gap-2 text-sm text-slate-700">
          <Checkbox
            checked={isAllDeletableSelected}
            onCheckedChange={(checked) => onToggleAll(checked === true)}
          />
          <span>{t("selectAllDeletable")}</span>
        </Label>
      </div>
      <div className="flex flex-col gap-2 sm:flex-row sm:items-center">
        <Button
          type="button"
          className="w-full sm:w-auto"
          variant="outline"
          onClick={onClearSelection}
        >
          <X className="h-4 w-4" />
          {t("clearSelection")}
        </Button>
        <Button
          type="button"
          className="w-full sm:w-auto"
          disabled={isDeletePending}
          variant="destructive"
          onClick={onBatchDelete}
        >
          <Trash2 className="h-4 w-4" />
          {t("deleteSelected", { count: selectedCount })}
        </Button>
      </div>
    </div>
  );
}

function EmptyHistory() {
  const { t } = useI18n();

  return (
    <div className="flex min-h-44 flex-col items-center justify-center rounded-md border border-dashed bg-slate-50 p-6 text-center">
      <FileText className="h-8 w-8 text-muted-foreground" />
      <p className="mt-3 text-sm font-medium">{t("emptyHistoryTitle")}</p>
      <p className="mt-1 text-sm text-muted-foreground">{t("emptyHistoryDescription")}</p>
    </div>
  );
}

function HistoryListHeader() {
  const { t } = useI18n();

  return (
    <div className="hidden gap-3 px-3 text-xs font-medium text-muted-foreground lg:grid lg:grid-cols-[36px_88px_minmax(180px,1fr)_minmax(160px,220px)_170px_88px] lg:items-center">
      <span aria-hidden="true" />
      <span>{t("status")}</span>
      <span>{t("text")}</span>
      <span>{t("voice")}</span>
      <span>{t("createdAt")}</span>
      <span className="text-right">{t("operation")}</span>
    </div>
  );
}

function HistoryRow({
  isDeletePending,
  isSelected,
  job,
  uiLanguage,
  onDelete,
  onToggle
}: {
  isDeletePending: boolean;
  isSelected: boolean;
  job: TtsJobPublic;
  uiLanguage: UiLanguage;
  onDelete: () => void;
  onToggle: (isSelected: boolean) => void;
}) {
  const { t } = useI18n();
  const canDeleteJob = job.status !== "running";

  return (
    <article className="grid gap-3 rounded-md border bg-card p-3 transition-colors hover:bg-slate-50 lg:grid-cols-[36px_88px_minmax(180px,1fr)_minmax(160px,220px)_170px_88px] lg:items-center">
      <Checkbox
        className="lg:justify-self-center"
        checked={isSelected}
        disabled={!canDeleteJob}
        title={canDeleteJob ? t("selectJob") : t("deleteRunningDisabled")}
        onCheckedChange={(checked) => onToggle(checked === true)}
      />
      <Link
        to="/history/$jobId"
        params={{ jobId: job.id }}
        className="min-w-0 text-foreground no-underline lg:contents"
      >
        <div className="flex flex-col gap-2 lg:contents">
          <StatusBadge status={job.status} />
          <strong className="line-clamp-2 text-sm leading-6">
            {job.text_preview || t("emptyTextPreview")}
          </strong>
          <span className="inline-flex min-w-0 items-center gap-1.5 text-sm text-muted-foreground">
            <Mic2 className="h-3.5 w-3.5 shrink-0" />
            <span className="truncate">{job.voice_choice}</span>
          </span>
          <span className="inline-flex min-w-0 items-center gap-1.5 text-sm text-muted-foreground">
            <Clock3 className="h-3.5 w-3.5 shrink-0" />
            <span className="truncate">{formatDateTime(job.created_at, uiLanguage)}</span>
          </span>
        </div>
      </Link>
      <Button
        type="button"
        className="w-full lg:w-[88px]"
        disabled={isDeletePending || !canDeleteJob}
        size="sm"
        title={canDeleteJob ? t("deleteHistory") : t("deleteRunningDisabled")}
        variant="destructive"
        onClick={onDelete}
      >
        <Trash2 className="h-4 w-4" />
        {t("delete")}
      </Button>
    </article>
  );
}

function formatBatchDeleteSummary(result: {
  blocked_running_job_ids?: string[];
  deleted_job_ids?: string[];
  failed_job_ids?: string[];
  missing_job_ids?: string[];
}, t: ReturnType<typeof useI18n>["t"]): string {
  const deletedJobIds = result.deleted_job_ids ?? [];
  const blockedRunningJobIds = result.blocked_running_job_ids ?? [];
  const missingJobIds = result.missing_job_ids ?? [];
  const failedJobIds = result.failed_job_ids ?? [];
  const parts = [t("batchDeleteSucceeded", { count: deletedJobIds.length })];
  if (blockedRunningJobIds.length > 0) {
    parts.push(t("batchDeleteRunning", { count: blockedRunningJobIds.length }));
  }
  if (missingJobIds.length > 0) {
    parts.push(t("batchDeleteMissing", { count: missingJobIds.length }));
  }
  if (failedJobIds.length > 0) {
    parts.push(t("batchDeleteFailed", { count: failedJobIds.length }));
  }

  return parts.join("，");
}

function StatusBadge({ status }: { status: string }) {
  const { t } = useI18n();
  const variant =
    status === "succeeded" ? "success" : status === "failed" ? "destructive" : "warning";
  const labels: Record<string, "failed" | "generating" | "succeeded"> = {
    failed: "failed",
    running: "generating",
    succeeded: "succeeded"
  };

  return (
    <Badge
      className={cn("w-fit justify-center", status === "running" && "animate-pulse")}
      variant={variant}
    >
      {t(labels[status] ?? "status")}
    </Badge>
  );
}

function formatDateTime(value: string, uiLanguage: UiLanguage): string {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) {
    return value;
  }

  return date.toLocaleString(uiLanguage === "zh" ? "zh-CN" : "en-US");
}
