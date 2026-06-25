import type { ReactNode } from "react";
import { Link, useNavigate } from "@tanstack/react-router";
import { AlertCircle, ArrowLeft, Clock3, Gauge, Mic2, Trash2 } from "lucide-react";

import { GeneratedFilesPanel } from "./GeneratedFilesPanel";
import { JobProgressPanel } from "./JobProgressPanel";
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
import { translateProgressMessage, useI18n } from "@/i18n";
import { cn } from "@/lib/utils";
import { useDeleteTtsJob, useTtsJob } from "../hooks/useTtsApi";

const JOB_DETAIL_POLL_INTERVAL_MS = 1000;

export function JobDetail({ jobId }: { jobId: string }) {
  const { language, t } = useI18n();
  const navigate = useNavigate();
  const jobQuery = useTtsJob(jobId, {
    refetchIntervalMs: JOB_DETAIL_POLL_INTERVAL_MS
  });
  const deleteJobMutation = useDeleteTtsJob();

  async function handleDeleteJob(): Promise<void> {
    if (!window.confirm(t("deleteConfirm"))) {
      return;
    }

    await deleteJobMutation.mutateAsync(jobId);
    await navigate({ to: "/history" });
  }

  if (jobQuery.isLoading) {
    return (
      <Card className="w-full border-slate-200 shadow-sm">
        <CardContent className="p-6 text-sm text-muted-foreground">
          {t("detailLoading")}
        </CardContent>
      </Card>
    );
  }

  if (jobQuery.error) {
    return (
      <Alert variant="destructive">
        <AlertCircle className="h-4 w-4" />
        <AlertDescription>{jobQuery.error.message}</AlertDescription>
      </Alert>
    );
  }

  const job = jobQuery.data;
  if (!job) {
    return (
      <Alert variant="destructive">
        <AlertCircle className="h-4 w-4" />
        <AlertDescription>{t("detailNotFound")}</AlertDescription>
      </Alert>
    );
  }

  return (
    <Card className="w-full border-slate-200 shadow-sm">
      <CardHeader className="border-b bg-white/80">
        <div className="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
          <div className="min-w-0 space-y-3">
            <Button asChild className="w-fit" size="sm" variant="outline">
              <Link to="/history">
                <ArrowLeft className="h-4 w-4" />
                {t("detailBackToHistory")}
              </Link>
            </Button>
            <div className="flex flex-wrap items-center gap-2">
              <CardTitle className="text-xl">{t("detailTitle")}</CardTitle>
              <StatusBadge status={job.status} />
            </div>
            <CardDescription className="flex flex-wrap items-center gap-x-3 gap-y-1">
              <span className="inline-flex items-center gap-1.5">
                <Clock3 className="h-3.5 w-3.5" />
                {formatDateTime(job.created_at, language)}
              </span>
              <span className="inline-flex items-center gap-1.5">
                <Mic2 className="h-3.5 w-3.5" />
                {job.voice_choice}
              </span>
            </CardDescription>
          </div>
          <Button
            type="button"
            className="w-full sm:w-auto"
            disabled={deleteJobMutation.isPending || job.status === "running"}
            size="sm"
            title={job.status === "running" ? t("deleteRunningDisabled") : t("deleteHistory")}
            variant="destructive"
            onClick={() => {
              void handleDeleteJob();
            }}
          >
            <Trash2 className="h-4 w-4" />
            {t("delete")}
          </Button>
        </div>
      </CardHeader>

      <CardContent className="space-y-5 bg-white p-4 sm:p-5">
        <dl className="grid gap-3 sm:grid-cols-3">
          <Metric icon={<Mic2 className="h-4 w-4" />} label={t("voice")} value={job.voice_choice} />
          <Metric icon={<Gauge className="h-4 w-4" />} label={t("speed")} value={`${job.speed_percent}%`} />
          <Metric label={t("textLength")} value={`${job.text_length} ${t("wordUnit")}`} />
        </dl>

        <section className="rounded-md border bg-slate-50 p-4" aria-label={t("textPreview")}>
          <h2 className="text-sm font-semibold text-slate-900">{t("textPreview")}</h2>
          <p className="mt-2 text-sm leading-7 text-muted-foreground">
            {job.text_preview || t("emptyTextPreview")}
          </p>
        </section>

        {job.status === "running" && (
          <JobProgressPanel
            isFramed={false}
            progressMessage={translateProgressMessage(job.progress_message, t)}
            progressPercent={job.progress_percent}
          />
        )}

        {deleteJobMutation.error && (
          <Alert variant="destructive">
            <AlertCircle className="h-4 w-4" />
            <AlertDescription>{deleteJobMutation.error.message}</AlertDescription>
          </Alert>
        )}

        {job.error_message && (
          <Alert variant="destructive">
            <AlertCircle className="h-4 w-4" />
            <AlertDescription>{job.error_message}</AlertDescription>
          </Alert>
        )}

        {job.output_dir && (
          <section className="rounded-md border bg-slate-50 p-3" aria-label={t("outputDirectory")}>
            <p className="text-xs font-medium text-slate-500">{t("outputDirectory")}</p>
            <p className="mt-1 break-all text-sm text-muted-foreground">{job.output_dir}</p>
          </section>
        )}

        <GeneratedFilesPanel files={job.generated_files ?? []} />
      </CardContent>
    </Card>
  );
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
    <Badge className={cn("w-fit", status === "running" && "animate-pulse")} variant={variant}>
      {t(labels[status] ?? "status")}
    </Badge>
  );
}

function Metric({
  icon,
  label,
  value
}: {
  icon?: ReactNode;
  label: string;
  value: string;
}) {
  return (
    <div className="rounded-md border bg-muted/40 p-3">
      <dt className="flex items-center gap-1.5 text-xs text-muted-foreground">
        {icon}
        {label}
      </dt>
      <dd className="mt-1 break-words text-sm font-semibold">{value}</dd>
    </div>
  );
}

function formatDateTime(value: string, uiLanguage: string): string {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) {
    return value;
  }

  return date.toLocaleString(uiLanguage === "zh" ? "zh-CN" : "en-US");
}
