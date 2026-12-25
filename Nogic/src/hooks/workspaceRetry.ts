import { invoke } from "@tauri-apps/api/core";
import { invalidateCachedChatHistory } from "@/chatHistoryCache.ts";
import { resolveActiveModel } from "@/activeModel.ts";
import type { ChatMessage } from "@/WorkspaceContent.tsx";
import type { SkillTag } from "@/components/Composer.tsx";
import type { MemoTemplateType } from "@/memoTemplates.ts";
import type { WorkspaceHandlerContext } from "@/hooks/workspaceHandlerTypes.ts";
import { normalizeErrorPayload } from "@/types/errors.ts";

export async function retryFailedWorkspaceMessage(
  context: WorkspaceHandlerContext,
  failedMessageId: string,
  prompt: string,
  skill: SkillTag,
  templateType?: MemoTemplateType | null,
): Promise<void> {
  const chatId = context.chats.activeChatId.current;
  if (!chatId) throw new Error("Start a chat before retrying this file.");
  if (
    context.messages.pendingRegeneration.current ||
    context.messages.activeStreamsRef.current[chatId]
  ) {
    return;
  }
  const failedMessage = context.messages.activeMessages.find(
    (message) => message.persistedId === failedMessageId,
  );
  const userMessage = failedMessage
    ? context.messages.activeMessages.find(
        (message) =>
          message.role === "user" &&
          message.id === failedMessage.parent_id,
      )
    : undefined;
  if (
    !failedMessage ||
    failedMessage.role !== "assistant" ||
    failedMessage.isStreaming ||
    !userMessage ||
    userMessage.content !== prompt ||
    userMessage.skill !== skill
  ) {
    throw new Error("The failed generated-file message is no longer available.");
  }

  const requestId = `chat:${crypto.randomUUID()}`;
  const parentId = userMessage.id ?? null;
  const previousMessages = context.messages.messages;
  const previousLeafId = context.messages.activeLeafId;
  const streamingMessage: ChatMessage = {
    role: "assistant",
    content: "",
    id: requestId,
    parent_id: parentId,
    isStreaming: true,
    isFailedMessageRetry: true,
    thinking: "",
    pipelineStatus: { worker: "Supervisor", action: "Retrying..." },
  };
  context.messages.pendingRegeneration.current = { requestId, parentId };
  context.messages.activeStreamsRef.current[chatId] = {
    message: streamingMessage,
    requestId,
  };
  context.messages.mutationRollback.current = () => {
    context.messages.setMessages(previousMessages);
    context.messages.setActiveLeafId(previousLeafId);
    context.messages.setIsStreaming(false);
  };
  invalidateCachedChatHistory(chatId);
  context.messages.chatCache.set(chatId, [...previousMessages, streamingMessage]);
  context.messages.setMessages((current) => [...current, streamingMessage]);
  context.messages.setActiveLeafId(requestId);
  context.messages.setIsStreaming(true);
  context.messages.activeRequestId.current = requestId;

  try {
    const model = await resolveActiveModel(context.settings.activeModel);
    if (!model) throw new Error("Select a model before retrying this file.");
    await invoke("send_to_sidecar", {
      message: JSON.stringify({
        action: "retry_failed_message",
        id: requestId,
        chat_id: chatId,
        failed_message_id: failedMessageId,
        query: prompt,
        skill,
        template_type: templateType ?? undefined,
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
    delete context.messages.activeStreamsRef.current[chatId];
    context.messages.chatCache.set(chatId, previousMessages);
    if (context.messages.activeRequestId.current === requestId) {
      context.messages.activeRequestId.current = null;
    }
    if (context.chats.activeChatId.current === chatId) {
      context.messages.mutationRollback.current?.();
      context.messages.mutationRollback.current = null;
      context.messages.setErrorPayload(normalizeErrorPayload(error));
      context.messages.setStatusToast("generatedFile.retryFailedToast");
    }
    throw error;
  }
}
