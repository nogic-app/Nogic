import type { RefObject } from "react";
import { PanelLeftClose, PanelLeftOpen, Plus, Search } from "lucide-react";
import { useTranslation } from "react-i18next";
import logoDark from "@/assets/logo-dark.png";
import logoIcon from "@/assets/logo-icon.png";
import logoLight from "@/assets/logo-light.png";

interface SidebarHeaderProps {
  isOpen: boolean;
  onToggle: () => void;
  onCreateChat: () => void;
  searchInputRef: RefObject<HTMLInputElement | null>;
  isChatSearchOpen: boolean;
  chatSearch: string;
  onToggleChatSearch: () => void;
  onCloseChatSearch: () => void;
  onChatSearchChange: (value: string) => void;
}

export function SidebarHeader({
  isOpen,
  onToggle,
  onCreateChat,
  searchInputRef,
  isChatSearchOpen,
  chatSearch,
  onToggleChatSearch,
  onCloseChatSearch,
  onChatSearchChange,
}: SidebarHeaderProps) {
  const { t } = useTranslation();

  return isOpen ? (
    <div className="px-4 pb-4 pt-5">
      <div className="flex items-center justify-between pb-5">
        <img src={logoLight} alt="Nogic" className="h-8 w-auto dark:hidden" />
        <img
          src={logoDark}
          alt="Nogic"
          className="hidden h-8 w-auto dark:block"
        />
        <button
          type="button"
          aria-label={t("sidebar.collapse")}
          title={t("sidebar.collapse")}
          className="sidebar-icon-button"
          onClick={onToggle}
        >
          <PanelLeftClose size={16} aria-hidden="true" />
        </button>
      </div>
      <button
        type="button"
        onClick={onCreateChat}
        className="mb-4 flex w-full items-center justify-center gap-2 rounded-xl bg-[var(--fill)] py-2.5 font-medium text-white transition-opacity hover:opacity-90"
      >
        <Plus size={16} aria-hidden="true" />
        {t("sidebar.newChat")}
      </button>
      <div className="mb-6 flex w-full items-center gap-2 rounded-xl border border-[var(--border)] bg-[var(--bg)] px-3 py-2 text-sm text-[var(--text-secondary)]">
        <Search size={16} aria-hidden="true" className="shrink-0" />
        <input
          type="search"
          id="sidebar-chat-search"
          aria-label={t("sidebar.searchPlaceholder")}
          placeholder={t("sidebar.searchPlaceholder")}
          ref={searchInputRef}
          value={chatSearch}
          onFocus={() => {
            if (!isChatSearchOpen) onToggleChatSearch();
          }}
          onChange={(event) => onChatSearchChange(event.target.value)}
          onKeyDown={(event) => {
            if (event.key === "Escape") {
              event.stopPropagation();
              onCloseChatSearch();
              event.currentTarget.blur();
            }
          }}
          className="min-w-0 flex-1 bg-transparent text-[var(--text-primary)] outline-none placeholder:text-[var(--text-tertiary)]"
        />
        <kbd className="shrink-0 rounded border border-[var(--border)] px-1.5 py-0.5 text-[10px] text-[var(--text-tertiary)]">
          Ctrl K
        </kbd>
      </div>
    </div>
  ) : (
    <div className="flex flex-col items-center gap-3 px-2 pb-4 pt-3">
      <button
        type="button"
        aria-label={t("sidebar.expand")}
        title={t("sidebar.expand")}
        className="sidebar-icon-button hover:bg-[var(--bg-muted)] transition-colors rounded-md p-1"
        onClick={onToggle}
      >
        <PanelLeftOpen size={16} aria-hidden="true" />
      </button>
      <img src={logoIcon} alt="" className="h-5 w-5 object-contain" />
      <button
        type="button"
        id="new-chat-button"
        aria-label={t("sidebar.newChat")}
        title={t("sidebar.newChat")}
        className="sidebar-icon-button hover:bg-[var(--bg-muted)] transition-colors rounded-md p-1"
        onClick={onCreateChat}
      >
        <Plus size={16} aria-hidden="true" />
      </button>
    </div>
  );
}
