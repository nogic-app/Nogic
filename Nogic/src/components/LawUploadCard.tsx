import { useEffect, useId, useRef, useState } from "react";
import { invoke } from "@tauri-apps/api/core";
import { listenSidecar as listen } from "@/sidecarEvents.ts";
import { open } from "@tauri-apps/plugin-dialog";
import { isTauriCallbackIdError } from "@/sidecarRequest.ts";
import { useTranslation } from "react-i18next";
import { LawUploadForm } from "./LawUploadForm.tsx";
import {
  errorMessage,
  formatFileSize,
  isRecord,
  type CountrySelection,
  type SelectedFile,
  type UploadStatus,
} from "@/lawUploadUtils.ts";

export function LawUploadCard() {
  const { t } = useTranslation();
  const [file, setFile] = useState<SelectedFile | null>(null);
  const [name, setName] = useState("");
  const [country, setCountry] = useState<CountrySelection>("MA");
  const [otherCountryCode, setOtherCountryCode] = useState("");
  const [status, setStatus] = useState<UploadStatus>("idle");
  const [isSaving, setIsSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [savedName, setSavedName] = useState("");
  const nameInputId = useId();
  const countryInputId = useId();
  const otherCountryInputId = useId();
  const awaitingResponse = useRef(false);

  useEffect(() => {
    let unlisten: (() => void) | undefined;
    let cancelled = false;

    const startListening = async () => {
      try {
        const stopListening = await listen<string>("python-message", (event) => {
          let payload: unknown;
          try {
            payload = JSON.parse(event.payload);
          } catch {
            return;
          }
          if (!isRecord(payload) || payload.id !== "add_1") return;
          if (!awaitingResponse.current) return;

          if (payload.type === "error") {
            awaitingResponse.current = false;
            setIsSaving(false);
            setStatus("selected");
            setError(
              typeof payload.userMessage === "string"
                ? payload.userMessage
                : typeof payload.error === "string"
                ? payload.error
                : t("lawUpload.saveFailed"),
            );
            return;
          }
          if (payload.type !== "response" || !isRecord(payload.data)) return;

          awaitingResponse.current = false;
          setIsSaving(false);
          const responseName =
            typeof payload.data.law_name === "string"
              ? payload.data.law_name
              : name.trim();
          setSavedName(responseName);
          setStatus("saved");
          setError(null);
        });

        if (cancelled) {
          stopListening();
          return;
        }
        unlisten = stopListening;
      } catch (cause) {
        if (cancelled && isTauriCallbackIdError(cause)) return;
        console.error("Failed to listen for the law upload response.", cause);
      }
    };

    const startTimer = window.setTimeout(() => {
      void startListening();
    }, 0);
    return () => {
      cancelled = true;
      window.clearTimeout(startTimer);
      unlisten?.();
    };
  }, [name]);

  async function chooseFile() {
    setError(null);
    try {
      const selection = await open({
        multiple: false,
        filters: [{ name: "PDF", extensions: ["pdf"] }],
      });
      const path = Array.isArray(selection) ? selection[0] : selection;
      if (!path) return;
      if (!path.toLowerCase().endsWith(".pdf")) {
        setError(t("lawUpload.choosePdf"));
        return;
      }

      const filename = path.split(/[\\/]/).pop() ?? path;
      const size = await invoke<number>("law_file_size", {
        sourcePath: path,
      }).catch(() => 0);
      setFile({ path, name: filename, size });
      setStatus("selected");
    } catch (cause) {
      console.error("Failed to open the PDF picker.", cause);
      setError(t("lawUpload.filePickerFailed"));
    }
  }

  function removeFile() {
    awaitingResponse.current = false;
    setIsSaving(false);
    setFile(null);
    setName("");
    setError(null);
    setStatus("idle");
  }

  function cancel() {
    awaitingResponse.current = false;
    setIsSaving(false);
    setFile(null);
    setName("");
    setError(null);
    setStatus("cancelled");
  }

  async function save() {
    if (!file || !name.trim() || isSaving) return;
    const countryCode =
      country === "OTHER"
        ? otherCountryCode.trim().toUpperCase() || "INT"
        : country;
    if (
      country === "OTHER" &&
      countryCode !== "INT" &&
      !/^[A-Z]{2}$/.test(countryCode)
    ) {
      setError(t("lawUpload.invalidCountryCode"));
      return;
    }
    awaitingResponse.current = true;
    setIsSaving(true);
    setError(null);
    try {
      const validatedPath = await invoke<string>("copy_law_file", {
        sourcePath: file.path,
      });
      await invoke("send_to_sidecar", {
        message: JSON.stringify({
          action: "add_law",
          id: "add_1",
          file_path: validatedPath,
          law_name: name,
          country: countryCode,
        }),
      });
    } catch (cause) {
      awaitingResponse.current = false;
      setIsSaving(false);
      console.error("Failed to save the law PDF.", cause);
      setStatus("selected");
      setError(errorMessage(cause));
    }
  }

  if (status === "saved") {
    return (
      <div className="w-full max-w-[560px] rounded-lg border border-[var(--border)] bg-[var(--bg-elevated)] p-6 shadow-[0_1px_2px_rgba(0,0,0,0.04)]">
        <p className="text-[14px] leading-[1.6] text-[var(--text-primary)]">
          {t("lawUpload.saved", { name: savedName })}
        </p>
        <p className="mt-3 text-[12px] text-[var(--text-secondary)]">
          {t("lawUpload.libraryLabel")} · {file?.name ?? "PDF"} ·{" "}
          {file ? formatFileSize(file.size) : t("common.unknownSize")}
        </p>
      </div>
    );
  }

  if (status === "cancelled") {
    return (
      <div className="w-full max-w-[560px] rounded-lg border border-[var(--border)] bg-[var(--bg-elevated)] p-6 shadow-[0_1px_2px_rgba(0,0,0,0.04)]">
        <p className="text-[14px] text-[var(--text-secondary)]">
          {t("lawUpload.cancelled")}
        </p>
      </div>
    );
  }

  const canSave = Boolean(file) && name.trim().length > 0 && !isSaving;

  return (
    <LawUploadForm
      file={file}
      name={name}
      country={country}
      otherCountryCode={otherCountryCode}
      isSaving={isSaving}
      error={error}
      canSave={canSave}
      nameInputId={nameInputId}
      countryInputId={countryInputId}
      otherCountryInputId={otherCountryInputId}
      onNameChange={setName}
      onCountryChange={setCountry}
      onOtherCountryChange={setOtherCountryCode}
      onChooseFile={() => void chooseFile()}
      onRemoveFile={removeFile}
      onCancel={cancel}
      onSave={() => void save()}
    />
  );
}
