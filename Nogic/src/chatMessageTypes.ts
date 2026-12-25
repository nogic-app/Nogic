import type { SiteAnalysis, SiteData } from "@/components/SiteCard.tsx";
import type { FileAttachment } from "@/components/FilePill.tsx";
import type { SkillTag } from "@/components/Composer.tsx";
import type { GeneratedFileType } from "@/components/GeneratedFileCard.tsx";
import templateRegistry from "@/data/templates/registry.json";
import type { MemoTemplateType } from "@/memoTemplates.ts";
import type { LawSource } from "@/lawSources.ts";
import type { PlantData } from "@/plants.ts";
import type { WebSource } from "@/types/webSources.ts";
import type { WeatherData } from "@/weather.ts";

declare const pptxTemplateIdBrand: unique symbol;
export type PptxTemplateId = string & {
  readonly [pptxTemplateIdBrand]: true;
};

export interface ChatMessage {
  role: "user" | "assistant";
  content: string;
  /** Request ID used for event correlation while streaming. */
  id?: string;
  parent_id?: string | null;
  /** SQLite row ID used for persisted-message operations. */
  persistedId?: string;
  isStreaming?: boolean;
  isFailedMessageRetry?: boolean;
  sources?: LawSource[];
  plant_data?: PlantData[];
  /** Web-mode search results, rendered as favicons and a dropdown. */
  web_sources?: WebSource[];
  /** Marks an answer produced by opt-in search after local RAG found no data. */
  unverified_web?: boolean;
  site_data?: SiteData;
  weather_data?: WeatherData;
  weather_location?: string;
  file_path?: string;
  file_size?: number;
  file_type?: GeneratedFileType;
  template_type?: MemoTemplateType | PptxTemplateId | null;
  /** Streamed and persisted reasoning text (Think/DeepThink). */
  thinking?: string;
  /** True while reasoning chunks are arriving between progress steps. */
  isReasoningStreaming?: boolean;
  cached?: boolean;
  /** Current DeepThink pass label, e.g. "Drafting...". */
  step?: string;
  pipelineStatus?: { worker: string; action: string };
  imageRequired?: {
    generationId: string;
    slideIndex: number;
    slideHeading: string;
    imageDescription: string;
  };
  type?: "law_upload" | "plant_upload";
  attachments?: FileAttachment[];
  skill?: SkillTag;
  isEditable?: boolean;
}

export function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null;
}

export function isSiteAnalysis(value: unknown): value is SiteAnalysis {
  if (
    !isRecord(value) ||
    typeof value.walkability_score !== "number" ||
    typeof value.street_density !== "number" ||
    typeof value.intersection_count !== "number" ||
    typeof value.attribution !== "string" ||
    !isRecord(value.nearby_amenities)
  ) {
    return false;
  }
  return Object.values(value.nearby_amenities).every(
    (count) => typeof count === "number" && Number.isFinite(count),
  );
}

export function isSiteData(value: unknown): value is SiteData {
  return (
    isRecord(value) &&
    typeof value.display_name === "string" &&
    typeof value.lat === "number" &&
    typeof value.lon === "number" &&
    typeof value.type === "string" &&
    typeof value.plants === "string" &&
    typeof value.water === "string" &&
    typeof value.notes === "string" &&
    (value.analysis === undefined || isSiteAnalysis(value.analysis))
  );
}

export function isPptxTemplateId(value: unknown): value is PptxTemplateId {
  return (
    typeof value === "string" &&
    templateRegistry.pptx.some((template) => template.id === value)
  );
}

export function isGeneratedFileType(
  value: unknown,
): value is GeneratedFileType {
  return value === "PDF" || value === "DOCX" || value === "XLSX" ||
    value === "PPTX";
}
