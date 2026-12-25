import { useEffect, useState, type ReactNode } from "react";
import { Check, ChevronDown, Copy, Pencil, RefreshCw, X } from "lucide-react";
import { Markdown } from "./Markdown.tsx";
import { UnverifiedWebBadge } from "./UnverifiedWebBadge.tsx";
import { StreamingTicker } from "./StreamingTicker.tsx";
import logoIcon from "@/assets/logo-icon.png";
import {
  BranchNavigation,
  type BranchNavigationProps,
} from "./MessageBranchNavigation.tsx";
import { useTranslation } from "react-i18next";
import { message } from "@tauri-apps/plugin-dialog";

interface UserMessageProps {
  content: string;
  children: ReactNode;
  isEditing: boolean;
  onEditingChange: (isEditing: boolean) => void;
  onSave?: (content: string) => Promise<void>;
  branchNavigation?: BranchNavigationProps;
}

export function UserMessage({
  content,
  children,
  isEditing,
  onEditingChange,
  onSave,
  branchNavigation,
}: UserMessageProps) {
  const { t } = useTranslation();
  const [draft, setDraft] = useState(content);

  if (isEditing) {
    return (
      <div className="ml-auto w-full max-w-[80%]">
        <textarea
          value={draft}
          onChange={(event) => setDraft(event.target.value)}
          className="w-full rounded-md border border-[var(--border-strong)] bg-[var(--bg-elevated)] px-3 py-2 text-body text-[var(--text-primary)] outline-none focus:ring-2 focus:ring-[var(--focus)]"
          rows={Math.min(8, Math.max(2, draft.split("\n").length))}
          autoFocus
        />
        <div className="mt-1 flex justify-end gap-1">
          <button
            type="button"
            aria-label={t("chat.cancel")}
            title={t("chat.cancel")}
            onClick={() => {
              setDraft(content);
              onEditingChange(false);
            }}
            className="rounded-md p-1.5 text-[var(--text-secondary)] hover:bg-[var(--bg-muted)]"
          >
            <X size={14} aria-hidden="true" />
          </button>
          <button
            type="button"
            aria-label={t("chat.save")}
            title={t("chat.save")}
            disabled={!onSave}
            onClick={async () => {
              if (!onSave) return;
              const trimmedDraft = draft.trim();
              if (!trimmedDraft) {
                setDraft(content);
                onEditingChange(false);
                return;
              }
              onEditingChange(false);
              try {
                await onSave(trimmedDraft);
              } catch (error: unknown) {
                console.error("Failed to save edit.", error);
                await message("Failed to save edit.", {
                  title: "Error",
                  kind: "error",
                });
              }
            }}
            className="rounded-md p-1.5 text-[var(--accent)] hover:bg-[var(--accent-subtle)] disabled:text-[var(--text-tertiary)]"
          >
            <Check size={14} aria-hidden="true" />
          </button>
        </div>
      </div>
    );
  }

  // A div rather than a p: Markdown renders block elements (paragraphs, lists)
  // and nesting those inside a paragraph is invalid HTML.
  return (
    <div className="group relative ml-auto w-fit max-w-[80%]">
      <div className="user-message rounded-2xl bg-[var(--bg-muted)] px-4 py-2.5 text-sm text-[var(--text-primary)]">
        {children}
      </div>
      {branchNavigation && <BranchNavigation {...branchNavigation} />}
      {onSave && (
        <button
          type="button"
          aria-label={t("chat.editMessage")}
          title={t("chat.editMessage")}
          onClick={() => {
            setDraft(content);
            onEditingChange(true);
          }}
          className="absolute -left-8 top-1/2 -translate-y-1/2 rounded-md p-1.5 text-[var(--text-secondary)] opacity-0 transition-opacity group-hover:opacity-100 hover:bg-[var(--bg-muted)] hover:text-[var(--text-primary)] focus:opacity-100"
        >
          <Pencil size={14} aria-hidden="true" />
        </button>
      )}
    </div>
  );
}

function ThinkingPanel({ text }: { text: string }) {
  const { t } = useTranslation();
  const [isOpen, setIsOpen] = useState(true);
  return (
    <details
      open={isOpen}
      onToggle={(event) => setIsOpen(event.currentTarget.open)}
      className="group text-[var(--text-secondary)]"
    >
      <summary className="flex list-none cursor-pointer select-none items-center gap-1 text-xs opacity-60 transition-opacity duration-200 hover:opacity-100">
        {t("message.reasoning")}
        <ChevronDown
          size={12}
          aria-hidden="true"
          className="transition-transform group-open:rotate-180"
        />
      </summary>
      <div className="mt-1 opacity-70 text-xs">
        <Markdown>{text}</Markdown>
      </div>
    </details>
  );
}

interface AssistantMessageProps {
  children: ReactNode;
  isStreaming?: boolean;
  thinkingText?: string;
  stepText?: string;
  showThinking?: boolean;
  isExtractive?: boolean;
  pipelineStatus?: { worker: string; action: string };
  rawContent?: string;
  persistedMessageId?: string;
  isCached?: boolean;
  unverifiedWeb?: boolean;
  onRegenerate?: (messageId: string) => void;
  branchNavigation?: BranchNavigationProps;
}

export function AssistantMessage({
  children,
  isStreaming = false,
  thinkingText = "",
  stepText = "",
  showThinking = false,
  isExtractive = false,
  pipelineStatus,
  rawContent = "",
  persistedMessageId,
  isCached = false,
  unverifiedWeb = false,
  onRegenerate,
  branchNavigation,
}: AssistantMessageProps) {
  const { t } = useTranslation();
  const [isCopied, setIsCopied] = useState(false);
  const hasContent = children !== "" && children !== null && children !== undefined;
  const hasThinking = thinkingText.trim().length > 0;

  useEffect(() => {
    if (!isCopied) return;
    const timeout = window.setTimeout(() => setIsCopied(false), 2000);
    return () => window.clearTimeout(timeout);
  }, [isCopied]);

  async function copyMessage() {
    try {
      await navigator.clipboard.writeText(rawContent);
      setIsCopied(true);
    } catch (error) {
      console.error("Could not copy the assistant message to the clipboard.", error);
    }
  }

  // Think mode opens the panel before text arrives; after that its content
  // alone keeps it visible, so reasoning survives the end of streaming.
  const showPanel =
    !unverifiedWeb && (hasThinking || (isStreaming && showThinking));

  return (
    <div className="group relative flex items-start gap-3 pb-4 text-[15px] leading-relaxed text-primary">
      <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-[var(--bg-muted)] p-1.5">
        <img src={logoIcon} alt="" className="h-full w-full object-contain" />
      </div>
      <div className="min-w-0 flex-1">
        {unverifiedWeb && <UnverifiedWebBadge />}
        {isStreaming && !unverifiedWeb && (
          <div className="mb-2">
            <StreamingTicker
              pipelineStatus={pipelineStatus}
              currentStep={stepText}
              isExtractive={isExtractive}
            />
          </div>
        )}

        <div className="flex flex-col">
          {showPanel && (
            <ThinkingPanel key="thinking-panel" text={thinkingText} />
          )}
          {hasContent && (
            <div className="mb-4 text-[15px] leading-relaxed">{children}</div>
          )}
        </div>
        {!isStreaming && rawContent.length > 0 && (
          <div className="flex items-center gap-1">
            <button
              type="button"
              aria-label={isCopied ? t("message.copied") : t("message.copy")}
              title={isCopied ? t("message.copied") : t("message.copy")}
              onClick={() => void copyMessage()}
              className="rounded-md p-1.5 text-[var(--text-secondary)] transition-colors hover:bg-[var(--bg-muted)] hover:text-[var(--text-primary)]"
            >
              {isCopied ? (
                <Check size={14} aria-hidden="true" />
              ) : (
                <Copy size={14} aria-hidden="true" />
              )}
            </button>
            {isCached && (
              <span className="ml-2 rounded bg-[var(--bg-muted)] px-2 py-0.5 text-[10px] font-semibold uppercase text-[var(--text-tertiary)]">
                {t("message.cached")}
              </span>
            )}
            {onRegenerate && persistedMessageId && (
              <button
                type="button"
                aria-label={t("chat.regenerateResponse")}
                title={t("chat.regenerateResponse")}
                onClick={() => onRegenerate(persistedMessageId)}
                className="rounded-md p-1.5 text-[var(--text-secondary)] opacity-0 transition-opacity group-hover:opacity-100 hover:bg-[var(--bg-muted)] hover:text-[var(--text-primary)] focus:opacity-100"
              >
                <RefreshCw size={13} aria-hidden="true" />
              </button>
            )}
          </div>
        )}
        {!isStreaming && branchNavigation && (
          <BranchNavigation {...branchNavigation} />
        )}
      </div>
    </div>
  );
}

export function Refusal({ children }: { children: ReactNode }) {
  return (
    <p className="text-body italic text-secondary">{children}</p>
  );
}
