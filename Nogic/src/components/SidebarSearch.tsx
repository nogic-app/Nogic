import type { MessageSearchResult } from "../sidebarData.ts";
import { useTranslation } from "react-i18next";

interface SidebarSearchProps {
  chatSearch: string;
  isChatSearchOpen: boolean;
  areChatsExpanded: boolean;
  messageSearchResults: MessageSearchResult[] | null;
  messageSearchFailed: boolean;
  onCloseChatSearch: () => void;
  onSelectResult: (result: MessageSearchResult) => void;
}

export function SidebarSearch({
  chatSearch,
  isChatSearchOpen,
  areChatsExpanded,
  messageSearchResults,
  messageSearchFailed,
  onCloseChatSearch,
  onSelectResult,
}: SidebarSearchProps) {
  const { t } = useTranslation();
  const query = chatSearch.trim();
  if (
    !isChatSearchOpen ||
    !query ||
    query.length < 2 ||
    messageSearchFailed
  ) {
    return null;
  }

  return (
    <ul
      id="sidebar-message-search-results"
      hidden={!areChatsExpanded}
      className="absolute inset-x-0 top-7 z-10 max-h-64 space-y-0.5 overflow-y-auto bg-[var(--bg-side)]"
      onClick={onCloseChatSearch}
    >
      {messageSearchResults === null ? (
        <li className="px-3 py-2 text-meta text-[var(--text-secondary)]">
          {t("sidebar.searchingMessages")}
        </li>
      ) : messageSearchResults.length === 0 ? (
        <li className="px-3 py-2 text-meta text-[var(--text-secondary)]">
          {t("sidebar.noMatches")}
        </li>
      ) : (
        messageSearchResults.map((result, index) => (
          <li key={`${result.chat_id}:${index}`}>
            <button
              type="button"
              className="sidebar-list-item w-full rounded-md px-3 py-2 text-start hover:bg-[var(--bg-muted)]"
              onClick={() => onSelectResult(result)}
            >
              <span className="block truncate font-semibold text-[var(--text-primary)]">
                {result.chat_title}
              </span>
              <span
                className="block text-meta text-[var(--text-secondary)] [&_b]:font-semibold [&_b]:text-[var(--text-primary)]"
                dangerouslySetInnerHTML={{ __html: result.snippet }}
              />
            </button>
          </li>
        ))
      )}
    </ul>
  );
}
