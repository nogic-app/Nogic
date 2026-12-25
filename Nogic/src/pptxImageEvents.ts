import type { Dispatch, SetStateAction } from "react";
import type { ChatMessage } from "@/WorkspaceContent.tsx";
import { updateAssistantMessage } from "@/chatStreamUpdates.ts";

export function applyPptxImageRequiredEvent(
  payload: Record<string, unknown>,
  messageId: string | null,
  setMessages: Dispatch<SetStateAction<ChatMessage[]>>,
): void {
  if (
    typeof payload.generation_id !== "string" ||
    payload.generation_id !== messageId ||
    typeof payload.slide_index !== "number" ||
    !Number.isInteger(payload.slide_index) ||
    payload.slide_index < 1 ||
    typeof payload.slide_heading !== "string" ||
    typeof payload.image_description !== "string"
  ) {
    console.error(
      "Received an invalid PPTX image request from the Python sidecar.",
      payload,
    );
    return;
  }
  const imageRequired = {
    generationId: payload.generation_id,
    slideIndex: payload.slide_index,
    slideHeading: payload.slide_heading,
    imageDescription: payload.image_description,
  };
  setMessages((current) =>
    updateAssistantMessage(current, messageId, (message) => ({
      ...message,
      isStreaming: true,
      imageRequired,
    })),
  );
}
