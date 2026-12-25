import type { ReactNode } from "react";

interface SectionProps {
  title: string;
  description?: string;
  children: ReactNode;
}

export function Section({ title, description, children }: SectionProps) {
  return (
    <section className="mt-6 first:mt-0">
      <h3 className="mb-2 text-sm font-semibold text-[var(--text-primary)]">
        {title}
      </h3>
      {description ? (
        <p className="mb-3 text-sm text-[var(--text-secondary)]">
          {description}
        </p>
      ) : null}
      {children}
    </section>
  );
}

/** Group several switch rows behind quiet shared dividers. */
export function ToggleGroup({ children }: { children: ReactNode }) {
  return (
    <div className="mt-2 divide-y divide-[var(--border)] border-y border-[var(--border)]">
      {children}
    </div>
  );
}
