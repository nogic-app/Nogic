import { useEffect, type Dispatch, type MutableRefObject, type SetStateAction } from "react";
import { mergeStreamMessage } from "@/chatStreamCache.ts";
import { subscribeToChatHistory } from "@/chatHistoryCache.ts";
import { latestMessageId, type ChatMessage } from "@/WorkspaceContent.tsx";

interface ChatHistorySubscriptionOptions {
  activeChatId: MutableRefObject<string | null>;
  activeStreamsRef: MutableRefObject<
    Record<string, { message: ChatMessage; requestId: string }>
  >;
  skipCacheWrite: MutableRefObject<boolean>;
  onChatSettled: (chatId: string) => void;
  onChatFailed: (chatId: string) => void;
  setMessages: Dispatch<SetStateAction<ChatMessage[]>>;
  setActiveLeafId: Dispatch<SetStateAction<string | null>>;
}

/**
 * Paints history results only while their chat is still visible. A result for
 * a chat the user already left stays in the module cache and appears on the
 * next visit; it never touches the state of the chat currently on screen.
 */
export function useChatHistorySubscription({
  activeChatId,
  activeStreamsRef,
  skipCacheWrite,
  onChatSettled,
  onChatFailed,
  setMessages,
  setActiveLeafId,
}: ChatHistorySubscriptionOptions): void {
  useEffect(() => {
    return subscribeToChatHistory((event) => {
      onChatSettled(event.chatId);
      if (event.status === "failed") {
        onChatFailed(event.chatId);
        return;
      }
      if (activeChatId.current !== event.chatId) return;
      const stream = activeStreamsRef.current[event.chatId];
      const restored = stream
        ? mergeStreamMessage(event.messages, stream.requestId, stream.message)
        : event.messages;
      skipCacheWrite.current = true;
      setMessages(restored);
      setActiveLeafId((current) => {
        if (stream) return stream.requestId;
        if (
          current &&
          restored.some(
            (message) =>
              message.id === current || message.persistedId === current,
          )
        ) {
          return current;
        }
        return latestMessageId(restored);
      });
    });
  }, [
    activeChatId,
    activeStreamsRef,
    skipCacheWrite,
    onChatSettled,
    onChatFailed,
    setMessages,
    setActiveLeafId,
  ]);
}
