import { isLawSourceArray } from "@/lawSources.ts";
import { isPlantDataArray } from "@/plants.ts";
import { isWebSourceArray } from "@/types/webSources.ts";
import { isMemoTemplateType } from "@/memoTemplates.ts";
import { isWeatherData } from "@/weather.ts";
import {
  isGeneratedFileType,
  isPptxTemplateId,
  isRecord,
  isSiteData,
  type ChatMessage,
} from "@/chatMessageTypes.ts";

/**
 * Map SQLite history rows onto the display shape. The persisted `thinking`
 * column restores the Reasoning panel for messages loaded from disk.
 */
export function toHistoryMessages(rows: ChatMessage[]): ChatMessage[] {
  return rows.map((row) => {
    const message: ChatMessage = { role: row.role, content: row.content };
    if (typeof row.id === "string") message.id = row.id;
    if (typeof row.parent_id === "string" || row.parent_id === null) {
      message.parent_id = row.parent_id;
    }
    if (row.role === "assistant" && typeof row.id === "string") {
      message.persistedId = row.id;
    }
    if (row.sources && row.sources.length > 0) message.sources = row.sources;
    if (row.plant_data && row.plant_data.length > 0) {
      message.plant_data = row.plant_data;
    }
    if (row.web_sources && row.web_sources.length > 0) {
      message.web_sources = row.web_sources;
    }
    if (row.unverified_web === true) message.unverified_web = true;
    if (row.cached === true) message.cached = true;
    if (isSiteData(row.site_data)) {
      message.site_data = row.site_data;
    }
    if (isWeatherData(row.weather_data)) {
      message.weather_data = row.weather_data;
    }
    if (
      typeof row.weather_location === "string" &&
      row.weather_location.trim()
    ) {
      message.weather_location = row.weather_location;
    }
    if (typeof row.file_path === "string" && row.file_path.trim().length > 0) {
      message.file_path = row.file_path;
    }
    if (typeof row.file_size === "number" && row.file_size >= 0) {
      message.file_size = row.file_size;
    }
    if (isGeneratedFileType(row.file_type)) {
      message.file_type = row.file_type;
    }
    if (
      isMemoTemplateType(row.template_type) ||
      isPptxTemplateId(row.template_type)
    ) {
      message.template_type = row.template_type;
    }
    if (
      row.skill === "pdf" ||
      row.skill === "word" ||
      row.skill === "excel" ||
      row.skill === "pptx"
    ) {
      message.skill = row.skill;
    }
    if (typeof row.thinking === "string" && row.thinking.trim().length > 0) {
      message.thinking = row.thinking;
    }
    if (row.attachments && row.attachments.length > 0) {
      message.attachments = row.attachments;
    }
    return message;
  });
}

export function isChatMessageArray(data: unknown): data is ChatMessage[] {
  return (
    Array.isArray(data) &&
    data.every(
      (message) =>
        isRecord(message) &&
        (message.role === "user" || message.role === "assistant") &&
        typeof message.content === "string" &&
        (message.id === undefined || typeof message.id === "string") &&
        (message.parent_id === undefined ||
          message.parent_id === null ||
          typeof message.parent_id === "string") &&
        (message.sources === undefined ||
          message.sources === null ||
          isLawSourceArray(message.sources)) &&
        (message.plant_data === undefined ||
          message.plant_data === null ||
          isPlantDataArray(message.plant_data)) &&
        (message.web_sources === undefined ||
          message.web_sources === null ||
          isWebSourceArray(message.web_sources)) &&
        (message.unverified_web === undefined ||
          typeof message.unverified_web === "boolean") &&
        (message.cached === undefined ||
          typeof message.cached === "boolean") &&
        (message.site_data === undefined ||
          message.site_data === null ||
          isSiteData(message.site_data)) &&
        (message.weather_data === undefined ||
          message.weather_data === null ||
          isWeatherData(message.weather_data)) &&
        (message.weather_location === undefined ||
          message.weather_location === null ||
          typeof message.weather_location === "string") &&
        (message.file_path === undefined || typeof message.file_path === "string") &&
        (message.file_size === undefined ||
          message.file_size === null ||
          (typeof message.file_size === "number" &&
            Number.isInteger(message.file_size) &&
            message.file_size >= 0)) &&
        (message.file_type === undefined ||
          message.file_type === null ||
          isGeneratedFileType(message.file_type)) &&
        (message.template_type === undefined ||
          message.template_type === null ||
          isMemoTemplateType(message.template_type) ||
          isPptxTemplateId(message.template_type)) &&
        (message.thinking === undefined || typeof message.thinking === "string") &&
        (message.step === undefined || typeof message.step === "string") &&
        (message.pipelineStatus === undefined ||
          (isRecord(message.pipelineStatus) &&
            typeof message.pipelineStatus.worker === "string" &&
            typeof message.pipelineStatus.action === "string")) &&
        (message.type === undefined ||
          message.type === "law_upload" ||
          message.type === "plant_upload") &&
        (message.skill === undefined ||
          message.skill === null ||
          message.skill === "pdf" ||
          message.skill === "word" ||
          message.skill === "excel" ||
          message.skill === "pptx") &&
        (message.isEditable === undefined ||
          typeof message.isEditable === "boolean") &&
        (message.attachments === undefined ||
          message.attachments === null ||
          (Array.isArray(message.attachments) &&
            message.attachments.every((file) =>
              isRecord(file) &&
              typeof file.name === "string" &&
              typeof file.path === "string" &&
              typeof file.type === "string" &&
              typeof file.size === "number",
            ))),
    )
  );
}
