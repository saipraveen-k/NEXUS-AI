"use client";

import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { useIntelligenceStatus, useModelRegistry, useSavePolicy } from "@/hooks/use-intelligence";

import { BudgetTab } from "./budget-tab";
import { HistoryTab } from "./history-tab";
import { OverviewTab } from "./overview-tab";
import { PerformanceTab } from "./performance-tab";
import { PolicyTab } from "./policy-tab";
import { RegistryTab } from "./registry-tab";
import { QueryState } from "./shared";

export function IntelligenceView() {
  const status = useIntelligenceStatus();
  const models = useModelRegistry();
  const save = useSavePolicy(status.data?.policy ?? null);
  // Forms restart from the saved policy whenever a newer version of it arrives.
  const policy = status.data?.policy;
  const formKey = policy ? `${policy.id}:${policy.version}` : "default";

  return (
    <QueryState query={status.isPending || status.isError ? status : models} what="model routing">
      {status.data && models.data ? (
        <Tabs defaultValue="overview" onValueChange={() => save.reset()}>
          <TabsList className="flex-wrap">
            <TabsTrigger value="overview">Overview</TabsTrigger>
            <TabsTrigger value="performance">Performance</TabsTrigger>
            <TabsTrigger value="policy">Policy</TabsTrigger>
            <TabsTrigger value="budget">Budget</TabsTrigger>
            <TabsTrigger value="registry">Models</TabsTrigger>
            <TabsTrigger value="history">History</TabsTrigger>
          </TabsList>
          <TabsContent value="overview">
            <OverviewTab status={status.data} />
          </TabsContent>
          <TabsContent value="performance">
            <PerformanceTab />
          </TabsContent>
          <TabsContent value="policy">
            <PolicyTab key={formKey} status={status.data} models={models.data} save={save} />
          </TabsContent>
          <TabsContent value="budget">
            <BudgetTab key={formKey} status={status.data} save={save} />
          </TabsContent>
          <TabsContent value="registry">
            <RegistryTab models={models.data} />
          </TabsContent>
          <TabsContent value="history">
            <HistoryTab models={models.data} />
          </TabsContent>
        </Tabs>
      ) : null}
    </QueryState>
  );
}
