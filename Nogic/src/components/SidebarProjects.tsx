import { MoreHorizontal, Pin, Plus, Trash2 } from "lucide-react";
import { useTranslation } from "react-i18next";
import { ask } from "@tauri-apps/plugin-dialog";
import { Num } from "./Citation.tsx";
import type { ProjectItem } from "../sidebarData.ts";

interface SidebarProjectsProps {
  projects: ProjectItem[];
  projectsLoaded: boolean;
  areProjectsExpanded: boolean;
  onToggleProjects: () => void;
  openMenuProjectId: string | null;
  onToggleProjectMenu: (projectId: string) => void;
  onCloseProjectMenu: () => void;
  onCreateProject: () => void;
  onPinProject: (project: ProjectItem) => void;
  onAddChatToProject: (project: ProjectItem) => void;
  onRenameProject: (project: ProjectItem) => void;
  onDeleteProject: (project: ProjectItem) => void;
  onCloseChatSearch: () => void;
}

export function SidebarProjects({
  projects,
  projectsLoaded,
  areProjectsExpanded,
  onToggleProjects,
  openMenuProjectId,
  onToggleProjectMenu,
  onCloseProjectMenu,
  onCreateProject,
  onPinProject,
  onAddChatToProject,
  onRenameProject,
  onDeleteProject,
  onCloseChatSearch,
}: SidebarProjectsProps) {
  const { t } = useTranslation();

  return (
    <section aria-labelledby="sidebar-projects-heading">
      <div className="flex items-center justify-between">
        <h2
          id="sidebar-projects-heading"
          className="mb-2 px-2 text-[11px] font-semibold tracking-wider text-[var(--text-tertiary)]"
        >
          <button
            type="button"
            aria-expanded={areProjectsExpanded}
            aria-controls="sidebar-projects-list"
            className="text-start"
            onClick={onToggleProjects}
          >
            {t("sidebar.projects")}
          </button>
        </h2>
        <button
          type="button"
          id="new-project-button"
          aria-label={t("project.createProject")}
          title={t("project.createProject")}
          className="sidebar-icon-button hover:bg-[var(--bg-muted)] transition-colors rounded-md p-1"
          onClick={onCreateProject}
        >
          <Plus size={16} aria-hidden="true" />
        </button>
      </div>
      <ul
        id="sidebar-projects-list"
        hidden={!areProjectsExpanded}
        className="space-y-0.5"
        onClick={onCloseChatSearch}
      >
        {!projectsLoaded ? (
          <li className="px-3 py-2 text-meta text-tertiary">
            {t("sidebar.loadingProjects")}
          </li>
        ) : projects.length === 0 ? (
          <li className="px-3 py-2 text-meta text-tertiary">
            {t("sidebar.noProjects")}
          </li>
        ) : (
          projects.map((project) => (
            <li key={project.id} className="group relative">
              <div className="sidebar-list-item rounded-md px-3 py-2 pe-9">
                <span className="block truncate text-sec">{project.name}</span>
                <span className="block text-meta text-tertiary">
                  {project.is_pinned && (
                    <Pin size={12} className="me-1 inline" aria-label={t("sidebar.pinned")} />
                  )}
                  <Num>{project.date}</Num>
                </span>
              </div>
              <button
                type="button"
                aria-label={t("sidebar.moreActionsFor", { name: project.name })}
                aria-haspopup="menu"
                aria-expanded={openMenuProjectId === project.id}
                className={`absolute end-1 top-1/2 -translate-y-1/2 rounded p-1 text-secondary hover:bg-[var(--bg-muted)] ${
                  openMenuProjectId === project.id
                    ? "block"
                    : "hidden group-hover:block group-focus-within:block"
                }`}
                onClick={() => onToggleProjectMenu(project.id)}
              >
                <MoreHorizontal size={16} aria-hidden="true" />
              </button>
              {openMenuProjectId === project.id && (
                <div
                  role="menu"
                  className="absolute end-1 top-full z-20 mt-1 w-40 rounded-md border border-border bg-[var(--bg-elevated)] p-1 shadow-[0_1px_2px_rgba(0,0,0,0.04)]"
                >
                  <button
                    type="button"
                    role="menuitem"
                    className="flex w-full items-center gap-2 rounded px-2 py-1.5 text-start text-sec hover:bg-[var(--bg-muted)] hover:text-primary"
                    onClick={() => {
                      onCloseProjectMenu();
                      onPinProject(project);
                    }}
                  >
                    <Pin size={14} aria-hidden="true" />
                    {project.is_pinned ? t("projects.unpin") : t("projects.pin")}
                  </button>
                  <button
                    type="button"
                    role="menuitem"
                    className="flex w-full items-center gap-2 rounded px-2 py-1.5 text-start text-sec hover:bg-[var(--bg-muted)] hover:text-primary"
                    onClick={() => {
                      onCloseProjectMenu();
                      onAddChatToProject(project);
                    }}
                  >
                    <Plus size={14} aria-hidden="true" />
                    {t("projects.addChat")}
                  </button>
                  <button
                    type="button"
                    role="menuitem"
                    className="flex w-full items-center gap-2 rounded px-2 py-1.5 text-start text-sec hover:bg-[var(--bg-muted)] hover:text-primary"
                    onClick={() => {
                      onCloseProjectMenu();
                      onRenameProject(project);
                    }}
                  >
                    {t("sidebar.rename")}
                  </button>
                  <button
                    type="button"
                    role="menuitem"
                    className="flex w-full items-center gap-2 rounded px-2 py-1.5 text-start text-[var(--danger)] hover:bg-[var(--bg-muted)]"
                    onClick={async () => {
                      const confirmed = await ask(
                        t("projects.deleteConfirmation", { name: project.name }),
                        { title: t("projects.delete"), kind: "warning" },
                      );
                      if (!confirmed) return;
                      onCloseProjectMenu();
                      onDeleteProject(project);
                    }}
                  >
                    <Trash2 size={14} aria-hidden="true" />
                    {t("projects.delete")}
                  </button>
                </div>
              )}
            </li>
          ))
        )}
      </ul>
    </section>
  );
}
