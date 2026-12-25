export interface SuggestedModel {
  name: string;
  size: string; // e.g., "4.6 GB", "986 MB"
  capabilities: string[];
  vram?: string;
}

export type WorkerType =
  | "router"
  | "librarian"
  | "architect"
  | "judge"
  | "scout"
  | "scribe";

export type ModelSelectionType = WorkerType | "supervisor";

export type CatalogType =
  | "general"
  | "vision"
  | "tools"
  | "thinking"
  | "embedding"
  | "whisper";

export interface CatalogModel {
  name: string;
  size: string;
  vram: string;
  types: CatalogType[];
}

interface CatalogEntry extends CatalogModel {
  types: CatalogType[];
}

const CATALOG_GROUPS: CatalogEntry[][] = [
  [
    { name: "bonsai-2:2b", size: "0.91 GB", vram: "4 GB", types: ["general"] },
    { name: "lfm3-vl:2b", size: "1.5 GB", vram: "4 GB", types: ["vision"] },
    { name: "bonsai-2:4b", size: "1.6 GB", vram: "4 GB", types: ["general"] },
    { name: "qwen3-vl:2b", size: "1.9 GB", vram: "4 GB", types: ["vision"] },
    { name: "qwen3-vl:4b", size: "3.3 GB", vram: "4 GB tight / 6 GB", types: ["general", "vision"] },
    { name: "qwen3.5:4b", size: "3.3 GB", vram: "6–8 GB", types: ["general", "vision", "thinking"] },
    { name: "bonsai-2:9b", size: "3.2 GB", vram: "6 GB", types: ["general"] },
    { name: "qwen3-vl:8b", size: "6.2 GB", vram: "8 GB", types: ["general", "vision"] },
    { name: "ornith-1.5:9b", size: "6.6 GB", vram: "8 GB (short context)", types: ["general"] },
    { name: "mimo-v2.6:9b", size: "6.6 GB", vram: "8 GB (short context)", types: ["general", "thinking"] },
    { name: "gemma4:12b", size: "7.7 GB", vram: "12 GB", types: ["general"] },
    { name: "bonsai-2:27b", size: "8.3 GB", vram: "12 GB", types: ["general"] },
  ],
  [
    { name: "functiongemma:270m", size: "301 MB", vram: "4 GB", types: ["general", "tools"] },
    { name: "granite4:350m", size: "708 MB", vram: "4 GB", types: ["general"] },
    { name: "qwen2.5:0.5b", size: "398 MB", vram: "4 GB", types: ["general"] },
    { name: "qwen3:0.6b", size: "523 MB", vram: "4 GB", types: ["general", "thinking"] },
    { name: "tev1:0.8b", size: "834 MB", vram: "4 GB", types: ["general"] },
    { name: "bonsai-2:2b", size: "0.91 GB", vram: "4 GB", types: ["general"] },
    { name: "qwen3.5:0.8b", size: "1.0 GB", vram: "4–6 GB", types: ["general", "thinking"] },
    { name: "lfm2.5-thinking:1.2b", size: "731 MB", vram: "4–6 GB", types: ["general", "thinking"] },
    { name: "deepseek-r1:1.5b", size: "1.1 GB", vram: "6 GB", types: ["general", "thinking"] },
    { name: "lfm3:1.7b", size: "1.1 GB", vram: "6 GB", types: ["general"] },
    { name: "qwen3:1.7b", size: "1.4 GB", vram: "4 GB / 6 GB", types: ["general", "thinking"] },
    { name: "qwen3:4b", size: "2.5 GB", vram: "12 GB", types: ["general", "thinking"] },
  ],
  [
    { name: "granite-embedding:30m", size: "63 MB", vram: "4 GB", types: ["embedding"] },
    { name: "embeddinggemma-2:270m", size: "378 MB", vram: "4 GB", types: ["embedding"] },
    { name: "granite-embedding:278m", size: "563 MB", vram: "4 GB", types: ["embedding"] },
    { name: "embeddinggemma", size: "622 MB", vram: "4 GB", types: ["embedding"] },
    { name: "qwen3-embedding:0.6b", size: "639 MB", vram: "4–6 GB", types: ["embedding"] },
    { name: "embeddinggemma-2:440m", size: "714 MB", vram: "4–6 GB", types: ["embedding"] },
    { name: "nomic-embed-text-v2-moe", size: "958 MB", vram: "4–6 GB", types: ["embedding"] },
    { name: "snowflake-arctic-embed2", size: "1.2 GB", vram: "6 GB", types: ["embedding"] },
    { name: "embeddinggemma-2:740m", size: "1.3 GB", vram: "6–8 GB", types: ["embedding"] },
    { name: "qwen3-embedding:4b", size: "2.5 GB", vram: "12 GB", types: ["embedding"] },
  ],
  [
    { name: "qwen3:1.7b", size: "1.4 GB", vram: "4 GB", types: ["general", "thinking"] },
    { name: "qwen2.5-coder:3b", size: "1.9 GB", vram: "4 GB", types: ["general", "tools"] },
    { name: "qwen2.5-coder:7b", size: "4.7 GB", vram: "6–8 GB", types: ["general", "tools"] },
    { name: "granite-code:3b", size: "2.0 GB", vram: "4 GB", types: ["general", "tools"] },
    { name: "granite4:3b", size: "2.1 GB", vram: "4 GB", types: ["general", "tools"] },
    { name: "qwen3:4b", size: "2.5 GB", vram: "4 GB tight / 6 GB", types: ["general", "thinking"] },
    { name: "deepseek-coder:6.7b", size: "3.8 GB", vram: "6 GB", types: ["general", "tools"] },
    { name: "qwen3:8b", size: "5.2 GB", vram: "8 GB", types: ["general", "thinking"] },
    { name: "rnj-1:8b", size: "5.1 GB", vram: "8 GB", types: ["general"] },
    { name: "deepseek-coder-v2:16b", size: "8.9 GB", vram: "12 GB", types: ["general", "tools"] },
    { name: "qwen2.5-coder:14b", size: "9.0 GB", vram: "12 GB tight", types: ["general", "tools"] },
    { name: "qwen3:14b", size: "9.3 GB", vram: "12 GB tight", types: ["general", "thinking"] },
  ],
  [
    { name: "qwen3:0.6b", size: "523 MB", vram: "4 GB", types: ["general", "thinking"] },
    { name: "sam860/qwen3-reranker:0.6b-Q8_0", size: "639 MB", vram: "4 GB", types: ["general"] },
    { name: "gemma3:1b", size: "815 MB", vram: "4 GB", types: ["general"] },
    { name: "tev1:0.8b", size: "834 MB", vram: "4 GB", types: ["general"] },
    { name: "qwen2.5:1.5b", size: "986 MB", vram: "4 GB", types: ["general"] },
    { name: "qwen3.5:0.8b", size: "1.0 GB", vram: "4–6 GB", types: ["general", "thinking"] },
    { name: "sam860/qwen3-reranker:0.6b-F16", size: "1.2 GB", vram: "6 GB", types: ["general"] },
    { name: "qwen3:1.7b", size: "1.4 GB", vram: "6 GB", types: ["general", "thinking"] },
    { name: "bonsai-2:4b", size: "1.6 GB", vram: "6 GB", types: ["general"] },
    { name: "qwen3:4b", size: "2.5 GB", vram: "8–12 GB", types: ["general", "thinking"] },
    { name: "qwen3.5:2b", size: "2.7 GB", vram: "12 GB", types: ["general", "thinking"] },
    { name: "gemma3:4b", size: "3.3 GB", vram: "12 GB", types: ["general", "vision"] },
  ],
  [
    { name: "lfm3-vl:2b", size: "1.5 GB", vram: "4 GB", types: ["vision"] },
    { name: "minicpm-v", size: "1.6 GB", vram: "4 GB", types: ["vision"] },
    { name: "moondream", size: "1.7 GB", vram: "4 GB", types: ["vision"] },
    { name: "qwen3-vl:2b", size: "1.9 GB", vram: "4 GB", types: ["vision"] },
    { name: "qwen2.5vl:3b", size: "3.2 GB", vram: "6 GB", types: ["vision"] },
  ],
  [
    { name: "tiny", size: "31 MiB", vram: "4 GB", types: ["whisper"] },
    { name: "base", size: "142 MiB", vram: "4 GB", types: ["whisper"] },
    { name: "small", size: "466 MB", vram: "4 GB", types: ["whisper"] },
    { name: "medium", size: "514 MiB", vram: "6 GB", types: ["whisper"] },
    { name: "large-v3", size: "2.9 GiB", vram: "12 GB", types: ["whisper"] },
  ],
];

function buildModelCatalog(groups: CatalogEntry[][]): CatalogModel[] {
  const models = new Map<string, CatalogModel>();
  for (const group of groups) {
    for (const model of group) {
      const current = models.get(model.name);
      if (!current) {
        models.set(model.name, { ...model });
        continue;
      }

      current.types = [...new Set([...current.types, ...model.types])];
      if (!current.vram.split(" / ").includes(model.vram)) {
        current.vram = `${current.vram} / ${model.vram}`;
      }
    }
  }
  return [...models.values()];
}

export const MODEL_CATALOG = buildModelCatalog(CATALOG_GROUPS);

export const SUGGESTIONS: Record<"supervisor" | WorkerType, SuggestedModel[]> = {
  supervisor: [
    { name: "qwen3.5:4b", size: "3.3 GB", vram: "6–8 GB", capabilities: ["VISION", "TOOLS", "THINKING"] },
    { name: "gemma4:e4b", size: "6.6 GB", vram: "8-11 GB", capabilities: ["VISION", "TOOLS", "THINKING", "AUDIO"] },
    { name: "llama3.2:3b", size: "2.0 GB", capabilities: ["TOOLS", "THINKING"] },
    { name: "qwen2.5:7b", size: "4.7 GB", capabilities: ["TOOLS", "THINKING"] },
    { name: "gemma2:9b", size: "5.4 GB", capabilities: ["TOOLS", "THINKING"] }
  ],
  router: [
    { name: "qwen3:1.7b", size: "1.4 GB", capabilities: ["TOOLS", "THINKING"] },
    { name: "tinyllama", size: "638 MB", capabilities: ["TOOLS"] },
    { name: "stablelm2:1.6b", size: "983 MB", capabilities: ["TOOLS"] },
    { name: "qwen2:1.5b", size: "1.8 GB", capabilities: ["TOOLS"] },
    { name: "smollm:1.7b", size: "1.0 GB", capabilities: ["TOOLS"] }
  ],
  librarian: [
    { name: "nomic-embed-text", size: "274 MB", capabilities: [] },
    { name: "mxbai-embed-large", size: "670 MB", capabilities: [] },
    { name: "snowflake-arctic-embed", size: "669 MB", capabilities: [] },
    { name: "all-minilm", size: "46 MB", capabilities: [] },
    { name: "bge-m3", size: "1.2 GB", capabilities: [] }
  ],
  architect: [
    { name: "qwen2.5-coder:7b", size: "4.7 GB", capabilities: ["TOOLS"] },
    { name: "deepseek-coder:1.3b", size: "776 MB", capabilities: ["TOOLS"] },
    { name: "starcoder2:3b", size: "1.7 GB", capabilities: ["TOOLS"] },
    { name: "codegemma:2b", size: "1.6 GB", capabilities: ["TOOLS"] },
    { name: "qwen2.5-coder:7b", size: "4.7 GB", capabilities: ["TOOLS"] }
  ],
  judge: [
    { name: "qwen3:4b", size: "2.5 GB", capabilities: ["TOOLS", "THINKING"] },
    { name: "qwen3:0.6b", size: "523 MB", capabilities: [] },
    { name: "qwen2.5:0.5b", size: "398 MB", capabilities: [] },
    { name: "smollm:360m", size: "200 MB", capabilities: [] },
    { name: "smollm:135m", size: "100 MB", capabilities: [] },
    { name: "qwen2:0.5b", size: "400 MB", capabilities: [] }
  ],
  scout: [
    { name: "lfm3-vl:2b", size: "1.5 GB", capabilities: ["VISION"] },
    { name: "minicpm-v", size: "1.6 GB", capabilities: ["VISION"] },
    { name: "moondream", size: "1.7 GB", capabilities: ["VISION"] },
    { name: "qwen3-vl:2b", size: "1.9 GB", capabilities: ["VISION"] },
    { name: "qwen2.5vl:3b", size: "3.2 GB", capabilities: ["VISION"] }
  ],
  scribe: [
    { name: "tiny", size: "31 MiB", capabilities: ["SPEECH"] },
    { name: "base", size: "142 MiB", capabilities: ["SPEECH"] },
    { name: "small", size: "466 MB", capabilities: ["SPEECH"] },
    { name: "medium", size: "514 MiB", capabilities: ["SPEECH"] },
    { name: "large-v3", size: "2.9 GiB", capabilities: ["SPEECH"] }
  ]
};
