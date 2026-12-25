/**
 * Public surface for chat-message shapes, history mapping, and branch walks.
 * Implementations live in `chatMessageTypes`, `chatMessageHistory`, and
 * `chatBranches`; this barrel keeps the historical import path stable.
 */
export { isLawSourceArray } from "@/lawSources.ts";
export type { ChatMessage, PptxTemplateId } from "@/chatMessageTypes.ts";
export {
  isPptxTemplateId,
  isRecord,
  isSiteData,
} from "@/chatMessageTypes.ts";
export { isChatMessageArray, toHistoryMessages } from "@/chatMessageHistory.ts";
export {
  activeBranchMessages,
  latestDescendantLeafId,
  latestMessageId,
  messageNodeId,
  messageSiblings,
} from "@/chatBranches.ts";
