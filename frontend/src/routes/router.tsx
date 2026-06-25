import {
  Link,
  Outlet,
  createRootRoute,
  createRoute,
  createRouter
} from "@tanstack/react-router";
import { History, Languages, Mic2, WandSparkles } from "lucide-react";

import { buttonVariants } from "@/components/ui/button";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue
} from "@/components/ui/select";
import { useI18n, type UiLanguage } from "@/i18n";
import { cn } from "@/lib/utils";
import { JobDetail } from "../components/JobDetail";
import { JobHistory } from "../components/JobHistory";
import { TtsGenerator } from "../components/TtsGenerator";

const rootRoute = createRootRoute({
  component: RootLayout
});

const indexRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: "/",
  component: TtsGenerator
});

const historyRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: "/history",
  component: JobHistory
});

const jobDetailRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: "/history/$jobId",
  component: JobDetailRoute
});

const routeTree = rootRoute.addChildren([indexRoute, historyRoute, jobDetailRoute]);

export const router = createRouter({ routeTree });

declare module "@tanstack/react-router" {
  interface Register {
    router: typeof router;
  }
}

function RootLayout() {
  const { language, setLanguage, t } = useI18n();

  return (
    <main className="min-h-screen bg-[#f6f7f9] text-slate-950">
      <section className="mx-auto flex min-h-screen w-full max-w-7xl flex-col px-4 py-4 sm:px-6 lg:px-8">
        <header className="mb-5 flex flex-col gap-4 border-b border-slate-200 pb-4 sm:flex-row sm:items-center sm:justify-between">
          <div className="flex min-w-0 items-center gap-3">
            <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-slate-950 text-white shadow-sm">
              <Mic2 className="h-5 w-5" />
            </div>
            <div className="min-w-0">
              <h1 className="text-xl font-semibold tracking-normal sm:text-2xl">
                {t("appName")}
              </h1>
              <p className="mt-1 max-w-2xl text-sm text-muted-foreground">
                {t("appDescription")}
              </p>
            </div>
          </div>
          <div className="flex flex-col gap-2 sm:flex-row sm:items-center">
            <nav
              className="inline-flex w-fit items-center gap-1 rounded-lg border bg-white p-1 shadow-sm"
              aria-label={t("mainNav")}
            >
              <Link
                to="/"
                className={cn(buttonVariants({ size: "sm", variant: "ghost" }))}
                activeProps={{
                  className: cn(buttonVariants({ size: "sm", variant: "default" }))
                }}
              >
                <WandSparkles className="h-4 w-4" />
                {t("generate")}
              </Link>
              <Link
                to="/history"
                className={cn(buttonVariants({ size: "sm", variant: "ghost" }))}
                activeProps={{
                  className: cn(buttonVariants({ size: "sm", variant: "default" }))
                }}
              >
                <History className="h-4 w-4" />
                {t("history")}
              </Link>
            </nav>
            <LanguageSwitch language={language} onChange={setLanguage} />
          </div>
        </header>

        <Outlet />
      </section>
    </main>
  );
}

function LanguageSwitch({
  language,
  onChange
}: {
  language: UiLanguage;
  onChange: (language: UiLanguage) => void;
}) {
  const { t } = useI18n();

  return (
    <Select value={language} onValueChange={(value) => onChange(value as UiLanguage)}>
      <SelectTrigger
        className="h-9 w-[132px] gap-2 bg-white shadow-sm"
        aria-label={t("languageSelector")}
      >
        <div className="flex min-w-0 flex-1 items-center gap-2 overflow-hidden">
          <Languages className="h-4 w-4 shrink-0" />
          <span className="truncate">
            <SelectValue />
          </span>
        </div>
      </SelectTrigger>
      <SelectContent align="end">
        <SelectItem value="zh">{t("languageChinese")}</SelectItem>
        <SelectItem value="en">{t("languageEnglish")}</SelectItem>
      </SelectContent>
    </Select>
  );
}

function JobDetailRoute() {
  const { jobId } = jobDetailRoute.useParams();
  return <JobDetail jobId={jobId} />;
}
