import { useTranslation } from "react-i18next";
import {
  NAME_PLACEHOLDER_KEYS,
  formatFileSize,
  type CountrySelection,
  type SelectedFile,
} from "@/lawUploadUtils.ts";

interface LawUploadFormProps {
  file: SelectedFile | null;
  name: string;
  country: CountrySelection;
  otherCountryCode: string;
  isSaving: boolean;
  error: string | null;
  canSave: boolean;
  nameInputId: string;
  countryInputId: string;
  otherCountryInputId: string;
  onNameChange: (value: string) => void;
  onCountryChange: (value: CountrySelection) => void;
  onOtherCountryChange: (value: string) => void;
  onChooseFile: () => void;
  onRemoveFile: () => void;
  onCancel: () => void;
  onSave: () => void;
}

export function LawUploadForm({
  file,
  name,
  country,
  otherCountryCode,
  isSaving,
  error,
  canSave,
  nameInputId,
  countryInputId,
  otherCountryInputId,
  onNameChange,
  onCountryChange,
  onOtherCountryChange,
  onChooseFile,
  onRemoveFile,
  onCancel,
  onSave,
}: LawUploadFormProps) {
  const { t } = useTranslation();

  return (
    <div className="w-full max-w-[560px] rounded-lg border border-[var(--border)] bg-[var(--bg-elevated)] p-6 shadow-[0_1px_2px_rgba(0,0,0,0.04)]">
      <h2 className="text-[16px] font-medium leading-[1.3] text-[var(--text-primary)]">
        {t("lawUpload.addTitle")}
      </h2>
      <p className="mt-1 text-sm leading-[1.6] text-[var(--text-secondary)]">
        {t("lawUpload.description")}
      </p>

      <div className="mt-4">
        <label
          htmlFor={countryInputId}
          className="mb-1 block text-sm text-[var(--text-primary)]"
        >
          {t("lawUpload.country")}
        </label>
        <select
          id={countryInputId}
          value={country}
          onChange={(event) =>
            onCountryChange(event.target.value as CountrySelection)
          }
          disabled={isSaving}
          className="w-full rounded-md border border-[var(--border)] bg-[var(--bg)] px-3 py-2 text-sm text-[var(--text-primary)] focus:border-[var(--border-strong)] focus:outline-none focus:ring-2 focus:ring-[var(--focus)] disabled:opacity-60"
        >
          <option value="MA">{t("countries.morocco")}</option>
          <option value="FR">{t("countries.france")}</option>
          <option value="US">{t("lawUpload.unitedStates")}</option>
          <option value="EU">{t("lawUpload.europeanUnion")}</option>
          <option value="UK">{t("lawUpload.unitedKingdom")}</option>
          <option value="OTHER">{t("lawUpload.countryOther")}</option>
        </select>
      </div>

      {country === "OTHER" && (
        <div className="mt-3">
          <label
            htmlFor={otherCountryInputId}
            className="mb-1 block text-sm text-[var(--text-primary)]"
          >
            {t("lawUpload.countryCode")}
          </label>
          <input
            id={otherCountryInputId}
            type="text"
            value={otherCountryCode}
            onChange={(event) =>
              onOtherCountryChange(event.target.value.toUpperCase())
            }
            placeholder={t("lawUpload.countryCodePlaceholder")}
            maxLength={2}
            autoCapitalize="characters"
            disabled={isSaving}
            className="w-full rounded-md border border-[var(--border)] bg-[var(--bg)] px-3 py-2 text-sm text-[var(--text-primary)] placeholder:text-[var(--text-tertiary)] focus:border-[var(--border-strong)] focus:outline-none focus:ring-2 focus:ring-[var(--focus)] disabled:opacity-60"
          />
        </div>
      )}

      <button
        type="button"
        onClick={onChooseFile}
        disabled={isSaving}
        className="mt-4 flex w-full flex-col items-center justify-center gap-1 rounded-lg border border-dashed border-[var(--border)] bg-[var(--bg-muted)] px-6 py-8 text-center transition-colors hover:bg-[var(--accent-subtle)] focus-visible:outline focus-visible:outline-2 focus-visible:outline-[var(--accent)] disabled:opacity-60"
      >
        <span className="text-sm text-[var(--text-primary)]">
          {t("lawUpload.dropPrompt")}
        </span>
        <span className="text-[12px] text-[var(--text-secondary)]">
          {t("lawUpload.pdfOnly")}
        </span>
      </button>

      {file && (
        <div className="mt-3 flex items-start justify-between gap-4">
          <div className="min-w-0">
            <p className="truncate font-mono text-[13px] text-[var(--text-primary)]">
              {file.name}
            </p>
            <p className="mt-1 text-[12px] text-[var(--text-secondary)]">
              {formatFileSize(file.size)}
            </p>
          </div>
          <button
            type="button"
            onClick={onRemoveFile}
            disabled={isSaving}
            className="shrink-0 text-[13px] text-[var(--text-secondary)] underline-offset-2 hover:text-[var(--text-primary)] hover:underline focus-visible:outline focus-visible:outline-2 focus-visible:outline-[var(--accent)] disabled:opacity-50"
          >
            {t("common.remove")}
          </button>
        </div>
      )}

      <div className="mt-4">
        <label
          htmlFor={nameInputId}
          className="mb-1 block text-sm text-[var(--text-primary)]"
        >
          {t("lawUpload.name")}
        </label>
        <input
          id={nameInputId}
          type="text"
          value={name}
          onChange={(event) => onNameChange(event.target.value)}
          placeholder={t(NAME_PLACEHOLDER_KEYS[country])}
          dir="auto"
          disabled={isSaving}
          className="w-full rounded-md border border-[var(--border)] bg-[var(--bg)] px-3 py-2 text-sm text-[var(--text-primary)] placeholder:text-[var(--text-tertiary)] focus:border-[var(--border-strong)] focus:outline-none focus:ring-2 focus:ring-[var(--focus)] disabled:opacity-60"
        />
      </div>

      {error && (
        <p role="alert" className="mt-3 text-[13px] text-[var(--danger)]">
          {error}
        </p>
      )}

      <div className="mt-4 flex items-center justify-end gap-2">
        <button
          type="button"
          onClick={onCancel}
          className="h-8 rounded-md border border-[var(--border-strong)] bg-[var(--bg-elevated)] px-3 text-[13px] text-[var(--text-primary)] transition-colors hover:bg-[var(--bg-muted)] focus-visible:outline focus-visible:outline-2 focus-visible:outline-[var(--accent)]"
        >
          {t("common.cancel")}
        </button>
        <button
          type="button"
          onClick={onSave}
          disabled={!canSave}
          className="h-8 rounded-md bg-[var(--accent)] px-3 text-[13px] text-on-accent transition-opacity hover:opacity-90 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--accent)] disabled:opacity-40"
        >
          {isSaving ? t("lawUpload.processing") : t("common.save")}
        </button>
      </div>
      {isSaving && (
        <p className="mt-2 text-[11px] text-[var(--text-secondary)]">
          {t("lawUpload.ocrProgress")}
        </p>
      )}
    </div>
  );
}
