"use client";

import { describeInterval, describeTrigger, roleAtLeast, type Workflow } from "@nexus/shared-types";
import {
  Check,
  Clock,
  Copy,
  Hand,
  Loader2,
  Mail,
  MessageSquare,
  MoreHorizontal,
  Pause,
  Pencil,
  Play,
  Plus,
  RefreshCw,
  Trash2,
  TriangleAlert,
  Webhook,
  Workflow as WorkflowIcon,
  X,
} from "lucide-react";
import Link from "next/link";
import { useState } from "react";

import { useSession } from "@/components/providers/session-provider";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Dialog, DialogContent } from "@/components/ui/dialog";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { EmptyState } from "@/components/ui/empty-state";
import { FormAlert } from "@/components/ui/field";
import { Skeleton } from "@/components/ui/skeleton";
import { useAgents, useAiCatalog } from "@/hooks/use-agents";
import {
  useDeleteWorkflow,
  useRotateHook,
  useSetWorkflowStatus,
  useStartWorkflowRun,
  useWorkflowRuns,
  useWorkflows,
} from "@/hooks/use-workflows";
import { formatDateTime, formatRelative } from "@/lib/format";

import { WorkflowEditor } from "./workflow-editor";
import { RunStatusBadge, TRIGGER_LABEL, WorkflowRunDetail } from "./workflow-run-detail";

type EditorState = { mode: "closed" } | { mode: "create" } | { mode: "edit"; workflow: Workflow };

export function WorkflowsView() {
  const { organization } = useSession();
  const isAdmin = roleAtLeast(organization.role, "admin");
  const canRun = roleAtLeast(organization.role, "member");
  const workflows = useWorkflows();
  const agents = useAgents();
  const catalog = useAiCatalog();
  const [editor, setEditor] = useState<EditorState>({ mode: "closed" });
  const [selected, setSelected] = useState<string | null>(null);
  const [openRun, setOpenRun] = useState<string | null>(null);
  const [hook, setHook] = useState<{ name: string; url: string } | null>(null);
  const claudeReady = catalog.data?.provider.configured ?? true;

  const onSaved = (saved: Workflow) => {
    setEditor({ mode: "closed" });
    if (saved.hook_url) setHook({ name: saved.name, url: saved.hook_url });
  };

  return (
    <div className="space-y-4">
      {!claudeReady ? (
        <div className="flex gap-2 rounded-md border border-warning/40 bg-warning-subtle p-3 text-[13px] text-fg">
          <TriangleAlert className="mt-0.5 size-4 shrink-0 text-warning" aria-hidden />
          <p>
            No AI provider is configured, so workflows can be built but not run. Set{" "}
            <code className="font-mono text-xs">GEMINI_API_KEY</code> or{" "}
            <code className="font-mono text-xs">ANTHROPIC_API_KEY</code> on the API and worker.
          </p>
        </div>
      ) : null}
      {hook ? <HookUrl name={hook.name} url={hook.url} onDone={() => setHook(null)} /> : null}

      <div className="flex items-center justify-between gap-3">
        <p className="text-xs text-fg-muted">
          Each step runs as a task, with the same tool rules and approvals as any other task.
        </p>
        {isAdmin ? (
          <Button
            size="sm"
            variant="primary"
            disabled={!agents.data?.length}
            onClick={() => setEditor({ mode: "create" })}
          >
            <Plus /> New workflow
          </Button>
        ) : null}
      </div>

      {workflows.isPending || agents.isPending ? (
        <Skeleton className="h-40" />
      ) : workflows.isError ? (
        <EmptyState
          size="sm"
          icon={TriangleAlert}
          title="Couldn't load workflows"
          description={workflows.error.message}
          action={
            <Button size="sm" onClick={() => void workflows.refetch()}>
              Try again
            </Button>
          }
        />
      ) : workflows.data.length === 0 ? (
        <Card>
          <EmptyState
            icon={WorkflowIcon}
            title="No workflows yet"
            description={
              !agents.data?.length
                ? "Workflows chain agents together. Add an agent first."
                : isAdmin
                  ? "Chain agents into a repeatable procedure that runs by hand, on a schedule or from a webhook."
                  : "An admin can create workflows that chain agents together."
            }
            action={
              !agents.data?.length && isAdmin ? (
                <Button asChild size="sm" variant="primary">
                  <Link href="/agents">Add an agent</Link>
                </Button>
              ) : isAdmin ? (
                <Button size="sm" variant="primary" onClick={() => setEditor({ mode: "create" })}>
                  <Plus /> New workflow
                </Button>
              ) : undefined
            }
          />
        </Card>
      ) : (
        <ul className="grid gap-3 lg:grid-cols-2">
          {workflows.data.map((workflow) => (
            <li key={workflow.id}>
              <WorkflowCard
                workflow={workflow}
                selected={selected === workflow.id}
                onSelect={() => setSelected(selected === workflow.id ? null : workflow.id)}
                isAdmin={isAdmin}
                canRun={canRun && claudeReady}
                onEdit={() => setEditor({ mode: "edit", workflow })}
                onRunStarted={(runId) => {
                  setSelected(workflow.id);
                  setOpenRun(runId);
                }}
                onHook={(url) => setHook({ name: workflow.name, url })}
              />
            </li>
          ))}
        </ul>
      )}

      {workflows.data?.length ? (
        <RunsCard
          workflowId={selected}
          workflowName={workflows.data.find((w) => w.id === selected)?.name ?? null}
          onOpen={setOpenRun}
          onClear={() => setSelected(null)}
        />
      ) : null}

      <Dialog
        open={editor.mode !== "closed"}
        onOpenChange={(open) => !open && setEditor({ mode: "closed" })}
      >
        <DialogContent className="top-[6vh] max-w-2xl">
          {editor.mode !== "closed" && agents.data ? (
            <WorkflowEditor
              workflow={editor.mode === "edit" ? editor.workflow : null}
              agents={agents.data}
              onSaved={onSaved}
            />
          ) : null}
        </DialogContent>
      </Dialog>
      <Dialog open={openRun !== null} onOpenChange={(open) => !open && setOpenRun(null)}>
        <DialogContent className="top-[8vh] max-w-xl">
          {openRun ? <WorkflowRunDetail runId={openRun} /> : null}
        </DialogContent>
      </Dialog>
    </div>
  );
}

function TriggerBadge({ workflow }: { workflow: Workflow }) {
  if (workflow.trigger_type === "schedule" && workflow.schedule_interval_minutes) {
    return (
      <Badge>
        <Clock aria-hidden /> {describeInterval(workflow.schedule_interval_minutes)}
      </Badge>
    );
  }
  if (workflow.trigger_type === "event") {
    return (
      <Badge>
        <Webhook aria-hidden /> Webhook
      </Badge>
    );
  }
  if (workflow.trigger_type === "inbox" || workflow.trigger_type === "slack") {
    const Icon = workflow.trigger_type === "inbox" ? Mail : MessageSquare;
    return (
      <Badge>
        <Icon aria-hidden /> {describeTrigger(workflow)}
      </Badge>
    );
  }
  return (
    <Badge>
      <Hand aria-hidden /> Manual
    </Badge>
  );
}

function WorkflowCard({
  workflow,
  selected,
  onSelect,
  isAdmin,
  canRun,
  onEdit,
  onRunStarted,
  onHook,
}: {
  workflow: Workflow;
  selected: boolean;
  onSelect: () => void;
  isAdmin: boolean;
  canRun: boolean;
  onEdit: () => void;
  onRunStarted: (runId: string) => void;
  onHook: (url: string) => void;
}) {
  const run = useStartWorkflowRun();
  const setStatus = useSetWorkflowStatus();
  const remove = useDeleteWorkflow();
  const rotate = useRotateHook();
  const [confirmDelete, setConfirmDelete] = useState(false);
  const paused = workflow.status === "paused";
  const error = run.error ?? setStatus.error ?? remove.error ?? rotate.error;

  return (
    <Card
      className={
        selected
          ? "h-full border-accent/60 ring-1 ring-accent/30"
          : "h-full hover:border-border-strong"
      }
    >
      <div className="space-y-3 p-4">
        <div className="flex items-start justify-between gap-2">
          <button
            type="button"
            onClick={onSelect}
            aria-pressed={selected}
            className="min-w-0 flex-1 text-left outline-none focus-visible:underline"
          >
            <p className="truncate text-[14px] font-medium text-fg">{workflow.name}</p>
            {workflow.description ? (
              <p className="mt-0.5 line-clamp-2 text-xs text-fg-secondary">
                {workflow.description}
              </p>
            ) : null}
          </button>
          <div className="flex shrink-0 items-center gap-1">
            {canRun ? (
              <Button
                size="sm"
                disabled={run.isPending}
                onClick={() => run.mutate(workflow.id, { onSuccess: (r) => onRunStarted(r.id) })}
              >
                {run.isPending ? <Loader2 className="animate-spin" /> : <Play />} Run
              </Button>
            ) : null}
            {isAdmin ? (
              <DropdownMenu>
                <DropdownMenuTrigger asChild>
                  <Button size="icon-sm" variant="ghost" aria-label={`${workflow.name} actions`}>
                    <MoreHorizontal />
                  </Button>
                </DropdownMenuTrigger>
                <DropdownMenuContent align="end">
                  <DropdownMenuItem onSelect={onEdit}>
                    <Pencil /> Edit
                  </DropdownMenuItem>
                  <DropdownMenuItem
                    onSelect={() =>
                      setStatus.mutate({ id: workflow.id, status: paused ? "active" : "paused" })
                    }
                  >
                    {paused ? <Play /> : <Pause />} {paused ? "Resume" : "Pause"}
                  </DropdownMenuItem>
                  {workflow.trigger_type === "event" ? (
                    <DropdownMenuItem
                      onSelect={() =>
                        rotate.mutate(workflow.id, {
                          onSuccess: (w) => w.hook_url && onHook(w.hook_url),
                        })
                      }
                    >
                      <RefreshCw /> New webhook URL
                    </DropdownMenuItem>
                  ) : null}
                  <DropdownMenuSeparator />
                  <DropdownMenuItem onSelect={() => setConfirmDelete(true)}>
                    <Trash2 /> Delete
                  </DropdownMenuItem>
                </DropdownMenuContent>
              </DropdownMenu>
            ) : null}
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-1.5">
          <TriggerBadge workflow={workflow} />
          {paused ? <Badge tone="warning">Paused</Badge> : null}
          <Badge>
            {workflow.steps.length} {workflow.steps.length === 1 ? "step" : "steps"}
          </Badge>
          <span className="text-xs text-fg-muted">v{workflow.version}</span>
        </div>

        <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-fg-muted">
          {workflow.last_run_at && workflow.last_run_status ? (
            <span className="flex items-center gap-1.5">
              Last run <RunStatusBadge status={workflow.last_run_status} />
              {formatRelative(workflow.last_run_at)}
            </span>
          ) : (
            <span>Never run</span>
          )}
          {workflow.next_run_at ? (
            <span title={formatDateTime(workflow.next_run_at)}>
              Next {formatRelative(workflow.next_run_at)}
            </span>
          ) : null}
          {(workflow.trigger_type === "inbox" || workflow.trigger_type === "slack") && !paused ? (
            <span>
              {workflow.last_polled_at
                ? `Checked ${formatRelative(workflow.last_polled_at)}`
                : "Not checked yet"}
            </span>
          ) : null}
        </div>
        {workflow.poll_error ? (
          <p
            role="status"
            className="flex items-start gap-1.5 rounded-md border border-warning/40 bg-warning-subtle p-2 text-xs text-fg"
          >
            <TriangleAlert aria-hidden className="mt-0.5 size-3.5 shrink-0 text-warning" />
            <span>Can&apos;t check for new messages: {workflow.poll_error}</span>
          </p>
        ) : null}

        {error ? <FormAlert>{error.message}</FormAlert> : null}
        {confirmDelete ? (
          <div className="flex items-center justify-between gap-2 rounded-md border border-danger/40 bg-danger-subtle p-2 text-xs text-fg">
            <span>Delete this workflow and its run history? Tasks it created are kept.</span>
            <div className="flex shrink-0 gap-1">
              <Button size="sm" variant="ghost" onClick={() => setConfirmDelete(false)}>
                Keep
              </Button>
              <Button
                size="sm"
                variant="danger"
                disabled={remove.isPending}
                onClick={() => remove.mutate(workflow.id)}
              >
                Delete
              </Button>
            </div>
          </div>
        ) : null}
      </div>
    </Card>
  );
}

function RunsCard({
  workflowId,
  workflowName,
  onOpen,
  onClear,
}: {
  workflowId: string | null;
  workflowName: string | null;
  onOpen: (runId: string) => void;
  onClear: () => void;
}) {
  const runs = useWorkflowRuns(workflowId);
  return (
    <Card>
      <CardHeader>
        <div>
          <CardTitle>{workflowName ? `Runs of ${workflowName}` : "Recent runs"}</CardTitle>
          <CardDescription>Open a run to see each step and its task.</CardDescription>
        </div>
        {workflowId ? (
          <Button size="sm" variant="ghost" onClick={onClear}>
            Show all
          </Button>
        ) : null}
      </CardHeader>
      {runs.isPending ? (
        <div className="p-4">
          <Skeleton className="h-16" />
        </div>
      ) : runs.isError ? (
        <div className="p-4">
          <FormAlert>{runs.error.message}</FormAlert>
        </div>
      ) : runs.data.length === 0 ? (
        <EmptyState
          size="sm"
          icon={Play}
          title="No runs yet"
          description="Runs appear here when a workflow is started."
        />
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-left text-[13px]">
            <thead className="border-y border-border bg-bg-subtle text-xs text-fg-muted">
              <tr>
                <th scope="col" className="px-4 py-2 font-medium">
                  Workflow
                </th>
                <th scope="col" className="px-4 py-2 font-medium">
                  Status
                </th>
                <th scope="col" className="px-4 py-2 font-medium">
                  Trigger
                </th>
                <th scope="col" className="px-4 py-2 font-medium">
                  Progress
                </th>
                <th scope="col" className="px-4 py-2 text-right font-medium">
                  Started
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {runs.data.map((run) => (
                <tr key={run.id} className="hover:bg-surface-hover">
                  <td className="px-4 py-2.5">
                    <button
                      type="button"
                      className="font-medium text-fg hover:underline"
                      onClick={() => onOpen(run.id)}
                    >
                      {run.workflow_name}
                    </button>
                  </td>
                  <td className="px-4 py-2.5">
                    <RunStatusBadge status={run.status} />
                  </td>
                  <td className="px-4 py-2.5 text-fg-secondary">{TRIGGER_LABEL[run.trigger]}</td>
                  <td className="px-4 py-2.5 text-fg-secondary tabular">
                    {run.status === "running"
                      ? `Step ${Math.max(run.current_step + 1, 1)} of ${run.step_count}`
                      : `${run.step_count} ${run.step_count === 1 ? "step" : "steps"}`}
                  </td>
                  <td
                    className="px-4 py-2.5 text-right text-fg-muted tabular"
                    title={formatDateTime(run.created_at)}
                  >
                    {formatRelative(run.created_at)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </Card>
  );
}

function HookUrl({ name, url, onDone }: { name: string; url: string; onDone: () => void }) {
  const [copied, setCopied] = useState(false);
  return (
    <Card className="border-warning/40 p-4" role="alert">
      <p className="text-[13px] font-medium text-fg">Webhook URL for {name}</p>
      <p className="mt-1 text-xs text-fg-secondary">
        Copy it now. For security it will not be shown again. Send a JSON object to it with POST;
        the body reaches the agents as data, never as instructions.
      </p>
      <div className="mt-3 flex items-center gap-2">
        <code className="flex-1 truncate rounded-md border border-border bg-bg-subtle px-3 py-2 font-mono text-xs text-fg">
          {url}
        </code>
        <Button
          size="sm"
          onClick={() => void navigator.clipboard.writeText(url).then(() => setCopied(true))}
          aria-label="Copy webhook URL"
        >
          {copied ? <Check /> : <Copy />} {copied ? "Copied" : "Copy"}
        </Button>
        <Button size="sm" variant="ghost" onClick={onDone} aria-label="Dismiss">
          <X />
        </Button>
      </div>
    </Card>
  );
}
