import { invoke } from "@tauri-apps/api/core";
import { listenSidecar as listen } from "@/sidecarEvents.ts";
import { isChatItem } from "@/sidebarData.ts";
import type { WorkspaceHandlerContext } from "@/hooks/workspaceHandlerTypes.ts";

export async function ensureWorkspaceChat(
  context: WorkspaceHandlerContext,
): Promise<string> {
  const currentChatId = context.chats.activeChatId.current;
  if (currentChatId) return currentChatId;

  const requestId = `create_chat:${crypto.randomUUID()}`;
  let resolveCreate: (chat: NonNullable<typeof context.chats.activeChat>) => void =
    () => undefined;
  let rejectCreate: (error: Error) => void = () => undefined;
  const responsePromise = new Promise<NonNullable<typeof context.chats.activeChat>>(
    (resolve, reject) => {
      resolveCreate = resolve;
      rejectCreate = reject;
    },
  );
  const stopListening = await listen<string>("python-message", (event) => {
    let payload: unknown;
    try {
      payload = JSON.parse(event.payload);
    } catch (error) {
      console.error("Received invalid JSON while creating a chat.", error);
      return;
    }
    if (!payload || typeof payload !== "object") return;
    const message = payload as {
      type?: unknown;
      id?: unknown;
      data?: unknown;
      error?: unknown;
    };
    if (message.id !== requestId) return;
    if (message.type === "response" && isChatItem(message.data)) {
      resolveCreate(message.data);
    } else {
      rejectCreate(
        new Error(
          typeof message.error === "string"
            ? message.error
            : "Unable to create chat.",
        ),
      );
    }
  });
  try {
    await invoke("send_to_sidecar", {
      message: JSON.stringify({
        action: "create_chat",
        id: requestId,
        project_id: context.chats.activeProjectId,
      }),
    });
    const newChat = await responsePromise;
    context.composer.persistedNewChatId.current = newChat.id;
    context.messages.cacheNewChatMessages(newChat.id);
    context.chats.activeChatId.current = newChat.id;
    context.chats.setActiveChat(newChat);
    return newChat.id;
  } finally {
    stopListening();
  }
}
