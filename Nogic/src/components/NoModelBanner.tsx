import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { AlertCircle } from "lucide-react";
import { requestSidecar } from "@/sidecarRequest";
import { useSettings } from "@/contexts/SettingsContext";
import { Button } from "./ui/button";

interface CapabilityResponse {
  model: string;
  available: boolean;
  error?: string;
}

function isCapabilityResponse(value: unknown): value is CapabilityResponse {
  if (!value || typeof value !== "object") return false;
  const r = value as Record<string, unknown>;
  return typeof r.model === "string" && typeof r.available === "boolean";
}

export function NoModelBanner({ onOpenSettings }: { onOpenSettings?: () => void }) {
  const { t } = useTranslation();
  const { activeModel } = useSettings();
  const activeSupervisor = activeModel?.trim() || null;
  const [unavailable, setUnavailable] = useState(false);

  useEffect(() => {
    if (!activeSupervisor) {
      setUnavailable(true);
      return;
    }
    requestSidecar<CapabilityResponse>(
      "get_model_capabilities",
      { model_name: activeSupervisor },
      isCapabilityResponse,
    )
      .then((res) => setUnavailable(res ? !res.available : false))
      .catch(() => setUnavailable(false));
  }, [activeSupervisor]);

  if (!unavailable) return null;

  return (
    <div
      role="status"
      className="flex items-center gap-3 border-b border-[var(--border)] bg-[var(--bg-elevated)] px-4 py-2 text-sec text-[var(--text-primary)]"
    >
      <AlertCircle size={16} className="text-[var(--accent)]" aria-hidden="true" />
      <span className="flex-1">
        {activeSupervisor
          ? t("workspace.noModelInstalled", { model: activeSupervisor })
          : t("workspace.noModelSelected")}
      </span>
      {onOpenSettings ? (
        <Button variant="ghost" onClick={onOpenSettings}>
          {t("workspace.pickModel")}
        </Button>
      ) : null}
    </div>
  );
}
