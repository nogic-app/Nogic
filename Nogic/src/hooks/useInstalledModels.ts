import { useEffect, useState } from "react";
import { requestSidecar } from "@/sidecarRequest.ts";
import { parseInstalledModelNames } from "@/modelSettingsUtils.ts";

export function useInstalledModels(enabled: boolean): string[] {
  const [models, setModels] = useState<string[]>([]);

  useEffect(() => {
    if (!enabled) return;
    let cancelled = false;
    void requestSidecar("get_installed_models", {}, undefined, 12000)
      .then((result) => {
        const names = parseInstalledModelNames(result);
        if (names === null) {
          throw new Error("The sidecar returned an invalid installed-model list.");
        }
        if (!cancelled) setModels(names);
      })
      .catch((error: unknown) => {
        if (cancelled) return;
        console.error("Could not read installed models for onboarding.", error);
        setModels([]);
      });
    return () => {
      cancelled = true;
    };
  }, [enabled]);

  return models;
}
