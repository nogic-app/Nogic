// Scribe uses faster-whisper naming: tiny/base/small/medium/large-v3. Do NOT use whisper.cpp quantized names (tiny-q5_1, base-q8_0, etc.) — those were deprecated in V1.3.

export type HardwareTier = "cpu" | "4gb" | "6gb" | "8gb" | "12gb" | "16gb";

export interface WorkerAssignment {
  supervisor: string | null;
  router: string | null;
  architect: string | null;
  judge: string | null;
  scout: string | null;
  librarian: string | null;
  scribe: string | null;
}

export interface ComboPreset {
  id: string;
  name: string;
  philosophy: string;
  bestFor: string;
  tier: HardwareTier;
  workers: WorkerAssignment;
  estimatedVramGb: number;
  maxParallelVramGb: number;
  estimatedGenerationSec: [number, number];
}

type ComboInput = Omit<ComboPreset, "workers"> & {
  workers: Omit<WorkerAssignment, "librarian" | "scribe">;
};

function combo(input: ComboInput): ComboPreset {
  return {
    ...input,
    workers: {
      ...input.workers,
      librarian: "nomic-embed-text",
      scribe: "tiny",
    },
  };
}

export const COMBOS: ComboPreset[] = [
  // ===== CPU (no GPU) =====
  combo({
    id: "cpu_ultra_fast", name: "Ultra-Fast CPU",
    philosophy: "Speed-first. Everything tiny so CPU inference stays fast.",
    bestFor: "Users who just want a working PPTX quickly.", tier: "cpu",
    workers: { supervisor: "qwen3.5:3b", router: "qwen3:0.6b", architect: "qwen2.5-coder:1.5b", judge: "qwen3:0.6b", scout: "lfm3-vl:2b" },
    estimatedVramGb: 2, maxParallelVramGb: 2, estimatedGenerationSec: [60, 120],
  }),
  combo({
    id: "cpu_quality", name: "Quality CPU",
    philosophy: "Content-first. Slightly bigger models for better reasoning.",
    bestFor: "Users willing to wait 90-120s for better content.", tier: "cpu",
    workers: { supervisor: "phi3:latest", router: "qwen3:0.6b", architect: "qwen2.5-coder:3b", judge: "qwen3:1.7b", scout: "lfm3-vl:2b" },
    estimatedVramGb: 2.3, maxParallelVramGb: 2.3, estimatedGenerationSec: [90, 150],
  }),
  combo({
    id: "cpu_chart_focused", name: "CPU Chart Specialist",
    philosophy: "No vision (too slow on CPU). Invest in better chart code.",
    bestFor: "Users who care about charts, not image analysis.", tier: "cpu",
    workers: { supervisor: "qwen3.5:3b", router: "qwen3:0.6b", architect: "qwen2.5-coder:3b", judge: "qwen3:1.7b", scout: null },
    estimatedVramGb: 2, maxParallelVramGb: 2, estimatedGenerationSec: [70, 120],
  }),
  // ===== 4GB =====
  combo({
    id: "4gb_balanced", name: "Balanced 4GB",
    philosophy: "Strong workers, acceptable supervisor. Sequential loading.",
    bestFor: "Most 4GB users.", tier: "4gb",
    workers: { supervisor: "qwen3.5:4b", router: "d3:2b", architect: "qwen3.5:4b", judge: "d3:4b", scout: "lfm3-vl:2b" },
    estimatedVramGb: 2.5, maxParallelVramGb: 2.8, estimatedGenerationSec: [40, 60],
  }),
  combo({
    id: "4gb_supervisor_first", name: "Supervisor-First 4GB",
    philosophy: "phi3-mini as supervisor for better orchestration. Smaller workers.",
    bestFor: "Users who value orchestration quality over worker power.", tier: "4gb",
    workers: { supervisor: "phi3:latest", router: "qwen3:0.6b", architect: "qwen2.5-coder:3b", judge: "qwen3:1.7b", scout: "lfm3-vl:2b" },
    estimatedVramGb: 2.3, maxParallelVramGb: 2.6, estimatedGenerationSec: [40, 55],
  }),
  combo({
    id: "4gb_architect_first", name: "Architect-First 4GB",
    philosophy: "7B architect for excellent charts. Smaller supervisor.",
    bestFor: "Users who generate chart-heavy decks.", tier: "4gb",
    workers: { supervisor: "qwen3.5:3b", router: "qwen3:0.6b", architect: "qwen2.5-coder:7b", judge: "qwen3:1.7b", scout: "lfm3-vl:2b" },
    estimatedVramGb: 4.5, maxParallelVramGb: 4.5, estimatedGenerationSec: [50, 75],
  }),
  combo({
    id: "4gb_vision_first", name: "Vision-First 4GB",
    philosophy: "Bigger Scout for site photos. Weaker charts.",
    bestFor: "Users analyzing site photos more than generating charts.", tier: "4gb",
    workers: { supervisor: "qwen3.5:3b", router: "qwen3:0.6b", architect: "qwen2.5-coder:1.5b", judge: "qwen3:1.7b", scout: "lfm3-vl:3b" },
    estimatedVramGb: 2, maxParallelVramGb: 2, estimatedGenerationSec: [45, 65],
  }),
  // ===== 6GB =====
  combo({
    id: "6gb_balanced", name: "Balanced 6GB",
    philosophy: "All workers at 3-4B. Some parallel execution.",
    bestFor: "Most 6GB users.", tier: "6gb",
    workers: { supervisor: "qwen3.5:4b", router: "qwen3:1.7b", architect: "qwen2.5-coder:4b", judge: "d3:4b", scout: "lfm3-vl:2b" },
    estimatedVramGb: 2.5, maxParallelVramGb: 3.6, estimatedGenerationSec: [35, 50],
  }),
  combo({
    id: "6gb_power_balanced", name: "Power Balanced 6GB",
    philosophy: "7B architect for excellent charts. Strong judge.",
    bestFor: "Users who prioritize document quality over speed.", tier: "6gb",
    workers: { supervisor: "phi3:latest", router: "qwen3:1.7b", architect: "qwen2.5-coder:7b", judge: "qwen3:3b", scout: "lfm3-vl:2b" },
    estimatedVramGb: 4.5, maxParallelVramGb: 4.5, estimatedGenerationSec: [40, 60],
  }),
  combo({
    id: "6gb_parallel", name: "Parallel Workers 6GB",
    philosophy: "Supervisor + Architect stay loaded together. Faster switches.",
    bestFor: "Users who generate many decks per session.", tier: "6gb",
    workers: { supervisor: "qwen3.5:3b", router: "qwen3:0.6b", architect: "qwen2.5-coder:3b", judge: "qwen3:1.7b", scout: "lfm3-vl:2b" },
    estimatedVramGb: 2, maxParallelVramGb: 4, estimatedGenerationSec: [30, 45],
  }),
  // ===== 8GB =====
  combo({
    id: "8gb_balanced", name: "Balanced 8GB",
    philosophy: "Your default stack. Strong supervisor, capable workers.",
    bestFor: "Most 8GB users.", tier: "8gb",
    workers: { supervisor: "qwen3.5:4b", router: "qwen3:1.7b", architect: "qwen2.5-coder:7b", judge: "qwen3:4b", scout: "lfm3-vl:2b" },
    estimatedVramGb: 2.5, maxParallelVramGb: 5, estimatedGenerationSec: [25, 45],
  }),
  combo({
    id: "8gb_max_quality", name: "Max Quality 8GB",
    philosophy: "7B supervisor + 7B architect (loaded separately). Best content.",
    bestFor: "Users who prioritize output quality over speed.", tier: "8gb",
    workers: { supervisor: "qwen3.5:7b", router: "qwen3:1.7b", architect: "qwen2.5-coder:7b", judge: "qwen3:3b", scout: "lfm3-vl:2b" },
    estimatedVramGb: 4.5, maxParallelVramGb: 4.5, estimatedGenerationSec: [40, 65],
  }),
  combo({
    id: "8gb_fast_parallel", name: "Fast Parallel 8GB",
    philosophy: "All models fit in parallel. Fastest generation.",
    bestFor: "Users who value speed over maximum quality.", tier: "8gb",
    workers: { supervisor: "qwen3.5:4b", router: "qwen3:1.7b", architect: "qwen2.5-coder:3b", judge: "qwen3:1.7b", scout: "lfm3-vl:2b" },
    estimatedVramGb: 2.5, maxParallelVramGb: 5.6, estimatedGenerationSec: [15, 30],
  }),
  combo({
    id: "8gb_vision_specialist", name: "Vision Specialist 8GB",
    philosophy: "Bigger Scout. Better site photo analysis and image ranking.",
    bestFor: "Users who analyze site photos more than generating charts.", tier: "8gb",
    workers: { supervisor: "qwen3.5:4b", router: "qwen3:1.7b", architect: "qwen2.5-coder:3b", judge: "qwen3:1.7b", scout: "lfm3-vl:4b" },
    estimatedVramGb: 2.5, maxParallelVramGb: 5.6, estimatedGenerationSec: [25, 45],
  }),
  // ===== 12GB =====
  combo({
    id: "12gb_balanced", name: "Balanced 12GB",
    philosophy: "All 7B/3B models. Parallel execution where possible.",
    bestFor: "Most 12GB users.", tier: "12gb",
    workers: { supervisor: "qwen3.5:7b", router: "qwen3:3b", architect: "qwen2.5-coder:7b", judge: "qwen3:3b", scout: "lfm3-vl:3b" },
    estimatedVramGb: 4.5, maxParallelVramGb: 8.5, estimatedGenerationSec: [20, 35],
  }),
  combo({
    id: "12gb_max_quality", name: "Max Quality 12GB",
    philosophy: "Largest models that fit. Best quality, slower.",
    bestFor: "Users who want the absolute best output.", tier: "12gb",
    workers: { supervisor: "qwen3.5:8b", router: "qwen3:3b", architect: "qwen2.5-coder:7b", judge: "qwen3:4b", scout: "lfm3-vl:4b" },
    estimatedVramGb: 5, maxParallelVramGb: 7, estimatedGenerationSec: [30, 50],
  }),
  combo({
    id: "12gb_fast_parallel", name: "Fast Parallel 12GB",
    philosophy: "Everything fits in parallel. Maximum speed.",
    bestFor: "Users who generate many decks per hour.", tier: "12gb",
    workers: { supervisor: "qwen3.5:4b", router: "qwen3:1.7b", architect: "qwen2.5-coder:4b", judge: "qwen3:3b", scout: "lfm3-vl:3b" },
    estimatedVramGb: 2.5, maxParallelVramGb: 10.4, estimatedGenerationSec: [12, 22],
  }),
  // ===== 16GB =====
  combo({
    id: "16gb_balanced", name: "Balanced 16GB",
    philosophy: "14B supervisor + strong workers. Excellent orchestration.",
    bestFor: "Power users who want the best content.", tier: "16gb",
    workers: { supervisor: "qwen3.5:14b", router: "qwen3:3b", architect: "qwen2.5-coder:7b", judge: "qwen3:4b", scout: "lfm3-vl:4b" },
    estimatedVramGb: 8.5, maxParallelVramGb: 10.5, estimatedGenerationSec: [20, 40],
  }),
  combo({
    id: "16gb_max_quality", name: "Max Quality 16GB",
    philosophy: "14B supervisor + 7B architect. Best possible quality.",
    bestFor: "Users who generate professional decks.", tier: "16gb",
    workers: { supervisor: "qwen3.5:14b", router: "qwen3:3b", architect: "qwen2.5-coder:7b", judge: "qwen3:4b", scout: "lfm3-vl:4b" },
    estimatedVramGb: 8.5, maxParallelVramGb: 8.5, estimatedGenerationSec: [35, 55],
  }),
  combo({
    id: "16gb_vision_max", name: "Vision Max 16GB",
    philosophy: "Largest Scout for exceptional site analysis. Excellent charts.",
    bestFor: "Users who do heavy site analysis.", tier: "16gb",
    workers: { supervisor: "qwen3.5:7b", router: "qwen3:3b", architect: "qwen2.5-coder:7b", judge: "qwen3:4b", scout: "lfm3-vl:4b" },
    estimatedVramGb: 4.5, maxParallelVramGb: 7, estimatedGenerationSec: [25, 45],
  }),
];
