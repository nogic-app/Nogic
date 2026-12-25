import { Droplet, Leaf, Scale } from "lucide-react";
import logoIcon from "@/assets/logo-icon.png";
import { useSettings } from "@/contexts/SettingsContext.tsx";

interface WelcomeScreenProps {
  onPromptSelect: (prompt: string) => void;
  t: (key: string) => string;
}

export function WelcomeScreen({ onPromptSelect, t }: WelcomeScreenProps) {
  const { userName } = useSettings();
  const promptCards = [
    { key: "welcome.prompt1", Icon: Scale },
    { key: "welcome.prompt2", Icon: Leaf },
    { key: "welcome.prompt3", Icon: Droplet },
  ];

  return (
    <section
      className="flex w-full flex-col items-center text-center"
      aria-label={t("welcome.label")}
    >
      <img src={logoIcon} alt="Nogic" className="h-12 w-12 object-contain" />
      <h1 className="mt-6 text-4xl font-semibold text-[var(--text-primary)]">
        {t("welcome.greeting")},{" "}
        {userName.trim() || t("welcome.fallbackName")}.
      </h1>
      <p className="mt-2 max-w-md text-center text-sm text-[var(--text-secondary)]">
        {t("welcome.subtitle")}
      </p>
      <div className="mt-10 flex flex-wrap justify-center gap-4">
        {promptCards.map(({ key, Icon }) => {
          const prompt = t(key);
          return (
            <button
              key={key}
              type="button"
              className="welcome-prompt-card flex w-64 cursor-pointer flex-col items-start rounded-xl border border-[var(--border)] bg-[var(--bg-elevated)] p-4 text-left transition-colors hover:border-[var(--accent)]"
              onClick={() => onPromptSelect(prompt)}
            >
              <span className="rounded-lg bg-[var(--accent-subtle)] p-1.5 text-[var(--accent)]">
                <Icon size={18} aria-hidden="true" />
              </span>
              <span className="mt-3 text-sm text-[var(--text-primary)]">
                {prompt}
              </span>
            </button>
          );
        })}
      </div>
    </section>
  );
}
