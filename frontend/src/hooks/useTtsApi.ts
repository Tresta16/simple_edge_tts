import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import {
  batchDeleteJobsApiV1TtsJobsBatchDeletePost,
  createJobApiV1TtsJobsPost,
  deleteJobApiV1TtsJobsJobIdDelete,
  extractTextFromFileApiV1FilesExtractTextPost,
  getJobApiV1TtsJobsJobIdGet,
  listJobsApiV1TtsJobsGet,
  listVoicesApiV1VoicesGet,
  type TtsJobPublic,
  type TtsJobsPublic,
  type TtsRequest,
  type VoiceCatalogResponse
} from "../client";

const VOICE_CATALOG_QUERY_KEY = ["voice-catalog"] as const;
const TTS_JOBS_QUERY_KEY = ["tts-jobs"] as const;
const DEFAULT_HISTORY_LIMIT = 20;
const REQUEST_OPTIONS = {
  throwOnError: true
} as const;

type TtsJobQueryOptions = {
  refetchIntervalMs?: number | false;
};

export function useVoiceCatalog() {
  return useQuery<VoiceCatalogResponse>({
    queryKey: VOICE_CATALOG_QUERY_KEY,
    queryFn: async () => {
      const response = await listVoicesApiV1VoicesGet(REQUEST_OPTIONS);
      return response.data;
    }
  });
}

export function useTtsJobs(limit: number = DEFAULT_HISTORY_LIMIT) {
  return useQuery<TtsJobsPublic>({
    queryKey: [...TTS_JOBS_QUERY_KEY, limit],
    queryFn: async () => {
      const response = await listJobsApiV1TtsJobsGet({
        ...REQUEST_OPTIONS,
        query: { limit }
      });
      return response.data;
    }
  });
}

export function useTtsJob(jobId: string, options: TtsJobQueryOptions = {}) {
  return useQuery<TtsJobPublic>({
    queryKey: [...TTS_JOBS_QUERY_KEY, jobId],
    queryFn: async () => {
      const response = await getJobApiV1TtsJobsJobIdGet({
        ...REQUEST_OPTIONS,
        path: { job_id: jobId }
      });
      return response.data;
    },
    enabled: jobId.length > 0,
    refetchInterval: (query) => {
      if (!options.refetchIntervalMs) {
        return false;
      }

      const job = query.state.data as TtsJobPublic | undefined;
      if (job?.status === "succeeded" || job?.status === "failed") {
        return false;
      }

      return options.refetchIntervalMs;
    }
  });
}

export function useCreateTtsJob() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: async (request: TtsRequest) => {
      const response = await createJobApiV1TtsJobsPost({
        ...REQUEST_OPTIONS,
        body: request
      });
      return response.data;
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: TTS_JOBS_QUERY_KEY });
    }
  });
}

export function useDeleteTtsJob() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: async (jobId: string) => {
      await deleteJobApiV1TtsJobsJobIdDelete({
        ...REQUEST_OPTIONS,
        path: { job_id: jobId }
      });
    },
    onSuccess: (_data, jobId) => {
      void queryClient.invalidateQueries({ queryKey: TTS_JOBS_QUERY_KEY });
      void queryClient.removeQueries({ queryKey: [...TTS_JOBS_QUERY_KEY, jobId] });
    }
  });
}

export function useBatchDeleteTtsJobs() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: async (jobIds: string[]) => {
      const response = await batchDeleteJobsApiV1TtsJobsBatchDeletePost({
        ...REQUEST_OPTIONS,
        body: { job_ids: jobIds }
      });
      return response.data;
    },
    onSuccess: (result) => {
      void queryClient.invalidateQueries({ queryKey: TTS_JOBS_QUERY_KEY });

      for (const jobId of result.deleted_job_ids ?? []) {
        void queryClient.removeQueries({ queryKey: [...TTS_JOBS_QUERY_KEY, jobId] });
      }
    }
  });
}

export function useExtractTextFromFile() {
  return useMutation({
    mutationFn: async (file: File) => {
      const response = await extractTextFromFileApiV1FilesExtractTextPost({
        ...REQUEST_OPTIONS,
        body: { file }
      });
      return response.data;
    }
  });
}
