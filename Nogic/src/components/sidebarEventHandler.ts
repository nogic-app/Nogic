import { invoke } from "@tauri-apps/api/core";
import type { Dispatch, MutableRefObject, SetStateAction } from "react";
import { handleChatDeletionResponse } from "./sidebarChatDeletion.ts";
import {
  isChatItem,
  isProjectItem,
  isRecord,
  type ChatItem,
  type ProjectItem,
} from "../sidebarData.ts";
import { parseLearningActive } from "@/chatStreamEvents.ts";
import { pruneCachedChatHistory } from "@/chatHistoryCache.ts";

interface SidebarEventState {
  pendingSearchChat: MutableRefObject<{
    chatId: string;
    requestId: string;
  } | null>;
  pendingDeleteChatId: MutableRefObject<string | null>;
  pendingDeleteProjectId: MutableRefObject<string | null>;
  setLearningActive: Dispatch<SetStateAction<boolean>>;
  setChats: Dispatch<SetStateAction<ChatItem[]>>;
  setProjects: Dispatch<SetStateAction<ProjectItem[]>>;
  setProjectsLoaded: Dispatch<SetStateAction<boolean>>;
  onChatDeleted: (chatId: string) => void;
  onProjectDeleted: (projectId: string) => void;
  onProjectCreated: (projectId: string) => void;
  onSelectChat: (chat: ChatItem) => void;
}

function refresh(action: "get_chats" | "get_projects", prefix: string) {
  return invoke("send_to_sidecar", {
    message: JSON.stringify({ action, id: `${prefix}:${crypto.randomUUID()}` }),
  });
}

export function handleSidebarEvent(
  serializedPayload: string,
  state: SidebarEventState,
): void {
  let payload: unknown;
  try {
    payload = JSON.parse(serializedPayload);
  } catch (error) {
    console.error("Received invalid JSON while loading sidebar data.", error);
    return;
  }
  if (!isRecord(payload)) return;

  if (payload.type === "learning_active") {
    console.log("Learning event:", payload);
  }
  const learning = parseLearningActive(payload);
  if (learning !== null) {
    state.setLearningActive(learning);
    return;
  }
  if (payload.type === "chat_id_synced") {
    if (
      typeof payload.old_id !== "string" ||
      typeof payload.new_id !== "string"
    ) {
      console.error("Received an invalid chat ID update from the Python sidecar.", payload);
      return;
    }
    void refresh("get_chats", "refresh_chats").catch((error: unknown) => {
      console.error("Failed to refresh chats after persisting a chat.", error);
    });
    return;
  }
  if (
    handleChatDeletionResponse(
      payload,
      state.pendingDeleteChatId,
      state.onChatDeleted,
    )
  ) {
    return;
  }

  if (
    payload.type === "response" &&
    typeof payload.id === "string" &&
    payload.id.startsWith("delete_project:")
  ) {
    if (
      !isRecord(payload.data) ||
      payload.data.success !== true ||
      typeof payload.data.project_id !== "string"
    ) {
      console.error("Received an invalid project deletion response.", payload);
      state.pendingDeleteProjectId.current = null;
      return;
    }
    const projectId = payload.data.project_id;
    if (projectId !== state.pendingDeleteProjectId.current) {
      console.error(
        "Received a project deletion response for an unexpected project.",
        payload,
      );
      state.pendingDeleteProjectId.current = null;
      return;
    }
    state.pendingDeleteProjectId.current = null;
    state.onProjectDeleted(projectId);
    void refresh("get_projects", "refresh_projects");
    void refresh("get_chats", "refresh_chats");
    return;
  }
  if (
    payload.type === "response" &&
    typeof payload.id === "string" &&
    payload.id.startsWith("create_project:")
  ) {
    if (!isProjectItem(payload.data)) {
      console.error(
        "Received invalid project data from the project creation response.",
        payload,
      );
      return;
    }
    state.onProjectCreated(payload.data.id);
    void refresh("get_projects", "refresh_projects").catch((error: unknown) => {
      console.error("Failed to refresh projects after creating a project.", error);
    });
    return;
  }
  if (
    payload.type === "response" &&
    typeof payload.id === "string" &&
    (payload.id.startsWith("pin_chat:") || payload.id.startsWith("pin_project:"))
  ) {
    const isChat = payload.id.startsWith("pin_chat:");
    void refresh(
      isChat ? "get_chats" : "get_projects",
      isChat ? "refresh_chats" : "refresh_projects",
    );
    return;
  }
  if (
    payload.type === "response" &&
    typeof payload.id === "string" &&
    (payload.id.startsWith("rename_chat:") ||
      payload.id.startsWith("rename_project:"))
  ) {
    const isChat = payload.id.startsWith("rename_chat:");
    void refresh(
      isChat ? "get_chats" : "get_projects",
      isChat ? "refresh_chats" : "refresh_projects",
    ).catch((error: unknown) => {
      console.error("Failed to refresh the sidebar after renaming.", error);
    });
    return;
  }
  if (payload.type === "chat_title_updated") {
    if (
      typeof payload.chat_id !== "string" ||
      typeof payload.new_title !== "string"
    ) {
      console.error("Received an invalid chat title update from the Python sidecar.", payload);
      return;
    }
    const chatId = payload.chat_id;
    const title = payload.new_title;
    state.setChats((chats) =>
      chats.map((chat) => (chat.id === chatId ? { ...chat, title } : chat)),
    );
    void refresh("get_chats", "refresh_chats").catch((error: unknown) => {
      console.error("Failed to refresh chats after a title update.", error);
    });
    return;
  }
  if (typeof payload.id !== "string") return;

  if (
    payload.type === "error" &&
    state.pendingSearchChat.current?.requestId === payload.id
  ) {
    state.pendingSearchChat.current = null;
    console.error("Could not load chat details for a message search result.", payload.error);
    return;
  }

  const isSidebarRequest =
    payload.id === "init_sidebar" ||
    payload.id.startsWith("init_projects:") ||
    payload.id.startsWith("init_chats:") ||
    payload.id.startsWith("refresh_chats:") ||
    payload.id.startsWith("refresh_projects:");
  const isCreateChatRequest = payload.id.startsWith("create_chat:");
  if (payload.type === "response" && isCreateChatRequest) {
    if (!isChatItem(payload.data)) {
      console.error("Received invalid chat data from the chat creation response.", payload);
      return;
    }
    state.onSelectChat(payload.data);
    void refresh("get_chats", "refresh_chats").catch((error: unknown) => {
      console.error("Failed to refresh chats after creating a chat.", error);
    });
    return;
  }
  if (payload.type === "error") {
    if (isSidebarRequest || isCreateChatRequest) {
      console.error("The Python sidecar reported a sidebar action error.", payload.error);
    }
    if (
      payload.id === "init_sidebar" ||
      payload.id.startsWith("init_projects:") ||
      payload.id.startsWith("refresh_projects:")
    ) {
      state.setProjects([]);
      state.setProjectsLoaded(true);
    }
    if (
      payload.id === "init_sidebar" ||
      payload.id.startsWith("init_chats:") ||
      payload.id.startsWith("refresh_chats:")
    ) {
      state.setChats([]);
    }
    return;
  }
  if (!isSidebarRequest) return;

  if (
    (payload.id === "init_sidebar" ||
      payload.id.startsWith("init_projects:") ||
      payload.id.startsWith("refresh_projects:")) &&
    payload.type === "projects"
  ) {
    const projects: ProjectItem[] = [];
    if (!Array.isArray(payload.data)) {
      console.error("Received an invalid project list from the Python sidecar.", payload.data);
      state.setProjects([]);
      state.setProjectsLoaded(true);
      return;
    }
    for (const project of payload.data) {
      if (!isProjectItem(project)) {
        console.error("Received invalid project data from the Python sidecar.", payload.data);
        state.setProjects([]);
        state.setProjectsLoaded(true);
        return;
      }
      projects.push(project);
    }
    state.setProjects(
      projects.map((project) => ({
        id: project.id,
        name: project.name,
        date: project.date.slice(0, 10),
        is_pinned: project.is_pinned,
      })),
    );
    state.setProjectsLoaded(true);
    return;
  }
  if (
    (payload.id === "init_sidebar" ||
      payload.id.startsWith("init_chats:") ||
      payload.id.startsWith("refresh_chats:")) &&
    payload.type === "chats"
  ) {
    const chats: ChatItem[] = [];
    if (!Array.isArray(payload.data)) {
      console.error("Received an invalid chat list from the Python sidecar.", payload.data);
      state.setChats([]);
      return;
    }
    for (const chat of payload.data) {
      if (!isChatItem(chat)) {
        console.error("Received invalid chat data from the Python sidecar.", payload.data);
        state.setChats([]);
        return;
      }
      chats.push(chat);
    }
    state.setChats(chats);
    // The list is authoritative: drop in-memory history for deleted chats so
    // a new chat with a recycled position can never show another branch.
    pruneCachedChatHistory(new Set(chats.map((chat) => chat.id)));
    const pending = state.pendingSearchChat.current;
    if (pending?.requestId === payload.id) {
      state.pendingSearchChat.current = null;
      const selectedChat = chats.find((chat) => chat.id === pending.chatId);
      if (selectedChat) {
        state.onSelectChat(selectedChat);
      } else {
        console.error(
          "The chat for a message search result no longer exists.",
          pending.chatId,
        );
      }
    }
    return;
  }

  console.error("Received an invalid sidebar response from the Python sidecar.", payload);
}

