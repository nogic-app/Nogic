import { Pill } from "./Pill.tsx";
import { useTranslation } from "react-i18next";

export function UnverifiedWebBadge() {
  const { t } = useTranslation();
  return (
    <div className="mb-2">
      <span
        title={t("web.unverifiedDescription")}
        aria-label={t("web.unverifiedDescription")}
      >
        <Pill variant="warning">{t("web.unverifiedResult")}</Pill>
      </span>
    </div>
  );
}
