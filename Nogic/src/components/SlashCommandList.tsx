import {
  Leaf,
  MessageCircle,
  Search,
  MapPinned,
  Scale,
  type LucideIcon,
} from "lucide-react";

const COMMANDS: ReadonlyArray<{
  command: string;
  description: string;
  icon: LucideIcon;
}> = [
  {
    command: "/add-law",
    description: "Add a custom law PDF to the local library.",
    icon: Scale,
  },
  {
    command: "/add-plant",
    description: "Add a custom plant with provenance to the verified table.",
    icon: Leaf,
  },
  {
    command: '/plant ""',
    description: "Look up a verified plant directly, bypassing the LLM.",
    icon: Search,
  },
  {
    command: '/site ""',
    description: "Fetch site data and a map.",
    icon: MapPinned,
  },
  {
    command: "/help",
    description: "List available commands and their usage.",
    icon: MessageCircle,
  },
];

export function SlashCommandList({
  input,
  onSelect,
}: {
  input: string;
  onSelect: (command: string) => void;
}) {
  const query = input.trim().split(/\s/, 1)[0]?.toLowerCase() ?? "";
  const matches = COMMANDS.filter((item) =>
    item.command.split(/\s/, 1)[0].startsWith(query),
  );
  if (matches.length === 0) return null;

  return (
    <div
      aria-label="Slash commands"
      className="mb-2 rounded-xl border border-[var(--border)] bg-[var(--bg-elevated)] p-2"
    >
      {matches.map(({ command, description, icon: Icon }) => (
        <button
          key={command}
          type="button"
          onClick={() => onSelect(command)}
          className="grid w-full grid-cols-[20px_140px_1fr] items-center gap-2 rounded-lg px-3 py-3 text-left text-sm text-[var(--text-primary)] transition-colors hover:bg-[var(--bg-muted)] focus-visible:bg-[var(--bg-muted)] focus-visible:outline-none"
        >
          <Icon
            size={15}
            aria-hidden="true"
            className="text-[var(--accent)]"
          />
          <span className="font-mono font-medium">{command}</span>
          <span className="text-[var(--text-secondary)]">{description}</span>
        </button>
      ))}
    </div>
  );
}
