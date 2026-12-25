import { useCallback } from "react";
import type { ChatItem } from "@/components/Sidebar.tsx";
import type { SkillTag } from "@/components/Composer.tsx";
import type { useWorkspaceChats } from "@/hooks/useWorkspaceChats.ts";
import type { useWorkspaceComposer } from "@/hooks/useWorkspaceComposer.ts";
import type { useWorkspaceMessages } from "@/hooks/useWorkspaceMessages.ts";
import type { useWorkspaceHandlers } from "@/hooks/useWorkspaceHandlers.ts";
import type { MemoTemplateType } from "@/memoTemplates.ts";
import { useMemoryDeleted } from "@/useMemoryDeleted.ts";

interface WorkspaceActionsInput {
  chats: ReturnType<typeof useWorkspaceChats>;
  composer: ReturnType<typeof useWorkspaceComposer>;
  messages: ReturnType<typeof useWorkspaceMessages>;
  handleSend: ReturnType<typeof useWorkspaceHandlers>["handleSend"];
  retryFailedMessage: ReturnType<
    typeof useWorkspaceHandlers
  >["handleRetryFailedMessage"];
  retryRequest: ReturnType<typeof useWorkspaceHandlers>["retryRequest"];
}

/**
 * Chat/project lifecycle callbacks shared by the workspace shell.
 * They clear streaming state and reset the visible conversation exactly as
 * the inline handlers did before the split.
 */
export function useWorkspaceActions({
  chats,
  composer,
  messages,
  handleSend,
  retryFailedMessage,
  retryRequest,
}: WorkspaceActionsInput) {
  const handleMemoryDeleted = useCallback(() => {
    messages.resetWorkspaceMessages();
    chats.memoryDeleted();
    composer.clearDraft();
  }, [
    chats.memoryDeleted,
    composer.clearDraft,
    messages.resetWorkspaceMessages,
  ]);
  useMemoryDeleted(handleMemoryDeleted);

  const handleSelectChat = useCallback(
    (chat: ChatItem) => messages.selectChatMessages(chat),
    [messages.selectChatMessages],
  );

  const handleChatDeleted = useCallback(
    (chatId: string) => {
      messages.deleteChatMessages(chatId);
      chats.chatDeleted(chatId);
    },
    [chats.chatDeleted, messages.deleteChatMessages],
  );

  const handleProjectDeleted = useCallback(() => {
    messages.resetWorkspaceMessages();
    chats.projectDeleted();
  }, [chats.projectDeleted, messages.resetWorkspaceMessages]);

  const handleCreateChat = useCallback(
    (projectId: string | null) => {
      messages.setErrorPayload(null);
      messages.contextStartIndex.current = 0;
      chats.activeChatId.current = null;
      messages.activeRequestId.current = null;
      messages.plantLookupRequestId.current = null;
      chats.createChat(projectId);
      messages.setMessages([]);
      messages.setActiveLeafId(null);
      messages.setIsStreaming(false);
    },
    [
      chats.createChat,
      chats.activeChatId,
      messages.activeRequestId,
      messages.contextStartIndex,
      messages.plantLookupRequestId,
      messages.setActiveLeafId,
      messages.setErrorPayload,
      messages.setIsStreaming,
      messages.setMessages,
    ],
  );

  const handleProjectCreated = useCallback(
    (projectId: string) => {
      chats.projectCreated(projectId);
      messages.contextStartIndex.current = 0;
      messages.setMessages([]);
      messages.setActiveLeafId(null);
    },
    [
      chats.projectCreated,
      messages.contextStartIndex,
      messages.setActiveLeafId,
      messages.setMessages,
    ],
  );

  const handleRetryError = useCallback(() => {
    const previous = retryRequest.current;
    if (previous) {
      void handleSend(
        previous.modes,
        previous.attachments,
        previous.skill,
        previous.content,
      );
    }
  }, [handleSend, retryRequest]);

  const handleRetryMessage = useCallback(
    (
      prompt: string,
      skill: SkillTag | null,
      templateType?: MemoTemplateType | null,
      failedMessageId?: string,
    ) => {
      if (failedMessageId && skill) {
        return retryFailedMessage(
          failedMessageId,
          prompt,
          skill,
          templateType,
        );
      }
      return handleSend(composer.activeModes, [], skill, prompt);
    },
    [composer.activeModes, handleSend, retryFailedMessage],
  );

  const onCreateProjectShortcut = useCallback(() => {
    document.getElementById("new-project-button")?.click();
  }, []);

  return {
    handleSelectChat,
    handleChatDeleted,
    handleProjectDeleted,
    handleCreateChat,
    handleProjectCreated,
    handleRetryError,
    handleRetryMessage,
    onCreateProjectShortcut,
  };
}
