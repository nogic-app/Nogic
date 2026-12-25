import { useCallback, useState } from "react";

function withChat(
  chats: ReadonlySet<string>,
  chatId: string,
  present: boolean,
): ReadonlySet<string> {
  if (chats.has(chatId) === present) return chats;
  const next = new Set(chats);
  if (present) next.add(chatId);
  else next.delete(chatId);
  return next;
}

/**
 * Loading flags are tracked per chat. A single global boolean loses the state
 * of a chat whose history is still arriving while the user looks at another
 * chat, so returning to it shows the welcome screen instead of the loader.
 *
 * Failed chats are tracked separately so a chat that has messages in SQLite
 * but could not be read never falls through to the "new, empty chat" screen.
 */
export function usePerChatLoading() {
  const [loadingChats, setLoadingChats] = useState<ReadonlySet<string>>(
    () => new Set(),
  );
  const [failedChats, setFailedChats] = useState<ReadonlySet<string>>(
    () => new Set(),
  );

  const markChatLoading = useCallback((chatId: string) => {
    setFailedChats((previous) => withChat(previous, chatId, false));
    setLoadingChats((previous) => withChat(previous, chatId, true));
  }, []);

  const settleChatLoading = useCallback((chatId: string) => {
    setLoadingChats((previous) => withChat(previous, chatId, false));
  }, []);

  const markChatFailed = useCallback((chatId: string) => {
    setLoadingChats((previous) => withChat(previous, chatId, false));
    setFailedChats((previous) => withChat(previous, chatId, true));
  }, []);

  const clearAllChatStatus = useCallback(() => {
    setLoadingChats((previous) => (previous.size === 0 ? previous : new Set()));
    setFailedChats((previous) => (previous.size === 0 ? previous : new Set()));
  }, []);

  return {
    loadingChats,
    failedChats,
    markChatLoading,
    settleChatLoading,
    markChatFailed,
    clearAllChatStatus,
  };
}
