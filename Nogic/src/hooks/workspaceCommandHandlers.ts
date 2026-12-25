import { latestMessageId, type ChatMessage } from "@/WorkspaceContent.tsx";
import i18n from "@/i18n.ts";
import type { SkillTag } from "@/components/Composer.tsx";
import type { WorkspaceHandlerContext } from "@/hooks/workspaceHandlerTypes.ts";
import {
  EMPTY_LAW_LIBRARY_MESSAGE,
  fetchLawStatus,
  isLawQuestion,
} from "@/lawLibrary.ts";

export function parsePlantCommand(content: string): string | null {
  const match = /^\/plant(?:\s+([\s\S]*))?$/.exec(content);
  if (!match) return null;
  let name = (match[1] ?? "").trim();
  if (name.length >= 2) {
    const first = name.charAt(0);
    const last = name.charAt(name.length - 1);
    if ((first === '"' && last === '"') || (first === "'" && last === "'")) {
      name = name.slice(1, -1).trim();
    }
  }
  return name;
}

export function appendLocalCommandTurn(
  context: WorkspaceHandlerContext,
  content: string,
  assistantMessage: Omit<ChatMessage, "role" | "parent_id">,
  optimisticUserMessage?: ChatMessage,
) {
  const userMessageId = optimisticUserMessage?.id ?? crypto.randomUUID();
  const assistantMessageId = assistantMessage.id ?? crypto.randomUUID();
  const userMessage =
    optimisticUserMessage ??
    ({
      role: "user",
      content,
      id: userMessageId,
      parent_id: latestMessageId(context.messages.activeMessages),
      isEditable: false,
    } satisfies ChatMessage);
  const responseMessage: ChatMessage = {
    ...assistantMessage,
    role: "assistant",
    id: assistantMessageId,
    parent_id: userMessageId,
  };

  if (!optimisticUserMessage) {
    context.messages.setMessages((current) => [...current, userMessage]);
  }
  context.messages.setMessages((current) => [...current, responseMessage]);
  context.messages.setActiveLeafId(assistantMessageId);
}

export async function handleLocalWorkspaceCommand(
  context: WorkspaceHandlerContext,
  content: string,
  attachments: WorkspaceHandlerContext["composer"]["attachments"],
  skill: SkillTag | null,
  optimisticUserMessage: ChatMessage,
): Promise<boolean> {
  if (
    !content.startsWith("/") &&
    attachments.length === 0 &&
    skill === null &&
    isLawQuestion(content)
  ) {
    const status = await fetchLawStatus();
    if (status?.article_count === 0) {
      context.messages.setIsStreaming(false);
      const assistantId = crypto.randomUUID();
      context.messages.setMessages((current) => [
        ...current,
        {
          role: "assistant",
          content: EMPTY_LAW_LIBRARY_MESSAGE,
          id: assistantId,
          parent_id: optimisticUserMessage.id ?? null,
        },
      ]);
      context.messages.setActiveLeafId(assistantId);
      return true;
    }
  }

  if (content === "/add-law" || content === "/add-plant") {
    context.messages.setIsStreaming(false);
    appendLocalCommandTurn(context, content, {
      content: "",
      type: content === "/add-law" ? "law_upload" : "plant_upload",
    }, optimisticUserMessage);
    return true;
  }

  if (content === "/help") {
    context.messages.setIsStreaming(false);
    appendLocalCommandTurn(
      context,
      content,
      {
        content: i18n.t("workspace.commandHelp"),
      },
      optimisticUserMessage,
    );
    context.composer.setInput("");
    return true;
  }
  return false;
}
