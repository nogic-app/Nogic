import { useCallback, useEffect, useRef, useState, type ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { openUrl } from "@tauri-apps/plugin-opener";
import { message } from "@tauri-apps/plugin-dialog";
import { Button } from "@/components/ui/button.tsx";
import logoDark from "@/assets/logo-dark.png";
import { OnboardingLayout, OnboardingModelList } from "./OnboardingParts.tsx";
import { MODEL_CATALOG, type ModelOption } from "@/modelCatalog.ts";
import { useSettings } from "@/contexts/SettingsContext.tsx";
import { useHardwareInfo } from "@/hooks/useHardwareInfo";
import { recommendModels } from "@/modelRecommendations.ts";
import { cn } from "@/lib/utils";
import {
  isCapabilityArray,
  isModelCapabilityResponse,
  parseCapabilities,
} from "@/modelCapabilities.ts";
import { isRecord, requestSidecar } from "@/sidecarRequest.ts";
import { useInstalledModels } from "@/hooks/useInstalledModels";
import { OnboardingRegionStep } from "./OnboardingRegionStep";

const OLLAMA_DOWNLOAD_URL = "https://ollama.com/download";
const STEP_COUNT = 7;

/** get_settings answers with a flat key/value map of strings. */
function isSettingsRecord(value: unknown): value is Record<string, string> {
  return isRecord(value) && Object.values(value).every((item) => typeof item === "string");
}

/**
 * The first-run flag lives in SQLite, not the WebView's localStorage: a
 * reinstall wipes the database but can keep the WebView profile, so a stored
 * flag would silently skip the wizard on a fresh install.
 *
 * The name saved by the wizard is the marker. A missing or blank `userName`
 * means this is a first run.
 */
export async function hasCompletedOnboarding(): Promise<boolean> {
  // The bundled sidecar is a one-file PyInstaller executable; its first launch
  // can take several seconds to unpack, so allow more than the default timeout.
  const stored = await requestSidecar("get_settings", {}, isSettingsRecord, 30000);
  const userName = stored.userName;
  return typeof userName === "string" && userName.trim().length > 0;
}

type OllamaState = "checking" | "running" | "offline";

function isOllamaStatus(value: unknown): value is { status: string } {
  return isRecord(value) && typeof value.status === "string";
}

interface OnboardingWizardProps {
  onFinish: () => void;
}

/**
 * Seven calm steps on first launch, ending with a guide to smart features.
 * No close button — the wizard ends on Finish.
 */
export function OnboardingWizard({ onFinish }: OnboardingWizardProps) {
  const { t } = useTranslation();
  const { activeModel, setActiveModel, userName, setUserName } = useSettings();
  const { info: hardwareInfo } = useHardwareInfo();
  const [step, setStep] = useState(1);
  const [name, setName] = useState(userName);
  const [ollama, setOllama] = useState<OllamaState>("checking");
  const [selectedModel, setSelectedModel] = useState(activeModel ?? "");
  const [capabilities, setCapabilities] = useState<string[] | null>(null);
  const [qualityTier, setQualityTier] = useState<1 | 2 | 3>(1);
  const capabilityRequest = useRef(0);
  const installedModels = useInstalledModels(step === 3);
  const recommendations = recommendModels(
    MODEL_CATALOG,
    hardwareInfo,
    installedModels,
  );

  // Model settings load from SQLite after the first paint; adopt the stored
  // selection once it arrives instead of leaving the list unselected.
  useEffect(() => {
    if (activeModel && !selectedModel) setSelectedModel(activeModel);
  }, [activeModel, selectedModel]);

  // Settings load from SQLite after the first paint, so adopt the stored name
  // once it arrives instead of showing an empty field.
  useEffect(() => {
    if (userName && !name) setName(userName);
  }, [name, userName]);

  const checkOllama = useCallback(async () => {
    setOllama("checking");
    try {
      const value = await requestSidecar(
        "get_ollama_status",
        {},
        isOllamaStatus,
        12000,
      );
      setOllama(value.status !== "offline" ? "running" : "offline");
    } catch (error) {
      console.error("Could not read the Ollama status.", error);
      setOllama("offline");
    }
  }, []);

  useEffect(() => {
    if (step === 2) void checkOllama();
  }, [step, checkOllama]);

  useEffect(() => {
    if (step !== 7) return;
    void requestSidecar(
      "get_model_capabilities",
      {},
      isRecord,
      12000,
    )
      .then((value) => {
        if (isRecord(value) && typeof value.tier === "number") {
          const tier = value.tier === 3 ? 3 : value.tier === 2 ? 2 : 1;
          setQualityTier(tier);
        }
      })
      .catch((error: unknown) => {
        console.error("Could not read quality mode.", error);
      });
  }, [step]);

  const handleSelectModel = useCallback(
    (model: ModelOption) => {
      const requestId = capabilityRequest.current + 1;
      capabilityRequest.current = requestId;
      setSelectedModel(model.name);
      setCapabilities(null);
      setActiveModel(model.name);

      void requestSidecar(
        "get_model_capabilities",
        { model_name: model.name },
        isModelCapabilityResponse,
        12000,
      )
        .then((value) => {
          if (capabilityRequest.current === requestId) {
            setCapabilities(
              isCapabilityArray(value) ? parseCapabilities(value) : null,
            );
          }
        })
        .catch((error: unknown) => {
          if (capabilityRequest.current !== requestId) return;
          console.error("Could not read the model capabilities.", error);
          setCapabilities([]);
        });
    },
    [setActiveModel],
  );

  const trimmedName = name.trim();

  const handleContinue = () => {
    if (step === 1) {
      if (!trimmedName) return;
      setUserName(trimmedName);
    }
    if (step < STEP_COUNT) {
      setStep(step + 1);
      return;
    }
    // Saving the name through SettingsContext writes it to the SQLite settings
    // table, which is what suppresses this wizard on the next launch.
    setUserName(trimmedName);
    onFinish();
  };

  const lacksVision =
    capabilities !== null && !capabilities.includes("vision");

  let content: ReactNode = null;
  let title = t("onboarding.welcomeTitle");
  let description = t("onboarding.welcomeBody");

  if (step === 1) {
    content = (
      <div>
        <label
          htmlFor="onboarding-name"
          className="mt-8 block text-sec text-[var(--text-secondary)]"
        >
          {t("onboarding.nameLabel")}
        </label>
        <input
          id="onboarding-name"
          value={name}
          onChange={(event) => setName(event.target.value)}
          placeholder={t("onboarding.namePlaceholder")}
          autoFocus
          className="mt-2 h-9 w-full rounded-md border border-[var(--border)] bg-[var(--bg-elevated)] px-3 text-body text-[var(--text-primary)] outline-none transition-colors focus:border-[var(--border-strong)]"
        />
      </div>
    );
  } else if (step === 2) {
    title = t("onboarding.ollamaTitle");
    description = t("onboarding.ollamaBody");
    content = (
      <div>
        <div className="mt-6 flex items-center gap-2 text-sec">
          <span
            aria-hidden="true"
            className={cn(
              "h-2 w-2 rounded-full",
              ollama === "running"
                ? "bg-[var(--accent)]"
                : ollama === "offline"
                  ? "bg-[var(--warning)]"
                  : "bg-[var(--text-tertiary)]",
            )}
          />
          <span className="text-[var(--text-secondary)]">
            {ollama === "checking"
              ? t("onboarding.checkingOllama")
              : ollama === "running"
                ? t("onboarding.ollamaRunning")
                : t("onboarding.ollamaOffline")}
          </span>
        </div>
        {ollama === "offline" ? (
          <div className="mt-5">
            <p className="max-w-[46ch] text-sec text-[var(--text-secondary)]">
              {t("onboarding.ollamaOfflineBody")}
            </p>
            <a
              href={OLLAMA_DOWNLOAD_URL}
              onClick={(event) => {
                event.preventDefault();
                void openUrl(OLLAMA_DOWNLOAD_URL).catch((error: unknown) => {
                  console.error("Could not open the Ollama download page.", error);
                  window.open(OLLAMA_DOWNLOAD_URL, "_blank", "noopener,noreferrer");
                });
              }}
              className="mt-4 inline-flex h-11 items-center justify-center rounded-md bg-[var(--accent)] px-6 text-body font-medium text-on-accent transition-opacity hover:opacity-90"
            >
              {t("onboarding.downloadOllama")}
            </a>
            <div className="mt-2">
              <Button variant="ghost" onClick={() => void checkOllama()}>
                {t("onboarding.retry")}
              </Button>
            </div>
          </div>
        ) : null}
      </div>
    );
  } else if (step === 3) {
    title = t("onboarding.modelTitle");
    description = t("onboarding.modelBody");
    content = (
      <div>
        <OnboardingModelList
          hardware={hardwareInfo}
          installedModels={installedModels}
          onSelect={handleSelectModel}
          recommendations={recommendations}
          selectedModel={selectedModel}
        />
        {lacksVision ? (
          <p
            role="status"
            className="mt-4 border-s-2 border-[var(--warning)] ps-3 text-sec text-[var(--warning)]"
          >
            {t("onboarding.visionWarning")}
          </p>
        ) : null}
      </div>
    );
  } else if (step === 4) {
    title = t("onboarding.lawsTitle");
    description = t("onboarding.lawsBody");
    content = (
      <div>
        <p className="mt-6 rounded-lg border border-[var(--border)] bg-[var(--bg-muted)] px-3 py-2 font-mono text-meta text-[var(--text-secondary)]">
          /add-law
        </p>
      </div>
    );
  } else if (step === 5) {
    title = t("onboarding.regionTitle");
    description = t("onboarding.regionBody");
    content = (
      <OnboardingRegionStep
        onConfirm={(region, city) => {
          void requestSidecar("save_setting", {
            key: "default_region",
            value: region,
          }).catch(async (error: unknown) => {
            console.error("Could not save the default region.", error);
            await message("Failed to save region settings. Please try again.", {
              title: "Error",
              kind: "error",
            });
          });
          void requestSidecar("save_setting", {
            key: "default_city",
            value: city,
          }).catch(async (error: unknown) => {
            console.error("Could not save the default city.", error);
            await message("Failed to save region settings. Please try again.", {
              title: "Error",
              kind: "error",
            });
          });
          setStep(6);
        }}
        onSkip={() => setStep(6)}
      />
    );
  } else if (step === 6) {
    title = t("onboarding.step5Title");
    description = t("onboarding.step5Body");
    content = (
      <p className="mt-4 text-meta text-[var(--text-secondary)]">
        {t("onboarding.step5Hint")}
      </p>
    );
  } else {
    const tierLabel =
      qualityTier === 1
        ? t("settings.qualityBasic")
        : qualityTier === 2
          ? t("settings.qualityStandard")
          : t("settings.qualityEnhanced");
    title = t("onboarding.qualityTitle", { tier: tierLabel });
    description =
      qualityTier === 1
        ? t("onboarding.qualityBasic")
        : qualityTier === 2
          ? t("onboarding.qualityStandard")
          : t("onboarding.qualityEnhanced");
    content = null;
  }

  return (
    <OnboardingLayout
      step={step}
      stepCount={STEP_COUNT}
      title={title}
      description={description}
      logo={logoDark}
      continueLabel={
        step === STEP_COUNT
          ? t("onboarding.finish")
          : t("onboarding.continue")
      }
      continueDisabled={step === 1 && !trimmedName}
      onBack={() => setStep(step - 1)}
      onContinue={handleContinue}
    >
      {content}
    </OnboardingLayout>
  );
}
