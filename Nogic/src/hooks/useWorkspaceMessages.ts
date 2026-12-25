import {
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
  type Dispatch,
  type MutableRefObject,
  type SetStateAction,
} from "react";
import type { ChatItem } from "@/components/Sidebar.tsx";
import type { ChatMessage } from "@/WorkspaceContent.tsx";
import { activeBranchMessages } from "@/WorkspaceContent.tsx";
import { mergeStreamMessage } from "@/chatStreamCache.ts";
import {
  chatHistoryCache,
  invalidateCachedChatHistory,
  isChatHistoryLoading,
  loadChatHistory,
} from "@/chatHistoryCache.ts";
import { useChatHistoryOnSwitch, type ChatMessageRef } from "@/hooks/useChatHistoryOnSwitch.ts";
import { useChatHistorySubscription } from "@/hooks/useChatHistorySubscription.ts";
import { usePerChatLoading } from "@/hooks/usePerChatLoading.ts";
import { usePythonMessages } from "@/usePythonMessages.ts";
import type { ErrorPayload } from "@/types/errors.ts";
import type { TokenUsage } from "@/types/tokenUsage.ts";
import type { FileAttachment } from "@/components/FilePill.tsx";

type ActiveChatSetter = Dispatch<SetStateAction<ChatItem | null>>;

interface WorkspaceMessageOptions {
  activeChat: ChatItem | null;
  setActiveChat: ActiveChatSetter;
  selectChat: (chat: ChatItem) => void;
  activeChatId: MutableRefObject<string | null>;
  draftsRef: MutableRefObject<
    Record<string, { text: string; attachments: FileAttachment[] }>
  >;
}

export function useWorkspaceMessages({
  activeChat,
  setActiveChat,
  selectChat,
  activeChatId,
  draftsRef,
}: WorkspaceMessageOptions) {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [activeLeafId, setActiveLeafId] = useState<string | null>(null);
  const [isStreaming, setIsStreaming] = useState(false);
  // Per-chat flags: switching away must not clear another chat's loading state.
  const {
    loadingChats,
    failedChats,
    markChatLoading,
    settleChatLoading,
    markChatFailed,
    clearAllChatStatus,
  } = usePerChatLoading();
  const [errorPayload, setErrorPayload] = useState<ErrorPayload | null>(null);
  const [statusToast, setStatusToast] = useState<string | null>(null);
  const [lastTokenUsage, setLastTokenUsage] = useState<TokenUsage | null>(null);
  const isHistoryLoading =
    activeChat !== null && loadingChats.has(activeChat.id);
  const isHistoryError =
    activeChat !== null && failedChats.has(activeChat.id);
  const activeMessages = useMemo(
    () => activeBranchMessages(messages, activeLeafId),
    [activeLeafId, messages],
  );
  const activeRequestId = useRef<string | null>(null);
  const plantLookupRequestId = useRef<string | null>(null);
  const remappedChatId = useRef<string | null>(null);
  const activeStreamsRef = useRef<Record<string, ChatMessageRef>>({});
  const contextStartIndex = useRef(0);
  const skipHistoryFetch = useRef(false);
  const mutationRollback = useRef<(() => void) | null>(null);
  const pendingRegeneration = useRef<{
    requestId: string;
    parentId: string | null;
  } | null>(null);
  const skipCacheWrite = useRef(false);

  usePythonMessages(
    {
      activeRequestId,
      plantLookupRequestId,
      remappedChatId,
      activeChatId,
      activeStreamsRef,
      draftsRef,
      chatCache: chatHistoryCache,
      mutationRollback,
      pendingRegeneration,
    },
    {
      setMessages,
      setActiveLeafId,
      setIsStreaming,
      setActiveChat,
      setErrorPayload,
      setLastTokenUsage,
      setStatusToast,
    },
  );

  useEffect(() => {
    if (!statusToast) return;
    const timeout = window.setTimeout(() => setStatusToast(null), 4000);
    return () => window.clearTimeout(timeout);
  }, [statusToast]);

  const handleChatHistoryFailed = useCallback(
    (chatId: string) => {
      // A failed background refresh must not hide history that is already
      // cached: a chat is only unreadable when nothing was ever loaded.
      if (chatHistoryCache.has(chatId)) return;
      markChatFailed(chatId);
    },
    [markChatFailed],
  );

  // Fetches outlive chat switches; this only paints results for the visible
  // chat and clears its flags when a request settles.
  useChatHistorySubscription({
    activeChatId,
    activeStreamsRef,
    skipCacheWrite,
    onChatSettled: settleChatLoading,
    onChatFailed: handleChatHistoryFailed,
    setMessages,
    setActiveLeafId,
  });

  useChatHistoryOnSwitch({
    chatId: activeChat?.id ?? null,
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
    onHistoryFailed: handleChatHistoryFailed,
  });

  useEffect(() => {
    const chatId = activeChat?.id;
    if (!chatId || chatId.startsWith("temp_")) return;
    if (skipCacheWrite.current) {
      skipCacheWrite.current = false;
      return;
    }
    if (chatHistoryCache.has(chatId)) chatHistoryCache.set(chatId, messages);
  }, [activeChat?.id, messages]);

  const selectChatMessages = useCallback((chat: ChatItem) => {
    setErrorPayload(null);
    contextStartIndex.current = 0;
    const currentChatId = activeChatId.current;
    if (
      currentChatId &&
      !currentChatId.startsWith("temp_") &&
      // Write through only for chats that already have an authoritative
      // history. Caching the empty placeholder of a chat whose fetch is still
      // running (or has failed) is what made a returning visit look empty.
      chatHistoryCache.has(currentChatId) &&
      !isChatHistoryLoading(currentChatId)
    ) {
      const currentStream = activeStreamsRef.current[currentChatId];
      chatHistoryCache.set(
        currentChatId,
        currentStream
          ? mergeStreamMessage(messages, currentStream.requestId, currentStream.message)
          : messages,
      );
    }
    activeChatId.current = chat.id;
    const selectedStream = activeStreamsRef.current[chat.id];
    activeRequestId.current = selectedStream?.requestId ?? null;
    setIsStreaming(selectedStream !== undefined);
    if (chat.id.startsWith("temp_")) {
      activeRequestId.current = null;
      plantLookupRequestId.current = null;
      setIsStreaming(false);
      setMessages([]);
      setActiveLeafId(null);
    }
    selectChat(chat);
  }, [activeChatId, messages, selectChat]);

  const deleteChatMessages = useCallback((chatId: string) => {
    invalidateCachedChatHistory(chatId);
    delete activeStreamsRef.current[chatId];
    settleChatLoading(chatId);
    if (activeChatId.current !== chatId) return;
    contextStartIndex.current = 0;
    activeChatId.current = null;
    activeRequestId.current = null;
    plantLookupRequestId.current = null;
    setActiveChat(null);
    setMessages([]);
    setActiveLeafId(null);
    setIsStreaming(false);
  }, [activeChatId, settleChatLoading, setActiveChat]);

  const resetWorkspaceMessages = useCallback(() => {
    activeChatId.current = null;
    contextStartIndex.current = 0;
    activeRequestId.current = null;
    plantLookupRequestId.current = null;
    pendingRegeneration.current = null;
    remappedChatId.current = null;
    skipHistoryFetch.current = false;
    chatHistoryCache.clear();
    activeStreamsRef.current = {};
    clearAllChatStatus();
    setMessages([]);
    setActiveLeafId(null);
    setIsStreaming(false);
  }, [activeChatId, clearAllChatStatus]);

  const cacheNewChatMessages = useCallback((chatId: string) => {
    chatHistoryCache.set(chatId, messages);
    skipHistoryFetch.current = true;
  }, [messages]);

  const retryChatHistory = useCallback(() => {
    const chatId = activeChat?.id;
    if (!chatId) return;
    markChatLoading(chatId);
    // A failure event marks the chat unreadable again.
    void loadChatHistory(chatId).catch((error: unknown) => {
      console.error("History fetch failed", error);
      handleChatHistoryFailed(chatId);
    });
  }, [activeChat?.id, handleChatHistoryFailed, markChatLoading]);

  return {
    messages,
    setMessages,
    activeLeafId,
    setActiveLeafId,
    activeMessages,
    isStreaming,
    setIsStreaming,
    isHistoryLoading,
    isHistoryError,
    retryChatHistory,
    errorPayload,
    setErrorPayload,
    statusToast,
    setStatusToast,
    lastTokenUsage,
    activeRequestId,
    plantLookupRequestId,
    remappedChatId,
    activeStreamsRef,
    contextStartIndex,
    skipHistoryFetch,
    chatCache: chatHistoryCache,
    mutationRollback,
    pendingRegeneration,
    selectChatMessages,
    deleteChatMessages,
    resetWorkspaceMessages,
    cacheNewChatMessages,
  };
}
