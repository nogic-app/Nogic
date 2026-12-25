import { Columns2 } from "lucide-react";
import { useTranslation } from "react-i18next";
import { toPlantCard, type PlantData } from "@/plants.ts";
import { PlantCard } from "@/components/PlantCard.tsx";

export function PlantResults({
  plants,
  selectedPlants,
  onSelectionChange,
  onCompare,
}: {
  plants: PlantData[];
  selectedPlants: PlantData[];
  onSelectionChange: (plant: PlantData, selected: boolean) => void;
  onCompare: () => void;
}) {
  const { t } = useTranslation();

  return (
    <div className="my-4 flex w-full flex-col">
      <div className="mb-3 flex items-center justify-between px-1">
        <span className="text-sm font-semibold text-[var(--text-primary)]">
          {t("plants.speciesCount", { count: plants.length })}
        </span>
        {selectedPlants.length >= 2 && (
          <button
            type="button"
            className="flex items-center gap-2 rounded-lg bg-[var(--accent-subtle)] px-3 py-1.5 text-sm font-medium text-[var(--accent)] transition-colors hover:bg-[var(--accent)] hover:text-[var(--on-accent)]"
            onClick={onCompare}
          >
            <Columns2 size={16} aria-hidden="true" />
            {t("plants.compare", { count: selectedPlants.length })}
          </button>
        )}
      </div>
      <ul className="flex flex-col gap-2" aria-label={t("plants.results")}>
        {plants.map((plant) => (
          <PlantCard
            key={plant.id}
            plant={toPlantCard(plant)}
            selected={selectedPlants.some((item) => item.id === plant.id)}
            onSelectionChange={(selected) => onSelectionChange(plant, selected)}
          />
        ))}
      </ul>
      {plants.some(
        (plant) =>
          plant.source_type === "gbif" ||
          plant.verification_source === "gbif",
      ) && (
        <p className="mt-2 text-meta text-[var(--text-secondary)]">
          {t("plants.dataAttribution")}
        </p>
      )}
    </div>
  );
}
