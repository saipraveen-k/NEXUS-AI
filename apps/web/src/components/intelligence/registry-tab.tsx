"use client";

import type { RegistryModel } from "@nexus/shared-types";

import { Badge } from "@/components/ui/badge";
import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";

import { formatMoney, humanize, providerLabel, Table, tableHead, Td, Th } from "./shared";

const compact = new Intl.NumberFormat("en-US", { notation: "compact" });

function capabilities(model: RegistryModel): string {
  const found = [
    model.function_calling && "tools",
    model.web_search && "web search",
    model.web_fetch && "web pages",
    model.vision && "images",
  ].filter(Boolean);
  return found.join(", ") || "text only";
}

export function RegistryTab({ models }: { models: RegistryModel[] }) {
  return (
    <Card>
      <CardHeader className="flex-col items-start gap-0.5">
        <CardTitle>Model registry</CardTitle>
        <CardDescription>
          What each model can do on this platform. Quality is the operator&apos;s rating used for
          ranking, not a benchmark result. Prices are list prices per million tokens.
        </CardDescription>
      </CardHeader>
      <Table label="Model registry">
        <thead className={tableHead}>
          <tr>
            <Th>Model</Th>
            <Th>Status</Th>
            <Th className="text-right">Quality</Th>
            <Th>Speed</Th>
            <Th>Can use</Th>
            <Th className="text-right">Context</Th>
            <Th className="text-right">Input / output</Th>
          </tr>
        </thead>
        <tbody className="divide-y divide-border">
          {models.map((model) => (
            <tr key={model.id}>
              <Td className="text-fg">
                {model.display_name}
                <span className="block text-xs text-fg-muted">{providerLabel(model.provider)}</span>
              </Td>
              <Td>
                <Badge tone={model.available ? "success" : "neutral"}>
                  {model.available ? "Available" : "Not available"}
                </Badge>
                {model.unavailable_reason ? (
                  <span className="mt-1 block text-xs text-fg-muted">
                    {humanize(model.unavailable_reason)}
                  </span>
                ) : null}
              </Td>
              <Td className="text-right tabular-nums">{model.quality}</Td>
              <Td>{humanize(model.latency)}</Td>
              <Td>{humanize(capabilities(model))}</Td>
              <Td className="text-right tabular-nums">{compact.format(model.context_window)}</Td>
              <Td className="text-right tabular-nums">
                {model.price ? (
                  <a
                    href={model.price.source}
                    target="_blank"
                    rel="noreferrer"
                    className="underline decoration-border underline-offset-2 hover:text-fg"
                  >
                    {formatMoney(model.price.input_usd_per_mtok)} /{" "}
                    {formatMoney(model.price.output_usd_per_mtok)}
                  </a>
                ) : (
                  "Unknown"
                )}
                <span className="block text-xs text-fg-muted">
                  {model.billing_tier === "free"
                    ? "Free tier: no charge"
                    : model.next_price
                      ? `${formatMoney(model.next_price.input_usd_per_mtok)} / ${formatMoney(model.next_price.output_usd_per_mtok)} from ${model.next_price.effective_from}`
                      : `Checked ${model.verified_on}`}
                </span>
              </Td>
            </tr>
          ))}
        </tbody>
      </Table>
    </Card>
  );
}
