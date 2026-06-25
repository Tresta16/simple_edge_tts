import { useEffect, useMemo, useRef, useState } from "react";
import {
  AlertCircle,
  Check,
  ChevronsUpDown,
  Gauge,
  Languages,
  TextCursorInput,
  Upload,
  WandSparkles
} from "lucide-react";

import type { TtsJobPublic } from "../client";
import { GeneratedFilesPanel } from "./GeneratedFilesPanel";
import { JobProgressPanel } from "./JobProgressPanel";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle
} from "@/components/ui/card";
import {
  Command,
  CommandEmpty,
  CommandGroup,
  CommandInput,
  CommandItem,
  CommandList
} from "@/components/ui/command";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  Popover,
  PopoverContent,
  PopoverTrigger
} from "@/components/ui/popover";
import { Textarea } from "@/components/ui/textarea";
import { translateProgressMessage, useI18n, type UiLanguage } from "@/i18n";
import { cn } from "@/lib/utils";
import {
  useCreateTtsJob,
  useExtractTextFromFile,
  useTtsJob,
  useVoiceCatalog
} from "../hooks/useTtsApi";

const DEFAULT_SPEED_PERCENT = 100;
const MIN_SPEED_PERCENT = 50;
const MAX_SPEED_PERCENT = 200;
const SPEED_STEP = 5;
const JOB_POLL_INTERVAL_MS = 1000;
const INITIAL_PROGRESS_PERCENT = 0;
const EMPTY_TEXT_LENGTH = 0;
const VOICE_SELECTION_STORAGE_KEY = "tts-generator-voice-selection-v1";
const VOICE_CATEGORY_SEPARATOR = " · ";
const DIALECT_LABELS: Record<string, string> = {
  粤语: "Cantonese",
  普通话: "Mandarin",
  简体: "Simplified Chinese",
  繁体: "Traditional Chinese"
};
const VOICE_METADATA_LABELS: Record<string, string> = {
  女声: "Female",
  男声: "Male",
  儿童: "Child",
  通用: "General",
  新闻: "News",
  小说: "Novel",
  客服: "Customer service",
  助理: "Assistant",
  聊天: "Chat",
  教育: "Education",
  友好: "Friendly",
  "友好/积极": "Friendly/Positive",
  积极: "Positive",
  温暖: "Warm",
  平静: "Calm",
  严肃: "Serious",
  开心: "Cheerful",
  悲伤: "Sad",
  生气: "Angry",
  兴奋: "Excited",
  希望: "Hopeful",
  害怕: "Fearful",
  不友好: "Unfriendly",
  轻松: "Relaxed"
};
const PREFERRED_LANGUAGE_CODE_ORDER = [
  "zh",
  "en",
  "ja",
  "ko",
  "es",
  "fr",
  "de",
  "pt",
  "it",
  "ru",
  "ar",
  "tr",
  "vi",
  "th",
  "id",
  "ms",
  "nl",
  "pl",
  "hi",
  "cs"
] as const;
const SPEED_PRESETS = [
  { labelKey: "speedSlow", value: 80 },
  { labelKey: "speedNormal", value: 100 },
  { labelKey: "speedFast", value: 125 }
] as const;

type SearchableOption = {
  description?: string;
  id: string;
  label: string;
  languageCode?: string;
  searchText: string;
};

type VoiceOption = {
  category: string;
  language: string;
  languageCode: string;
  languageDisplayLabel: string;
  languageEnglishLabel: string;
  label: string;
  locale: string;
  searchText: string;
  variant: string;
  variantDisplayLabel: string;
  voiceDisplayLabel: string;
  voiceId: string;
};

type PersistedVoiceSelection = {
  language: string;
  speedPercent: number;
  variant: string;
  voice: string;
};

export function TtsGenerator() {
  const { language: uiLanguage, t } = useI18n();
  const voiceCatalogQuery = useVoiceCatalog();
  const createJobMutation = useCreateTtsJob();
  const extractTextMutation = useExtractTextFromFile();
  const uploadInputRef = useRef<HTMLInputElement>(null);
  const resultAreaRef = useRef<HTMLDivElement>(null);
  const hasInitializedVoiceSelectionRef = useRef(false);
  const shouldScrollToProgressRef = useRef(false);
  const [selectedVoice, setSelectedVoice] = useState("");
  const [selectedLanguage, setSelectedLanguage] = useState("");
  const [selectedVariant, setSelectedVariant] = useState("");
  const [selectedUploadFileName, setSelectedUploadFileName] = useState("");
  const [languageSearchText, setLanguageSearchText] = useState("");
  const [variantSearchText, setVariantSearchText] = useState("");
  const [voiceSearchText, setVoiceSearchText] = useState("");
  const [text, setText] = useState("");
  const [speedPercent, setSpeedPercent] = useState(DEFAULT_SPEED_PERCENT);
  const [job, setJob] = useState<TtsJobPublic | null>(null);
  const [activeJobId, setActiveJobId] = useState("");
  const shouldPollJob = activeJobId.length > 0 && job?.status !== "succeeded" && job?.status !== "failed";
  const activeJobQuery = useTtsJob(activeJobId, {
    refetchIntervalMs: shouldPollJob ? JOB_POLL_INTERVAL_MS : false
  });

  const voiceOptions = useMemo(() => {
    const categories = voiceCatalogQuery.data?.categories;
    if (!categories) {
      return [];
    }

    return flattenVoiceCatalog(categories, uiLanguage);
  }, [uiLanguage, voiceCatalogQuery.data]);

  useEffect(() => {
    const catalog = voiceCatalogQuery.data;
    if (!catalog || hasInitializedVoiceSelectionRef.current || voiceOptions.length === 0) {
      return;
    }

    const persistedSelection = readPersistedVoiceSelection();
    const restoredVoiceOption = resolvePersistedVoiceOption(
      voiceOptions,
      persistedSelection
    );
    const defaultVoiceOption = findDefaultVoiceOption(catalog.default_category, catalog.default_voice, voiceOptions);
    const nextVoiceOption = restoredVoiceOption ?? defaultVoiceOption ?? voiceOptions[0];

    if (!nextVoiceOption) {
      return;
    }

    hasInitializedVoiceSelectionRef.current = true;
    setSelectedLanguage(nextVoiceOption.language);
    setSelectedVariant(nextVoiceOption.category);
    setSelectedVoice(nextVoiceOption.label);
    setLanguageSearchText(nextVoiceOption.languageDisplayLabel);
    setVariantSearchText(nextVoiceOption.variantDisplayLabel);
    setVoiceSearchText(nextVoiceOption.voiceDisplayLabel);
    if (persistedSelection) {
      setSpeedPercent(persistedSelection.speedPercent);
    }
  }, [voiceCatalogQuery.data, voiceOptions]);

  const languageOptions = useMemo(
    () => buildLanguageOptions(voiceOptions, selectedLanguage),
    [selectedLanguage, voiceOptions]
  );

  const variantOptions = useMemo(
    () => buildVariantOptions(voiceOptions, selectedLanguage),
    [selectedLanguage, voiceOptions]
  );

  const concreteVoiceOptions = useMemo(
    () => buildConcreteVoiceOptions(voiceOptions, selectedVariant || selectedLanguage),
    [selectedLanguage, selectedVariant, voiceOptions]
  );

  useEffect(() => {
    const activeJob = activeJobQuery.data;
    if (!activeJob) {
      return;
    }

    setJob(activeJob);

    if (activeJob.status === "succeeded" || activeJob.status === "failed") {
      setActiveJobId("");
    }
  }, [activeJobQuery.data]);

  useEffect(() => {
    if (!hasInitializedVoiceSelectionRef.current || !selectedVoice) {
      return;
    }

    const matchingVoice = voiceOptions.find((voiceOption) => voiceOption.label === selectedVoice);
    if (!matchingVoice) {
      return;
    }

    setLanguageSearchText(matchingVoice.languageDisplayLabel);
    setVariantSearchText(matchingVoice.variantDisplayLabel);
    setVoiceSearchText(matchingVoice.voiceDisplayLabel);
  }, [selectedVoice, uiLanguage, voiceOptions]);

  async function handleFileChange(file: File | null): Promise<void> {
    if (!file) {
      return;
    }

    setSelectedUploadFileName(file.name);
    const response = await extractTextMutation.mutateAsync(file);
    setText(response.text);
  }

  async function handleGenerate(): Promise<void> {
    setJob(null);
    setActiveJobId("");
    shouldScrollToProgressRef.current = true;

    try {
      const nextJob = await createJobMutation.mutateAsync({
        text,
        voice_choice: selectedVoice,
        speed_percent: speedPercent
      });
      setJob(nextJob);
      setActiveJobId(String(nextJob.id));
    } catch {
      setActiveJobId("");
    }
  }

  function handleLanguageSelect(option: SearchableOption): void {
    const nextVariantOption = buildVariantOptions(voiceOptions, option.id)[0];
    const nextVoiceOption = nextVariantOption
      ? buildConcreteVoiceOptions(voiceOptions, nextVariantOption.id)[0]
      : undefined;

    setSelectedLanguage(option.id);
    setLanguageSearchText(option.label);

    if (nextVariantOption) {
      setSelectedVariant(nextVariantOption.id);
      setVariantSearchText(nextVariantOption.label);
    } else {
      setSelectedVariant("");
      setVariantSearchText("");
    }

    if (nextVoiceOption) {
      setSelectedVoice(nextVoiceOption.id);
      setVoiceSearchText(nextVoiceOption.label);
    } else {
      setSelectedVoice("");
      setVoiceSearchText("");
    }
  }

  function handleVariantSelect(option: SearchableOption): void {
    const nextVoiceOption = buildConcreteVoiceOptions(voiceOptions, option.id)[0];

    setSelectedVariant(option.id);
    setVariantSearchText(option.label);

    const matchingVoice = voiceOptions.find((voiceOption) => voiceOption.category === option.id);
    if (matchingVoice) {
      setSelectedLanguage(matchingVoice.language);
      setLanguageSearchText(matchingVoice.languageDisplayLabel);
    }

    if (nextVoiceOption) {
      setSelectedVoice(nextVoiceOption.id);
      setVoiceSearchText(nextVoiceOption.label);
    } else {
      setSelectedVoice("");
      setVoiceSearchText("");
    }
  }

  function handleVoiceSelect(option: SearchableOption): void {
    const matchingVoice = voiceOptions.find((voiceOption) => voiceOption.label === option.id);
    if (!matchingVoice) {
      return;
    }

    setSelectedLanguage(matchingVoice.language);
    setSelectedVariant(matchingVoice.category);
    setSelectedVoice(matchingVoice.label);
    setLanguageSearchText(matchingVoice.languageDisplayLabel);
    setVariantSearchText(matchingVoice.variantDisplayLabel);
    setVoiceSearchText(matchingVoice.voiceDisplayLabel);
  }

  useEffect(() => {
    if (!hasInitializedVoiceSelectionRef.current) {
      return;
    }

    const persistedSelection: PersistedVoiceSelection = {
      language: selectedLanguage,
      speedPercent,
      variant: selectedVariant,
      voice: selectedVoice
    };

    try {
      window.localStorage.setItem(
        VOICE_SELECTION_STORAGE_KEY,
        JSON.stringify(persistedSelection)
      );
    } catch {
      // 本地存储写入失败时不阻塞主流程，避免浏览器隐私设置影响可用性。
    }
  }, [selectedLanguage, selectedVariant, selectedVoice, speedPercent]);

  const errorMessage = formatError(
    createJobMutation.error ?? extractTextMutation.error ?? voiceCatalogQuery.error
  );
  const isGenerating = createJobMutation.isPending || job?.status === "running";
  const progressPercent = job?.progress_percent ?? INITIAL_PROGRESS_PERCENT;
  const progressMessage = translateProgressMessage(job?.progress_message, t);
  const textLength = text.trim().length;

  useEffect(() => {
    if (!isGenerating || !shouldScrollToProgressRef.current) {
      return;
    }

    const frameId = window.requestAnimationFrame(() => {
      resultAreaRef.current?.scrollIntoView({
        behavior: "smooth",
        block: "start"
      });
    });

    return () => window.cancelAnimationFrame(frameId);
  }, [isGenerating, job?.id]);

  return (
    <>
      <div className="grid min-w-0 gap-4 lg:grid-cols-[minmax(0,1.55fr)_minmax(320px,0.8fr)]">
        <Card className="min-w-0 overflow-hidden border-slate-200 shadow-sm">
          <CardHeader className="border-b bg-white/80">
            <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
              <div className="min-w-0">
                <CardTitle className="flex items-center gap-2 text-lg">
                  <TextCursorInput className="h-5 w-5 text-primary" />
                  {t("sourceTextTitle")}
                </CardTitle>
                <CardDescription className="mt-1">
                  {t("sourceTextDescription")}
                </CardDescription>
              </div>
              <span className="rounded-md border bg-slate-50 px-2.5 py-1 text-xs font-medium text-muted-foreground">
                {textLength || EMPTY_TEXT_LENGTH} {t("wordUnit")}
              </span>
            </div>
          </CardHeader>
          <CardContent className="min-w-0 space-y-4 bg-white p-4 sm:p-5">
            <Textarea
              id="source-text"
              className="min-h-[430px] resize-y border-slate-200 bg-slate-50/70 text-base leading-7 shadow-inner lg:min-h-[500px]"
              value={text}
              onChange={(event) => setText(event.target.value)}
              placeholder={t("sourceTextPlaceholder")}
            />
            <div className="rounded-md border border-dashed bg-slate-50 p-3">
              <div className="flex min-w-0 flex-col gap-2 sm:flex-row sm:items-center">
                <input
                  ref={uploadInputRef}
                  type="file"
                  accept=".txt,.doc,.docx"
                  className="hidden"
                  onChange={(event) => {
                    void handleFileChange(event.currentTarget.files?.[0] ?? null);
                    event.currentTarget.value = "";
                  }}
                />
                <Button
                  type="button"
                  className="w-full sm:w-auto"
                  disabled={extractTextMutation.isPending}
                  variant="outline"
                  onClick={() => uploadInputRef.current?.click()}
                >
                  <Upload className="h-4 w-4" />
                  {extractTextMutation.isPending ? t("uploadReading") : t("uploadDocument")}
                </Button>
                <span className="min-w-0 truncate text-sm text-muted-foreground">
                  {selectedUploadFileName || t("uploadSupport")}
                </span>
              </div>
            </div>
          </CardContent>
        </Card>

        <Card className="h-fit min-w-0 border-slate-200 shadow-sm">
          <CardHeader className="border-b bg-white/80">
            <CardTitle className="flex items-center gap-2 text-lg">
              <Languages className="h-5 w-5 text-primary" />
              {t("generatorSettingsTitle")}
            </CardTitle>
            <CardDescription>{t("generatorSettingsDescription")}</CardDescription>
          </CardHeader>
          <CardContent className="min-w-0 space-y-5 bg-white p-4 sm:p-5">
            <div className="space-y-3">
              <SearchableCombobox
                id="language-search"
                label={t("language")}
                noResultsLabel={t("noComboboxResults")}
                options={languageOptions}
                placeholder={t("languageSearchPlaceholder")}
                searchText={languageSearchText}
                selectedId={selectedLanguage}
                onSearchTextChange={(nextSearchText) => {
                  setLanguageSearchText(nextSearchText);
                  setSelectedLanguage("");
                  setSelectedVariant("");
                  setVariantSearchText("");
                  setSelectedVoice("");
                  setVoiceSearchText("");
                }}
                onSelect={handleLanguageSelect}
              />
              <SearchableCombobox
                id="variant-search"
                label={t("variant")}
                noResultsLabel={t("noComboboxResults")}
                options={variantOptions}
                placeholder={t("variantSearchPlaceholder")}
                searchText={variantSearchText}
                selectedId={selectedVariant}
                onSearchTextChange={(nextSearchText) => {
                  setVariantSearchText(nextSearchText);
                  setSelectedVariant("");
                  setSelectedVoice("");
                  setVoiceSearchText("");
                }}
                onSelect={handleVariantSelect}
              />
              <SearchableCombobox
                id="voice-search"
                label={t("voiceSpecific")}
                noResultsLabel={t("noComboboxResults")}
                options={concreteVoiceOptions}
                placeholder={t("voiceSearchPlaceholder")}
                searchText={voiceSearchText}
                selectedId={selectedVoice}
                onSearchTextChange={(nextSearchText) => {
                  setVoiceSearchText(nextSearchText);
                  setSelectedVoice("");
                }}
                onSelect={handleVoiceSelect}
              />
            </div>

            <div className="space-y-3 rounded-lg border bg-muted/40 p-3">
              <div className="flex items-center justify-between gap-3">
                <Label className="flex items-center gap-2" htmlFor="speed">
                  <Gauge className="h-4 w-4 text-primary" />
                  {t("speed")}
                </Label>
                <strong className="text-sm text-primary">{speedPercent}%</strong>
              </div>
              <div className="grid grid-cols-3 gap-2" aria-label={t("speedPresets")}>
                {SPEED_PRESETS.map((preset) => (
                  <Button
                    key={preset.value}
                    type="button"
                    size="sm"
                    variant={speedPercent === preset.value ? "default" : "outline"}
                    onClick={() => setSpeedPercent(preset.value)}
                  >
                    {t(preset.labelKey)}
                  </Button>
                ))}
              </div>
              <Input
                id="speed"
                type="range"
                min={MIN_SPEED_PERCENT}
                max={MAX_SPEED_PERCENT}
                step={SPEED_STEP}
                value={speedPercent}
                onChange={(event) => setSpeedPercent(Number(event.target.value))}
              />
              <div className="flex justify-between text-xs text-muted-foreground" aria-hidden="true">
                <span>{MIN_SPEED_PERCENT}%</span>
                <span>{MAX_SPEED_PERCENT}%</span>
              </div>
            </div>

            <Button
              type="button"
              className="h-11 w-full text-sm font-semibold"
              disabled={isGenerating || !text.trim() || !selectedVoice}
              onClick={() => {
                void handleGenerate();
              }}
            >
              <WandSparkles className="h-4 w-4" />
              {isGenerating ? t("generatingAction") : t("generateAction")}
            </Button>
          </CardContent>
        </Card>
      </div>

      <div ref={resultAreaRef} className="scroll-mt-4">
        {errorMessage && (
          <Alert className="mt-4" variant="destructive">
            <AlertCircle className="h-4 w-4" />
            <AlertDescription>{errorMessage}</AlertDescription>
          </Alert>
        )}

        {isGenerating && (
          <JobProgressPanel
            progressMessage={progressMessage}
            progressPercent={progressPercent}
          />
        )}

        {job && <JobResult job={job} />}
      </div>
    </>
  );
}

function JobResult({ job }: { job: TtsJobPublic }) {
  const { t } = useI18n();
  const isSucceeded = job.status === "succeeded";

  return (
    <Card className="mt-4 min-w-0 border-slate-200 shadow-sm">
      <CardHeader className="border-b bg-white/80">
        <div className="flex flex-col gap-2 sm:flex-row sm:items-start sm:justify-between">
          <div>
            <CardTitle className="text-lg">
              {isSucceeded ? t("generatedDone") : t("generatorCreated")}
            </CardTitle>
            <CardDescription>
              {isSucceeded
                ? t("generatorDoneDescription")
                : t("generatorCreatedDescription")}
            </CardDescription>
          </div>
          <span className="rounded-md border bg-slate-50 px-2.5 py-1 text-xs font-medium text-muted-foreground">
            {job.total_duration_seconds}s
          </span>
        </div>
        {job.output_dir && (
          <CardDescription className="mt-2 break-all">
            {t("outputDirectoryInline", { path: job.output_dir })}
          </CardDescription>
        )}
      </CardHeader>
      <CardContent className="min-w-0 bg-white p-4 sm:p-5">
        <GeneratedFilesPanel files={job.generated_files ?? []} />
      </CardContent>
    </Card>
  );
}

function formatError(error: unknown): string {
  if (error instanceof Error) {
    return error.message;
  }

  return "";
}

function SearchableCombobox({
  id,
  label,
  noResultsLabel,
  options,
  placeholder,
  searchText,
  selectedId,
  onSearchTextChange,
  onSelect
}: {
  id: string;
  label: string;
  noResultsLabel: string;
  options: SearchableOption[];
  placeholder: string;
  searchText: string;
  selectedId: string;
  onSearchTextChange: (value: string) => void;
  onSelect: (option: SearchableOption) => void;
}) {
  const [isOpen, setIsOpen] = useState(false);
  const selectedOption = options.find((option) => option.id === selectedId);

  return (
    <div className="space-y-2">
      <Label htmlFor={id}>{label}</Label>
      <Popover open={isOpen} onOpenChange={setIsOpen}>
        <PopoverTrigger asChild>
          <Button
            id={id}
            type="button"
            variant="outline"
            role="combobox"
            aria-expanded={isOpen}
            className="h-auto min-h-9 w-full justify-between px-3 py-2 text-left font-normal"
          >
            <span className="min-w-0 truncate">
              {searchText || selectedOption?.label || placeholder}
            </span>
            <ChevronsUpDown className="ml-2 h-4 w-4 shrink-0 opacity-50" />
          </Button>
        </PopoverTrigger>
        <PopoverContent className="w-[var(--radix-popover-trigger-width)] p-0" align="start">
          <Command filter={filterCommandOption}>
            <CommandInput placeholder={placeholder} />
            <CommandList>
              <CommandEmpty>{noResultsLabel}</CommandEmpty>
              <CommandGroup>
                {options.map((option) => (
                  <CommandItem
                    key={option.id}
                    value={option.searchText}
                    onSelect={() => {
                      onSearchTextChange(option.label);
                      onSelect(option);
                      setIsOpen(false);
                    }}
                  >
                    <Check
                      className={cn(
                        "mt-0.5 h-4 w-4 shrink-0",
                        option.id === selectedId ? "opacity-100" : "opacity-0"
                      )}
                    />
                    <span className="min-w-0">
                      <span className="block truncate font-medium">{option.label}</span>
                      {option.description && (
                        <span className="block truncate text-xs text-muted-foreground">
                          {option.description}
                        </span>
                      )}
                    </span>
                  </CommandItem>
                ))}
              </CommandGroup>
            </CommandList>
          </Command>
        </PopoverContent>
      </Popover>
    </div>
  );
}

function flattenVoiceCatalog(
  categories: Record<string, Record<string, string>>,
  uiLanguage: UiLanguage
): VoiceOption[] {
  return Object.entries(categories).flatMap(([category, voices]) =>
    Object.entries(voices).map(([label, voiceId]) => {
      const [language, variant, locale] = parseVoiceCategory(category);
      const languageCode = extractLanguageCode(locale);
      const languageEnglishLabel = formatLanguageLabel(languageCode, "en");
      const languageDisplayLabel = formatLanguageLabel(languageCode, uiLanguage);
      const variantDisplayLabel = formatVariantLabel({
        locale,
        uiLanguage,
        variant
      });
      const voiceDisplayLabel = formatVoiceLabel({
        label,
        uiLanguage,
        variantDisplayLabel
      });

      return {
        category,
        language,
        languageCode,
        languageDisplayLabel,
        languageEnglishLabel,
        label,
        locale,
        searchText: `${category} ${variantDisplayLabel} ${voiceDisplayLabel} ${languageDisplayLabel} ${languageEnglishLabel} ${languageCode} ${label} ${voiceId}`.toLowerCase(),
        variant,
        variantDisplayLabel,
        voiceDisplayLabel,
        voiceId
      };
    })
  );
}

function parseVoiceCategory(category: string): [string, string, string] {
  const [language = category, variant = category, locale = category] =
    category.split(VOICE_CATEGORY_SEPARATOR);

  return [language, variant, locale];
}

function extractLanguageCode(locale: string): string {
  return locale.split("-", 1)[0].toLowerCase();
}

function formatLanguageLabel(languageCode: string, uiLanguage: UiLanguage): string {
  try {
    const displayNames = new Intl.DisplayNames([uiLanguage === "zh" ? "zh-Hans-CN" : "en"], {
      type: "language"
    });
    return displayNames.of(languageCode) ?? languageCode;
  } catch {
    return languageCode;
  }
}

function formatVariantLabel({
  locale,
  uiLanguage,
  variant
}: {
  locale: string;
  uiLanguage: UiLanguage;
  variant: string;
}): string {
  if (uiLanguage === "zh") {
    return variant;
  }

  const regionCode = extractRegionCode(locale);
  const regionLabel = regionCode ? formatRegionLabel(regionCode) : variant;
  const dialectLabel = extractDialectLabel(variant);

  return dialectLabel ? `${regionLabel} (${dialectLabel})` : regionLabel;
}

function extractRegionCode(locale: string): string {
  const [, regionCode = ""] = locale.split("-");
  return regionCode.toUpperCase();
}

function formatRegionLabel(regionCode: string): string {
  try {
    const displayNames = new Intl.DisplayNames(["en"], { type: "region" });
    return displayNames.of(regionCode) ?? regionCode;
  } catch {
    return regionCode;
  }
}

function extractDialectLabel(variant: string): string {
  const dialectMatch = variant.match(/[（(]([^）)]+)[）)]/);
  const dialect = dialectMatch?.[1];
  if (!dialect) {
    return "";
  }

  return DIALECT_LABELS[dialect] ?? dialect;
}

function formatVoiceLabel({
  label,
  uiLanguage,
  variantDisplayLabel
}: {
  label: string;
  uiLanguage: UiLanguage;
  variantDisplayLabel: string;
}): string {
  if (uiLanguage === "zh") {
    return label;
  }

  const [voiceName = label, ...metadataParts] = label.split(VOICE_CATEGORY_SEPARATOR);
  const translatedParts = metadataParts.map((part) => translateVoiceMetadataPart(part));
  const hasRegionInLabel = translatedParts.some((part) => part === variantDisplayLabel);

  return [
    voiceName,
    ...translatedParts.filter(Boolean),
    hasRegionInLabel ? "" : variantDisplayLabel
  ]
    .filter(Boolean)
    .join(VOICE_CATEGORY_SEPARATOR);
}

function translateVoiceMetadataPart(part: string): string {
  return VOICE_METADATA_LABELS[part] ?? part;
}

function compareLanguageOptions(
  leftOption: SearchableOption,
  rightOption: SearchableOption,
  selectedLanguage: string
): number {
  if (leftOption.id === selectedLanguage && rightOption.id !== selectedLanguage) {
    return -1;
  }

  if (rightOption.id === selectedLanguage && leftOption.id !== selectedLanguage) {
    return 1;
  }

  const leftPriority = getLanguagePriority(leftOption.languageCode);
  const rightPriority = getLanguagePriority(rightOption.languageCode);
  if (leftPriority !== rightPriority) {
    return leftPriority - rightPriority;
  }

  return leftOption.label.localeCompare(rightOption.label, "zh-Hans-CN");
}

function getLanguagePriority(languageCode: string | undefined): number {
  if (!languageCode) {
    return PREFERRED_LANGUAGE_CODE_ORDER.length;
  }

  const priorityIndex = PREFERRED_LANGUAGE_CODE_ORDER.indexOf(
    languageCode as (typeof PREFERRED_LANGUAGE_CODE_ORDER)[number]
  );

  return priorityIndex === -1 ? PREFERRED_LANGUAGE_CODE_ORDER.length : priorityIndex;
}

function buildLanguageOptions(
  voiceOptions: VoiceOption[],
  selectedLanguage: string
): SearchableOption[] {
  const languageOptions = new Map<string, SearchableOption>();

  for (const voiceOption of voiceOptions) {
    if (!languageOptions.has(voiceOption.languageCode)) {
      languageOptions.set(voiceOption.languageCode, {
        description: `${voiceOption.languageEnglishLabel} · ${voiceOption.languageCode}`,
        id: voiceOption.language,
        label: voiceOption.languageDisplayLabel,
        languageCode: voiceOption.languageCode,
        searchText: `${voiceOption.language} ${voiceOption.languageDisplayLabel} ${voiceOption.languageEnglishLabel} ${voiceOption.languageCode}`.toLowerCase()
      });
    }
  }

  return Array.from(languageOptions.values()).sort((leftOption, rightOption) =>
    compareLanguageOptions(leftOption, rightOption, selectedLanguage)
  );
}

function buildVariantOptions(
  voiceOptions: VoiceOption[],
  selectedLanguage: string
): SearchableOption[] {
  const variantOptions = new Map<string, SearchableOption>();

  for (const voiceOption of voiceOptions) {
    if (selectedLanguage && voiceOption.language !== selectedLanguage) {
      continue;
    }

    if (!variantOptions.has(voiceOption.category)) {
      variantOptions.set(voiceOption.category, {
        description: `${voiceOption.languageDisplayLabel} · ${voiceOption.locale}`,
        id: voiceOption.category,
        label: voiceOption.variantDisplayLabel,
        searchText: `${voiceOption.category} ${voiceOption.variantDisplayLabel} ${voiceOption.language} ${voiceOption.locale}`.toLowerCase()
      });
    }
  }

  return Array.from(variantOptions.values());
}

function buildConcreteVoiceOptions(
  voiceOptions: VoiceOption[],
  selectedCategoryOrLanguage: string
): SearchableOption[] {
  const filteredVoiceOptions = voiceOptions.filter((voiceOption) => {
    if (!selectedCategoryOrLanguage) {
      return true;
    }

    return (
      voiceOption.category === selectedCategoryOrLanguage ||
      voiceOption.language === selectedCategoryOrLanguage
    );
  });

  return filteredVoiceOptions.map((voiceOption) => ({
    description: `${voiceOption.variantDisplayLabel} · ${voiceOption.locale}`,
    id: voiceOption.label,
    label: voiceOption.voiceDisplayLabel,
    searchText: voiceOption.searchText
  }));
}

function filterCommandOption(value: string, searchText: string): number {
  const normalizedSearchParts = searchText
    .trim()
    .toLowerCase()
    .split(/\s+/)
    .filter(Boolean);

  if (normalizedSearchParts.length === 0) {
    return 1;
  }

  const normalizedValue = value.toLowerCase();

  return normalizedSearchParts.every((searchPart) =>
    normalizedValue.includes(searchPart)
  )
    ? 1
    : 0;
}

function findDefaultVoiceOption(
  defaultCategory: string,
  defaultVoice: string,
  voiceOptions: VoiceOption[]
): VoiceOption | undefined {
  return voiceOptions.find(
    (voiceOption) =>
      voiceOption.category === defaultCategory && voiceOption.label === defaultVoice
  );
}

function resolvePersistedVoiceOption(
  voiceOptions: VoiceOption[],
  persistedSelection: PersistedVoiceSelection | null
): VoiceOption | undefined {
  if (!persistedSelection) {
    return undefined;
  }

  const directMatch = voiceOptions.find(
    (voiceOption) => voiceOption.label === persistedSelection.voice
  );
  if (directMatch) {
    return directMatch;
  }

  const variantMatch = voiceOptions.find(
    (voiceOption) => voiceOption.category === persistedSelection.variant
  );
  if (variantMatch) {
    return variantMatch;
  }

  return voiceOptions.find((voiceOption) => voiceOption.language === persistedSelection.language);
}

function readPersistedVoiceSelection(): PersistedVoiceSelection | null {
  try {
    const rawSelection = window.localStorage.getItem(VOICE_SELECTION_STORAGE_KEY);
    if (!rawSelection) {
      return null;
    }

    const parsedSelection = JSON.parse(rawSelection) as PersistedVoiceSelection;
    if (
      typeof parsedSelection !== "object" ||
      parsedSelection === null ||
      typeof parsedSelection.language !== "string" ||
      typeof parsedSelection.variant !== "string" ||
      typeof parsedSelection.voice !== "string" ||
      typeof parsedSelection.speedPercent !== "number"
    ) {
      return null;
    }

    return parsedSelection;
  } catch {
    // 本地存储里可能有旧格式或损坏数据，忽略后回退到默认选择。
    return null;
  }
}
