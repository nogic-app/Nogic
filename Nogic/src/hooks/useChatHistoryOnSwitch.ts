import {
  useEffect,
  type Dispatch,
  type MutableRefObject,
  type SetStateAction,
} from "react";
import { mergeStreamMessage } from "@/chatStreamCache.ts";
import { chatHistoryCache, loadChatHistory } from "@/chatHistoryCache.ts";
import { latestMessageId, type ChatMessage } from "@/WorkspaceContent.tsx";

export type ChatMessageRef = {
  message: ChatMessage;
  requestId: string;
};

interface ChatHistorySwitchOptions {
  chatId: string | null;
  activeStreamsRef: MutableRefObject<Record<string, ChatMessageRef>>;
  activeRequestId: MutableRefObject<string | null>;
  plantLookupRequestId: MutableRefObject<string | null>;
  remappedChatId: MutableRefObject<string | null>;
  skipHistoryFetch: MutableRefObject<boolean>;
  skipCacheWrite: MutableRefObject<boolean>;
  markChatLoading: (chatId: string) => void;
  setMessages: Dispatch<SetStateAction<ChatMessage[]>>;
  setActiveLeafId: Dispatch<SetStateAction<string | null>>;
  setIsStreaming: Dispatch<SetStateAction<boolean>>;
  onHistoryFailed: (chatId: string) => void;
}

/**
 * Loads history whenever the visible chat changes. The fetch is owned by the
 * module cache, so leaving a chat never cancels it; results are painted by
 * `useChatHistorySubscription` only while their chat is still visible.
 */
export function useChatHistoryOnSwitch({
  chatId,
  activeStreamsRef,
  activeRequestId,
  plantLookupRequestId,
  remappedChatId,
  skipHistoryFetch,
  skipCacheWrite,
  markChatLoading,
  setMessages,
  setActiveLeafId,
  setIsStreaming,
  onHistoryFailed,
}: ChatHistorySwitchOptions): void {
  useEffect(() => {
    if (skipHistoryFetch.current) {
      skipHistoryFetch.current = false;
      return;
    }
    if (chatId && remappedChatId.current === chatId) {
      remappedChatId.current = null;
      return;
    }
    if (chatId?.startsWith("temp_")) return;
    plantLookupRequestId.current = null;
    const activeStream = chatId ? activeStreamsRef.current[chatId] : undefined;
    activeRequestId.current = activeStream?.requestId ?? null;
    setIsStreaming(activeStream !== undefined);

    if (!chatId) {
      setMessages([]);
      setActiveLeafId(null);
      return;
    }

    // Cache-first paint. An empty cached array is a loaded, truly empty chat;
    // only an absent entry means "not fetched yet".
    const cachedMessages = chatHistoryCache.get(chatId);
    if (cachedMessages !== undefined) {
      const restoredMessages = activeStream
        ? mergeStreamMessage(
            cachedMessages,
            activeStream.requestId,
            activeStream.message,
          )
        : cachedMessages;
      chatHistoryCache.set(chatId, restoredMessages);
      skipCacheWrite.current = true;
      setMessages(restoredMessages);
      setActiveLeafId(
        activeStream?.requestId ?? latestMessageId(restoredMessages),
      );
    } else {
      // Never fetched: a quiet placeholder, never the welcome screen.
      skipCacheWrite.current = true;
      const initialMessages = activeStream
        ? mergeStreamMessage([], activeStream.requestId, activeStream.message)
        : [];
      setMessages(initialMessages);
      setActiveLeafId(
        activeStream?.requestId ?? latestMessageId(initialMessages),
      );
      if (initialMessages.length === 0) markChatLoading(chatId);
    }

    // Start a fetch or attach to the one already in flight for this chat.
    void loadChatHistory(chatId).catch((error: unknown) => {
      console.error("History fetch failed", error);
      onHistoryFailed(chatId);
    });
  }, [
    chatId,
    activeStreamsRef,
    activeRequestId,
    plantLookupRequestId,
    remappedChatId,
    skipHistoryFetch,
    skipCacheWrite,
    markChatLoading,
    setMessages,
    setActiveLeafId,
    setIsStreaming,
    onHistoryFailed,
  ]);
}
