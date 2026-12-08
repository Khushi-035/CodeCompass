"use client";

import * as React from "react";
import { FolderTree, X } from "lucide-react";

import { useSessionScope } from "@/features/chat/hooks/use-session-scope";
import { useStudioStore } from "@/features/studio/store/studio-store";
import { useStudioWorkbenchSessionOptional } from "@/features/studio/context/studio-workbench-context";

/** Always-visible scope summary when AI dock is closed. */
export function ScopeBar(): React.JSX.Element {
  const workbench = useStudioWorkbenchSessionOptional();
  const storeSessionId = useStudioStore((s) => s.activeSessionId);
  const sessionId = workbench?.activeSessionId ?? storeSessionId;
  const { scopePaths, toggleScopePath } = useSessionScope(sessionId);

  if (scopePaths.length === 0) {
    return (
      <div className="shrink-0 border-t border-secondary px-3 py-1.5 text-[10px] text-muted-foreground">
        <span className="flex items-center gap-1.5">
          <FolderTree className="h-3 w-3 shrink-0" />
          Scope empty — right-click files in Explorer to add
        </span>
      </div>
    );
  }

  return (
    <div className="shrink-0 border-t border-secondary px-3 py-2" data-testid="scope-bar">
      <div className="mb-1 flex items-center gap-1.5 text-[10px] font-bold uppercase tracking-wider text-muted-foreground">
        <FolderTree className="h-3 w-3" />
        Scope ({scopePaths.length})
      </div>
      <div className="flex max-h-16 flex-wrap gap-1 overflow-y-auto custom-scrollbar">
        {scopePaths.map((path) => (
          <span
            key={path}
            className="inline-flex max-w-full items-center gap-0.5 truncate rounded border border-border bg-muted px-1.5 py-0.5 font-mono text-[10px] text-foreground"
            title={path}
          >
            <span className="truncate">{path}</span>
            <button
              type="button"
              className="shrink-0 rounded p-0.5 text-muted-foreground hover:text-destructive hover:bg-destructive/10"
              aria-label={`Remove ${path} from scope`}
              onClick={() => toggleScopePath(path)}
            >
              <X className="h-2.5 w-2.5" />
            </button>
          </span>
        ))}
      </div>
    </div>
  );
}
