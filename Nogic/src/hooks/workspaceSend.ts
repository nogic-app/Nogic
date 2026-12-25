import { invoke } from "@tauri-apps/api/core";
import { mergeStreamMessage } from "@/chatStreamCache.ts";
import {
  messageNodeId,
  type ChatMessage,
} from "@/WorkspaceContent.tsx";
import { normalizeErrorPayload } from "@/types/errors.ts";
import { resolveActiveModel } from "@/activeModel.ts";
import type { ChatModes } from "@/chatModes.ts";
import type { FileAttachment } from "@/components/FilePill.tsx";
import type { SkillTag } from "@/components/Composer.tsx";
import type { WorkspaceHandlerContext } from "@/hooks/workspaceHandlerTypes.ts";
import { appendLocalCommandTurn, handleLocalWorkspaceCommand, parsePlantCommand } from "@/hooks/workspaceCommandHandlers.ts";
import { ensureWorkspaceChat } from "@/hooks/workspaceChatCreation.ts";
import i18n from "@/i18n.ts";

export async function sendWorkspaceMessage(
  context: WorkspaceHandlerContext,
  modes: ChatModes,
  attachments: FileAttachment[],
  skill: SkillTag | null,
  retryContent?: string,
): Promise<void> {
  context.composer.setEditingMessageId(null);
  const content = (retryContent ?? context.composer.input).trim();
  if ((!content && attachments.length === 0 && skill === null) || context.messages.isStreaming) {
    return;
  }
  context.messages.setErrorPayload(null);
  context.retryRequest.current = { content, modes, attachments, skill };
  context.messages.setIsStreaming(true);
  const userMessageId = crypto.randomUUID();
  const userMessage: ChatMessage = {
    role: "user",
    content,
    id: userMessageId,
    attachments,
    skill: skill ?? undefined,
  };
  userMessage.parent_id =
    [...context.messages.activeMessages]
      .reverse()
      .map(messageNodeId)
      .find((id): id is string => id !== null) ?? null;
  context.composer.setInput("");
  context.messages.setMessages((current) => [...current, userMessage]);
  context.messages.setActiveLeafId(userMessageId);

  if (
    await handleLocalWorkspaceCommand(
      context,
      content,
      attachments,
      skill,
      userMessage,
    )
  ) {
    return;
  }

  let chatId: string;
  try {
    chatId = await ensureWorkspaceChat(context);
  } catch (error) {
    console.error("Failed to create a chat before sending a message.", error);
    const payload = normalizeErrorPayload(error);
    context.messages.setErrorPayload(payload);
    const assistantId = crypto.randomUUID();
    context.messages.setMessages((current) => [
      ...current,
      {
        role: "assistant",
        content: i18n.t("errors.sendMessage", { error: payload.message }),
        id: assistantId,
        parent_id: userMessageId,
      },
    ]);
    context.messages.setActiveLeafId(assistantId);
    context.messages.setIsStreaming(false);
    return;
  }
  const plantName = parsePlantCommand(content);
  if (plantName !== null) {
    if (!plantName) {
      context.messages.setIsStreaming(false);
      appendLocalCommandTurn(context, content, {
        content: i18n.t("workspace.plantLookupUsage"),
      }, userMessage);
      return;
    }

    const requestId = `plant_lookup:${crypto.randomUUID()}`;
    context.messages.setIsStreaming(false);
    context.messages.plantLookupRequestId.current = requestId;
    appendLocalCommandTurn(
      context,
      content,
      { content: "", id: requestId },
      userMessage,
    );
    try {
      await invoke("send_to_sidecar", {
        message: JSON.stringify({
          action: "search_plants",
          id: requestId,
          query: plantName,
        }),
      });
    } catch (error) {
      if (context.messages.plantLookupRequestId.current !== requestId) return;
      context.messages.plantLookupRequestId.current = null;
      console.error("Failed to look up a plant in the Python sidecar.", error);
      const payload = normalizeErrorPayload(error);
      context.messages.setErrorPayload(payload);
      context.messages.setMessages((current) => {
        const last = current.at(-1);
        if (!last || last.role !== "assistant") return current;
        return [
          ...current.slice(0, -1),
          {
            ...last,
            content: i18n.t("errors.plantLookup", { error: payload.message }),
          },
        ];
      });
    }
    return;
  }

  const model = await resolveActiveModel(context.settings.activeModel);
  if (!model) {
    context.messages.setIsStreaming(false);
    const assistantId = crypto.randomUUID();
    context.messages.setMessages((current) => [
      ...current,
      {
        role: "assistant",
        content: i18n.t("workspace.selectModel"),
        id: assistantId,
        parent_id: userMessageId,
      },
    ]);
    context.messages.setActiveLeafId(assistantId);
    return;
  }
  if (model !== context.settings.activeModel) {
    context.settings.setActiveModel(model);
  }

  const isSlashCommand = /^\/(?:site|help|plant)(?:\s|$)/.test(content);
  const conversation = [
    ...context.messages.activeMessages.slice(
      context.messages.contextStartIndex.current,
    ),
    userMessage,
  ];
  const requestId = `chat:${crypto.randomUUID()}`;
  context.messages.activeRequestId.current = requestId;
  context.composer.setActiveModes(modes);
  const assistantMessage: ChatMessage = {
    role: "assistant",
    content: "",
    id: requestId,
    parent_id: userMessageId,
    isStreaming: true,
    thinking: "",
    step: modes.web && !isSlashCommand ? "searching web" : "thinking",
  };
  context.messages.activeStreamsRef.current[chatId] = {
    message: assistantMessage,
    requestId,
  };
  const cachedMessages =
    context.messages.chatCache.get(chatId) ?? context.messages.messages;
  context.messages.chatCache.set(chatId, [
    ...cachedMessages,
    ...(cachedMessages.some((message) => message.id === userMessageId)
      ? []
      : [userMessage]),
    assistantMessage,
  ]);
  context.messages.setMessages((current) => [...current, assistantMessage]);
  context.messages.setActiveLeafId(requestId);

  try {
    await invoke("send_to_sidecar", {
      message: JSON.stringify({
        action: skill === "pptx" ? "generate_pptx" : "chat",
        id: requestId,
        chat_id: chatId,
        model,
        messages: conversation,
        attachments,
        skill,
        user_message_id: userMessageId,
        modes,
        hardware: context.hardwareInfo,
        temperature: context.settings.temperature,
        num_ctx: context.settings.contextWindow,
        keep_alive: context.settings.modelKeepAlive,
        persona: context.settings.persona,
      }),
    });
  } catch (error) {
    console.error("Failed to send a message to the Python sidecar.", error);
    if (context.messages.activeRequestId.current !== requestId) {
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
        context.messages.setIsStreaming(false);
      }
      return;
    }
    const payload = normalizeErrorPayload(error);
    context.messages.setErrorPayload(payload);
    context.messages.setMessages((current) => {
      const last = current.at(-1);
      if (!last || last.role !== "assistant") return current;
      return [
        ...current.slice(0, -1),
        {
          ...last,
          content: i18n.t("errors.sendMessage", { error: payload.message }),
          isStreaming: false,
        },
      ];
    });
    context.messages.activeRequestId.current = null;
    delete context.messages.activeStreamsRef.current[chatId];
    context.messages.setIsStreaming(false);
  }
}
