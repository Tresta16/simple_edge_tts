import type { GeneratedFile } from "../client";
import { Archive, Download, FileAudio2 } from "lucide-react";

import { Button } from "@/components/ui/button";
import { useI18n } from "@/i18n";

const AUDIO_FILE_EXTENSIONS = [".mp3", ".wav", ".m4a", ".ogg"] as const;
const ZIP_FILE_EXTENSION = ".zip";
const FINAL_AUDIO_LABEL = "完整音频";
const PACKAGE_LABEL = "下载包";
const COMPLETE_AUDIO_FILENAME_PART = "complete_audio";

type GeneratedFilesPanelProps = {
  files: GeneratedFile[];
};

export function GeneratedFilesPanel({ files }: GeneratedFilesPanelProps) {
  const { t } = useI18n();
  const finalAudioFile = findFinalAudioFile(files);
  const zipFile = findZipFile(files);

  if (!finalAudioFile && !zipFile) {
    return (
      <div className="rounded-md border border-dashed bg-slate-50 p-4 text-sm text-muted-foreground">
        {t("emptyFinalFiles")}
      </div>
    );
  }

  return (
    <section className="grid gap-3 lg:grid-cols-[minmax(0,1fr)_260px]" aria-label={t("generatedFiles")}>
      {finalAudioFile && (
        <div className="rounded-md border bg-slate-50 p-4">
          <div className="mb-3 flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
            <div className="min-w-0">
              <h3 className="flex items-center gap-2 text-base font-semibold">
                <FileAudio2 className="h-4 w-4 text-primary" />
                {t("finalAudio")}
              </h3>
              <p className="mt-1 truncate text-sm text-muted-foreground">
                {finalAudioFile.filename}
              </p>
            </div>
            {finalAudioFile.url ? (
              <Button asChild className="w-full sm:w-auto" variant="outline">
                <a href={finalAudioFile.url} download>
                  <Download className="h-4 w-4" />
                  {t("finalAudioDownload")}
                </a>
              </Button>
            ) : (
              <Button className="w-full sm:w-auto" disabled variant="outline">
                <Download className="h-4 w-4" />
                {t("finalAudioDownload")}
              </Button>
            )}
          </div>
          <audio
            className="w-full min-w-0"
            controls
            preload="metadata"
            src={finalAudioFile.url ?? undefined}
          />
        </div>
      )}

      <div className="rounded-md border bg-white p-4">
        <h3 className="flex items-center gap-2 text-base font-semibold">
          <Archive className="h-4 w-4 text-primary" />
          {t("packageTitle")}
        </h3>
        <p className="mt-1 text-sm text-muted-foreground">
          {t("packageDescription")}
        </p>
        <div className="mt-4">
          {zipFile?.url ? (
            <Button asChild className="w-full" variant="secondary">
              <a href={zipFile.url} download>
                <Download className="h-4 w-4" />
                {t("packageDownload")}
              </a>
            </Button>
          ) : (
            <Button className="w-full" disabled variant="secondary">
              <Download className="h-4 w-4" />
              {t("packageDownload")}
            </Button>
          )}
        </div>
        {zipFile && (
          <p className="mt-3 truncate text-xs text-muted-foreground">
            {zipFile.filename}
          </p>
        )}
      </div>
    </section>
  );
}

function findFinalAudioFile(files: GeneratedFile[]): GeneratedFile | undefined {
  const playableFiles = files.filter(isPlayableAudioFile);
  return (
    playableFiles.find((file) => file.label === FINAL_AUDIO_LABEL) ??
    playableFiles.find((file) =>
      file.filename.toLowerCase().includes(COMPLETE_AUDIO_FILENAME_PART)
    )
  );
}

function findZipFile(files: GeneratedFile[]): GeneratedFile | undefined {
  return (
    files.find((file) => file.label === PACKAGE_LABEL) ??
    files.find((file) => file.filename.toLowerCase().endsWith(ZIP_FILE_EXTENSION))
  );
}

function isPlayableAudioFile(file: GeneratedFile): boolean {
  const normalizedFilename = file.filename.toLowerCase();
  return AUDIO_FILE_EXTENSIONS.some((extension) =>
    normalizedFilename.endsWith(extension)
  );
}
