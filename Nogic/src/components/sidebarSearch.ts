import type { Dispatch, MutableRefObject, SetStateAction } from "react";
import { isMessageSearchResult, type MessageSearchResult } from "../sidebarData.ts";
import { requestSidecar } from "@/sidecarRequest.ts";

interface MessageSearchOptions {
  query: string;
  isOpen: boolean;
  version: number;
  currentVersion: MutableRefObject<number>;
  setResults: Dispatch<SetStateAction<MessageSearchResult[] | null>>;
  setFailed: Dispatch<SetStateAction<boolean>>;
}

export function scheduleMessageSearch({
  query,
  isOpen,
  version,
  currentVersion,
  setResults,
  setFailed,
}: MessageSearchOptions): number | null {
  if (!isOpen || query.length < 2) {
    setResults(null);
    setFailed(false);
    return null;
  }
  setResults(null);
  setFailed(false);
  return window.setTimeout(() => {
    void requestSidecar<MessageSearchResult[]>(
      "search_messages",
      { query },
      (value): value is MessageSearchResult[] =>
        Array.isArray(value) && value.every(isMessageSearchResult),
    )
      .then((results) => {
        if (currentVersion.current === version) setResults(results);
      })
      .catch((error: unknown) => {
        console.error(
          "Failed to search message content through the Python sidecar.",
          error,
        );
        if (currentVersion.current === version) setFailed(true);
      });
  }, 300);
}
