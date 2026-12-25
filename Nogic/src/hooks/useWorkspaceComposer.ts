import { useCallback, useEffect, useRef, useState } from "react";
import type { FileAttachment } from "@/components/FilePill.tsx";
import { DEFAULT_CHAT_MODES, type ChatModes } from "@/chatModes.ts";
import { NEW_CHAT_DRAFT_ID } from "@/hooks/useWorkspaceChats.ts";

export function useWorkspaceComposer(activeChatId: string | null) {
  const [input, setInput] = useState("");
  const [attachments, setAttachments] = useState<FileAttachment[]>([]);
  const [editingMessageId, setEditingMessageId] = useState<string | null>(null);
  const [activeModes, setActiveModes] = useState<ChatModes>(DEFAULT_CHAT_MODES);
  const draftsRef = useRef<
    Record<string, { text: string; attachments: FileAttachment[] }>
  >({});
  const previousDraftChatId = useRef(NEW_CHAT_DRAFT_ID);
  const persistedNewChatId = useRef<string | null>(null);

  useEffect(() => {
    const previousChatId = previousDraftChatId.current;
    const draftChatId = activeChatId ?? NEW_CHAT_DRAFT_ID;
    draftsRef.current[previousChatId] = { text: input, attachments };
    if (
      previousChatId === NEW_CHAT_DRAFT_ID &&
      persistedNewChatId.current === draftChatId
    ) {
      draftsRef.current[draftChatId] = draftsRef.current[NEW_CHAT_DRAFT_ID];
      delete draftsRef.current[NEW_CHAT_DRAFT_ID];
      persistedNewChatId.current = null;
    }
    previousDraftChatId.current = draftChatId;
    const draft = draftsRef.current[draftChatId];
    setInput(draft?.text ?? "");
    setAttachments(draft?.attachments ?? []);
  }, [activeChatId]);

  const clearDraft = useCallback(() => {
    setInput("");
    setAttachments([]);
  }, []);

  return {
    input,
    setInput,
    attachments,
    setAttachments,
    editingMessageId,
    setEditingMessageId,
    activeModes,
    setActiveModes,
    draftsRef,
    persistedNewChatId,
    clearDraft,
  };
}
