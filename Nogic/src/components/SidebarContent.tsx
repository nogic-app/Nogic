import type { ChatItem, MessageSearchResult, ProjectItem } from "../sidebarData.ts";
import { CreateProjectModal } from "./CreateProjectModal.tsx";
import { RenameModal } from "./RenameModal.tsx";
import { SidebarChats } from "./SidebarChats.tsx";
import { SidebarFooter } from "./SidebarFooter.tsx";
import { SidebarHeader } from "./SidebarHeader.tsx";
import { SidebarProjects } from "./SidebarProjects.tsx";
import { SidebarSearch } from "./SidebarSearch.tsx";
import type { SidebarProps, RenameTarget } from "./sidebarTypes.ts";

interface SidebarContentData {
  projects: ProjectItem[];
  projectsLoaded: boolean;
  chats: ChatItem[];
  messageSearchResults: MessageSearchResult[] | null;
  messageSearchFailed: boolean;
  projectToast: string | null;
  learningActive: boolean;
  isCreateProjectOpen: boolean;
  areChatsExpanded: boolean;
  areProjectsExpanded: boolean;
  openMenuChatId: string | null;
  openShareChatId: string | null;
  openMenuProjectId: string | null;
  renameTarget: RenameTarget | null;
}

interface SidebarContentHandlers {
  openCreateProject: () => void;
  selectMessageSearchResult: (result: MessageSearchResult) => void;
  closeChatMenu: () => void;
  toggleChatMenu: (chatId: string) => void;
  openShareMenu: (chatId: string) => void;
  closeShareMenu: (chatId: string) => void;
  closeProjectMenu: () => void;
  toggleProjectMenu: (projectId: string) => void;
  toggleChats: () => void;
  toggleProjects: () => void;
  closeCreateProject: () => void;
  closeRename: () => void;
  renameChat: (chat: ChatItem) => void;
  renameProject: (project: ProjectItem) => void;
}

interface SidebarContentActions {
  createProject: (name: string, chatIds: string[]) => Promise<void>;
  deleteChat: (chatId: string) => Promise<void>;
  exportChat: (
    chatId: string,
    format: "pdf" | "word" | "markdown",
    title: string,
  ) => void;
  pinChat: (chat: ChatItem) => Promise<unknown>;
  pinProject: (project: ProjectItem) => Promise<unknown>;
  renameChat: (chatId: string, newTitle: string) => Promise<unknown>;
  renameProject: (projectId: string, newName: string) => Promise<unknown>;
  deleteProject: (project: ProjectItem) => Promise<void>;
}

interface SidebarContentProps {
  sidebarProps: SidebarProps;
  data: SidebarContentData;
  handlers: SidebarContentHandlers;
  actions: SidebarContentActions;
  userName: string;
}

export function SidebarContent({
  sidebarProps,
  data,
  handlers,
  actions,
  userName,
}: SidebarContentProps) {
  return (
    <>
      <SidebarHeader
        isOpen={sidebarProps.isOpen}
        onToggle={sidebarProps.onToggle}
        onCreateChat={() => sidebarProps.onCreateChat(null)}
        searchInputRef={sidebarProps.searchInputRef}
        isChatSearchOpen={sidebarProps.isChatSearchOpen}
        chatSearch={sidebarProps.chatSearch}
        onToggleChatSearch={sidebarProps.onToggleChatSearch}
        onCloseChatSearch={sidebarProps.onCloseChatSearch}
        onChatSearchChange={sidebarProps.onChatSearchChange}
      />
      <div
        hidden={!sidebarProps.isOpen}
        className="relative min-h-0 flex-1 space-y-5 overflow-y-auto px-2"
      >
        <div className="relative">
          <SidebarChats
            chats={data.chats}
            activeChatId={sidebarProps.activeChatId}
            chatSearch={sidebarProps.chatSearch}
            areChatsExpanded={data.areChatsExpanded}
            onToggleChats={handlers.toggleChats}
            openMenuChatId={data.openMenuChatId}
            openShareChatId={data.openShareChatId}
            onToggleChatMenu={handlers.toggleChatMenu}
            onCloseChatMenu={handlers.closeChatMenu}
            onOpenShareMenu={handlers.openShareMenu}
            onCloseShareMenu={handlers.closeShareMenu}
            onSelectChat={sidebarProps.onSelectChat}
            onPinChat={(chat) => void actions.pinChat(chat)}
            onRenameChat={handlers.renameChat}
            onDeleteChat={(chatId) => void actions.deleteChat(chatId)}
            onExportChat={actions.exportChat}
            onCloseChatSearch={sidebarProps.onCloseChatSearch}
          />
          <SidebarSearch
            chatSearch={sidebarProps.chatSearch}
            isChatSearchOpen={sidebarProps.isChatSearchOpen}
            areChatsExpanded={data.areChatsExpanded}
            messageSearchResults={data.messageSearchResults}
            messageSearchFailed={data.messageSearchFailed}
            onCloseChatSearch={sidebarProps.onCloseChatSearch}
            onSelectResult={handlers.selectMessageSearchResult}
          />
        </div>
        <SidebarProjects
          projects={data.projects}
          projectsLoaded={data.projectsLoaded}
          areProjectsExpanded={data.areProjectsExpanded}
          onToggleProjects={handlers.toggleProjects}
          openMenuProjectId={data.openMenuProjectId}
          onToggleProjectMenu={handlers.toggleProjectMenu}
          onCloseProjectMenu={handlers.closeProjectMenu}
          onCreateProject={handlers.openCreateProject}
          onPinProject={(project) => void actions.pinProject(project)}
          onAddChatToProject={(project) =>
            sidebarProps.onCreateChat(project.id)
          }
          onRenameProject={handlers.renameProject}
          onDeleteProject={(project) => void actions.deleteProject(project)}
          onCloseChatSearch={sidebarProps.onCloseChatSearch}
        />
      </div>
      <SidebarFooter
        isOpen={sidebarProps.isOpen}
        learningActive={data.learningActive}
        userName={userName}
        onOpenUsage={sidebarProps.onOpenUsage}
        onOpenSettings={sidebarProps.onOpenSettings}
      />
      <CreateProjectModal
        chats={data.chats}
        open={data.isCreateProjectOpen}
        onClose={handlers.closeCreateProject}
        onSave={actions.createProject}
      />
      {data.renameTarget && (
        <RenameModal
          open
          kind={data.renameTarget.kind}
          currentName={data.renameTarget.name}
          onClose={handlers.closeRename}
          onSave={(name) => {
            if (data.renameTarget?.kind === "chat") {
              void actions.renameChat(data.renameTarget.id, name);
            } else if (data.renameTarget?.kind === "project") {
              void actions.renameProject(data.renameTarget.id, name);
            }
            handlers.closeRename();
          }}
        />
      )}
      {data.projectToast && (
        <div
          role="status"
          className="fixed bottom-6 left-1/2 z-40 -translate-x-1/2 rounded-md border border-border bg-[var(--bg-elevated)] px-4 py-2 text-sec text-primary shadow-xl"
        >
          {data.projectToast}
        </div>
      )}
    </>
  );
}
