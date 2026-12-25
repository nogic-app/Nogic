import type { ChatItem } from "@/sidebarData.ts";

/**
 * Quick-cache for the sidebar chat list.
 *
 * The list is rendered from the previous payload immediately on mount, then
 * refreshed from the sidecar in the background. Without this the sidebar shows
 * an empty "Chats" section until the first `get_chats` response arrives.
 */
let chatListCache: ChatItem[] | null = null;

export function getCachedSidebarChats(): ChatItem[] | null {
  return chatListCache;
}

export function cacheSidebarChats(chats: ChatItem[]): void {
  chatListCache = chats;
}

export function clearCachedSidebarChats(): void {
  chatListCache = null;
}

/** Remove one chat immediately after a confirmed deletion. */
export function removeCachedSidebarChat(chatId: string): void {
  if (chatListCache === null) return;
  chatListCache = chatListCache.filter((chat) => chat.id !== chatId);
}
