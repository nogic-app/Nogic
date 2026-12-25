import { Component, type ErrorInfo, type ReactNode } from "react";
import i18n from "@/i18n.ts";
import { requestSidecar } from "@/sidecarRequest.ts";

interface ErrorBoundaryProps {
  children: ReactNode;
}

interface ErrorBoundaryState {
  hasError: boolean;
  error: Error | null;
  errorInfo: ErrorInfo | null;
  restoreStatus: "idle" | "restoring";
}

export class ErrorBoundary extends Component<ErrorBoundaryProps, ErrorBoundaryState> {
  state: ErrorBoundaryState = {
    hasError: false,
    error: null,
    errorInfo: null,
    restoreStatus: "idle",
  };

  static getDerivedStateFromError(): Pick<ErrorBoundaryState, "hasError"> {
    return { hasError: true };
  }

  componentDidCatch(error: Error, errorInfo: ErrorInfo): void {
    this.setState({ error, errorInfo });
    console.error("REACT CRASH:", error, errorInfo);
    console.error("[ErrorBoundary] panel crashed:", error, errorInfo.componentStack);

    void requestSidecar("log_frontend_error", {
      message: error.message,
      stack: error.stack,
      componentStack: errorInfo.componentStack,
    }).catch((loggingError: unknown) => {
      console.error("Could not log the frontend crash to the sidecar.", loggingError);
    });
  }

  handleReload = async (): Promise<void> => {
    this.setState({ restoreStatus: "restoring" });
    try {
      await requestSidecar("restore_database", { source_path: "" });
      await new Promise((resolve) => setTimeout(resolve, 1000));
    } catch (error) {
      console.warn("Restore failed", error);
    }
    // Reset the error boundary state. React will try to re-render the children.
    // If the cause was a transient Vite import failure, the module is now cached and will succeed.
    this.setState({ hasError: false, error: null, errorInfo: null });
  };

  render(): ReactNode {
    if (this.state.hasError) {
      return (
        <div className="flex-1 h-full flex items-center justify-center">
          <section
            role="alert"
            className="flex flex-col items-center justify-center gap-3 rounded-lg border border-[var(--border)] bg-[var(--bg-elevated)] p-6 text-[var(--text-primary)]"
          >
            <p className="text-base font-medium">{i18n.t("errors.panelCrashed")}</p>
            <button
              type="button"
              onClick={() => void this.handleReload()}
              disabled={this.state.restoreStatus === "restoring"}
              className="rounded-md border border-[var(--border)] bg-transparent px-3 py-1.5 text-sm text-[var(--accent)] hover:bg-[var(--accent-subtle)]"
            >
              {this.state.restoreStatus === "restoring"
                ? "Restoring..."
                : i18n.t("common.reload")}
            </button>
          </section>
        </div>
      );
    }
    return (
      <div className="flex min-h-0 min-w-0 flex-1">
        {this.props.children}
      </div>
    );
  }
}
