import { useCallback, useEffect, useRef, useState, type Dispatch, type SetStateAction } from "react";
import { invoke } from "@tauri-apps/api/core";
import { useSettings } from "@/contexts/SettingsContext.tsx";
import { listenSidecar as listen } from "@/sidecarEvents.ts";
import {
  type ChatItem,
  type MessageSearchResult,
  type ProjectItem,
} from "../sidebarData.ts";
import {
  cacheSidebarChats,
  getCachedSidebarChats,
} from "@/sidebarChatCache.ts";
import { isTauriCallbackIdError } from "@/sidecarRequest.ts";
import { SidebarContent } from "./SidebarContent.tsx";
import { createSidebarActions } from "./sidebarActions.ts";
import { createSidebarHandlers } from "./sidebarHandlers.ts";
import { handleSidebarEvent } from "./sidebarEventHandler.ts";
import { scheduleMessageSearch } from "./sidebarSearch.ts";
import type { RenameTarget, SidebarProps } from "./sidebarTypes.ts";

export type { ChatItem } from "../sidebarData.ts";
export type { SidebarProps } from "./sidebarTypes.ts";

export function Sidebar(props: SidebarProps) {
  const {
    onSelectChat,
    onChatDeleted,
    onProjectDeleted,
    onProjectCreated,
    isOpen,
    searchInputRef,
    isChatSearchOpen,
    chatSearch,
    refreshToken,
  } = props;
  const { userName } = useSettings();
  const [projects, setProjects] = useState<ProjectItem[]>([]);
  const [projectsLoaded, setProjectsLoaded] = useState(false);
  // Paint the previous list immediately, then refresh in the background.
  const [chats, setChats] = useState<ChatItem[]>(
    () => getCachedSidebarChats() ?? [],
  );
  const setChatsAndCache = useCallback<Dispatch<SetStateAction<ChatItem[]>>>(
    (action) => {
      setChats((current) => {
        const next =
          typeof action === "function" ? action(current) : action;
        cacheSidebarChats(next);
        return next;
      });
    },
    [],
  );
  const [messageSearchResults, setMessageSearchResults] =
    useState<MessageSearchResult[] | null>(null);
  const [messageSearchFailed, setMessageSearchFailed] = useState(false);
  const [projectToast, setProjectToast] = useState<string | null>(null);
  const [learningActive, setLearningActive] = useState(false);
  const [isCreateProjectOpen, setIsCreateProjectOpen] = useState(false);
  const [areChatsExpanded, setAreChatsExpanded] = useState(true);
  const [areProjectsExpanded, setAreProjectsExpanded] = useState(true);
  const [openMenuChatId, setOpenMenuChatId] = useState<string | null>(null);
  const [openShareChatId, setOpenShareChatId] = useState<string | null>(null);
  const [openMenuProjectId, setOpenMenuProjectId] = useState<string | null>(null);
  const [renameTarget, setRenameTarget] = useState<RenameTarget | null>(null);
  const messageSearchVersion = useRef(0);
  const pendingSearchChat = useRef<{ chatId: string; requestId: string } | null>(null);
  const pendingDeleteChatId = useRef<string | null>(null);
  const pendingDeleteProjectId = useRef<string | null>(null);
  const projectToastTimeout = useRef<number | null>(null);
  const actions = createSidebarActions({ pendingDeleteChatId, pendingDeleteProjectId });

  useEffect(() => {
    return () => {
      if (projectToastTimeout.current !== null) {
        window.clearTimeout(projectToastTimeout.current);
      }
    };
  }, []);

  useEffect(() => {
    if (isChatSearchOpen) searchInputRef.current?.focus();
  }, [isChatSearchOpen, searchInputRef]);

  useEffect(() => {
    const version = ++messageSearchVersion.current;
    const timeout = scheduleMessageSearch({
      query: chatSearch.trim(),
      isOpen: isChatSearchOpen,
      version,
      currentVersion: messageSearchVersion,
      setResults: setMessageSearchResults,
      setFailed: setMessageSearchFailed,
    });
    return () => {
      if (timeout !== null) window.clearTimeout(timeout);
      messageSearchVersion.current += 1;
    };
  }, [chatSearch, isChatSearchOpen]);

  useEffect(() => {
    let unlisten: (() => void) | undefined;
    let cancelled = false;
    const state = {
      pendingSearchChat,
      pendingDeleteChatId,
      pendingDeleteProjectId,
      setLearningActive,
      setChats: setChatsAndCache,
      setProjects,
      setProjectsLoaded,
      onChatDeleted,
      onProjectDeleted,
      onProjectCreated,
      onSelectChat,
    };
    const loadSidebar = async () => {
      try {
        const stopListening = await listen<string>("python-message", (event) => {
          handleSidebarEvent(event.payload, state);
        });
        if (cancelled) {
          stopListening();
          return;
        }
        unlisten = stopListening;
        await Promise.all([
          invoke("send_to_sidecar", {
            message: JSON.stringify({
              action: "get_projects",
              id: `init_projects:${crypto.randomUUID()}`,
            }),
          }),
          invoke("send_to_sidecar", {
            message: JSON.stringify({
              action: "get_chats",
              id: `init_chats:${crypto.randomUUID()}`,
            }),
          }),
        ]);
      } catch (error) {
        if (cancelled && isTauriCallbackIdError(error)) return;
        console.error("Failed to load sidebar data from the Python sidecar.", error);
        setProjects([]);
        setProjectsLoaded(true);
        setChatsAndCache([]);
      }
    };
    const timer = window.setTimeout(() => void loadSidebar(), 0);
    return () => {
      cancelled = true;
      window.clearTimeout(timer);
      unlisten?.();
    };
  }, [onChatDeleted, onProjectCreated, onProjectDeleted, onSelectChat, refreshToken, setChatsAndCache]);

  const handlers = createSidebarHandlers({
    chats,
    renameTarget,
    pendingSearchChat,
    projectToastTimeout,
    setProjectToast,
    setIsCreateProjectOpen,
    setAreChatsExpanded,
    setAreProjectsExpanded,
    setOpenMenuChatId,
    setOpenShareChatId,
    setOpenMenuProjectId,
    setRenameTarget,
    onSelectChat,
  });
  const data = {
    projects,
    projectsLoaded,
    chats,
    messageSearchResults,
    messageSearchFailed,
    projectToast,
    learningActive,
    isCreateProjectOpen,
    areChatsExpanded,
    areProjectsExpanded,
    openMenuChatId,
    openShareChatId,
    openMenuProjectId,
    renameTarget,
  };

  return (
    <aside
      className={`flex h-full shrink-0 flex-col border-r border-[var(--border)] bg-[var(--bg-side)] transition-[width] duration-200 ${
        isOpen ? "w-64" : "w-16"
      }`}
    >
      <SidebarContent
        sidebarProps={props}
        data={data}
        handlers={handlers}
        actions={actions}
        userName={userName}
      />
    </aside>
  );
}
