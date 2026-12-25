import { useEffect, useState } from "react";
import {
  ArrowUpRight,
  Bug,
  CircleHelp,
  FileText,
  Newspaper,
  Scale,
  ShieldCheck,
  type LucideIcon,
} from "lucide-react";
import { getVersion } from "@tauri-apps/api/app";
import { Button } from "./ui/button.tsx";
import { useTranslation } from "react-i18next";
import { openUrl } from "@tauri-apps/plugin-opener";
import { writeText } from "@tauri-apps/plugin-clipboard-manager";
import { collectDiagnostics } from "@/diagnostics.ts";
import { DocumentModal } from "./DocumentModal.tsx";
import { SettingsAboutUpdates } from "./SettingsAboutUpdates.tsx";
import logoIcon from "@/assets/logo-icon.png";

const ISSUES_URL = "https://github.com/nogic-app/nogic/issues";
const REPORT_URL_PREFIX = `${ISSUES_URL}/new?body=`;
const MAX_DIAGNOSTICS_CHARS = 4000;
const MAX_REPORT_URL_LENGTH = 8000;
interface AboutLink {
  key: string;
  icon: LucideIcon;
  filePath?: string;
  /** External URL opened in the system browser. */
  url?: string;
}

const LINKS: AboutLink[] = [
  { key: "documentation", icon: FileText, filePath: "docs/DOCUMENTATION.md" },
  { key: "licences", icon: Scale, filePath: "docs/LICENSES.md" },
  {
    key: "thirdPartyLicenses",
    icon: ShieldCheck,
    filePath: "docs/THIRD_PARTY_LICENSES.md",
  },
  { key: "releaseNotes", icon: Newspaper, filePath: "docs/RELEASE_NOTES.md" },
  { key: "reportProblem", icon: Bug, url: ISSUES_URL },
];

const DOCUMENT_TITLE_KEYS: Record<string, string> = {
  "docs/DOCUMENTATION.md": "settings.documentation",
  "docs/LICENSES.md": "settings.licences",
  "docs/THIRD_PARTY_LICENSES.md": "settings.thirdPartyLicenses",
  "docs/RELEASE_NOTES.md": "settings.releaseNotes",
};

export function SettingsAbout({ onOpenChangelog }: { onOpenChangelog?: () => void }) {
  const { t } = useTranslation();
  const [appVersion, setAppVersion] = useState("1.2.0");
  const [activeDocPath, setActiveDocPath] = useState<string | null>(null);
  const [linkError, setLinkError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    void getVersion()
      .then((version) => {
        if (!cancelled) setAppVersion(version);
      })
      .catch((error: unknown) => {
        console.error("Could not read the Nogic app version.", error);
      });

    return () => {
      cancelled = true;
    };
  }, []);

  const openAboutLink = async (link: AboutLink) => {
    setLinkError(null);
    setNotice(null);
    try {
      if (link.key === "reportProblem") {
        await reportProblem();
        return;
      }
      if (link.filePath) {
        setActiveDocPath(link.filePath);
        return;
      }
      if (link.url) await openUrl(link.url);
    } catch (error) {
      console.error(`Could not open ${link.key}.`, error);
      setLinkError(
        t("errors.openTarget", {
          target: t(`settings.${link.key}`),
        }),
      );
    }
  };

  const reportProblem = async () => {
    try {
      const diagnostics = await collectDiagnostics();
      try {
        await writeText(diagnostics);
        setNotice(t("settings.diagnosticsCopied"));
      } catch (error) {
        console.warn("Could not copy diagnostics to the clipboard.", error);
      }

      let truncatedDiagnostics = "";
      let encodedLength = 0;
      let characterCount = 0;
      for (const character of diagnostics) {
        if (characterCount >= MAX_DIAGNOSTICS_CHARS) break;
        const characterLength = encodeURIComponent(character).length;
        if (
          REPORT_URL_PREFIX.length + encodedLength + characterLength >
          MAX_REPORT_URL_LENGTH
        ) {
          break;
        }
        truncatedDiagnostics += character;
        encodedLength += characterLength;
        characterCount += 1;
      }
      const reportUrl =
        `${REPORT_URL_PREFIX}${encodeURIComponent(truncatedDiagnostics)}`;
      await openUrl(reportUrl);
    } catch (err) {
      console.error("Diagnostics Error:", err);
      setNotice(null);
      setLinkError(t("settings.diagnosticsFailed"));
    }
  };

  return (
    <div className="max-w-2xl w-full flex flex-col gap-6">
      <div className="flex items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <img
            src={logoIcon}
            alt="Nogic"
            className="w-12 h-12 rounded-xl shadow-sm"
          />
          <div>
            <p className="text-title font-medium text-[var(--text-primary)]">
              Nogic
            </p>
            <p className="text-meta text-[var(--text-secondary)]">
              <span>{t("settingsAbout.version", { version: appVersion })}</span>
              <span aria-hidden="true"> · </span>
              <button type="button" onClick={onOpenChangelog} className="text-[var(--accent)] underline underline-offset-2">
                {t("settingsAbout.whatsNew")}
              </button>
            </p>
          </div>
        </div>
        <Button
          variant="outline"
          onClick={() => setActiveDocPath("docs/DOCUMENTATION.md")}
          className="h-9 rounded-lg border-[var(--border-strong)] bg-transparent px-4 text-[var(--text-secondary)] hover:bg-[var(--bg-muted)]"
        >
          <CircleHelp size={16} aria-hidden="true" />
          {t("settings.help")}
        </Button>
      </div>

      <p className="mb-3 max-w-[52ch] text-sm text-[var(--text-secondary)]">
        {t("settings.aboutDescription")}
      </p>

      <SettingsAboutUpdates />

      <ul className="w-full divide-y divide-[var(--border)] border-y border-[var(--border)]">
        {LINKS.map((link) => (
          <li key={link.key} className="w-full">
            <button
              type="button"
              onClick={() => void openAboutLink(link)}
              className="group flex w-full items-center justify-between gap-4 py-2.5 text-start text-sec text-[var(--text-primary)] transition-colors duration-[120ms] hover:text-[var(--accent)]"
            >
              <span className="flex items-center gap-2">
                <link.icon size={16} aria-hidden="true" />
                {t(`settings.${link.key}`)}
              </span>
              <span className="flex items-center gap-1 text-meta text-[var(--text-tertiary)] transition-colors duration-[120ms] group-hover:text-[var(--accent)]">
                {t("settings.open")}
                <ArrowUpRight size={14} aria-hidden="true" />
              </span>
            </button>
          </li>
        ))}
      </ul>

      {linkError && (
        <p role="alert" className="text-meta text-[var(--text-secondary)]">
          {linkError}
        </p>
      )}
      {notice && (
        <p role="status" aria-live="polite" className="text-meta text-[var(--text-secondary)]">
          {notice}
        </p>
      )}

      <DocumentModal
        filePath={activeDocPath}
        titleKey={
          activeDocPath
            ? DOCUMENT_TITLE_KEYS[activeDocPath]
            : "settings.documentation"
        }
        onClose={() => setActiveDocPath(null)}
      />

      <p className="text-meta text-[var(--text-tertiary)]">
        {t("settings.copyright")}
      </p>
    </div>
  );
}
