"use client";

import * as React from "react";
import Link from "next/link";
import { Files, MessageSquare, Search, GitPullRequestDraft, Database } from "lucide-react";

import { Button } from "@/components/ui/button";
import { useStudioStore } from "@/features/studio/store/studio-store";
import { useRepositories } from "@/features/repositories/hooks/use-repositories";

export function WelcomeTab(): React.JSX.Element {
  const {
    selectedRepositoryId,
    focusSidebar,
    setAiPanelOpen,
    openWelcomeTab,
  } = useStudioStore();
  const { repositories } = useRepositories();
  const repo = repositories.find((r) => r.id === selectedRepositoryId);

  React.useEffect(() => {
    openWelcomeTab();
  }, [openWelcomeTab]);

  return (
    <div
      className="flex h-full w-full flex-col items-center justify-center gap-8 bg-background p-8 xl:p-12"
      data-testid="welcome-tab"
    >
      <div className="w-full max-w-2xl space-y-6 text-center xl:max-w-3xl">
        <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-xl border border-border bg-muted">
          <Database className="h-7 w-7 text-primary" />
        </div>
        <div className="space-y-2">
          <h1 className="text-xl font-semibold text-foreground xl:text-2xl">
            {repo ? repo.repo_id.split("/").pop() : "Codebase Studio"}
          </h1>
          <p className="text-sm text-muted-foreground xl:text-base">
            {repo
              ? "Browse files in the explorer, open editors in tabs, and use the AI assistant when you need it."
              : "Select a repository from the dashboard to start exploring your codebase."}
          </p>
        </div>

        {!selectedRepositoryId && (
          <Button asChild variant="outline" className="border-border">
            <Link href="/dashboard">Add a repository on the dashboard</Link>
          </Button>
        )}

        {selectedRepositoryId && (
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <Button
              variant="outline"
              className="h-auto flex-col gap-2 border-border py-4"
              onClick={() => {
                focusSidebar("explorer");
              }}
            >
              <Files className="h-5 w-5 text-primary" />
              <span className="text-sm font-medium">Open Explorer</span>
            </Button>
            <Button
              variant="outline"
              className="h-auto flex-col gap-2 border-border py-4"
              onClick={() => focusSidebar("search")}
            >
              <Search className="h-5 w-5 text-primary" />
              <span className="text-sm font-medium">Search Codebase</span>
            </Button>
            <Button
              variant="outline"
              className="h-auto flex-col gap-2 border-border py-4"
              onClick={() => focusSidebar("patches")}
            >
              <GitPullRequestDraft className="h-5 w-5 text-primary" />
              <span className="text-sm font-medium">Review Patches</span>
            </Button>
            <Button
              variant="outline"
              className="h-auto flex-col gap-2 border-border py-4"
              onClick={() => {
                setAiPanelOpen(true);
                focusSidebar("sessions");
              }}
            >
              <MessageSquare className="h-5 w-5 text-primary" />
              <span className="text-sm font-medium">Ask AI</span>
              <span className="text-[10px] text-muted-foreground">Ctrl+L</span>
            </Button>
          </div>
        )}
      </div>
    </div>
  );
}
