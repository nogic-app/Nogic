import { invoke } from "@tauri-apps/api/core";
import type { Dispatch, MutableRefObject, SetStateAction } from "react";
import type {
  ChatItem,
  MessageSearchResult,
  ProjectItem,
} from "../sidebarData.ts";
import type { RenameTarget } from "./sidebarTypes.ts";

interface SidebarHandlerOptions {
  chats: ChatItem[];
  renameTarget: RenameTarget | null;
  pendingSearchChat: MutableRefObject<{ chatId: string; requestId: string } | null>;
  projectToastTimeout: MutableRefObject<number | null>;
  setProjectToast: Dispatch<SetStateAction<string | null>>;
  setIsCreateProjectOpen: Dispatch<SetStateAction<boolean>>;
  setAreChatsExpanded: Dispatch<SetStateAction<boolean>>;
  setAreProjectsExpanded: Dispatch<SetStateAction<boolean>>;
  setOpenMenuChatId: Dispatch<SetStateAction<string | null>>;
  setOpenShareChatId: Dispatch<SetStateAction<string | null>>;
  setOpenMenuProjectId: Dispatch<SetStateAction<string | null>>;
  setRenameTarget: Dispatch<SetStateAction<RenameTarget | null>>;
  onSelectChat: (chat: ChatItem) => void;
}

export function createSidebarHandlers(options: SidebarHandlerOptions) {
  return {
    openCreateProject: () => {
      if (!options.chats.some((chat) => chat.project_id === null)) {
        options.setProjectToast(
          "You need to create a chat before creating a project.",
        );
        if (options.projectToastTimeout.current !== null) {
          window.clearTimeout(options.projectToastTimeout.current);
        }
        options.projectToastTimeout.current = window.setTimeout(() => {
          options.setProjectToast(null);
          options.projectToastTimeout.current = null;
        }, 3200);
        return;
      }
      options.setIsCreateProjectOpen(true);
    },
    selectMessageSearchResult: (result: MessageSearchResult) => {
      const chat = options.chats.find((item) => item.id === result.chat_id);
      if (chat) {
        options.onSelectChat(chat);
        return;
      }
      const requestId = `refresh_chats:${crypto.randomUUID()}`;
      options.pendingSearchChat.current = { chatId: result.chat_id, requestId };
      void invoke("send_to_sidecar", {
        message: JSON.stringify({ action: "get_chats", id: requestId }),
      }).catch((error: unknown) => {
        if (options.pendingSearchChat.current?.requestId !== requestId) return;
        options.pendingSearchChat.current = null;
        console.error(
          "Failed to load chat details for a message search result.",
          error,
        );
      });
    },
    closeChatMenu: () => {
      options.setOpenMenuChatId(null);
      options.setOpenShareChatId(null);
    },
    toggleChatMenu: (chatId: string) => {
      options.setOpenMenuChatId((current) =>
        current === chatId ? null : chatId,
      );
      options.setOpenShareChatId(null);
    },
    openShareMenu: (chatId: string) => options.setOpenShareChatId(chatId),
    closeShareMenu: (chatId: string) =>
      options.setOpenShareChatId((current) =>
        current === chatId ? null : current,
      ),
    closeProjectMenu: () => options.setOpenMenuProjectId(null),
    toggleProjectMenu: (projectId: string) =>
      options.setOpenMenuProjectId((current) =>
        current === projectId ? null : projectId,
      ),
    toggleChats: () =>
      options.setAreChatsExpanded((expanded) => !expanded),
    toggleProjects: () =>
      options.setAreProjectsExpanded((expanded) => !expanded),
    closeCreateProject: () => options.setIsCreateProjectOpen(false),
    closeRename: () => options.setRenameTarget(null),
    renameChat: (chat: ChatItem) =>
      options.setRenameTarget({
        kind: "chat",
        id: chat.id,
        name: chat.title,
      }),
    renameProject: (project: ProjectItem) =>
      options.setRenameTarget({
        kind: "project",
        id: project.id,
        name: project.name,
      }),
  };
}
