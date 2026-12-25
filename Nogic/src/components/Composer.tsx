import {
  useEffect,
  useLayoutEffect,
  useRef,
  useState,
  type KeyboardEvent,
  type ReactNode,
} from "react";
import {
  ChevronDown,
  Square,
} from "lucide-react";
import type { ChatModes } from "@/chatModes.ts";
import { useSettings } from "@/contexts/SettingsContext.tsx";
import { useTranslation } from "react-i18next";
import type { FileAttachment } from "./FilePill.tsx";
import { AttachmentCard } from "./AttachmentCard.tsx";
import { ComposerModeToggles } from "./ComposerModeToggles.tsx";
import { ComposerMenu } from "./ComposerMenu.tsx";
import { AttachedSkillPill } from "./AttachedSkillPill.tsx";
import { message, open } from "@tauri-apps/plugin-dialog";
import { invoke } from "@tauri-apps/api/core";

export type SkillTag = "pdf" | "word" | "excel" | "pptx";

interface ComposerProps {
  text: string;
  onTextChange: (value: string) => void;
  attachments: FileAttachment[];
  onAttachmentsChange: (attachments: FileAttachment[]) => void;
  isStreaming: boolean;
  onSend: (
    modes: ChatModes,
    attachments: FileAttachment[],
    skill: SkillTag | null,
  ) => void;
  onStop: () => void;
  modelCapabilities: string[] | null;
  /** False when the active Ollama model reports no thinking capability. */
  supportsThinking: boolean;
  /** Inline notice below the composer (e.g. Ollama offline). */
  notice?: ReactNode;
}

const MAX_LINES = 6;
const ATTACHMENT_EXTENSIONS = [
  "pdf",
  "docx",
  "xlsx",
  "txt",
  "md",
  "jpg",
  "jpeg",
  "png",
  "webp",
  "mp3",
  "wav",
  "m4a",
  "ogg",
];

export function Composer({
  text,
  onTextChange,
  attachments,
  onAttachmentsChange,
  isStreaming,
  onSend,
  onStop,
  modelCapabilities,
  supportsThinking,
  notice,
}: ComposerProps) {
  const { sendWithEnter } = useSettings();
  const { t } = useTranslation();
  const ref = useRef<HTMLTextAreaElement>(null);
  const [isDeepThink, setIsDeepThink] = useState<boolean>(false);
  const [isWeb, setIsWeb] = useState<boolean>(false);
  const [isThink, setIsThink] = useState<boolean>(false);
  const [attachedSkill, setAttachedSkill] = useState<SkillTag | null>(null);

  useEffect(() => {
    if (supportsThinking) return;
    setIsThink(false);
    setIsDeepThink(false);
  }, [supportsThinking]);

  // Auto-grow up to 6 lines, then scroll.
  useLayoutEffect(() => {
    const el = ref.current;
    if (!el) return;
    el.style.height = "auto";
    const lineHeight = parseFloat(getComputedStyle(el).lineHeight) || 22.4;
    const max = lineHeight * MAX_LINES;
    el.style.height = `${Math.min(el.scrollHeight, max)}px`;
    el.style.overflowY = el.scrollHeight > max ? "auto" : "hidden";
  }, [text]);

  const canSend = !isStreaming && (
    text.trim().length > 0 ||
    attachments.length > 0 ||
    attachedSkill !== null
  );

  const send = () => {
    if (!canSend) return;
    onSend(
      {
        think: supportsThinking && isThink,
        deep_think: supportsThinking && isDeepThink,
        web: isWeb,
      },
      attachments,
      attachedSkill,
    );
    onAttachmentsChange([]);
    setAttachedSkill(null);
  };

  const attachFile = async () => {
    try {
      const selected = await open({
        multiple: false,
        filters: [{
          name: "Supported files",
          extensions: ATTACHMENT_EXTENSIONS,
        }],
      });
      if (typeof selected !== "string") return;
      const file = await invoke<{ name: string; size: number; type: string }>("get_file_metadata", {
        filePath: selected,
      });
      onAttachmentsChange([
        ...attachments.filter((item) => item.path !== selected),
        { ...file, path: selected },
      ]);
    } catch (error) {
      console.error("Failed to save the attached file.", error);
      await message(t("errors.saveFile", { error: String(error) }), {
        title: "Error",
        kind: "error",
      });
    }
  };

  const onKeyDown = (e: KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key !== "Enter") return;

    if (sendWithEnter) {
      // Enter sends; Shift+Enter keeps the default newline behaviour.
      if (e.shiftKey) return;
      e.preventDefault();
      send();
      return;
    }

    // Enter inserts a newline; Ctrl+Enter (or Cmd+Enter) sends.
    if (e.ctrlKey || e.metaKey) {
      e.preventDefault();
      send();
    }
  };

  return (
    <div className="w-full">
      <div className="mx-auto w-full max-w-4xl rounded-2xl border border-[var(--border)] bg-[var(--bg-elevated)] p-3 shadow-sm">
        {attachments.length > 0 && (
          <div className="flex flex-wrap gap-2 px-4 pt-3">
            {attachments.map((file) => (
              <AttachmentCard
                key={file.path}
                file={file}
                compact
                onRemove={() => onAttachmentsChange(
                  attachments.filter((item) => item.path !== file.path),
                )}
              />
            ))}
          </div>
        )}
        {attachedSkill && (
          <AttachedSkillPill
            skill={attachedSkill}
            onRemove={() => setAttachedSkill(null)}
          />
        )}
        <textarea
          id="chat-composer"
          ref={ref}
          dir="auto"
          rows={1}
          value={text}
          placeholder={t("composer.placeholder")}
          onChange={(e) => onTextChange(e.target.value)}
          onKeyDown={onKeyDown}
          className="block w-full resize-none bg-transparent px-1 pb-2 pt-1 text-body text-[var(--text-primary)] placeholder:text-[var(--text-tertiary)] focus:outline-none"
        />
        <div className="flex items-center justify-between gap-2">
          <div className="flex min-w-0 items-center gap-1">
            <ComposerMenu
              attachLabel={t("composer.attach")}
              onAttachFile={() => void attachFile()}
              onSelectSkill={setAttachedSkill}
            />
            <ComposerModeToggles
              supportsThinking={supportsThinking}
              isDeepThink={isDeepThink}
              onDeepThinkChange={setIsDeepThink}
              isWeb={isWeb}
              onWebChange={setIsWeb}
            />
          </div>
          <div className="flex shrink-0 items-center gap-1">
            <div className="relative">
              <select
                aria-label={t("composer.reasoningMode")}
                value={supportsThinking && isThink ? "think" : "fast"}
                onChange={(event) => setIsThink(supportsThinking && event.target.value === "think")}
                className={`h-8 cursor-pointer appearance-none rounded-md border ps-2.5 pe-7 text-sec transition-colors focus:outline-none focus-visible:border-[var(--border-strong)] ${
                  supportsThinking && isThink
                    ? "border-[var(--accent)] bg-[var(--accent-subtle)] text-[var(--accent)]"
                    : "border-[var(--border)] bg-transparent text-secondary hover:bg-[var(--bg-muted)] hover:text-primary"
                }`}
              >
                <option value="fast" className="bg-[var(--bg-elevated)] text-[var(--text-primary)]">
                  {t("composer.fastMode")}
                </option>
                <option value="think" disabled={!supportsThinking} className="bg-[var(--bg-elevated)] text-[var(--text-primary)] disabled:opacity-50">{t("composer.thinkMode")}</option>
              </select>
              <ChevronDown
                size={12}
                aria-hidden="true"
                className="pointer-events-none absolute end-2 top-1/2 -translate-y-1/2 text-tertiary"
              />
            </div>
            <button
              type="button"
              aria-label={isStreaming ? t("sidebar.stopGenerating") : t("composer.send")}
              title={isStreaming ? t("sidebar.stopGenerating") : undefined}
              disabled={!isStreaming && !canSend}
              onClick={isStreaming ? onStop : send}
              className={`flex h-9 w-9 shrink-0 items-center justify-center rounded-full transition-opacity hover:opacity-90 disabled:opacity-40 ${
                isStreaming
                  ? "bg-[var(--danger)] text-[var(--on-accent)]"
                  : "bg-[var(--fill)] text-on-accent"
              }`}
            >
              {isStreaming ? (
                <Square size={13} fill="currentColor" aria-hidden="true" />
              ) : (
                <svg width="16" height="16" viewBox="0 0 16 16" fill="none" aria-hidden="true">
                  <path
                    d="M8 13V3M3.5 7.5 8 3l4.5 4.5"
                    stroke="currentColor"
                    strokeWidth="1.5"
                    strokeLinecap="round"
                    strokeLinejoin="round"
                  />
                </svg>
              )}
            </button>
          </div>
        </div>
      </div>
      <p className="mt-2 text-center text-[11px] text-[var(--text-tertiary)]">
        {t("composer.localWebAssurance")}
      </p>
      {notice && <p className="mt-2 text-sec text-secondary">{notice}</p>}
      {attachedSkill && !supportsThinking && (
        <p className="mt-2 text-meta text-[var(--warning)]">
          {t("composer.simpleModelWarning")}
        </p>
      )}
    </div>
  );
}
