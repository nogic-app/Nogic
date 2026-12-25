import { useCallback, useRef, useState } from "react";
import type { ChatItem } from "@/components/Sidebar.tsx";
import { clearCachedSidebarChats } from "@/sidebarChatCache.ts";

export const NEW_CHAT_DRAFT_ID = "__new__";

export function useWorkspaceChats() {
  const [activeChat, setActiveChat] = useState<ChatItem | null>(null);
  const [activeProjectId, setActiveProjectId] = useState<string | null>(null);
  const [sidebarRefreshToken, setSidebarRefreshToken] = useState(0);
  const activeChatId = useRef<string | null>(null);

  const selectChat = useCallback((chat: ChatItem) => {
    activeChatId.current = chat.id;
    setActiveProjectId(chat.project_id);
    setActiveChat(chat);
  }, []);

  const createChat = useCallback((projectId: string | null) => {
    setActiveProjectId((current) => projectId ?? current);
    activeChatId.current = null;
    setActiveChat(null);
  }, []);

  const projectCreated = useCallback((projectId: string) => {
    setActiveProjectId(projectId);
    activeChatId.current = null;
    setActiveChat(null);
  }, []);

  const chatDeleted = useCallback((chatId: string) => {
    if (activeChatId.current !== chatId) return;
    activeChatId.current = null;
    setActiveChat(null);
  }, []);

  const projectDeleted = useCallback(() => {
    activeChatId.current = null;
    setActiveProjectId(null);
    setActiveChat(null);
  }, []);

  const memoryDeleted = useCallback(() => {
    activeChatId.current = null;
    setActiveChat(null);
    clearCachedSidebarChats();
    setSidebarRefreshToken((token) => token + 1);
  }, []);

  return {
    activeChat,
    setActiveChat,
    activeProjectId,
    setActiveProjectId,
    activeChatId,
    sidebarRefreshToken,
    selectChat,
    createChat,
    projectCreated,
    chatDeleted,
    projectDeleted,
    memoryDeleted,
  };
}
