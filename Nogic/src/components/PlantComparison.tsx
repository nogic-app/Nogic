import { useMemo } from "react";
import { useTranslation } from "react-i18next";
import type { PlantData } from "@/plants.ts";
import { Markdown } from "@/components/Markdown.tsx";

export function PlantComparison({
  plants,
  onClose,
}: {
  plants: PlantData[];
  onClose: () => void;
}) {
  const { t } = useTranslation();
  const comparisonMarkdown = useMemo(() => {
    const cell = (value: string, sourceUrl: string) =>
      `[${value || t("plants.notRecorded")}](${sourceUrl})`;
    const headers = (plants || []).map(
      (plant) => plant.common_name?.trim() || plant.latin_name,
    );
    const rows: Array<[string, string[]]> = [
      [
        t("plants.water"),
        (plants || []).map((plant) => plant.water_need?.trim() || ""),
      ],
      [
        t("plants.sun"),
        (plants || []).map((plant) => plant.sun_exposure?.trim() || ""),
      ],
      [
        t("plants.nativeRegion"),
        (plants || []).map((plant) =>
          plant.native_to_morocco
            ? t("plants.native")
            : t("plants.notMarkedNative"),
        ),
      ],
    ];
    return [
      `| ${t("plants.feature")} | ${headers.join(" | ")} |`,
      `| --- | ${headers.map(() => "---").join(" | ")} |`,
      ...rows.map(
        ([feature, values]) =>
          `| ${feature} | ${values
            .map((value, index) => cell(value, plants[index].source_url))
            .join(" | ")} |`,
      ),
    ].join("\n");
  }, [plants, t]);

  return (
    <div className="fixed inset-0 z-[100] flex items-center justify-center bg-black/30 px-6">
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="plant-comparison-title"
        className="max-h-[80vh] w-full max-w-3xl overflow-auto rounded-lg border border-[var(--border)] bg-[var(--bg-elevated)] p-5 shadow-xl"
      >
        <div className="mb-4 flex items-center justify-between gap-4">
          <h2 id="plant-comparison-title" className="text-body font-medium">
            {t("plants.comparison")}
          </h2>
          <button
            type="button"
            className="rounded-md px-2 py-1 text-sec text-secondary hover:bg-[var(--bg-muted)]"
            onClick={onClose}
          >
            {t("common.close")}
          </button>
        </div>
        <Markdown>{comparisonMarkdown}</Markdown>
      </div>
    </div>
  );
}
