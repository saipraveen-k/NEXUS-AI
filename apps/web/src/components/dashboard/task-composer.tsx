"use client";

import { useRouter } from "next/navigation";

import { TaskComposerForm } from "@/components/tasks/task-composer-form";

/** Natural-language task entry on the Overview; opens the conversation in the Command Center. */
export function TaskComposer() {
  const router = useRouter();
  return (
    <TaskComposerForm
      onSubmitted={(task) => router.push(`/command-center?c=${task.conversation_id}`)}
    />
  );
}
