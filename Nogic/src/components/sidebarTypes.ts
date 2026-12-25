import type { RefObject } from "react";
import type { ChatItem } from "../sidebarData.ts";

export interface SidebarProps {
  activeChatId: string | null;
  onSelectChat: (chat: ChatItem) => void;
  onChatDeleted: (chatId: string) => void;
  onProjectDeleted: (projectId: string) => void;
  onCreateChat: (projectId: string | null) => void;
  onProjectCreated: (projectId: string) => void;
  isOpen: boolean;
  onToggle: () => void;
  onOpenSettings: () => void;
  searchInputRef: RefObject<HTMLInputElement | null>;
  isChatSearchOpen: boolean;
  chatSearch: string;
  onToggleChatSearch: () => void;
  onCloseChatSearch: () => void;
  onChatSearchChange: (value: string) => void;
  onOpenUsage: () => void;
  refreshToken: number;
}

export type RenameTarget =
  | { kind: "chat"; id: string; name: string }
  | { kind: "project"; id: string; name: string };
