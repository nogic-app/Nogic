import type { ChatMessage } from "@/WorkspaceContent.tsx";
import type { MemoTemplateType } from "@/memoTemplates.ts";
import type { WeatherData } from "@/weather.ts";

const EMPTY_ANSWER_NOTICE =
  "The local model returned an empty answer. Try again or switch modes.";

function assistantIndex(
  current: ChatMessage[],
  messageId: string | null,
): number {
  if (messageId) {
    const index = current.findIndex(
      (message) => message.role === "assistant" && message.id === messageId,
    );
    if (index >= 0) return index;
  }
  const lastIndex = current.length - 1;
  return lastIndex >= 0 && current[lastIndex].role === "assistant"
    ? lastIndex
    : -1;
}

export function updateAssistantMessage(
  current: ChatMessage[],
  messageId: string | null,
  update: (message: ChatMessage) => ChatMessage,
): ChatMessage[] {
  const index = assistantIndex(current, messageId);
  if (index < 0) return current;
  const next = [...current];
  next[index] = update(next[index]);
  return next;
}

export function completeAssistantMessage(
  current: ChatMessage[],
  messageId: string | null,
  sources: ChatMessage["sources"],
  plantData: NonNullable<ChatMessage["plant_data"]>,
  webSources: NonNullable<ChatMessage["web_sources"]>,
  siteData: ChatMessage["site_data"],
  finalThinking: string,
  finalContent: string,
  filePath: string | null,
  persistedMessageId: string | null,
  fileSize?: number,
  fileType?: ChatMessage["file_type"],
  templateType?: MemoTemplateType,
  cached = false,
  unverifiedWeb = false,
  weatherData?: WeatherData,
  weatherLocation?: string,
): ChatMessage[] {
  return updateAssistantMessage(current, messageId, (message) => {
    const finished: ChatMessage = {
      ...message,
      isStreaming: false,
      isReasoningStreaming: false,
      cached,
      sources,
      plant_data: plantData,
      web_sources: webSources,
      site_data: siteData,
      ...(weatherData
        ? {
            weather_data: weatherData,
            weather_location: weatherLocation ?? "",
          }
        : {}),
      ...(unverifiedWeb ? { unverified_web: true } : {}),
      step: undefined,
    };
    delete finished.pipelineStatus;
    if (persistedMessageId) {
      finished.persistedId = persistedMessageId;
    } else {
      delete finished.persistedId;
    }
    delete finished.isFailedMessageRetry;
    if (filePath) finished.file_path = filePath;
    if (fileSize !== undefined) finished.file_size = fileSize;
    if (fileType !== undefined) finished.file_type = fileType;
    if (templateType !== undefined) finished.template_type = templateType;
    if (finalContent.trim().length > 0) {
      finished.content = finalContent;
    } else if (message.content.trim().length === 0) {
      finished.content = EMPTY_ANSWER_NOTICE;
    }
    const thinking =
      finalThinking.trim().length > 0 ? finalThinking : message.thinking;
    if (thinking !== undefined) finished.thinking = thinking;
    return finished;
  });
}
