import {
  Activity,
  Blocks,
  BookOpen,
  Bot,
  Briefcase,
  Building2,
  CheckCircle2,
  CreditCard,
  FileText,
  Gauge,
  KeyRound,
  LayoutDashboard,
  ListChecks,
  type LucideIcon,
  Megaphone,
  Plug,
  ScrollText,
  Search,
  Settings2,
  Sparkles,
  TrendingUp,
  Users,
  UsersRound,
  Wallet,
  Workflow,
} from "lucide-react";

/**
 * Delivery status of a module. Drives honest UI copy: the app never implies a
 * module works before its backing services exist.
 */
export type ModuleAvailability = "available" | "planned";

export interface NavItem {
  /** Stable identifier, also used for tests and analytics. */
  id: string;
  title: string;
  href: string;
  icon: LucideIcon;
  description: string;
  availability: ModuleAvailability;
  /** Roadmap phase that delivers this module (see docs/architecture/roadmap.md). */
  phase: 1 | 2 | 3 | 4 | 5;
  /** What the module will do once delivered. Shown on its page. */
  capabilities: string[];
  /** What must exist before the module can show real data. */
  requires: string[];
  /** Extra words that should match this page in the command palette. */
  keywords?: string[];
}

export interface NavGroup {
  id: string;
  label: string;
  items: NavItem[];
}

export const NAVIGATION: NavGroup[] = [
  {
    id: "workspace",
    label: "Workspace",
    items: [
      {
        id: "overview",
        title: "Overview",
        href: "/",
        icon: LayoutDashboard,
        description: "Your business operating system at a glance.",
        availability: "available",
        phase: 1,
        capabilities: [],
        requires: [],
        keywords: ["dashboard", "home", "executive command center"],
      },
      {
        id: "command-center",
        title: "AI Command Center",
        href: "/command-center",
        icon: Sparkles,
        description:
          "Describe an outcome in natural language. The Supervisor plans, delegates to specialist agents and reports back.",
        availability: "available",
        phase: 1,
        capabilities: [
          "Conversational task input with classification",
          "Supervisor planning and agent delegation",
          "Live execution progress and structured results",
          "Conversation history, follow-ups, cancellation and safe retry",
        ],
        requires: ["Authentication", "Claude provider", "Supervisor and Research agents"],
        keywords: ["chat", "ask", "supervisor", "new task"],
      },
      {
        id: "tasks",
        title: "Tasks",
        href: "/tasks",
        icon: ListChecks,
        description: "Every task submitted to NEXUS AI, its owner agents and its outcome.",
        availability: "available",
        phase: 1,
        capabilities: [
          "Task list with status, owner agents and timestamps",
          "Filtering by status, agent and date",
          "Cancellation of running tasks",
        ],
        requires: ["Authentication", "Organization", "Agent runtime"],
      },
      {
        id: "agents",
        title: "Agents",
        href: "/agents",
        icon: Bot,
        description: "Configure the AI agents that work for your business, and what they may do.",
        availability: "available",
        phase: 1,
        capabilities: [
          "Agent registry: Supervisor, Research, Sales, Finance and more",
          "Instructions, model settings, tool allowlists and execution limits",
          "Versioned configuration with test runs",
          "Usage and performance per agent",
        ],
        requires: ["Authentication", "Organization", "Agent registry API"],
      },
      {
        id: "workflows",
        title: "Workflows",
        href: "/workflows",
        icon: Workflow,
        description: "Trigger → Condition → Agent → Tool → Approval → Action automations.",
        availability: "planned",
        phase: 2,
        capabilities: [
          "Manual, scheduled and event-based triggers",
          "Agent, tool, approval and notification steps",
          "Execution history per workflow run",
        ],
        requires: ["Agent platform", "Approval gateway", "Background workers"],
      },
    ],
  },
  {
    id: "intelligence",
    label: "Business Intelligence",
    items: [
      {
        id: "sales",
        title: "Sales Intelligence",
        href: "/intelligence/sales",
        icon: TrendingUp,
        description: "Leads, pipeline, referrals and follow-ups — including BNI chapter workflows.",
        availability: "planned",
        phase: 3,
        capabilities: [
          "Lead management, enrichment and qualification",
          "Sales pipeline and relationship history",
          "Referral and introduction tracking for BNI members",
          "Follow-up recommendations from your own records",
        ],
        requires: ["Organization", "Contacts and leads data", "Sales Agent"],
        keywords: ["leads", "pipeline", "bni", "referrals"],
      },
      {
        id: "customers",
        title: "Customer Intelligence",
        href: "/intelligence/customers",
        icon: UsersRound,
        description: "Customer profiles, interactions, segments and retention signals.",
        availability: "planned",
        phase: 3,
        capabilities: [
          "Customer profiles and interaction history",
          "Segmentation and feedback analysis",
          "Retention insights and follow-up recommendations",
        ],
        requires: ["Organization", "Customer data", "Customer Success Agent"],
      },
      {
        id: "marketing",
        title: "Marketing Intelligence",
        href: "/intelligence/marketing",
        icon: Megaphone,
        description:
          "Campaign planning, content drafts and performance — publishing always needs approval.",
        availability: "planned",
        phase: 3,
        capabilities: [
          "Content research and draft generation",
          "Campaign planning and social calendar",
          "Audience insights and campaign performance",
        ],
        requires: ["Organization", "Brand knowledge", "Marketing Agent", "Approval gateway"],
      },
      {
        id: "finance",
        title: "Finance Intelligence",
        href: "/intelligence/finance",
        icon: Wallet,
        description:
          "Deterministic financial summaries. AI explains figures; it never invents them.",
        availability: "planned",
        phase: 3,
        capabilities: [
          "Revenue, expense and cash-flow overviews",
          "Budget monitoring and variance explanations",
          "Invoice assistance and report generation",
        ],
        requires: ["Organization", "Accounting data or integration", "Finance Agent"],
      },
      {
        id: "operations",
        title: "Operations Intelligence",
        href: "/intelligence/operations",
        icon: Gauge,
        description: "Workflow health, bottlenecks and process improvement suggestions.",
        availability: "planned",
        phase: 3,
        capabilities: [
          "Operational reports and workflow monitoring",
          "Bottleneck detection",
          "Recurring task automation",
        ],
        requires: ["Workflows", "Operations Agent"],
      },
      {
        id: "executive",
        title: "Executive Intelligence",
        href: "/intelligence/executive",
        icon: Briefcase,
        description:
          "KPIs, risks and strategic options — facts and AI suggestions clearly separated.",
        availability: "planned",
        phase: 3,
        capabilities: [
          "Executive summaries and performance reports",
          "KPI monitoring and risk detection",
          "Decision support with labelled AI suggestions",
        ],
        requires: ["Business data from other modules", "Executive Agent"],
      },
    ],
  },
  {
    id: "knowledge",
    label: "Knowledge",
    items: [
      {
        id: "knowledge-base",
        title: "Knowledge Base",
        href: "/knowledge",
        icon: BookOpen,
        description: "Organization-specific knowledge your agents can search and cite.",
        availability: "planned",
        phase: 3,
        capabilities: [
          "Semantic search over your documents (pgvector)",
          "Retrieval-augmented answers with source citations",
          "Strict per-organization isolation",
        ],
        requires: ["Organization", "Document processing pipeline", "Knowledge Agent"],
      },
      {
        id: "documents",
        title: "Documents",
        href: "/knowledge/documents",
        icon: FileText,
        description: "Upload and manage the documents that power your knowledge base.",
        availability: "planned",
        phase: 3,
        capabilities: [
          "Secure upload with type and size validation",
          "Text extraction, chunking and embedding",
          "Processing status per document",
        ],
        requires: ["Organization", "Object storage", "Background workers"],
      },
      {
        id: "research",
        title: "Research",
        href: "/research",
        icon: Search,
        description: "Structured research reports from approved sources, with references.",
        availability: "planned",
        phase: 1,
        capabilities: [
          "Research across approved sources",
          "Evidence comparison and summaries",
          "Source references recorded with every report",
        ],
        requires: ["Claude provider", "Research Agent", "Tool framework"],
      },
    ],
  },
  {
    id: "governance",
    label: "Governance",
    items: [
      {
        id: "approvals",
        title: "Approvals",
        href: "/approvals",
        icon: CheckCircle2,
        description:
          "Review the exact payload of every external or sensitive action before it runs.",
        availability: "available",
        phase: 1,
        capabilities: [
          "Inbox of pending Level 2 actions with risk classification",
          "Approvals bound to an immutable payload hash",
          "Expiry, idempotent execution and full audit trail",
        ],
        requires: ["Authentication", "Policy engine", "Approval gateway"],
      },
      {
        id: "activity",
        title: "Agent Activity",
        href: "/activity",
        icon: Activity,
        description:
          "Execution timelines, handoffs, tool calls, tokens and errors — in plain language.",
        availability: "available",
        phase: 2,
        capabilities: [
          "Run timelines with agent handoffs",
          "Tool calls, approvals and retries",
          "Token usage, model and duration per run",
        ],
        requires: ["Agent runtime", "Execution history"],
        keywords: ["observatory", "runs", "executions"],
      },
      {
        id: "audit-logs",
        title: "Audit Logs",
        href: "/audit-logs",
        icon: ScrollText,
        description:
          "Immutable record of consequential actions in this organization, by people and agents.",
        availability: "available",
        phase: 1,
        capabilities: [
          "Who did what, when, and on whose authority",
          "Filtering by actor, action and resource",
          "Export for compliance review",
        ],
        requires: ["Authentication", "Organization"],
      },
    ],
  },
  {
    id: "integrations",
    label: "Integrations",
    items: [
      {
        id: "connected-apps",
        title: "Connected Apps",
        href: "/integrations",
        icon: Plug,
        description: "Tools your organization has connected, with their scopes and health.",
        availability: "available",
        phase: 4,
        capabilities: [
          "Connection status and granted scopes",
          "Encrypted credential storage",
          "Disconnect and re-authorize",
        ],
        requires: ["Organization", "Credential vault"],
      },
      {
        id: "marketplace",
        title: "Integration Marketplace",
        href: "/integrations/marketplace",
        icon: Blocks,
        description: "Google Workspace, Slack, Microsoft 365, WhatsApp Business, CRMs and more.",
        availability: "available",
        phase: 4,
        capabilities: [
          "Browse available integrations",
          "Guided connection with least-privilege scopes",
        ],
        requires: ["Integration framework"],
      },
    ],
  },
  {
    id: "administration",
    label: "Administration",
    items: [
      {
        id: "members",
        title: "Team Members",
        href: "/settings/members",
        icon: Users,
        description: "People in this organization and their roles.",
        availability: "available",
        phase: 1,
        capabilities: ["Invitations", "Membership management", "Role assignment"],
        requires: ["Authentication", "Organization"],
      },
      {
        id: "roles",
        title: "Roles & Permissions",
        href: "/settings/roles",
        icon: KeyRound,
        description: "Role-based access control for people and agents.",
        availability: "available",
        phase: 1,
        capabilities: ["Built-in roles", "Permission matrix", "Approval authority"],
        requires: ["Authentication", "RBAC"],
      },
      {
        id: "organization",
        title: "Organization Settings",
        href: "/settings/organization",
        icon: Building2,
        description: "Organization profile and identifiers.",
        availability: "available",
        phase: 1,
        capabilities: [
          "Organization profile",
          "Level 1 auto-execution policy",
          "Data retention settings",
        ],
        requires: ["Authentication", "Organization onboarding"],
      },
      {
        id: "billing",
        title: "Billing & Usage",
        href: "/settings/billing",
        icon: CreditCard,
        description: "Model usage, token consumption and estimated cost.",
        availability: "available",
        phase: 5,
        capabilities: [
          "Usage accounting per model and source",
          "Estimated cost at list price",
          "Plans and invoicing (not connected)",
        ],
        requires: ["Usage accounting", "Billing provider"],
      },
    ],
  },
];

/** Pages reachable outside the sidebar (user menu, command palette). */
export const SECONDARY_PAGES: NavItem[] = [
  {
    id: "preferences",
    title: "Preferences",
    href: "/preferences",
    icon: Settings2,
    description: "Personal appearance and interface preferences, stored in this browser.",
    availability: "available",
    phase: 1,
    capabilities: [],
    requires: [],
    keywords: ["theme", "appearance", "dark mode", "light mode"],
  },
];

export const ALL_NAV_ITEMS: NavItem[] = [
  ...NAVIGATION.flatMap((group) => group.items),
  ...SECONDARY_PAGES,
];

export function findNavItem(id: string): NavItem {
  const item = ALL_NAV_ITEMS.find((candidate) => candidate.id === id);
  if (!item) throw new Error(`Unknown navigation item: ${id}`);
  return item;
}

/** Longest-prefix match so nested routes highlight their parent entry. */
export function matchNavItem(pathname: string): NavItem | undefined {
  const normalized = pathname.length > 1 ? pathname.replace(/\/+$/, "") : pathname;
  let best: NavItem | undefined;
  for (const item of ALL_NAV_ITEMS) {
    const isMatch =
      item.href === "/"
        ? normalized === "/"
        : normalized === item.href || normalized.startsWith(`${item.href}/`);
    if (isMatch && (!best || item.href.length > best.href.length)) best = item;
  }
  return best;
}

export function isNavItemActive(item: NavItem, pathname: string): boolean {
  return matchNavItem(pathname)?.id === item.id;
}

export interface Breadcrumb {
  label: string;
  href?: string;
}

export function getBreadcrumbs(pathname: string): Breadcrumb[] {
  const item = matchNavItem(pathname);
  if (!item) return [{ label: "NEXUS AI", href: "/" }];
  const group = NAVIGATION.find((g) => g.items.some((i) => i.id === item.id));
  const crumbs: Breadcrumb[] = [];
  if (group) crumbs.push({ label: group.label });
  crumbs.push({ label: item.title, href: item.href });
  return crumbs;
}
