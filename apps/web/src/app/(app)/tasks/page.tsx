import type { Metadata } from "next";

import { PageHeader } from "@/components/modules/page-header";
import { TasksView } from "@/components/tasks/tasks-view";
import { findNavItem } from "@/config/navigation";

const item = findNavItem("tasks");

export const metadata: Metadata = { title: item.title };

export default function TasksPage() {
  return (
    <>
      <PageHeader title={item.title} description={item.description} />
      <TasksView />
    </>
  );
}
