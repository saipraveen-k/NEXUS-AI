import { Check, Minus } from "lucide-react";

import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";

import { RoleBadge } from "./role-badge";

/**
 * The permissions enforced by the API and by row-level security policies.
 * This table documents them; it does not grant anything. Built-in roles are fixed.
 */
const PERMISSIONS: { label: string; roles: [boolean, boolean, boolean, boolean] }[] = [
  { label: "View dashboards, agents, tasks and approvals", roles: [true, true, true, true] },
  { label: "Submit tasks and chat with agents", roles: [true, true, true, false] },
  { label: "Create and edit agents", roles: [true, true, false, false] },
  { label: "Approve or reject Level 2 actions", roles: [true, true, false, false] },
  { label: "Manage webhooks and integrations", roles: [true, true, false, false] },
  { label: "Change the Level 1 auto-execution policy", roles: [true, true, false, false] },
  { label: "Invite members, change roles (except owner)", roles: [true, true, false, false] },
  { label: "Read the audit log", roles: [true, true, false, false] },
  { label: "Grant or remove the owner role", roles: [true, false, false, false] },
];

const ROLES = ["owner", "admin", "member", "viewer"] as const;

export function RolesMatrix() {
  return (
    <Card>
      <CardHeader>
        <div>
          <CardTitle>Built-in roles</CardTitle>
          <CardDescription>
            Enforced by the API and by database row-level security. Every organization keeps at
            least one owner. Agents act with the permissions of the person who started the task, and
            Level 2 actions always wait for an admin&apos;s approval.
          </CardDescription>
        </div>
      </CardHeader>
      <div className="overflow-x-auto">
        <table className="w-full text-left text-[13px]">
          <thead className="border-y border-border bg-bg-subtle text-xs text-fg-muted">
            <tr>
              <th scope="col" className="px-4 py-2 font-medium">
                Permission
              </th>
              {ROLES.map((role) => (
                <th key={role} scope="col" className="px-4 py-2 text-center font-medium">
                  <RoleBadge role={role} />
                </th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-border">
            {PERMISSIONS.map((permission) => (
              <tr key={permission.label}>
                <th scope="row" className="px-4 py-2.5 font-normal text-fg">
                  {permission.label}
                </th>
                {permission.roles.map((allowed, index) => (
                  <td key={ROLES[index]} className="px-4 py-2.5 text-center">
                    {allowed ? (
                      <Check className="mx-auto size-4 text-success" aria-label="Allowed" />
                    ) : (
                      <Minus className="mx-auto size-4 text-fg-muted" aria-label="Not allowed" />
                    )}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </Card>
  );
}
