import { lazy, Suspense, useCallback, useEffect, useState } from "react";
import { WorkspaceView } from "@/components/WorkspaceView.tsx";
import { WelcomeScreen } from "@/components/WelcomeScreen.tsx";
import { ErrorBoundary } from "@/components/ErrorBoundary.tsx";
import { ChatConversation } from "@/components/ChatConversation.tsx";
import { ChangelogModal, CURRENT_APP_VERSION } from "@/components/ChangelogModal.tsx";
import { SettingsModal } from './components/SettingsModal';
import type { SettingsTab } from "@/components/SettingsModal.tsx";
import { OnboardingWizard, hasCompletedOnboarding } from "@/components/OnboardingWizard.tsx";
import { StartupSplash } from "@/components/StartupSplash.tsx";
import { StartupError } from "@/components/StartupError.tsx";
import { useTranslation } from "react-i18next";
import { useSettings } from "@/contexts/SettingsContext.tsx";
import { useStartupHealthCheck } from "@/hooks/useStartupHealthCheck.ts";
import { useHardwareInfo } from "@/hooks/useHardwareInfo";
import { isExtractiveHardware } from "@/hardwareTier";
import { useModelCapabilities } from "@/modelCapabilities.ts";
import { useWorkspaceChats, NEW_CHAT_DRAFT_ID } from "@/hooks/useWorkspaceChats.ts";
import { useWorkspaceComposer } from "@/hooks/useWorkspaceComposer.ts";
import { useWorkspaceMessages } from "@/hooks/useWorkspaceMessages.ts";
import { useWorkspaceHandlers } from "@/hooks/useWorkspaceHandlers.ts";
import { useWorkspaceActions } from "@/hooks/useWorkspaceActions.ts";
import { NoModelBanner } from "@/components/NoModelBanner.tsx";

const PdfViewerPanel = lazy(() =>
  import("./components/PdfViewerPanel").then((module) => ({ default: module.PdfViewerPanel })),
);

export default function Workspace() {
  const { t } = useTranslation();
  const settings = useSettings();
  const startupHealth = useStartupHealthCheck();
  const { info: hardwareInfo } = useHardwareInfo();
  const isExtractive = isExtractiveHardware(hardwareInfo);
  const chats = useWorkspaceChats();
  const composer = useWorkspaceComposer(chats.activeChat?.id ?? null);
  const messages = useWorkspaceMessages({
    activeChat: chats.activeChat,
    setActiveChat: chats.setActiveChat,
    selectChat: chats.selectChat,
    activeChatId: chats.activeChatId,
    draftsRef: composer.draftsRef,
  });
  const {
    handleSend,
    handleEditMessage,
    handleRegenerateMessage,
    handleRetryFailedMessage,
    handleStop,
    handleClearContext,
    handleSelectBranch,
    retryRequest,
  } = useWorkspaceHandlers({
    chats,
    composer,
    messages,
    settings: {
      activeModel: settings.activeModel,
      setActiveModel: settings.setActiveModel,
      temperature: settings.temperature,
      contextWindow: settings.contextWindow,
      modelKeepAlive: settings.modelKeepAlive,
      persona: settings.persona,
    },
    hardwareInfo,
  });
  const modelCapabilities = useModelCapabilities(settings.activeModel ?? "");
  const supportsThinking =
    modelCapabilities === null || modelCapabilities.includes("thinking");
  const [isSidebarOpen, setIsSidebarOpen] = useState(true);
  const [isChatSearchOpen, setIsChatSearchOpen] = useState(false);
  const [chatSearch, setChatSearch] = useState("");
  const [isSettingsOpen, setIsSettingsOpen] = useState(false);
  const [isChangelogOpen, setIsChangelogOpen] = useState(false);
  const [settingsTab, setSettingsTab] = useState<SettingsTab>("general");
  const [isOnboarded, setIsOnboarded] = useState<boolean | null>(null);
  const [isFirstTimeUser, setIsFirstTimeUser] = useState<boolean | null>(null);
  const [pdfViewer, setPdfViewer] = useState<{
    filePath: string;
    page: number;
    country: string;
    citationIndex: number;
    citationCount: number;
  } | null>(null);

  useEffect(() => {
    if (
      !settings.settingsLoaded ||
      isOnboarded === null ||
      isFirstTimeUser === null
    ) {
      return;
    }

    if (isFirstTimeUser) {
      if (settings.seen_version !== CURRENT_APP_VERSION) {
        settings.setSeenVersion(CURRENT_APP_VERSION);
      }
      return;
    }

    if (settings.seen_version !== CURRENT_APP_VERSION) {
      setIsChangelogOpen(true);
    }
  }, [
    isFirstTimeUser,
    isOnboarded,
    settings.seen_version,
    settings.settingsLoaded,
    settings.setSeenVersion,
  ]);

  const closeChangelog = useCallback(() => {
    settings.setSeenVersion(CURRENT_APP_VERSION);
    setIsChangelogOpen(false);
  }, [settings.setSeenVersion]);

  useEffect(() => {
    let cancelled = false;
    void hasCompletedOnboarding()
      .then((completed) => {
        if (!cancelled) {
          setIsOnboarded(completed);
          setIsFirstTimeUser(!completed);
        }
      })
      .catch((error: unknown) => {
        console.error("Could not read the onboarding state from SQLite.", error);
        if (!cancelled) {
          setIsOnboarded(true);
          setIsFirstTimeUser(false);
        }
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const {
    handleSelectChat,
    handleChatDeleted,
    handleProjectDeleted,
    handleCreateChat,
    handleProjectCreated,
    handleRetryError,
    handleRetryMessage,
    onCreateProjectShortcut,
  } = useWorkspaceActions({
    chats,
    composer,
    messages,
    handleSend,
    retryFailedMessage: handleRetryFailedMessage,
    retryRequest,
  });

  if (startupHealth === "failed") return <StartupError />;
  if (isOnboarded === null) return <StartupSplash ready={startupHealth === "ready"} />;
  if (!isOnboarded) return <OnboardingWizard onFinish={() => setIsOnboarded(true)} />;

  return (
    <div className="flex h-full w-full flex-col overflow-hidden bg-[var(--bg)]">
      <NoModelBanner
        onOpenSettings={() => {
          setSettingsTab("models");
          setIsSettingsOpen(true);
        }}
      />
      <ErrorBoundary key={chats.activeChat?.id ?? NEW_CHAT_DRAFT_ID}>
        <WorkspaceView
          chatTitle={chats.activeChat?.title ?? "New chat"}
          onClearContext={handleClearContext}
          input={composer.input} onInputChange={composer.setInput}
          attachments={composer.attachments} onAttachmentsChange={composer.setAttachments}
          isStreaming={messages.isStreaming} onSend={handleSend} onStop={handleStop}
          activeChatId={chats.activeChat?.id ?? null} onSelectChat={handleSelectChat}
          onChatDeleted={handleChatDeleted}
          onProjectDeleted={handleProjectDeleted} onCreateChat={handleCreateChat}
          onProjectCreated={handleProjectCreated} isSidebarOpen={isSidebarOpen}
          onToggleSidebar={() => setIsSidebarOpen((open) => !open)}
          isChatSearchOpen={isChatSearchOpen}
          chatSearch={chatSearch}
          onCloseChatSearch={() => {
            setIsChatSearchOpen(false);
            setChatSearch("");
          }}
          onChatSearchChange={setChatSearch} sidebarRefreshToken={chats.sidebarRefreshToken}
          onOpenSettings={() => {
            setSettingsTab("general");
            setIsSettingsOpen(true);
          }}
          onCreateChatShortcut={() => handleCreateChat(null)}
          onCreateProjectShortcut={onCreateProjectShortcut}
          onToggleSearchShortcut={() => {
            if (!isSidebarOpen) {
              setIsSidebarOpen(true);
              setIsChatSearchOpen(true);
              return;
            }
            setIsChatSearchOpen((open) => {
              if (open) setChatSearch("");
              return !open;
            });
          }}
          onEscapeShortcut={() => {
            setIsChatSearchOpen(false); setChatSearch(""); setIsSettingsOpen(false); setIsChangelogOpen(false);
          }}
          onOpenUsage={() => {
            setSettingsTab("usage");
            setIsSettingsOpen(true);
          }}
          lastTokenUsage={messages.lastTokenUsage} errorPayload={messages.errorPayload}
          statusToast={messages.statusToast} onRetryError={handleRetryError}
          modelCapabilities={modelCapabilities} supportsThinking={supportsThinking}
          isWelcome={messages.activeMessages.length === 0 && !messages.isStreaming}
          welcome={
            messages.isHistoryLoading ? (
              <p
                role="status"
                className="animate-pulse text-center text-sec text-[var(--text-secondary)]"
              >
                {t("common.loading")}
              </p>
            ) : messages.isHistoryError ? (
              // A chat with messages in SQLite must never look like a brand new
              // chat when its history could not be read.
              <div className="mx-auto flex max-w-md flex-col items-center gap-3 text-center">
                <p className="text-sec text-[var(--text-secondary)]">
                  {t("workspace.historyUnavailable")}
                </p>
                <button
                  type="button"
                  onClick={messages.retryChatHistory}
                  className="rounded-md px-2 py-1 text-sec text-[var(--accent)] underline-offset-2 hover:underline"
                >
                  {t("common.reload")}
                </button>
              </div>
            ) : (
              <WelcomeScreen onPromptSelect={composer.setInput} t={t} />
            )
          }
          conversation={
            <ChatConversation
              messages={messages.activeMessages}
              branchMessages={messages.messages}
              isStreaming={messages.isStreaming}
              editingMessageId={composer.editingMessageId}
              isThinkMode={composer.activeModes.think}
              isExtractive={isExtractive}
              onRetry={handleRetryMessage}
              onEditMessage={handleEditMessage}
              onEditingMessageChange={composer.setEditingMessageId}
              onRegenerateMessage={handleRegenerateMessage}
              onSelectBranch={handleSelectBranch}
              onOpenPdf={(filePath, page, country, citationIndex, citationCount) =>
                setPdfViewer({ filePath, page, country, citationIndex, citationCount })
              }
            />
          }
          pdfPanel={
            pdfViewer ? (
              <ErrorBoundary>
                <Suspense fallback={<div>{t("common.loading")}</div>}>
                  <PdfViewerPanel
                    key={`${pdfViewer.filePath}:${pdfViewer.page}`}
                    filePath={pdfViewer.filePath}
                    initialPage={pdfViewer.page}
                    country={pdfViewer.country}
                    citationIndex={pdfViewer.citationIndex}
                    citationCount={pdfViewer.citationCount}
                    t={t}
                    onClose={() => setPdfViewer(null)}
                  />
                </Suspense>
              </ErrorBoundary>
            ) : null
          }
        />
      </ErrorBoundary>
      {isSettingsOpen && (
        <div className="fixed inset-0 z-[100] flex">
          <ErrorBoundary>
            <SettingsModal
              open={isSettingsOpen}
              initialTab={settingsTab}
              onClose={() => setIsSettingsOpen(false)}
              onOpenChangelog={() => setIsChangelogOpen(true)}
            />
          </ErrorBoundary>
        </div>
      )}
      <ChangelogModal open={isChangelogOpen} onClose={closeChangelog} />
    </div>
  );
}
