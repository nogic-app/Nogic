import { invoke } from "@tauri-apps/api/core";
import { mergeStreamMessage } from "@/chatStreamCache.ts";
import { invalidateCachedChatHistory } from "@/chatHistoryCache.ts";
import { normalizeErrorPayload } from "@/types/errors.ts";
import { resolveActiveModel } from "@/activeModel.ts";
import type { ChatMessage } from "@/WorkspaceContent.tsx";
import type { WorkspaceHandlerContext } from "@/hooks/workspaceHandlerTypes.ts";
import i18n from "@/i18n.ts";

export async function editWorkspaceMessage(
  context: WorkspaceHandlerContext,
  messageId: string,
  newContent: string,
): Promise<void> {
  const chatId = context.chats.activeChatId.current;
  const model = await resolveActiveModel(context.settings.activeModel);
  if (!chatId || !model) throw new Error("Select a model before editing a message.");
  const previousMessages = context.messages.messages;
  const sourceMessage = context.messages.activeMessages.find(
    (message) => message.id === messageId,
  );
  if (!sourceMessage) throw new Error("The message is no longer available.");
  const requestId = `chat:${crypto.randomUUID()}`;
  const optimisticUserId = crypto.randomUUID();
  const optimisticUser: ChatMessage = {
    role: "user",
    content: newContent,
    id: optimisticUserId,
    parent_id: sourceMessage.parent_id ?? null,
  };
  const optimisticAssistant: ChatMessage = {
    role: "assistant",
    content: "",
    id: requestId,
    parent_id: optimisticUserId,
    isStreaming: true,
    thinking: "",
  };
  context.messages.activeStreamsRef.current[chatId] = {
    message: optimisticAssistant,
    requestId,
  };
  // The edit replaces the visible branch, so the cached copy must not survive
  // as authoritative data. The optimistic turn below rebuilds it immediately.
  invalidateCachedChatHistory(chatId);
  context.messages.chatCache.set(chatId, [
    ...context.messages.messages,
    optimisticUser,
    optimisticAssistant,
  ]);
  const previousLeafId = context.messages.activeLeafId;
  context.messages.mutationRollback.current = () => {
    context.messages.setMessages(previousMessages);
    context.messages.setActiveLeafId(previousLeafId);
    context.messages.setIsStreaming(false);
  };
  context.messages.setMessages((current) => [
    ...current,
    optimisticUser,
    optimisticAssistant,
  ]);
  context.messages.setActiveLeafId(requestId);
  context.messages.setIsStreaming(true);
  context.composer.setActiveModes(context.composer.activeModes);
  context.messages.activeRequestId.current = requestId;

  try {
    await invoke("send_to_sidecar", {
      message: JSON.stringify({
        action: "edit_message_and_regenerate",
        id: requestId,
        chat_id: chatId,
        message_id: messageId,
        new_content: newContent,
        model,
        modes: context.composer.activeModes,
        hardware: context.hardwareInfo,
        temperature: context.settings.temperature,
        num_ctx: context.settings.contextWindow,
        keep_alive: context.settings.modelKeepAlive,
        persona: context.settings.persona,
      }),
    });
  } catch (error) {
    const stream = context.messages.activeStreamsRef.current[chatId];
    if (stream?.requestId === requestId) {
      stream.message = {
        ...stream.message,
        content: i18n.t("errors.sendMessage", {
          error: normalizeErrorPayload(error).message,
        }),
        isStreaming: false,
      };
      context.messages.chatCache.set(
        chatId,
        mergeStreamMessage(
          context.messages.chatCache.get(chatId) ?? [],
          requestId,
          stream.message,
        ),
      );
      delete context.messages.activeStreamsRef.current[chatId];
    }
    if (context.chats.activeChatId.current === chatId) {
      context.messages.mutationRollback.current?.();
      context.messages.mutationRollback.current = null;
    }
    if (context.messages.activeRequestId.current === requestId) {
      context.messages.activeRequestId.current = null;
    }
    if (context.chats.activeChatId.current === chatId) {
      context.messages.setErrorPayload(normalizeErrorPayload(error));
    }
  }
}

export async function regenerateWorkspaceMessage(
  context: WorkspaceHandlerContext,
  messageId: string,
): Promise<void> {
  const chatId = context.chats.activeChatId.current;
  const model = await resolveActiveModel(context.settings.activeModel);
  if (!chatId || !model) {
    throw new Error("Select a model before regenerating a message.");
  }

  const previousMessages = context.messages.messages;
  const assistantMessage = context.messages.activeMessages.find(
    (message) => message.persistedId === messageId,
  );
  if (!assistantMessage) throw new Error("The message is no longer available.");
  if (
    assistantMessage.role !== "assistant" ||
    assistantMessage.isStreaming ||
    assistantMessage.persistedId !== messageId
  ) {
    throw new Error("Only a completed assistant message can be regenerated.");
  }
  const requestId = `chat:${crypto.randomUUID()}`;
  context.messages.pendingRegeneration.current = {
    requestId,
    parentId: assistantMessage.parent_id ?? null,
  };
  const previousLeafId = context.messages.activeLeafId;
  context.messages.mutationRollback.current = () => {
    context.messages.setMessages(previousMessages);
    context.messages.setActiveLeafId(previousLeafId);
    context.messages.setIsStreaming(false);
  };
  const streamingMessage: ChatMessage = {
    role: "assistant",
    content: "",
    id: requestId,
    parent_id: assistantMessage.parent_id ?? null,
    isStreaming: true,
    thinking: "",
    step: "Regenerating...",
  };
  context.messages.activeStreamsRef.current[chatId] = {
    message: streamingMessage,
    requestId,
  };
  // A regenerated turn creates a new branch; the next load must not reuse the
  // previous branch from memory.
  invalidateCachedChatHistory(chatId);
  context.messages.chatCache.set(chatId, [
    ...context.messages.messages,
    streamingMessage,
  ]);
  context.messages.setMessages((current) => [...current, streamingMessage]);
  context.messages.setActiveLeafId(requestId);
  context.messages.setIsStreaming(true);
  context.composer.setActiveModes(context.composer.activeModes);
  context.messages.activeRequestId.current = requestId;

  try {
    await invoke("send_to_sidecar", {
      message: JSON.stringify({
        action: "regenerate_message",
        id: requestId,
        chat_id: chatId,
        message_id: messageId,
        model,
        modes: context.composer.activeModes,
        hardware: context.hardwareInfo,
        temperature: context.settings.temperature,
        num_ctx: context.settings.contextWindow,
        keep_alive: context.settings.modelKeepAlive,
        persona: context.settings.persona,
      }),
    });
  } catch (error) {
    context.messages.pendingRegeneration.current = null;
    const stream = context.messages.activeStreamsRef.current[chatId];
    if (stream?.requestId === requestId) {
      stream.message = {
        ...stream.message,
        content: i18n.t("errors.sendMessage", {
          error: normalizeErrorPayload(error).message,
        }),
        isStreaming: false,
      };
      context.messages.chatCache.set(
        chatId,
        mergeStreamMessage(
          context.messages.chatCache.get(chatId) ?? [],
          requestId,
          stream.message,
        ),
      );
      delete context.messages.activeStreamsRef.current[chatId];
    }
    if (context.chats.activeChatId.current === chatId) {
      context.messages.mutationRollback.current?.();
      context.messages.mutationRollback.current = null;
    }
    if (context.messages.activeRequestId.current === requestId) {
      context.messages.activeRequestId.current = null;
    }
    if (context.chats.activeChatId.current === chatId) {
      context.messages.setErrorPayload(normalizeErrorPayload(error));
    }
  }
}
