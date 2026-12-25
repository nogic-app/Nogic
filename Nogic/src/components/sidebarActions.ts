import { invoke } from "@tauri-apps/api/core";
import type { MutableRefObject } from "react";
import type { ChatItem, ProjectItem } from "../sidebarData.ts";
import type { ChatExportFormat } from "./sidebarChatExport.ts";
import { exportChat } from "./sidebarChatExport.ts";

interface PendingActions {
  pendingDeleteChatId: MutableRefObject<string | null>;
  pendingDeleteProjectId: MutableRefObject<string | null>;
}

function sendSidecar(action: string, id: string, data: Record<string, unknown> = {}) {
  return invoke("send_to_sidecar", {
    message: JSON.stringify({ action, id, ...data }),
  });
}

export function createSidebarActions({
  pendingDeleteChatId,
  pendingDeleteProjectId,
}: PendingActions) {
  return {
    createProject: async (name: string, chatIds: string[]) => {
      try {
        await sendSidecar("create_project", `create_project:${crypto.randomUUID()}`, {
          name,
          chat_ids: chatIds,
        });
      } catch (error: unknown) {
        console.error("Failed to create a project through the Python sidecar.", error);
        throw error;
      }
    },
    deleteChat: async (chatId: string) => {
      if (pendingDeleteChatId.current !== null) return;
      pendingDeleteChatId.current = chatId;
      try {
        await sendSidecar("delete_chat", "del_1", { chat_id: chatId });
      } catch (error) {
        pendingDeleteChatId.current = null;
        console.error("Failed to delete a chat through the Python sidecar.", error);
      }
    },
    exportChat: (chatId: string, format: ChatExportFormat, title: string) => {
      void exportChat(chatId, format, title);
    },
    pinChat: (chat: ChatItem) =>
      sendSidecar("pin_chat", `pin_chat:${crypto.randomUUID()}`, {
        chat_id: chat.id,
        is_pinned: !chat.is_pinned,
      }).catch((error: unknown) => {
        console.error("Failed to pin chat through the Python sidecar.", error);
      }),
    pinProject: (project: ProjectItem) =>
      sendSidecar("pin_project", `pin_project:${crypto.randomUUID()}`, {
        project_id: project.id,
        is_pinned: !project.is_pinned,
      }).catch((error: unknown) => {
        console.error("Failed to pin project through the Python sidecar.", error);
      }),
    renameChat: (chatId: string, newTitle: string) =>
      sendSidecar("rename_chat", `rename_chat:${crypto.randomUUID()}`, {
        chat_id: chatId,
        new_title: newTitle,
      }).catch((error: unknown) => {
        console.error("Failed to rename chat through the Python sidecar.", error);
      }),
    renameProject: (projectId: string, newName: string) =>
      sendSidecar("rename_project", `rename_project:${crypto.randomUUID()}`, {
        project_id: projectId,
        new_name: newName,
      }).catch((error: unknown) => {
        console.error("Failed to rename project through the Python sidecar.", error);
      }),
    deleteProject: async (project: ProjectItem) => {
      if (pendingDeleteProjectId.current !== null) return;
      pendingDeleteProjectId.current = project.id;
      try {
        await sendSidecar(
          "delete_project",
          `delete_project:${crypto.randomUUID()}`,
          { project_id: project.id },
        );
      } catch (error) {
        pendingDeleteProjectId.current = null;
        console.error("Failed to delete project through the Python sidecar.", error);
      }
    },
  };
}
