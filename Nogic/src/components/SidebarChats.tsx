import { useTranslation } from "react-i18next";
import { ask } from "@tauri-apps/plugin-dialog";
import {
  ChevronRight,
  FileText,
  FileType,
  MoreHorizontal,
  Pin,
  Share,
  Trash2,
} from "lucide-react";
import type { ChatItem } from "../sidebarData.ts";
import type { ChatExportFormat } from "./sidebarChatExport.ts";

interface SidebarChatsProps {
  chats: ChatItem[];
  activeChatId: string | null;
  chatSearch: string;
  areChatsExpanded: boolean;
  onToggleChats: () => void;
  openMenuChatId: string | null;
  openShareChatId: string | null;
  onToggleChatMenu: (chatId: string) => void;
  onCloseChatMenu: () => void;
  onOpenShareMenu: (chatId: string) => void;
  onCloseShareMenu: (chatId: string) => void;
  onSelectChat: (chat: ChatItem) => void;
  onPinChat: (chat: ChatItem) => void;
  onRenameChat: (chat: ChatItem) => void;
  onDeleteChat: (chatId: string) => void;
  onExportChat: (chatId: string, format: ChatExportFormat, title: string) => void;
  onCloseChatSearch: () => void;
}

export function SidebarChats({
  chats,
  activeChatId,
  chatSearch,
  areChatsExpanded,
  onToggleChats,
  openMenuChatId,
  openShareChatId,
  onToggleChatMenu,
  onCloseChatMenu,
  onOpenShareMenu,
  onCloseShareMenu,
  onSelectChat,
  onPinChat,
  onRenameChat,
  onDeleteChat,
  onExportChat,
  onCloseChatSearch,
}: SidebarChatsProps) {
  const { t } = useTranslation();
  const searchQuery = chatSearch.trim().toLocaleLowerCase();
  const visibleChats = chats.filter((chat) =>
    chat.title.toLocaleLowerCase().includes(searchQuery),
  );

  return (
    <section aria-labelledby="sidebar-chats-heading">
      <h2
        id="sidebar-chats-heading"
        className="mb-2 px-2 text-[11px] font-semibold tracking-wider text-[var(--text-tertiary)]"
      >
        <button
          type="button"
          aria-expanded={areChatsExpanded}
          aria-controls="sidebar-chats-list"
          className="text-start"
          onClick={onToggleChats}
        >
          {t("sidebar.chats")}
        </button>
      </h2>
      <ul
        id="sidebar-chats-list"
        hidden={!areChatsExpanded}
        className="space-y-0.5"
        onClick={onCloseChatSearch}
      >
        {visibleChats.length === 0 ? (
          <li className="px-3 py-2 text-meta text-tertiary">
            {chats.length === 0 ? t("sidebar.noChats") : t("sidebar.noMatches")}
          </li>
        ) : (
          visibleChats.map((chat) => (
            <li key={chat.id} className="group relative">
              <button
                type="button"
                aria-current={chat.id === activeChatId ? "page" : undefined}
                className={`sidebar-list-item w-full truncate rounded-lg py-2 ps-3 pe-9 text-start text-sec ${
                  chat.id === activeChatId
                    ? "bg-[var(--bg-muted)] text-[var(--text-primary)]"
                    : ""
                }`}
                onClick={() => onSelectChat(chat)}
              >
                <span className="flex min-w-0 items-center gap-1">
                  {chat.is_pinned && <Pin size={12} aria-label={t("sidebar.pinned")} />}
                  <span className="min-w-0 flex-1 truncate" title={chat.title}>
                    {chat.title}
                  </span>
                </span>
              </button>
              <button
                type="button"
                aria-label={t("sidebar.moreActionsFor", { name: chat.title })}
                aria-haspopup="menu"
                aria-expanded={openMenuChatId === chat.id}
                className={`absolute end-1 top-1/2 -translate-y-1/2 rounded p-1 text-secondary hover:bg-[var(--bg-muted)] ${
                  openMenuChatId === chat.id
                    ? "block"
                    : "hidden group-hover:block group-focus-within:block"
                }`}
                onClick={() => onToggleChatMenu(chat.id)}
              >
                <MoreHorizontal size={16} aria-hidden="true" />
              </button>
              {openMenuChatId === chat.id && (
                <div
                  role="menu"
                  className="absolute end-1 top-full z-20 mt-1 w-40 rounded-md border border-border bg-[var(--bg-elevated)] p-1 shadow-[0_1px_2px_rgba(0,0,0,0.04)]"
                >
                  <button
                    type="button"
                    role="menuitem"
                    className="flex w-full items-center gap-2 rounded px-2 py-1.5 text-start text-sec hover:bg-[var(--bg-muted)] hover:text-primary"
                    onClick={() => {
                      onCloseChatMenu();
                      onPinChat(chat);
                    }}
                  >
                    <Pin size={14} aria-hidden="true" />
                    {chat.is_pinned ? t("sidebar.unpinChat") : t("sidebar.pinChat")}
                  </button>
                  <button
                    type="button"
                    role="menuitem"
                    className="flex w-full items-center gap-2 rounded px-2 py-1.5 text-start text-sec hover:bg-[var(--bg-muted)] hover:text-primary"
                    onClick={() => {
                      onCloseChatMenu();
                      onRenameChat(chat);
                    }}
                  >
                    {t("sidebar.rename")}
                  </button>
                  <div
                    onMouseEnter={() => onOpenShareMenu(chat.id)}
                    onMouseLeave={() => onCloseShareMenu(chat.id)}
                  >
                    <button
                      type="button"
                      role="menuitem"
                      aria-haspopup="menu"
                      aria-expanded={openShareChatId === chat.id}
                      className="flex w-full items-center gap-2 rounded px-2 py-1.5 text-start text-sec hover:bg-[var(--bg-muted)] hover:text-primary"
                      onClick={() => onOpenShareMenu(chat.id)}
                    >
                      <Share size={14} aria-hidden="true" />
                      {t("common.share")}
                      <ChevronRight
                        size={12}
                        aria-hidden="true"
                        className={`ms-auto text-tertiary transition-transform ${
                          openShareChatId === chat.id ? "rotate-90" : ""
                        }`}
                      />
                    </button>
                    {openShareChatId === chat.id && (
                      <div
                        role="menu"
                        aria-label={t("sidebar.shareName", { name: chat.title })}
                        className="ms-3 space-y-0.5 border-s border-border ps-1.5 pt-0.5"
                      >
                        <button
                          type="button"
                          role="menuitem"
                          className="flex w-full items-center gap-2 rounded px-2 py-1.5 text-start text-sec hover:bg-[var(--bg-muted)] hover:text-primary"
                          onClick={() => {
                            onCloseChatMenu();
                            onExportChat(chat.id, "pdf", chat.title);
                          }}
                        >
                          <FileText size={14} aria-hidden="true" />
                          {t("export.asPdf")}
                        </button>
                        <button
                          type="button"
                          role="menuitem"
                          className="flex w-full items-center gap-2 rounded px-2 py-1.5 text-start text-sec hover:bg-[var(--bg-muted)] hover:text-primary"
                          onClick={() => {
                            onCloseChatMenu();
                            onExportChat(chat.id, "word", chat.title);
                          }}
                        >
                          <FileType size={14} aria-hidden="true" />
                          {t("export.asWord")}
                        </button>
                        <button
                          type="button"
                          role="menuitem"
                          className="flex w-full items-center gap-2 rounded px-2 py-1.5 text-start text-sec hover:bg-[var(--bg-muted)] hover:text-primary"
                          onClick={() => {
                            onCloseChatMenu();
                            onExportChat(chat.id, "markdown", chat.title);
                          }}
                        >
                          <FileText size={14} aria-hidden="true" />
                          {t("export.asMarkdown")}
                        </button>
                      </div>
                    )}
                  </div>
                  <button
                    type="button"
                    role="menuitem"
                    className="flex w-full items-center gap-2 rounded px-2 py-1.5 text-start text-[var(--danger)] hover:bg-[var(--bg-muted)]"
                    onClick={async () => {
                      onCloseChatMenu();
                      const confirmed = await ask(
                        "Are you sure you want to delete this chat?",
                        { title: "Delete chat", kind: "warning" },
                      );
                      if (!confirmed) return;
                      onDeleteChat(chat.id);
                    }}
                  >
                    <Trash2 size={14} aria-hidden="true" />
                    {t("common.delete")}
                  </button>
                </div>
              )}
            </li>
          ))
        )}
      </ul>
    </section>
  );
}
