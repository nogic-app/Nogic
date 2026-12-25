import { RegionConfirmDialog } from "./RegionConfirmDialog";

interface OnboardingRegionStepProps {
  onConfirm: (region: string, city: string) => void;
  onSkip: () => void;
}

export function OnboardingRegionStep({ onConfirm, onSkip }: OnboardingRegionStepProps) {
  return (
    <RegionConfirmDialog
      mode="onboarding"
      onConfirm={onConfirm}
      onSkip={onSkip}
    />
  );
}
