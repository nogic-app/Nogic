import type { Dispatch, RefObject, SetStateAction } from "react";
import type { TFunction } from "i18next";
import { remapChatStream } from "@/chatStreamCache.ts";
import { updateAssistantMessage } from "@/chatStreamEvents.ts";
import type { ChatHistoryStore } from "@/chatHistoryCache.ts";
import type { ChatItem } from "@/components/Sidebar.tsx";
import { isRecord, type ChatMessage } from "@/chatMessageTypes.ts";
import { isPlantDataArray } from "@/plants.ts";

interface ChatIdentityRefs {
  activeRequestId: RefObject<string | null>;
  activeChatId: RefObject<string | null>;
  remappedChatId: RefObject<string | null>;
  activeStreamsRef: RefObject<
    Record<string, { message: ChatMessage; requestId: string }>
  >;
  chatCache: ChatHistoryStore;
}

interface ChatIdentitySetters {
  setActiveChat: Dispatch<SetStateAction<ChatItem | null>>;
}

/**
 * Apply a `chat_id_synced` or `chat_title_updated` payload.
 * Returns true when the payload was one of those and has been handled.
 */
export function handleChatIdentityEvent(
  payload: Record<string, unknown>,
  refs: ChatIdentityRefs,
  setters: ChatIdentitySetters,
): boolean {
  const { setActiveChat } = setters;

  if (payload.type === "chat_id_synced") {
    if (
      typeof payload.old_id !== "string" ||
      typeof payload.new_id !== "string"
    ) {
      console.error("Received an invalid chat ID update from the Python sidecar.", payload);
      return true;
    }
    const temporaryChatId = payload.old_id;
    const updatedChatId = payload.new_id;
    remapChatStream(
      temporaryChatId,
      updatedChatId,
      refs.activeStreamsRef,
      refs.chatCache,
    );
    if (refs.activeChatId.current === temporaryChatId) {
      refs.remappedChatId.current = updatedChatId;
      refs.activeChatId.current = updatedChatId;
      refs.activeRequestId.current =
        refs.activeStreamsRef.current[updatedChatId]?.requestId ?? null;
      setActiveChat((current) =>
        current?.id === temporaryChatId
          ? { ...current, id: updatedChatId }
          : current,
      );
    }
    return true;
  }

  if (payload.type === "chat_title_updated") {
    const titleData = isRecord(payload.data) ? payload.data : payload;
    if (
      typeof titleData.chat_id !== "string" ||
      typeof titleData.new_title !== "string"
    ) {
      console.error("Received an invalid chat title update from the Python sidecar.", payload);
      return true;
    }
    const updatedChatId = titleData.chat_id;
    const updatedTitle = titleData.new_title;
    setActiveChat((current) =>
      current?.id === updatedChatId
        ? { ...current, title: updatedTitle }
        : current,
    );
    return true;
  }

  return false;
}

interface PlantLookupHandlers {
  requestId: string | null;
  plantLookupRequestId: RefObject<string | null>;
  setMessages: Dispatch<SetStateAction<ChatMessage[]>>;
  t: TFunction;
}

/**
 * Apply a sidecar response tied to the current plant lookup request.
 * Returns true when the payload belonged to that lookup.
 */
export function handlePlantLookupResponse(
  payload: Record<string, unknown>,
  handlers: PlantLookupHandlers,
): boolean {
  const { requestId, plantLookupRequestId, setMessages, t } = handlers;
  if (requestId === null || requestId !== plantLookupRequestId.current) {
    return false;
  }
  plantLookupRequestId.current = null;

  if (payload.type === "error") {
    const detail =
      typeof payload.error === "string" && payload.error.trim().length > 0
        ? payload.error.trim().split("\n")[0]
        : t("errors.unknownSidecar");
    console.error("The Python sidecar failed to look up a plant.", payload.error);
    setMessages((current) =>
      updateAssistantMessage(current, requestId, (message) => ({
        ...message,
        content: t("errors.readPlantTable", { detail }),
      })),
    );
    return true;
  }
  if (payload.type !== "response") return true;

  if (!isPlantDataArray(payload.data)) {
    console.error("Received invalid plant lookup data from the Python sidecar.", payload);
    setMessages((current) =>
      updateAssistantMessage(current, requestId, (message) => ({
        ...message,
        content: "The sidecar returned an unreadable plant table.",
      })),
    );
    return true;
  }

  const rows = payload.data;
  setMessages((current) =>
    updateAssistantMessage(current, requestId, (message) => ({
      ...message,
      content: rows.length > 0 ? "" : "Not in the table.",
      plant_data: rows,
    })),
  );
  return true;
}
