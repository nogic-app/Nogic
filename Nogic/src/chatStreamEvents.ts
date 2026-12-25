import type { Dispatch, MutableRefObject, SetStateAction } from "react";
import {
  isPptxTemplateId,
  isSiteData,
  isLawSourceArray,
  type ChatMessage,
} from "@/WorkspaceContent.tsx";
import { isPlantDataArray } from "@/plants.ts";
import { isWeatherData } from "@/weather.ts";
import { isWebSourceArray } from "@/types/webSources.ts";
import { isMemoTemplateType } from "@/memoTemplates.ts";
import {
  completeAssistantMessage,
  updateAssistantMessage,
} from "@/chatStreamUpdates.ts";
import {
  normalizeErrorPayload,
  type ErrorPayload,
} from "@/types/errors.ts";
import { applyPptxImageRequiredEvent } from "@/pptxImageEvents.ts";

export { updateAssistantMessage } from "@/chatStreamUpdates.ts";

/**
 * Parse a `learning_active` sidecar event (the Subconscious indicator).
 * Returns null for every other event type so callers can fall through.
 */
export function parseLearningActive(
  payload: Record<string, unknown>,
): boolean | null {
  if (payload.type !== "learning_active") return null;
  if (typeof payload.active !== "boolean") {
    console.error(
      "Received an invalid learning_active event from the Python sidecar.",
      payload,
    );
    return null;
  }
  return payload.active;
}

function isGeneratedFileType(
  value: unknown,
): value is NonNullable<ChatMessage["file_type"]> {
  return (
    value === "PDF" ||
    value === "DOCX" ||
    value === "XLSX" ||
    value === "PPTX"
  );
}

/**
 * Apply one chat-stream event to the assistant message whose ID matches it.
 */
export function handleChatStreamEvent(
  payload: Record<string, unknown>,
  activeRequestId: MutableRefObject<string | null>,
  setIsStreaming: Dispatch<SetStateAction<boolean>>,
  setMessages: Dispatch<SetStateAction<ChatMessage[]>>,
  setErrorPayload: Dispatch<SetStateAction<ErrorPayload | null>>,
): void {
  const messageId = typeof payload.id === "string" ? payload.id : null;

  if (payload.type === "chat_start") {
    setMessages((current) =>
      updateAssistantMessage(current, messageId, (message) => ({
        ...message,
        isStreaming: true,
        isReasoningStreaming: false,
      })),
    );
    setIsStreaming(true);
  } else if (payload.type === "worker_step") {
    if (
      typeof payload.worker !== "string" ||
      !payload.worker.trim() ||
      typeof payload.action !== "string" ||
      !payload.action.trim()
    ) {
      console.error("Received an invalid worker step from the Python sidecar.", payload);
      return;
    }
    const pipelineStatus = {
      worker: payload.worker,
      action: payload.action,
    };
    setMessages((current) =>
      updateAssistantMessage(current, messageId, (message) => ({
        ...message,
        isStreaming: true,
        pipelineStatus,
      })),
    );
  } else if (payload.type === "chat_thinking_chunk") {
    if (typeof payload.content !== "string") {
      console.error("Received a thinking chunk without string content.", payload);
      return;
    }
    const thinking = payload.content;
    setMessages((current) =>
      updateAssistantMessage(current, messageId, (message) => ({
        ...message,
        isStreaming: true,
        thinking: (message.thinking ?? "") + thinking,
        ...(thinking.trim().length > 0
          ? {
              pipelineStatus: {
                worker: message.pipelineStatus?.worker ?? "Supervisor",
                action: "Reasoning...",
              },
            }
          : {}),
        isReasoningStreaming:
          message.content.trim().length === 0 &&
          `${message.thinking ?? ""}${thinking}`.trim().length > 0,
      })),
    );
  } else if (payload.type === "chat_step") {
    if (typeof payload.step !== "string") {
      console.error("Received a chat step without a string label.", payload);
      return;
    }
    const step = payload.step;
    setMessages((current) =>
      updateAssistantMessage(current, messageId, (message) =>
        ({
          ...message,
          isStreaming: true,
          isReasoningStreaming: false,
          step: message.content.trim().length > 0 ? "drafting" : step,
        }),
      ),
    );
  } else if (payload.type === "chat_chunk") {
    if (typeof payload.content !== "string") {
      console.error("Received a chat chunk without string content.", payload);
      return;
    }
    const content = payload.content;
    setMessages((current) =>
      updateAssistantMessage(current, messageId, (message) => ({
        ...message,
        isStreaming: true,
        content: message.content + content,
        isReasoningStreaming:
          content.trim().length > 0 ? false : message.isReasoningStreaming,
        ...(content.trim().length > 0
          ? {
              step: "drafting",
              pipelineStatus: {
                worker: message.pipelineStatus?.worker ?? "Supervisor",
                action: "Drafting...",
              },
            }
          : {}),
      })),
    );
  } else if (payload.type === "pptx_image_required") {
    applyPptxImageRequiredEvent(payload, messageId, setMessages);
  } else if (payload.type === "chat_done") {
    const sources = payload.sources;
    const plantData = payload.plant_data ?? [];
    const webSources = payload.web_sources ?? [];
    const rawSiteData = payload.site_data;
    const siteData =
      rawSiteData === null || rawSiteData === undefined
        ? undefined
        : isSiteData(rawSiteData)
          ? rawSiteData
          : null;
    const rawWeatherData = payload.weather_data;
    const weatherData =
      rawWeatherData === null || rawWeatherData === undefined
        ? undefined
        : isWeatherData(rawWeatherData)
          ? rawWeatherData
          : null;
    const weatherLocation = payload.weather_location;
    const finalThinking = payload.thinking;
    const finalContent =
      typeof payload.content === "string" ? payload.content : "";
    const filePath =
      typeof payload.file_path === "string"
        ? payload.file_path
        : null;
    const persistedMessageId =
      typeof payload.message_id === "string" ? payload.message_id : null;
    const fileSize = payload.file_size;
    const fileType = payload.file_type;
    const templateType = payload.template_type;
    const unverifiedWeb = payload.unverified_web === true;
    const success = payload.success;
    if (
      !isLawSourceArray(sources) ||
      !isPlantDataArray(plantData) ||
      !isWebSourceArray(webSources) ||
      siteData === null ||
      weatherData === null ||
      (weatherLocation !== undefined &&
        weatherLocation !== null &&
        typeof weatherLocation !== "string") ||
      (weatherData !== undefined &&
        (typeof weatherLocation !== "string" ||
          weatherLocation.trim().length === 0)) ||
      (payload.unverified_web !== undefined &&
        typeof payload.unverified_web !== "boolean") ||
      (payload.cached !== undefined && typeof payload.cached !== "boolean") ||
      (success !== undefined && typeof success !== "boolean") ||
      (finalThinking !== undefined && typeof finalThinking !== "string") ||
      (fileSize !== undefined &&
        fileSize !== null &&
        (typeof fileSize !== "number" ||
          !Number.isInteger(fileSize) ||
          fileSize < 0)) ||
      (fileType !== undefined &&
        fileType !== null &&
        !isGeneratedFileType(fileType)) ||
      (templateType !== undefined &&
        templateType !== null &&
        !isMemoTemplateType(templateType) &&
        !isPptxTemplateId(templateType))
    ) {
      console.error(
        "Received invalid sources, plant data, or site data from the Python sidecar.",
        payload,
      );
      setMessages((current) =>
        updateAssistantMessage(current, messageId, (message) =>
          message.content.length > 0
            ? {
                ...message,
                isStreaming: false,
                isReasoningStreaming: false,
              }
            : {
                ...message,
                content: "The sidecar returned an unreadable response.",
                isStreaming: false,
                isReasoningStreaming: false,
              },
        ),
      );
      activeRequestId.current = null;
      setIsStreaming(false);
      return;
    }
    setMessages((current) =>
      completeAssistantMessage(
        current,
        messageId,
        sources,
        plantData,
        webSources,
        siteData,
        typeof finalThinking === "string" ? finalThinking : "",
        finalContent,
        filePath,
        persistedMessageId,
        typeof fileSize === "number" ? fileSize : undefined,
        isGeneratedFileType(fileType) ? fileType : undefined,
        isMemoTemplateType(templateType) ? templateType : undefined,
        payload.cached === true,
        unverifiedWeb,
        weatherData ?? undefined,
        typeof weatherLocation === "string" ? weatherLocation : undefined,
      ),
    );
    activeRequestId.current = null;
    setIsStreaming(false);
  } else if (payload.type === "error") {
    const errorPayload = normalizeErrorPayload(payload.payload ?? payload.error);
    setErrorPayload(errorPayload);
    console.error("The Python sidecar reported a chat error.", errorPayload);
    setMessages((current) =>
      updateAssistantMessage(current, messageId, (message) =>
        message.content.length > 0
          ? {
              ...message,
              isStreaming: false,
              isReasoningStreaming: false,
            }
          : {
              ...message,
              content: errorPayload.message,
              isStreaming: false,
              isReasoningStreaming: false,
            },
      ),
    );
    activeRequestId.current = null;
    setIsStreaming(false);
  }
}
