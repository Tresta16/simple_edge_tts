import {
  createContext,
  useCallback,
  useContext,
  useMemo,
  useState,
  type ReactNode
} from "react";

const LANGUAGE_STORAGE_KEY = "tts-ui-language-v1";

export const SUPPORTED_LANGUAGES = ["zh", "en"] as const;

export type UiLanguage = (typeof SUPPORTED_LANGUAGES)[number];

const translations = {
  zh: {
    appDescription: "输入文本，生成最终音频和 ZIP 输出包。",
    appName: "Simple Edge TTS",
    batchDeleteConfirm:
      "确认删除选中的 {count} 条历史记录？对应 outputs 输出文件夹也会一起删除。",
    batchDeleteFailed: "文件清理失败 {count} 条",
    batchDeleteMissing: "不存在 {count} 条",
    batchDeleteRunning: "运行中跳过 {count} 条",
    batchDeleteSucceeded: "已删除 {count} 条",
    clearSelection: "清除选择",
    createdAt: "创建时间",
    delete: "删除",
    deleteConfirm: "确认删除这条历史记录？对应 outputs 输出文件夹也会一起删除。",
    deleteHistory: "删除历史",
    deleteRunningDisabled: "运行中的任务不能删除",
    deleteSelected: "删除选中（{count}）",
    detailBackToHistory: "返回历史",
    detailLoading: "正在加载任务详情...",
    detailNotFound: "任务不存在",
    detailTitle: "任务详情",
    emptyFinalFiles: "暂无可展示的最终文件",
    emptyHistoryDescription: "完成一次生成后会在这里显示。",
    emptyHistoryTitle: "暂无历史记录",
    emptyTextPreview: "无文本预览",
    failed: "失败",
    finalAudio: "最终合成音频",
    finalAudioDownload: "下载音频",
    finalAudioLabel: "完整音频",
    generatedFiles: "生成文件",
    generate: "生成",
    generateAction: "开始生成",
    generatedDone: "生成完成",
    generating: "生成中",
    generatingAudio: "正在生成音频",
    generatingAction: "生成中...",
    generatorCreated: "任务已创建",
    generatorCreatedDescription: "任务正在后台生成，请等待进度更新。",
    generatorDoneDescription: "最终音频可在线播放或下载，完整输出包可在右侧获取。",
    generatorSettingsDescription: "选择语音和语速，然后开始生成。",
    generatorSettingsTitle: "生成设置",
    history: "历史",
    historyCount: "{count} 条",
    historyDescription: "查看任务状态、回放最终音频，或清理输出记录。",
    historyLoading: "正在加载历史记录...",
    historyTitle: "生成历史",
    language: "语言",
    languageSelector: "界面语言",
    languageEnglish: "English",
    languageChinese: "中文",
    languageSearchPlaceholder: "搜索中文、英语、日语...",
    mainNav: "主导航",
    noComboboxResults: "没有匹配的选项",
    operation: "操作",
    outputDirectory: "输出目录",
    outputDirectoryInline: "输出目录：{path}",
    packageDownload: "下载 ZIP",
    packageLabel: "下载包",
    packageTitle: "完整 ZIP",
    packageDescription: "包含本次任务的完整生成产物。",
    progressAriaLabel: "生成进度",
    progressComplete: "生成完成",
    progressCreating: "正在创建任务...",
    progressFailed: "生成失败",
    progressInitializing: "正在初始化生成任务...",
    progressQueued: "任务已创建，等待开始生成",
    progressMergingAudio: "正在合并音频...",
    progressPackagingFiles: "正在打包文件...",
    progressPreparingSegments: "正在按句子分段...",
    progressSubtitle: "正在生成精确字幕...",
    progressTextSegmented: "文本已分割为 {count} 段，开始生成音频...",
    progressAudioPadding: "正在优化音频起始留白...",
    progressSegmentDone: "第 {index}/{count} 段音频生成完成",
    progressSegmentGenerating: "正在生成第 {index}/{count} 段音频...",
    selectedCount: "已选 {count} 条",
    selectJob: "选择任务",
    selectAllDeletable: "全选可删除任务",
    sourceTextDescription: "粘贴文本或上传 TXT / DOCX 文件，生成完整语音。",
    sourceTextPlaceholder: "输入要转换为语音的文本。",
    sourceTextTitle: "输入文本",
    speed: "语速",
    speedFast: "快速",
    speedNormal: "正常",
    speedPresets: "语速预设",
    speedSlow: "慢速",
    status: "状态",
    succeeded: "成功",
    text: "文本",
    textLength: "文本长度",
    textPreview: "文本预览",
    uploadDocument: "上传文档",
    uploadReading: "读取中...",
    uploadSupport: "支持 TXT / DOC / DOCX 文件",
    variant: "地区 / 方言",
    variantSearchPlaceholder: "搜索中国大陆、粤语、美国...",
    voice: "语音",
    voiceSearchPlaceholder: "搜索晓晓、女声、新闻或 voice id",
    voiceSpecific: "具体语音",
    wordUnit: "字"
  },
  en: {
    appDescription: "Enter text, generate final audio, and download a ZIP package.",
    appName: "Simple Edge TTS",
    batchDeleteConfirm:
      "Delete {count} selected history records? Their outputs folders will also be removed.",
    batchDeleteFailed: "cleanup failed for {count}",
    batchDeleteMissing: "{count} missing",
    batchDeleteRunning: "{count} running skipped",
    batchDeleteSucceeded: "{count} deleted",
    clearSelection: "Clear selection",
    createdAt: "Created",
    delete: "Delete",
    deleteConfirm:
      "Delete this history record? Its outputs folder will also be removed.",
    deleteHistory: "Delete history",
    deleteRunningDisabled: "Running jobs cannot be deleted",
    deleteSelected: "Delete selected ({count})",
    detailBackToHistory: "Back to history",
    detailLoading: "Loading job details...",
    detailNotFound: "Job not found",
    detailTitle: "Job details",
    emptyFinalFiles: "No final files to display yet",
    emptyHistoryDescription: "Completed jobs will appear here.",
    emptyHistoryTitle: "No history yet",
    emptyTextPreview: "No text preview",
    failed: "Failed",
    finalAudio: "Final merged audio",
    finalAudioDownload: "Download audio",
    finalAudioLabel: "完整音频",
    generatedFiles: "Generated files",
    generate: "Generate",
    generateAction: "Start generation",
    generatedDone: "Generation complete",
    generating: "Generating",
    generatingAudio: "Generating audio",
    generatingAction: "Generating...",
    generatorCreated: "Job created",
    generatorCreatedDescription: "The job is running in the background. Watch the progress below.",
    generatorDoneDescription: "Play or download the final audio, with the full ZIP package nearby.",
    generatorSettingsDescription: "Choose a voice and speed, then start generation.",
    generatorSettingsTitle: "Generation settings",
    history: "History",
    historyCount: "{count} records",
    historyDescription: "Review status, replay final audio, or clean up output records.",
    historyLoading: "Loading history...",
    historyTitle: "Generation history",
    language: "Language",
    languageSelector: "Interface language",
    languageEnglish: "English",
    languageChinese: "中文",
    languageSearchPlaceholder: "Search Chinese, English, Japanese...",
    mainNav: "Main navigation",
    noComboboxResults: "No matching options",
    operation: "Actions",
    outputDirectory: "Output directory",
    outputDirectoryInline: "Output directory: {path}",
    packageDownload: "Download ZIP",
    packageLabel: "下载包",
    packageTitle: "Full ZIP",
    packageDescription: "Contains the complete artifacts for this job.",
    progressAriaLabel: "Generation progress",
    progressComplete: "Generation complete",
    progressCreating: "Creating job...",
    progressFailed: "Generation failed",
    progressInitializing: "Initializing generation job...",
    progressQueued: "Job created, waiting to start generation",
    progressMergingAudio: "Merging audio...",
    progressPackagingFiles: "Packaging files...",
    progressPreparingSegments: "Splitting text into sentences...",
    progressSubtitle: "Generating accurate subtitles...",
    progressTextSegmented: "Split text into {count} segments. Starting audio generation...",
    progressAudioPadding: "Optimizing audio padding...",
    progressSegmentDone: "Segment {index}/{count} generated",
    progressSegmentGenerating: "Generating segment {index}/{count}...",
    selectedCount: "{count} selected",
    selectJob: "Select job",
    selectAllDeletable: "Select all deletable jobs",
    sourceTextDescription: "Paste text or upload a TXT / DOCX file to generate complete audio.",
    sourceTextPlaceholder: "Enter the text to convert to speech.",
    sourceTextTitle: "Source text",
    speed: "Speed",
    speedFast: "Fast",
    speedNormal: "Normal",
    speedPresets: "Speed presets",
    speedSlow: "Slow",
    status: "Status",
    succeeded: "Succeeded",
    text: "Text",
    textLength: "Text length",
    textPreview: "Text preview",
    uploadDocument: "Upload document",
    uploadReading: "Reading...",
    uploadSupport: "TXT / DOC / DOCX files supported",
    variant: "Region / dialect",
    variantSearchPlaceholder: "Search Mainland China, Cantonese, United States...",
    voice: "Voice",
    voiceSearchPlaceholder: "Search Xiaoxiao, female, news, or voice id",
    voiceSpecific: "Voice",
    wordUnit: "chars"
  }
} as const;

export type TranslationKey = keyof (typeof translations)["zh"];

type I18nContextValue = {
  language: UiLanguage;
  setLanguage: (language: UiLanguage) => void;
  t: (key: TranslationKey, values?: Record<string, string | number>) => string;
};

const I18nContext = createContext<I18nContextValue | null>(null);

export function I18nProvider({ children }: { children: ReactNode }) {
  const [language, setLanguageState] = useState<UiLanguage>(() => readStoredLanguage());

  const setLanguage = useCallback((nextLanguage: UiLanguage): void => {
    setLanguageState(nextLanguage);
    try {
      window.localStorage.setItem(LANGUAGE_STORAGE_KEY, nextLanguage);
    } catch {
      // 浏览器隐私设置可能禁用本地存储，语言切换仍应在当前会话可用。
    }
  }, []);

  const t = useCallback(
    (key: TranslationKey, values: Record<string, string | number> = {}): string => {
      let text: string = translations[language][key] ?? translations.zh[key];
      for (const [name, value] of Object.entries(values)) {
        text = text.replaceAll(`{${name}}`, String(value));
      }

      return text;
    },
    [language]
  );

  const value = useMemo(
    () => ({
      language,
      setLanguage,
      t
    }),
    [language, setLanguage, t]
  );

  return <I18nContext.Provider value={value}>{children}</I18nContext.Provider>;
}

export function useI18n(): I18nContextValue {
  const context = useContext(I18nContext);
  if (!context) {
    throw new Error("useI18n must be used within I18nProvider");
  }

  return context;
}

export function translateProgressMessage(
  message: string | null | undefined,
  t: I18nContextValue["t"]
): string {
  if (!message) {
    return t("progressCreating");
  }

  const segmentGeneratingMatch = message.match(/^正在生成第 (\d+)\/(\d+) 段音频\.\.\.$/);
  if (segmentGeneratingMatch) {
    return t("progressSegmentGenerating", {
      count: segmentGeneratingMatch[2],
      index: segmentGeneratingMatch[1]
    });
  }

  const segmentDoneMatch = message.match(/^第 (\d+)\/(\d+) 段音频生成完成$/);
  if (segmentDoneMatch) {
    return t("progressSegmentDone", {
      count: segmentDoneMatch[2],
      index: segmentDoneMatch[1]
    });
  }

  const segmentedMatch = message.match(/^文本已分割为 (\d+) 段，开始生成音频\.\.\.$/);
  if (segmentedMatch) {
    return t("progressTextSegmented", { count: segmentedMatch[1] });
  }

  const progressMessages: Record<string, TranslationKey> = {
    "任务已创建，等待开始生成": "progressQueued",
    "正在初始化生成任务...": "progressInitializing",
    "正在优化音频起始留白...": "progressAudioPadding",
    "正在合并音频...": "progressMergingAudio",
    "正在打包文件...": "progressPackagingFiles",
    "正在按句子分段...": "progressPreparingSegments",
    "正在生成精确字幕...": "progressSubtitle",
    生成失败: "progressFailed",
    生成完成: "progressComplete"
  };
  const key = progressMessages[message];

  return key ? t(key) : message;
}

function readStoredLanguage(): UiLanguage {
  try {
    const storedLanguage = window.localStorage.getItem(LANGUAGE_STORAGE_KEY);
    if (storedLanguage === "zh" || storedLanguage === "en") {
      return storedLanguage;
    }
  } catch {
    // 无法读取本地存储时使用中文默认值，避免首屏渲染失败。
  }

  return "zh";
}
