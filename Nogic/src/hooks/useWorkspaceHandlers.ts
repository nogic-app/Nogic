import { useCallback, useRef } from "react";
import { DEFAULT_CHAT_MODES, type ChatModes } from "@/chatModes.ts";
import type { FileAttachment } from "@/components/FilePill.tsx";
import type { SkillTag } from "@/components/Composer.tsx";
import { requestSidecar } from "@/sidecarRequest.ts";
import type { WorkspaceHandlerContext } from "@/hooks/workspaceHandlerTypes.ts";
import type { MemoTemplateType } from "@/memoTemplates.ts";
import {
  editWorkspaceMessage,
  regenerateWorkspaceMessage,
} from "@/hooks/workspaceMessageMutations.ts";
import { retryFailedWorkspaceMessage } from "@/hooks/workspaceRetry.ts";
import { sendWorkspaceMessage } from "@/hooks/workspaceSend.ts";

type WorkspaceHandlerInputs = Omit<WorkspaceHandlerContext, "retryRequest">;

export function useWorkspaceHandlers(inputs: WorkspaceHandlerInputs) {
  const retryRequest = useRef<WorkspaceHandlerContext["retryRequest"]["current"]>(
    null,
  );
  const contextRef = useRef<WorkspaceHandlerContext>({
    ...inputs,
    retryRequest,
  });
  contextRef.current = { ...inputs, retryRequest };

  const handleSend = useCallback(
    (
      modes: ChatModes = DEFAULT_CHAT_MODES,
      attachments: FileAttachment[] = [],
      skill: SkillTag | null = null,
      retryContent?: string,
    ) =>
      sendWorkspaceMessage(
        contextRef.current,
        modes,
        attachments,
        skill,
        retryContent,
      ),
    [],
  );

  const handleEditMessage = useCallback(
    (messageId: string, newContent: string) =>
      editWorkspaceMessage(contextRef.current, messageId, newContent),
    [],
  );

  const handleRegenerateMessage = useCallback(
    (messageId: string) =>
      regenerateWorkspaceMessage(contextRef.current, messageId),
    [],
  );

  const handleRetryFailedMessage = useCallback(
    (
      messageId: string,
      prompt: string,
      skill: SkillTag,
      templateType?: MemoTemplateType | null,
    ) =>
      retryFailedWorkspaceMessage(
        contextRef.current,
        messageId,
        prompt,
        skill,
        templateType,
      ),
    [],
  );

  const handleStop = useCallback(() => {
    const { chats, messages } = contextRef.current;
    const chatId = chats.activeChatId.current;
    if (chatId) delete messages.activeStreamsRef.current[chatId];
    messages.activeRequestId.current = null;
    messages.setIsStreaming(false);
    messages.setMessages((current) => {
      const last = current.at(-1);
      if (!last || last.role !== "assistant") return current;
      if (last.content.length === 0) return current.slice(0, -1);
      return [...current.slice(0, -1), { ...last, isStreaming: false }];
    });
  }, []);

  const handleClearContext = useCallback(async () => {
    const { chats, messages } = contextRef.current;
    const chatId = chats.activeChatId.current;
    if (!chatId) throw new Error("Start a chat before clearing its context.");
    await requestSidecar<boolean>(
      "clear_context",
      { chat_id: chatId },
      (value): value is boolean => value === true,
    );
    messages.contextStartIndex.current = messages.activeMessages.length;
  }, []);

  const handleSelectBranch = useCallback((leafId: string) => {
    const { messages } = contextRef.current;
    messages.contextStartIndex.current = 0;
    messages.setActiveLeafId(leafId);
  }, []);

  return {
    handleSend,
    handleEditMessage,
    handleRegenerateMessage,
    handleRetryFailedMessage,
    handleStop,
    handleClearContext,
    handleSelectBranch,
    retryRequest,
  };
}
