import { invoke } from "@tauri-apps/api/core";
import type { ChatMessage } from "@/WorkspaceContent.tsx";

/**
 * In-memory chat history cache (ADR-068 behaviour, restored after the
 * Workspace hook split) with an explicit per-chat state machine:
 *
 *   not fetched -> absent from both `histories` and `pending`
 *   fetching    -> present in `pending`; every caller shares one promise
 *   loaded      -> present in `histories` (an empty array is a real result)
 *
 * The store is module-level, so it survives hook re-renders, workspace
 * remounts, and chat switches. A first visit starts a fetch that keeps running
 * when the user switches away; its result lands in `histories` and is only
 * painted if that chat is still active. Returning to a chat whose fetch is
 * still in flight attaches to the same promise instead of starting a second
 * request, and returning to a loaded chat paints instantly while a silent
 * refresh runs in the background.
 *
 * A failed fetch never writes to `histories`, so "chat is empty" (loaded, zero
 * messages) can never be confused with "chat data is missing" (not loaded).
 *
 * The loaded history is capped at 20 chats with LRU eviction. In-flight
 * requests are never evicted.
 */
const MAX_CACHED_CHATS = 20;
const histories = new Map<string, ChatMessage[]>();

interface PendingHistory {
  chatId: string;
  requestId: string;
  promise: Promise<ChatMessage[]>;
  resolve: (messages: ChatMessage[]) => void;
  reject: (error: Error) => void;
}

const pendingByChat = new Map<string, PendingHistory>();
const pendingByRequest = new Map<string, PendingHistory>();

/** Settled fetches are broadcast so the visible chat can repaint if needed. */
export type ChatHistoryLoadEvent =
  | { status: "loaded"; chatId: string; messages: ChatMessage[] }
  | { status: "failed"; chatId: string };

type ChatHistoryLoadListener = (event: ChatHistoryLoadEvent) => void;
const listeners = new Set<ChatHistoryLoadListener>();

export function subscribeToChatHistory(
  listener: ChatHistoryLoadListener,
): () => void {
  listeners.add(listener);
  return () => {
    listeners.delete(listener);
  };
}

function emitChatHistoryEvent(event: ChatHistoryLoadEvent): void {
  for (const listener of [...listeners]) listener(event);
}

/** Minimal store surface shared by the streaming helpers. */
export interface ChatHistoryStore {
  get(chatId: string): ChatMessage[] | undefined;
  set(chatId: string, messages: ChatMessage[]): void;
  has(chatId: string): boolean;
  delete(chatId: string): void;
  clear(): void;
}

function evictOverflow(): void {
  let excess = histories.size - MAX_CACHED_CHATS;
  if (excess <= 0) return;
  for (const chatId of [...histories.keys()]) {
    if (excess <= 0) return;
    histories.delete(chatId);
    excess -= 1;
  }
}

function storeCachedChatHistory(
  chatId: string,
  messages: ChatMessage[],
): void {
  histories.delete(chatId);
  histories.set(chatId, messages);
  evictOverflow();
}

export function getCachedChatHistory(
  chatId: string,
): ChatMessage[] | undefined {
  const messages = histories.get(chatId);
  if (messages === undefined) return undefined;
  // Re-insert so the map's iteration order stays a recency list.
  storeCachedChatHistory(chatId, messages);
  return messages;
}

export function setCachedChatHistory(
  chatId: string,
  messages: ChatMessage[],
): void {
  storeCachedChatHistory(chatId, messages);
}

export function hasCachedChatHistory(chatId: string): boolean {
  return histories.has(chatId);
}

/** A chat is fetching while its shared promise has not settled. */
export function isChatHistoryLoading(chatId: string): boolean {
  return pendingByChat.has(chatId);
}

export function isPendingChatHistoryRequest(requestId: string): boolean {
  return pendingByRequest.has(requestId);
}

function clearPending(entry: PendingHistory): void {
  pendingByChat.delete(entry.chatId);
  pendingByRequest.delete(entry.requestId);
}

function cancelPendingForChat(chatId: string): void {
  const entry = pendingByChat.get(chatId);
  if (!entry) return;
  clearPending(entry);
  entry.reject(new Error("The chat history request was cancelled."));
}

/**
 * Fetch a chat's history, reusing an in-flight request when one exists. The
 * returned promise settles on success (the result is already cached) or when
 * the request fails; callers that only need the side effect can ignore it.
 */
export function loadChatHistory(chatId: string): Promise<ChatMessage[]> {
  const inFlight = pendingByChat.get(chatId);
  if (inFlight) return inFlight.promise;

  const requestId = `history:${crypto.randomUUID()}`;
  let resolve: (messages: ChatMessage[]) => void = () => undefined;
  let reject: (error: Error) => void = () => undefined;
  const promise = new Promise<ChatMessage[]>((resolveFn, rejectFn) => {
    resolve = resolveFn;
    reject = rejectFn;
  });
  // Callers always attach a catch; this keeps an abandoned request from
  // surfacing as an unhandled rejection.
  void promise.catch(() => undefined);

  const entry: PendingHistory = { chatId, requestId, promise, resolve, reject };
  pendingByChat.set(chatId, entry);
  pendingByRequest.set(requestId, entry);

  void invoke("send_to_sidecar", {
    message: JSON.stringify({
      action: "get_history",
      id: requestId,
      chat_id: chatId,
    }),
  }).catch((error: unknown) => {
    failChatHistoryRequest(
      requestId,
      error instanceof Error ? error : new Error(String(error)),
    );
  });

  return promise;
}

/** Settle a shared history request; returns false for unrelated payloads. */
export function resolveChatHistoryRequest(
  requestId: string,
  messages: ChatMessage[],
  transform?: (
    chatId: string,
    messages: ChatMessage[],
  ) => ChatMessage[],
): boolean {
  const entry = pendingByRequest.get(requestId);
  if (!entry) return false;
  clearPending(entry);
  const restored = transform
    ? transform(entry.chatId, messages)
    : messages;
  storeCachedChatHistory(entry.chatId, restored);
  entry.resolve(restored);
  emitChatHistoryEvent({
    status: "loaded",
    chatId: entry.chatId,
    messages: restored,
  });
  return true;
}

export function failChatHistoryRequest(
  requestId: string,
  error: Error,
): boolean {
  const entry = pendingByRequest.get(requestId);
  if (!entry) return false;
  clearPending(entry);
  entry.reject(error);
  emitChatHistoryEvent({ status: "failed", chatId: entry.chatId });
  return true;
}

/** Drop one chat so the next visit fetches a fresh branch list. */
export function invalidateCachedChatHistory(chatId: string): void {
  cancelPendingForChat(chatId);
  histories.delete(chatId);
}

export function clearCachedChatHistory(): void {
  for (const entry of [...pendingByChat.values()]) {
    clearPending(entry);
    entry.reject(new Error("The chat history cache was cleared."));
  }
  histories.clear();
}

/**
 * Drop entries whose chat no longer exists in the sidebar list. Called after
 * every authoritative `chats` payload so deleted chats cannot linger.
 */
export function pruneCachedChatHistory(
  validChatIds: ReadonlySet<string>,
): void {
  for (const chatId of [...histories.keys()]) {
    if (!validChatIds.has(chatId)) histories.delete(chatId);
  }
  for (const chatId of [...pendingByChat.keys()]) {
    if (!validChatIds.has(chatId)) cancelPendingForChat(chatId);
  }
}

/** Stable singleton passed to the streaming helpers instead of a React ref. */
export const chatHistoryCache: ChatHistoryStore = {
  get: getCachedChatHistory,
  set: setCachedChatHistory,
  has: hasCachedChatHistory,
  delete: invalidateCachedChatHistory,
  clear: clearCachedChatHistory,
};
