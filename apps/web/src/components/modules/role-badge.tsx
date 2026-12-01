import type { MembershipRole } from "@nexus/shared-types";

import { Badge } from "@/components/ui/badge";

const ROLE_TONE = {
  owner: "accent",
  admin: "info",
  member: "neutral",
  viewer: "neutral",
} as const satisfies Record<MembershipRole, "accent" | "info" | "neutral">;

export function RoleBadge({ role }: { role: MembershipRole }) {
  return <Badge tone={ROLE_TONE[role]}>{role.charAt(0).toUpperCase() + role.slice(1)}</Badge>;
}
