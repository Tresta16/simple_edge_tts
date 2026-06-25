import { LoaderCircle } from "lucide-react";

import { Progress } from "@/components/ui/progress";
import { useI18n } from "@/i18n";

const PROGRESS_MIN_PERCENT = 0;
const PROGRESS_MAX_PERCENT = 100;

type JobProgressPanelProps = {
  isFramed?: boolean;
  progressMessage: string;
  progressPercent: number;
};

export function JobProgressPanel({
  isFramed = true,
  progressMessage,
  progressPercent
}: JobProgressPanelProps) {
  const { t } = useI18n();
  const boundedProgressPercent = Math.min(
    Math.max(progressPercent, PROGRESS_MIN_PERCENT),
    PROGRESS_MAX_PERCENT
  );

  return (
    <section
      className={
        isFramed
          ? "mt-4 rounded-lg border border-slate-200 bg-white p-4 text-card-foreground shadow-sm sm:p-5"
          : "space-y-3"
      }
      aria-label={t("progressAriaLabel")}
    >
      <div className="mb-3 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex min-w-0 items-center gap-3">
          <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-md bg-primary/10 text-primary">
            <LoaderCircle className="h-4 w-4 animate-spin" />
          </span>
          <div className="min-w-0">
            <strong className="text-sm font-semibold">{t("generatingAudio")}</strong>
            <p className="mt-1 truncate text-sm text-muted-foreground">{progressMessage}</p>
          </div>
        </div>
        <span className="w-fit rounded-md border bg-slate-50 px-2.5 py-1 text-sm font-semibold text-primary">
          {boundedProgressPercent}%
        </span>
      </div>
      <Progress
        value={boundedProgressPercent}
        aria-valuemin={PROGRESS_MIN_PERCENT}
        aria-valuemax={PROGRESS_MAX_PERCENT}
        aria-valuenow={boundedProgressPercent}
      />
    </section>
  );
}
