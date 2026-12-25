import type { useHardwareInfo } from "@/hooks/useHardwareInfo";
import type { useWorkspaceChats } from "@/hooks/useWorkspaceChats.ts";
import type { useWorkspaceComposer } from "@/hooks/useWorkspaceComposer.ts";
import type { useWorkspaceMessages } from "@/hooks/useWorkspaceMessages.ts";
import type { useSettings } from "@/contexts/SettingsContext.tsx";
import type { FileAttachment } from "@/components/FilePill.tsx";
import type { SkillTag } from "@/components/Composer.tsx";
import type { ChatModes } from "@/chatModes.ts";

export type WorkspaceHandlerContext = {
  chats: ReturnType<typeof useWorkspaceChats>;
  composer: ReturnType<typeof useWorkspaceComposer>;
  messages: ReturnType<typeof useWorkspaceMessages>;
  settings: Pick<
    ReturnType<typeof useSettings>,
    "activeModel" | "setActiveModel" | "temperature" | "contextWindow" | "modelKeepAlive" | "persona"
  >;
  hardwareInfo: ReturnType<typeof useHardwareInfo>["info"];
  retryRequest: {
    current: {
      content: string;
      modes: ChatModes;
      attachments: FileAttachment[];
      skill: SkillTag | null;
    } | null;
  };
};

export type WorkspaceSendArguments = {
  modes: ChatModes;
  attachments: FileAttachment[];
  skill: SkillTag | null;
  retryContent?: string;
};
