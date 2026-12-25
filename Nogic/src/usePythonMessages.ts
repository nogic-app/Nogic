import { useEffect, type Dispatch, type RefObject, type SetStateAction } from "react";
import { listenSidecar as listen } from "@/sidecarEvents.ts";
import { mergeStreamMessage } from "@/chatStreamCache.ts";
import {
  failChatHistoryRequest,
  isPendingChatHistoryRequest,
  resolveChatHistoryRequest,
  type ChatHistoryStore,
} from "@/chatHistoryCache.ts";
import { dispatchChatStreamEvent } from "@/chatStreamDispatcher.ts";
import type { ChatItem } from "@/components/Sidebar.tsx";
import { isChatMessageArray, isRecord, toHistoryMessages, type ChatMessage } from "@/WorkspaceContent.tsx";
import { isTauriCallbackIdError } from "@/sidecarRequest.ts";
import {
  handleChatIdentityEvent,
  handlePlantLookupResponse,
} from "@/pythonMessageHandlers.ts";
import type { ErrorPayload } from "@/types/errors.ts";
import type { TokenUsage } from "@/types/tokenUsage.ts";
import type { FileAttachment } from "@/components/FilePill.tsx";
import { useTranslation } from "react-i18next";

export interface PythonMessageRefs {
  activeRequestId: RefObject<string | null>;
  plantLookupRequestId: RefObject<string | null>;
  remappedChatId: RefObject<string | null>;
  activeChatId: RefObject<string | null>;
  activeStreamsRef: RefObject<
    Record<string, { message: ChatMessage; requestId: string }>
  >;
  draftsRef: RefObject<
    Record<string, { text: string; attachments: FileAttachment[] }>
  >;
  chatCache: ChatHistoryStore;
  mutationRollback: RefObject<(() => void) | null>;
  pendingRegeneration: RefObject<{
    requestId: string;
    parentId: string | null;
  } | null>;
}

interface PythonMessageSetters {
  setMessages: Dispatch<SetStateAction<ChatMessage[]>>;
  setActiveLeafId: Dispatch<SetStateAction<string | null>>;
  setIsStreaming: Dispatch<SetStateAction<boolean>>;
  setActiveChat: Dispatch<SetStateAction<ChatItem | null>>;
  setErrorPayload: Dispatch<SetStateAction<ErrorPayload | null>>;
  setLastTokenUsage: Dispatch<SetStateAction<TokenUsage | null>>;
  setStatusToast: Dispatch<SetStateAction<string | null>>;
}

export function usePythonMessages(
  refs: PythonMessageRefs,
  setters: PythonMessageSetters,
): void {
  const { t } = useTranslation();
  const {
    activeRequestId,
    plantLookupRequestId,
    remappedChatId,
    activeChatId,
    activeStreamsRef,
    draftsRef,
    chatCache,
    mutationRollback,
    pendingRegeneration,
  } = refs;
  const {
    setMessages,
    setActiveLeafId,
    setIsStreaming,
    setActiveChat,
    setErrorPayload,
    setLastTokenUsage,
    setStatusToast,
  } = setters;

  useEffect(() => {
    let unlisten: (() => void) | undefined;
    let cancelled = false;

    const startListening = async () => {
      try {
        const stopListening = await listen<string>("python-message", (event) => {
          let payload: unknown;
          try {
            payload = JSON.parse(event.payload);
          } catch (error) {
            console.error("Received invalid JSON from the Python sidecar.", error);
            return;
          }

          if (!isRecord(payload) || typeof payload.type !== "string") {
            console.error("Received an invalid message from the Python sidecar.", payload);
            return;
          }

          if (handleChatIdentityEvent(
            payload,
            {
              activeRequestId,
              activeChatId,
              remappedChatId,
              activeStreamsRef,
              chatCache,
            },
            { setActiveChat },
          )) {
            return;
          }

          const requestId = typeof payload.id === "string" ? payload.id : null;
          if (requestId !== null && isPendingChatHistoryRequest(requestId)) {
            if (payload.type === "error") {
              console.warn(
                "The Python sidecar failed to load chat history; keeping the cached copy.",
                payload.error,
              );
              failChatHistoryRequest(
                requestId,
                new Error(
                  typeof payload.error === "string"
                    ? payload.error
                    : "Unable to load chat history.",
                ),
              );
              return;
            }
            if (payload.type === "response") {
              if (!isChatMessageArray(payload.data)) {
                console.error(
                  "Received invalid chat history from the Python sidecar.",
                  payload,
                );
                failChatHistoryRequest(
                  requestId,
                  new Error("Invalid chat history payload."),
                );
                return;
              }
              resolveChatHistoryRequest(
                requestId,
                toHistoryMessages(payload.data),
                (chatId, history) => {
                  // If a turn is still streaming, its message is not in the
                  // SQLite snapshot yet. Keep it in both the cache and state.
                  const stream = activeStreamsRef.current[chatId];
                  return stream
                    ? mergeStreamMessage(
                        history,
                        stream.requestId,
                        stream.message,
                      )
                    : history;
                },
              );
              return;
            }
          }

          if (
            handlePlantLookupResponse(payload, {
              requestId,
              plantLookupRequestId,
              setMessages,
              t,
            })
          ) {
            return;
          }

          dispatchChatStreamEvent(
            payload,
            {
              activeRequestId,
              activeChatId,
              activeStreamsRef,
              draftsRef,
              chatCache,
              mutationRollback,
              pendingRegeneration,
            },
            {
              setMessages,
              setActiveLeafId,
              setIsStreaming,
              setErrorPayload,
              setLastTokenUsage,
              setStatusToast,
            },
          );
        });

        if (cancelled) {
          stopListening();
          return;
        }
        unlisten = stopListening;
      } catch (error) {
        if (cancelled && isTauriCallbackIdError(error)) return;
        console.error("Failed to listen for Python sidecar messages.", error);
      }
    };

    const startTimer = window.setTimeout(() => {
      void startListening();
    }, 0);

    return () => {
      cancelled = true;
      window.clearTimeout(startTimer);
      unlisten?.();
    };
  }, [
    activeChatId,
    activeStreamsRef,
    activeRequestId,
    plantLookupRequestId,
    remappedChatId,
    setActiveChat,
    draftsRef,
    setErrorPayload,
    setStatusToast,
    chatCache,
    mutationRollback,
    pendingRegeneration,
    setMessages,
    setIsStreaming,
    t,
  ]);
}
