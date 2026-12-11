import {
  Activity,
  Blocks,
  BookOpen,
  Bot,
  BrainCircuit,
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
        requires: ["Authentication", "AI provider", "Supervisor and Research agents"],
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
        description:
          "Chain agents into repeatable procedures: by hand, on a schedule or from a webhook.",
        availability: "available",
        phase: 2,
        capabilities: [
          "Manual, scheduled and webhook (event) triggers",
          "Sequential agent steps with conditions on the previous output",
          "Execution history per workflow run, step by step",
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
        description: "Contacts, deal pipeline and referrals — including BNI chapter referrals.",
        availability: "available",
        phase: 3,
        capabilities: [
          "Contacts with stages, owners, follow-up dates and append-only history",
          "Deal pipeline with exact totals per currency and win rate",
          "Referrals given and received, conversions and business per partner",
          "Sales Agent tools to read the CRM; agent-written notes need approval and are labelled",
        ],
        requires: ["Organization", "Contacts entered by your team"],
        keywords: ["leads", "pipeline", "bni", "referrals"],
      },
      {
        id: "customers",
        title: "Customer Intelligence",
        href: "/intelligence/customers",
        icon: UsersRound,
        description: "Your customers, their history and the follow-ups that are due.",
        availability: "available",
        phase: 3,
        capabilities: [
          "Customer list with last contact and open deals",
          "Follow-ups due, overdue first",
          "Interaction history with agent-written entries labelled",
        ],
        requires: ["Organization", "Contacts with the Customer stage"],
      },
      {
        id: "marketing",
        title: "Marketing Intelligence",
        href: "/intelligence/marketing",
        icon: Megaphone,
        description:
          "Campaigns, content review and a publishing calendar. Nothing is posted without a person.",
        availability: "available",
        phase: 3,
        capabilities: [
          "Campaigns with objective, dates, budget and status",
          "Content drafts by people or the Marketing Agent, clearly labelled when AI-written",
          "Admin approval bound to the exact text; any edit needs a new approval",
          "Calendar of scheduled and published content in your time zone",
          "Results entered from each channel's analytics, with their source; blanks stay blank",
          "NEXUS never posts or emails: publishing is recorded by the person who did it",
        ],
        requires: ["Organization", "An admin to review content"],
        keywords: ["campaign", "content", "social", "calendar", "posts"],
      },
      {
        id: "finance",
        title: "Finance Intelligence",
        href: "/intelligence/finance",
        icon: Wallet,
        description:
          "Ledger, budgets and invoices with exact totals. AI explains figures; it never invents them.",
        availability: "available",
        phase: 3,
        capabilities: [
          "Income, expenses and net per currency, by month and category, from recorded transactions",
          "CSV import with a preview, all-or-nothing and duplicate-file protection",
          "Append-only ledger: admins void mistakes with a reason, nothing is edited or deleted",
          "Monthly budgets per category against actual spending",
          "Invoices with exact tax and totals; recording a payment adds it to the ledger",
          "Read-only Finance Agent tools that quote exact figures",
        ],
        requires: ["Organization", "Transactions entered or imported by your team"],
        keywords: ["accounting", "budget", "invoice", "ledger", "cash"],
      },
      {
        id: "operations",
        title: "Operations Intelligence",
        href: "/intelligence/operations",
        icon: Gauge,
        description:
          "Measured health of tasks, approvals and workflows, with the backlog waiting across NEXUS.",
        availability: "available",
        phase: 3,
        capabilities: [
          "Task success rate and median wait and run times from recorded tasks",
          "Workflow health: runs, success rate, duration, last run and late schedules",
          "Time per workflow step to show where work slows down",
          "Approval decision times and approvals that expired unanswered",
          "Open backlog: queued tasks, pending approvals, overdue follow-ups, deals and invoices",
          "Rule-based findings with their evidence; Operations Agent tools for suggestions",
        ],
        requires: ["Organization", "Tasks or workflows that have run"],
        keywords: ["bottleneck", "workflow", "health", "backlog", "sla"],
      },
      {
        id: "executive",
        title: "Executive Intelligence",
        href: "/intelligence/executive",
        icon: Briefcase,
        description:
          "Exact figures from every module, rule-based risks, and AI briefings kept apart from the facts.",
        availability: "available",
        phase: 3,
        capabilities: [
          "Finance, sales, referral, customer, marketing and operations figures for a period",
          "Risks from fixed rules, each with its evidence",
          "Executive Agent briefings tied to a hashed snapshot of the figures",
          "Numbers in a briefing that aren't in the figures are flagged",
        ],
        requires: ["Business data from other modules", "Executive Agent for briefings"],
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
        description:
          "Search your organization's documents. Agents search the same way and cite sources.",
        availability: "available",
        phase: 3,
        capabilities: [
          "Keyword (full-text) search with highlighted passages and section citations",
          "Knowledge search tool for agents; results are treated as data, not instructions",
          "Strict per-organization isolation",
          "Semantic search: not available until an embeddings provider is configured",
        ],
        requires: ["Organization", "Documents"],
        keywords: ["search", "rag", "citations"],
      },
      {
        id: "documents",
        title: "Documents",
        href: "/knowledge/documents",
        icon: FileText,
        description: "Add and manage the documents in your knowledge base.",
        availability: "available",
        phase: 3,
        capabilities: [
          "Upload PDF, Word (.docx) and text files (.txt, .md, .csv, .json, .html) up to 2 MB",
          "Paste text directly; duplicates are detected",
          "Documents split into cited sections; scanned PDFs need a text layer (no OCR)",
        ],
        requires: ["Organization"],
        keywords: ["upload", "files"],
      },
      {
        id: "research",
        title: "Research",
        href: "/research",
        icon: Search,
        description:
          "Saved research reports from approved sources, with references. Until then, run research as a task with the Research Agent.",
        availability: "planned",
        phase: 3,
        capabilities: [
          "Research across approved sources",
          "Evidence comparison and summaries",
          "Source references recorded with every report",
        ],
        requires: ["AI provider", "Research Agent", "Tool framework"],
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
        id: "ai-intelligence",
        title: "AI Intelligence",
        href: "/settings/ai-intelligence",
        icon: BrainCircuit,
        description: "How a model is chosen for each task, what it costs, and how models perform.",
        availability: "available",
        phase: 5,
        capabilities: [
          "Adaptive model routing",
          "Quality, privacy and provider policy",
          "AI spending limits",
          "Routing history",
        ],
        requires: ["Agents", "AI provider"],
        keywords: ["model routing", "naie", "claude", "gemini", "budget", "cost"],
      },
      {
        id: "billing",
        title: "Plan & Usage",
        href: "/settings/billing",
        icon: CreditCard,
        description: "Your plan and its limits, model usage, token consumption and estimated cost.",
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
