import { Info } from "lucide-react";
import { useTranslation } from "react-i18next";
import { message as showMessage } from "@tauri-apps/plugin-dialog";
import { useState } from "react";
import { useSettings } from "@/contexts/SettingsContext.tsx";
import { lawSourceLabel } from "@/lawSources.ts";
import { ChatFileCard } from "@/components/ChatFileCard.tsx";
import { AssistantMessage, UserMessage } from "@/components/Message.tsx";
import { Markdown } from "@/components/Markdown.tsx";
import { SourceFooter } from "@/components/SourceFooter.tsx";
import { LawUploadCard } from "@/components/LawUploadCard.tsx";
import { PlantUploadCard } from "@/components/PlantUploadCard.tsx";
import { PlantResults } from "@/components/PlantResults.tsx";
import { PlantComparison } from "@/components/PlantComparison.tsx";
import { SiteCard } from "@/components/SiteCard.tsx";
import { WeatherCard } from "@/components/WeatherCard.tsx";
import { WebSources } from "@/components/WebSources.tsx";
import { AttachmentCard } from "@/components/AttachmentCard.tsx";
import { ImageRequiredCard } from "@/components/ImageRequiredCard.tsx";
import {
  latestDescendantLeafId,
  messageNodeId,
  messageSiblings,
  type ChatMessage,
} from "@/WorkspaceContent.tsx";
import type { SkillTag } from "@/components/Composer.tsx";
import type { MemoTemplateType } from "@/memoTemplates.ts";
import { requestSidecar } from "@/sidecarRequest.ts";
import type { PlantData } from "@/plants.ts";

function isLawPdfPath(value: unknown): value is string {
  return typeof value === "string" && value.trim().length > 0;
}

interface ChatConversationProps {
  messages: ChatMessage[];
  branchMessages: ChatMessage[];
  isStreaming: boolean;
  editingMessageId: string | null;
  isThinkMode: boolean;
  isExtractive: boolean;
  onRetry: (
    prompt: string,
    skill: SkillTag,
    templateType?: MemoTemplateType | null,
    failedMessageId?: string,
  ) => void | Promise<void>;
  onEditMessage: (messageId: string, content: string) => Promise<void>;
  onEditingMessageChange: (messageId: string | null) => void;
  onRegenerateMessage: (messageId: string) => Promise<void>;
  onSelectBranch: (leafId: string) => void;
  onOpenPdf: (
    filePath: string,
    page: number,
    country: string,
    citationIndex: number,
    citationCount: number,
  ) => void;
}

export function ChatConversation({
  messages,
  branchMessages,
  isStreaming,
  editingMessageId,
  isThinkMode,
  isExtractive,
  onRetry,
  onEditMessage,
  onEditingMessageChange,
  onRegenerateMessage,
  onSelectBranch,
  onOpenPdf,
}: ChatConversationProps) {
  const { showSources } = useSettings();
  const { t } = useTranslation();
  const [selectedPlants, setSelectedPlants] = useState<PlantData[]>([]);
  const [comparisonOpen, setComparisonOpen] = useState(false);

  function togglePlant(plant: PlantData, selected: boolean) {
    setSelectedPlants((current) =>
      selected
        ? current.some((item) => item.id === plant.id)
          ? current
          : [...current, plant]
        : current.filter((item) => item.id !== plant.id),
    );
  }
  return (
    <>
      {(messages || []).map((message, index) => {
    const key = message.id ?? `${message.role}-${index}`;
    const isUnverifiedWeb = message.unverified_web === true;
    const hasLawSources = (message.sources?.length ?? 0) > 0;
    const siblings = messageSiblings(branchMessages, message);
    const messageId = messageNodeId(message);
    const siblingIndex = siblings.findIndex(
      (sibling) => messageNodeId(sibling) === messageId,
    );
    const branchNavigation =
      !isStreaming && siblings.length > 1 && siblingIndex >= 0
        ? {
            current: siblingIndex + 1,
            total: siblings.length,
            onPrevious: () => selectSibling(siblingIndex - 1),
            onNext: () => selectSibling(siblingIndex + 1),
          }
        : undefined;
    function selectSibling(index: number) {
      const sibling = siblings[index];
      const siblingId = sibling ? messageNodeId(sibling) : null;
      if (!siblingId) return;
      onSelectBranch(
        latestDescendantLeafId(branchMessages, siblingId) ?? siblingId,
      );
    }

    if (message.type === "law_upload") {
      return <LawUploadCard key={key} />;
    }
    if (message.type === "plant_upload") {
      return <PlantUploadCard key={key} />;
    }
    if (message.role === "user") {
      return (
        <UserMessage
          key={key}
          content={message.content}
          isEditing={message.id === editingMessageId}
          onEditingChange={(isEditing) =>
            onEditingMessageChange(isEditing ? message.id ?? null : null)
          }
          branchNavigation={branchNavigation}
          onSave={
            message.id && message.isEditable !== false
              ? (content) => onEditMessage(message.id ?? "", content)
              : undefined
          }
        >
          <Markdown>{message.content}</Markdown>
          {message.skill && (
            <span className="mt-2 inline-flex items-center rounded-md bg-[var(--accent-subtle)] px-2 py-1 text-meta font-medium text-[var(--accent)]">
              {message.skill === "pdf"
                ? "📄 PDF Report"
                : message.skill === "word"
                  ? "📝 Word Document"
                  : message.skill === "pptx"
                    ? "Presentation Deck"
                    : "📊 Excel Document"}
            </span>
          )}
          {message.attachments && message.attachments.length > 0 && (
            <div className="mt-2 grid gap-2">
              {message.attachments.map((file) => (
                <AttachmentCard key={`${file.path}-${file.name}`} file={file} />
              ))}
            </div>
          )}
        </UserMessage>
      );
    }
    const previousMessage = messages[index - 1];
    const previousUser =
      previousMessage?.role === "user" ? previousMessage : undefined;
    return (
      <div key={key}>
        <AssistantMessage
          isStreaming={
            message.isStreaming ??
            (isStreaming && index === messages.length - 1)
          }
          thinkingText={message.thinking}
          stepText={message.step}
          showThinking={isThinkMode}
          isExtractive={isExtractive}
          pipelineStatus={message.pipelineStatus}
          rawContent={message.content}
          persistedMessageId={message.persistedId}
          isCached={message.cached === true}
          unverifiedWeb={isUnverifiedWeb}
          branchNavigation={branchNavigation}
          onRegenerate={
            index === messages.length - 1 && message.persistedId
              ? (messageId) => void onRegenerateMessage(messageId)
              : undefined
          }
        >
          {message.weather_data ? (
            <WeatherCard
              data={message.weather_data}
              location={message.weather_location ?? ""}
            />
          ) : message.content ? (
            <Markdown>{message.content}</Markdown>
          ) : null}
          {!isUnverifiedWeb && (
            <ChatFileCard
              message={message}
              previousUser={previousUser}
              showErrorCard={!(isStreaming && index === messages.length - 1)}
              onRetry={onRetry}
            />
          )}
          {message.imageRequired && (
            <ImageRequiredCard
              generationId={message.imageRequired.generationId}
              slideIndex={message.imageRequired.slideIndex}
              heading={message.imageRequired.slideHeading}
              description={message.imageRequired.imageDescription}
            />
          )}
        </AssistantMessage>
        {!isUnverifiedWeb && message.site_data && (
          <SiteCard data={message.site_data} />
        )}
        {!isUnverifiedWeb &&
          message.plant_data &&
          message.plant_data.length > 0 && (
          <PlantResults
            plants={message.plant_data}
            selectedPlants={selectedPlants}
            onSelectionChange={togglePlant}
            onCompare={() => setComparisonOpen(true)}
          />
        )}
        {!isUnverifiedWeb &&
          message.web_sources &&
          message.web_sources.length > 0 && (
          <WebSources sources={message.web_sources} />
        )}
        {!isUnverifiedWeb &&
          showSources &&
          message.sources &&
          message.sources.length > 0 && (
          <SourceFooter
            label="Sources"
            items={message.sources.map((source, sourceIndex) => ({
              label: lawSourceLabel(source),
              onClick: async () => {
                try {
                  const filePath = await requestSidecar(
                    "get_law_pdf_path",
                    {
                      law_name: source.law_name,
                      country: source.country ?? "MA",
                    },
                    isLawPdfPath,
                  );
                  onOpenPdf(
                    filePath,
                    source.page_num,
                    source.country ?? "MA",
                    sourceIndex + 1,
                    message.sources?.length ?? 1,
                  );
                } catch (error) {
                  console.error("Could not open the PDF file.", error);
                  await showMessage("Could not open the PDF file.", {
                    title: "Error",
                    kind: "error",
                  });
                }
              },
            }))}
          />
        )}
        {hasLawSources && (
          <div className="flex items-center gap-1.5 mt-2 text-[11px] text-[var(--text-tertiary)] italic">
            <Info className="w-3 h-3" aria-hidden="true" />
            <span>{t("disclaimer.lawAccuracy")}</span>
          </div>
        )}
      </div>
    );
      })}
      {comparisonOpen && selectedPlants.length >= 2 && (
        <PlantComparison
          plants={selectedPlants}
          onClose={() => setComparisonOpen(false)}
        />
      )}
    </>
  );
}
