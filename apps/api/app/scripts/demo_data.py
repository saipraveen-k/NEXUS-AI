"""Fictional data for the Nexus Demo Enterprises organization.

Every business, person and figure here is invented. Emails use the reserved ``.example`` domain,
so nothing can reach a real inbox. Dates are offsets in days from the day the seeder runs (never
in the future), so the demo always looks current. Amounts are in paise (INR minor units).
"""

from dataclasses import dataclass, field

ORG_NAME = "Nexus Demo Enterprises"
ORG_SLUG = "nexus-demo-enterprises"
# Written to organizations.settings; the seeder only ever changes or resets an organization
# that carries this marker.
SEED_MARKER = "nexus-demo-seed-v1"
EXTERNAL_SOURCE = "nexus-demo"

PROFILE = {
    "industry": "Professional Services and Business Consulting",
    "organization_type": "Small and Medium Business",
    "currency": "INR",
    "timezone": "Asia/Kolkata",
    "status": "active",
}


def rupees(amount: float) -> int:
    """Rupees to paise."""
    return round(amount * 100)


# --- CRM -------------------------------------------------------------------------------------


@dataclass(frozen=True)
class DemoContact:
    key: str
    full_name: str
    company: str
    job_title: str
    stage: str  # lead | prospect | customer | former_customer | partner
    source: str
    notes: str = ""
    follow_up_in_days: int | None = None  # negative = overdue

    @property
    def email(self) -> str:
        first = next(p for p in self.full_name.split() if not p.endswith(".")).lower()
        domain = "".join(ch for ch in self.company.lower() if ch.isalnum())[:24]
        return f"{first}@{domain}.example"


BNI = "BNI referral"
WEB = "Website inquiry"
LINKEDIN = "LinkedIn"
DIRECT = "Direct inquiry"
EVENT = "Event networking"
PARTNER = "Partner referral"

CONTACTS: list[DemoContact] = [
    # Customers
    DemoContact(
        "kaveri-1",
        "Meera Raghavan",
        "Kaveri Textiles Pvt Ltd",
        "Managing Director",
        "customer",
        BNI,
        "Retainer client since 2025. Prefers WhatsApp updates before calls.",
        -4,
    ),
    DemoContact(
        "kaveri-2",
        "Prakash Iyer",
        "Kaveri Textiles Pvt Ltd",
        "Finance Controller",
        "customer",
        BNI,
        "Approves invoices. Asks for GST breakdown on every invoice.",
        follow_up_in_days=8,
    ),
    DemoContact(
        "sundaram-1",
        "Vikram Sundaram",
        "Sundaram Logistics",
        "Founder & CEO",
        "customer",
        PARTNER,
        "Process automation project live since August.",
        6,
    ),
    DemoContact(
        "sundaram-2",
        "Lakshmi Narayan",
        "Sundaram Logistics",
        "Operations Head",
        "customer",
        PARTNER,
        "Day-to-day contact for the warehouse SOP rollout.",
    ),
    DemoContact(
        "lotus-1",
        "Dr. Anjali Menon",
        "Lotus Dental Clinics",
        "Owner",
        "customer",
        WEB,
        "Three clinics. Wants patient-retention reporting.",
        -9,
    ),
    DemoContact(
        "lotus-2", "Rahul Pillai", "Lotus Dental Clinics", "Practice Manager", "customer", WEB
    ),
    DemoContact(
        "vistara-1",
        "Sanjay Kapoor",
        "Vistara Interiors",
        "Partner",
        "customer",
        EVENT,
        "Met at the Chennai SME Summit. Growth strategy engagement.",
        3,
    ),
    DemoContact(
        "vistara-2", "Priya Deshmukh", "Vistara Interiors", "Marketing Lead", "customer", EVENT
    ),
    # Prospects
    DemoContact(
        "brightpath-1",
        "Kavya Reddy",
        "Brightpath Learning Academy",
        "Director",
        "prospect",
        LINKEDIN,
        "Interested in admissions-funnel review. Budget approval in January.",
        2,
    ),
    DemoContact(
        "brightpath-2",
        "Arvind Rao",
        "Brightpath Learning Academy",
        "Administrator",
        "prospect",
        LINKEDIN,
    ),
    DemoContact(
        "coastal-1",
        "Farhan Qureshi",
        "Coastal Spices Exports",
        "Export Manager",
        "prospect",
        BNI,
        "Needs export documentation SOPs. Proposal sent; no reply yet.",
        -6,
    ),
    DemoContact(
        "coastal-2", "Shalini George", "Coastal Spices Exports", "Director", "prospect", BNI
    ),
    DemoContact(
        "meridian-1",
        "Rohan Malhotra",
        "Meridian Hotels & Suites",
        "General Manager",
        "prospect",
        DIRECT,
        "Two properties. Negotiating scope of the guest-experience audit.",
        1,
    ),
    DemoContact(
        "meridian-2",
        "Neha Bhatia",
        "Meridian Hotels & Suites",
        "HR Manager",
        "prospect",
        DIRECT,
        follow_up_in_days=4,
    ),
    DemoContact(
        "indigo-1",
        "Aditya Verma",
        "Indigo Fitness Studios",
        "Co-founder",
        "prospect",
        EVENT,
        "Wants a membership-retention playbook.",
        10,
    ),
    DemoContact(
        "indigo-2", "Sneha Kulkarni", "Indigo Fitness Studios", "Co-founder", "prospect", EVENT
    ),
    # Leads
    DemoContact(
        "greenleaf-1",
        "Harish Gowda",
        "Greenleaf Organic Foods",
        "Founder",
        "lead",
        WEB,
        "Filled the website form asking about pricing packages.",
        0,
    ),
    DemoContact(
        "greenleaf-2", "Divya Shetty", "Greenleaf Organic Foods", "Sales Manager", "lead", WEB
    ),
    DemoContact(
        "nila-1",
        "Karthik Subramanian",
        "Nila Software Labs",
        "CEO",
        "lead",
        LINKEDIN,
        "Connected on LinkedIn after our post on SOPs for startups.",
        5,
    ),
    DemoContact(
        "nila-2", "Ishita Banerjee", "Nila Software Labs", "People Operations", "lead", LINKEDIN
    ),
    DemoContact(
        "riverbend-1",
        "Manoj Thakur",
        "Riverbend Pharma Distributors",
        "Director",
        "lead",
        PARTNER,
        "Referred by Harbor Insurance Brokers. Not contacted yet.",
        -2,
    ),
    DemoContact(
        "riverbend-2",
        "Pooja Agarwal",
        "Riverbend Pharma Distributors",
        "Accounts Head",
        "lead",
        PARTNER,
    ),
    # Former customer
    DemoContact(
        "arjun-1",
        "Suresh Natarajan",
        "Arjun Auto Components",
        "Plant Head",
        "former_customer",
        DIRECT,
        "Project completed in March. Possible re-engagement in Q1.",
        14,
    ),
    DemoContact(
        "arjun-2",
        "Revathi Krishnan",
        "Arjun Auto Components",
        "Quality Manager",
        "former_customer",
        DIRECT,
    ),
    # BNI and channel partners
    DemoContact(
        "pinnacle-1",
        "Deepak Chawla",
        "Pinnacle Realty Advisors",
        "Principal",
        "partner",
        BNI,
        "BNI Aurora chapter member. Strong source of SME referrals.",
        follow_up_in_days=-1,
    ),
    DemoContact(
        "pinnacle-2", "Asha Varghese", "Pinnacle Realty Advisors", "Associate", "partner", BNI
    ),
    DemoContact(
        "harbor-1",
        "Imran Sheikh",
        "Harbor Insurance Brokers",
        "Founder",
        "partner",
        BNI,
        "BNI Aurora chapter. Refers manufacturing and pharma clients.",
    ),
    DemoContact(
        "harbor-2",
        "Nandini Joshi",
        "Harbor Insurance Brokers",
        "Relationship Manager",
        "partner",
        BNI,
    ),
    DemoContact(
        "saffron-1",
        "Gaurav Mehta",
        "Saffron Events Co.",
        "Owner",
        "partner",
        EVENT,
        "Runs the Chennai SME Summit. Co-marketing partner.",
    ),
    DemoContact(
        "saffron-2", "Ritu Saxena", "Saffron Events Co.", "Partnerships Lead", "partner", EVENT
    ),
]


@dataclass(frozen=True)
class DemoDeal:
    contact: str
    title: str
    stage: str  # new | qualified | proposal | negotiation | won | lost
    amount: float
    close_in_days: int | None = None


DEALS: list[DemoDeal] = [
    DemoDeal("kaveri-1", "Kaveri: annual advisory retainer 2027", "negotiation", 1_440_000, 20),
    DemoDeal("kaveri-1", "Kaveri: inventory process redesign", "won", 380_000),
    DemoDeal("sundaram-1", "Sundaram: warehouse SOP rollout", "won", 520_000),
    DemoDeal("sundaram-1", "Sundaram: driver-safety training programme", "proposal", 210_000, 25),
    DemoDeal("lotus-1", "Lotus: patient-retention dashboard", "won", 275_000),
    DemoDeal("lotus-1", "Lotus: fourth clinic launch plan", "qualified", 180_000, 45),
    DemoDeal("vistara-1", "Vistara: growth strategy engagement", "negotiation", 640_000, 14),
    DemoDeal("brightpath-1", "Brightpath: admissions-funnel review", "proposal", 300_000, 35),
    DemoDeal("coastal-1", "Coastal Spices: export documentation SOPs", "proposal", 260_000, 18),
    DemoDeal("meridian-1", "Meridian: guest-experience audit", "negotiation", 450_000, 12),
    DemoDeal("indigo-1", "Indigo: membership-retention playbook", "qualified", 150_000, 40),
    DemoDeal("greenleaf-1", "Greenleaf: go-to-market starter package", "new", 120_000, 60),
    DemoDeal("nila-1", "Nila: people-operations SOP kit", "new", 95_000, 60),
    DemoDeal("riverbend-1", "Riverbend: distributor compliance review", "new", 350_000, 75),
    DemoDeal("arjun-1", "Arjun: lean manufacturing refresh", "qualified", 420_000, 50),
    DemoDeal("greenleaf-2", "Greenleaf: sales team training", "new", 80_000, 70),
    DemoDeal("meridian-2", "Meridian: HR policy handbook", "qualified", 110_000, 30),
    DemoDeal("vistara-2", "Vistara: brand refresh workshop", "lost", 90_000),
    DemoDeal("arjun-2", "Arjun: ISO audit preparation", "lost", 230_000),
    DemoDeal("coastal-2", "Coastal Spices: pricing strategy sprint", "qualified", 160_000, 28),
]

# (contact key, kind, days ago, summary)
INTERACTIONS: list[tuple[str, str, int, str]] = [
    (
        "kaveri-1",
        "meeting",
        3,
        "Quarterly review. Inventory redesign cut stock-outs; Meera asked for 2027 retainer terms.",
    ),
    ("kaveri-1", "email", 11, "Sent the 2027 retainer proposal with three options."),
    ("kaveri-2", "email", 18, "Shared the GST breakdown for invoice NDE-2026-003 as requested."),
    ("kaveri-2", "call", 40, "Confirmed purchase-order process for the inventory project."),
    ("sundaram-1", "meeting", 6, "SOP rollout steering meeting. Two warehouses live, one pending."),
    ("sundaram-1", "email", 15, "Sent the driver-safety training proposal."),
    ("sundaram-2", "call", 9, "Lakshmi flagged slow adoption at the Ambattur warehouse."),
    ("lotus-1", "email", 21, "Sent the retention dashboard demo link. No reply yet."),
    ("lotus-1", "meeting", 52, "Kick-off for the patient-retention dashboard."),
    ("lotus-2", "call", 30, "Walked Rahul through the weekly no-show report."),
    (
        "vistara-1",
        "meeting",
        4,
        "Negotiation call on growth-strategy scope; Sanjay wants a phased start.",
    ),
    ("vistara-2", "email", 33, "Vistara declined the brand refresh workshop for this year."),
    (
        "brightpath-1",
        "meeting",
        12,
        "Discovery session on admissions funnel; enquiry-to-visit rate is low.",
    ),
    ("brightpath-1", "email", 8, "Sent the admissions-funnel review proposal."),
    ("coastal-1", "email", 20, "Sent export documentation SOP proposal. Two reminders unanswered."),
    ("coastal-1", "call", 27, "Farhan described delays caused by missing certificates of origin."),
    ("coastal-2", "meeting", 16, "Shalini interested in a short pricing-strategy sprint."),
    (
        "meridian-1",
        "meeting",
        5,
        "Agreed audit covers both properties; discussing payment schedule.",
    ),
    ("meridian-2", "email", 13, "Neha asked for a sample HR policy handbook table of contents."),
    (
        "indigo-1",
        "meeting",
        24,
        "Met at the SME Summit follow-up coffee. Churn is around 9% a month.",
    ),
    ("indigo-2", "email", 22, "Sent a case study on membership retention."),
    ("greenleaf-1", "email", 2, "Replied to website enquiry with service packages and pricing."),
    ("greenleaf-2", "note", 2, "Divya wants sales-team training after the go-to-market work."),
    ("nila-1", "email", 7, "Karthik asked whether we work with 20-person startups."),
    (
        "riverbend-1",
        "note",
        3,
        "Referral from Harbor Insurance Brokers. First call not scheduled yet.",
    ),
    ("arjun-1", "call", 35, "Suresh may restart lean manufacturing work after Q1 budgets."),
    ("arjun-2", "email", 60, "Arjun chose another firm for ISO audit preparation on price."),
    ("pinnacle-1", "meeting", 10, "BNI one-to-one. Deepak will introduce two property developers."),
    ("harbor-1", "meeting", 17, "BNI one-to-one. Imran introduced Riverbend Pharma Distributors."),
    ("saffron-1", "meeting", 29, "Planned our speaking slot at the next SME Summit."),
    ("saffron-2", "email", 26, "Ritu shared the attendee list format for the summit."),
    ("pinnacle-2", "call", 45, "Asha asked for our one-page services sheet to share with clients."),
]

# (direction, partner contact, referred contact, status, amount, days ago, chapter, notes)
REFERRALS: list[tuple[str, str, str, str, float | None, int, str | None, str]] = [
    (
        "received",
        "harbor-1",
        "riverbend-1",
        "open",
        None,
        3,
        "BNI Aurora",
        "Pharma distributor needing compliance review.",
    ),
    (
        "received",
        "pinnacle-1",
        "kaveri-1",
        "converted",
        380_000,
        210,
        "BNI Aurora",
        "Became a retainer client.",
    ),
    (
        "received",
        "harbor-1",
        "coastal-1",
        "contacted",
        None,
        30,
        "BNI Aurora",
        "Exporter; proposal sent.",
    ),
    (
        "received",
        "saffron-1",
        "vistara-1",
        "converted",
        640_000,
        120,
        None,
        "Met through the SME Summit.",
    ),
    (
        "received",
        "pinnacle-2",
        "sundaram-1",
        "converted",
        520_000,
        150,
        "BNI Aurora",
        "Logistics founder.",
    ),
    ("received", "saffron-2", "indigo-1", "contacted", None, 25, None, "Fitness studio chain."),
    (
        "received",
        "harbor-2",
        "arjun-1",
        "closed_lost",
        None,
        90,
        "BNI Aurora",
        "Chose another firm.",
    ),
    (
        "given",
        "harbor-1",
        "lotus-1",
        "converted",
        45_000,
        60,
        "BNI Aurora",
        "We referred Lotus for clinic insurance.",
    ),
    (
        "given",
        "pinnacle-1",
        "meridian-1",
        "contacted",
        None,
        20,
        "BNI Aurora",
        "Meridian looking at a third property.",
    ),
    (
        "given",
        "saffron-1",
        "brightpath-1",
        "open",
        None,
        9,
        None,
        "Brightpath wants to host an education fair.",
    ),
]

# --- Finance ---------------------------------------------------------------------------------

BUDGET_CATEGORIES: dict[str, float] = {
    "Rent": 85_000,
    "Software": 30_000,
    "Marketing": 60_000,
    "Travel": 25_000,
    "Professional fees": 40_000,
}


@dataclass(frozen=True)
class DemoTransaction:
    months_ago: int
    day: int
    kind: str  # income | expense
    description: str
    category: str
    counterparty: str | None
    amount: float


def _monthly(months_ago: int) -> list[DemoTransaction]:
    return [
        DemoTransaction(
            months_ago,
            2,
            "income",
            "Advisory retainer",
            "Consulting",
            "Kaveri Textiles Pvt Ltd",
            120_000,
        ),
        DemoTransaction(
            months_ago,
            3,
            "expense",
            "Office rent, Anna Nagar",
            "Rent",
            "Fictional Estates LLP",
            85_000,
        ),
        DemoTransaction(
            months_ago,
            5,
            "expense",
            "Software subscriptions (CRM, accounting, design)",
            "Software",
            "Various vendors",
            27_500 + 1_500 * (months_ago % 3),
        ),
    ]


# 6 months x 3 recurring = 18, plus 12 one-off = 30 transactions.
TRANSACTIONS: list[DemoTransaction] = [
    *(t for m in range(6) for t in _monthly(m)),
    DemoTransaction(
        5,
        18,
        "income",
        "Workshop: SOPs for growing teams",
        "Training",
        "Saffron Events Co.",
        65_000,
    ),
    DemoTransaction(5, 21, "expense", "LinkedIn sponsored posts", "Marketing", "LinkedIn", 22_000),
    DemoTransaction(
        4, 12, "expense", "Travel to Coimbatore client site", "Travel", "Fictional Travels", 18_400
    ),
    DemoTransaction(
        4, 25, "income", "Process audit, phase 1", "Consulting", "Arjun Auto Components", 150_000
    ),
    DemoTransaction(
        3,
        9,
        "expense",
        "Chartered accountant fees, Q2",
        "Professional fees",
        "R. Iyer & Associates",
        38_000,
    ),
    DemoTransaction(
        3, 20, "expense", "SME Summit stall and printing", "Marketing", "Saffron Events Co.", 54_000
    ),
    DemoTransaction(
        2, 7, "expense", "Travel to Madurai, Lotus clinics", "Travel", "Fictional Travels", 26_900
    ),
    DemoTransaction(
        2, 16, "income", "Strategy workshop", "Training", "Brightpath Learning Academy", 40_000
    ),
    DemoTransaction(
        1,
        6,
        "expense",
        "Email newsletter tool, annual plan",
        "Marketing",
        "Fictional Mail Co.",
        18_000,
    ),
    DemoTransaction(
        1,
        14,
        "expense",
        "Legal review of client contracts",
        "Professional fees",
        "Fictional Legal LLP",
        45_000,
    ),
    DemoTransaction(0, 4, "expense", "Google Ads, December", "Marketing", "Google Ads", 31_500),
    DemoTransaction(
        0, 8, "expense", "Client visit, Meridian Hotels", "Travel", "Fictional Travels", 12_300
    ),
]


@dataclass(frozen=True)
class DemoInvoice:
    number: str
    contact: str
    issued_days_ago: int
    due_in_days_after_issue: int
    lines: list[tuple[str, int, float]]  # description, quantity, unit amount in rupees
    status: str  # draft | sent | paid
    paid_days_ago: int | None = None
    notes: str = ""
    tax_rate_bps: int = 1800  # 18% GST


INVOICES: list[DemoInvoice] = [
    DemoInvoice(
        "NDE-2026-001",
        "sundaram-1",
        120,
        15,
        [("Warehouse SOP rollout, phase 1", 1, 260_000)],
        "paid",
        100,
    ),
    DemoInvoice(
        "NDE-2026-002", "lotus-1", 95, 15, [("Patient-retention dashboard", 1, 275_000)], "paid", 70
    ),
    DemoInvoice(
        "NDE-2026-003", "kaveri-1", 80, 15, [("Inventory process redesign", 1, 380_000)], "paid", 60
    ),
    DemoInvoice(
        "NDE-2026-004",
        "sundaram-1",
        55,
        15,
        [("Warehouse SOP rollout, phase 2", 1, 260_000)],
        "paid",
        30,
    ),
    DemoInvoice(
        "NDE-2026-005",
        "vistara-1",
        50,
        15,
        [("Growth strategy discovery", 1, 120_000)],
        "sent",
        notes="Overdue: reminder sent twice.",
    ),
    DemoInvoice(
        "NDE-2026-006", "kaveri-2", 40, 15, [("Advisory hours (October)", 12, 6_500)], "sent"
    ),
    DemoInvoice("NDE-2026-007", "lotus-2", 34, 14, [("Clinic staff training", 2, 22_000)], "sent"),
    DemoInvoice(
        "NDE-2026-008",
        "meridian-1",
        6,
        21,
        [("Guest-experience audit, deposit", 1, 90_000)],
        "sent",
    ),
    DemoInvoice(
        "NDE-2026-009", "brightpath-1", 4, 30, [("Strategy workshop follow-up", 1, 35_000)], "sent"
    ),
    DemoInvoice(
        "NDE-2026-010", "indigo-1", 1, 30, [("Membership-retention diagnostic", 1, 50_000)], "draft"
    ),
]

# --- Marketing -------------------------------------------------------------------------------


@dataclass(frozen=True)
class DemoCampaign:
    key: str
    name: str
    kind: str
    audience: str
    objective: str
    status: str  # planned | active | completed
    start_days_ago: int
    end_in_days: int  # negative = ended in the past
    budget: float


CAMPAIGNS: list[DemoCampaign] = [
    DemoCampaign(
        "email",
        "Monthly SME Insights newsletter",
        "Email marketing",
        "Owners of 10-200 person businesses in Tamil Nadu",
        "Grow the newsletter list and turn readers into discovery calls.",
        "active",
        150,
        30,
        60_000,
    ),
    DemoCampaign(
        "referral",
        "BNI referral boost",
        "Referral campaign",
        "BNI Aurora chapter members and their clients",
        "Double partner referrals with a one-page services sheet and a referral thank-you offer.",
        "active",
        90,
        45,
        25_000,
    ),
    DemoCampaign(
        "social",
        "SOPs that scale - LinkedIn series",
        "Social media campaign",
        "Founders and operations heads on LinkedIn",
        "Build authority on process design with a weekly post series.",
        "completed",
        120,
        -20,
        40_000,
    ),
    DemoCampaign(
        "launch",
        "Launch: AI-readiness assessment",
        "Product launch",
        "Existing clients and warm prospects",
        "Launch the fixed-price AI-readiness assessment and book 10 assessments.",
        "planned",
        0,
        75,
        80_000,
    ),
    DemoCampaign(
        "retention",
        "Client success check-ins",
        "Customer retention campaign",
        "Current and former customers",
        "Keep retainer renewals above 90% with quarterly value reviews.",
        "completed",
        200,
        -60,
        15_000,
    ),
]


@dataclass(frozen=True)
class DemoContent:
    campaign: str
    channel: str
    title: str
    body: str
    status: str  # idea | draft | in_review | approved | published
    published_days_ago: int | None = None
    # (impressions, clicks, conversions, spend in rupees) for published content
    result: tuple[int, int, int, float] | None = None


CONTENT: list[DemoContent] = [
    DemoContent(
        "email",
        "newsletter",
        "October issue: 5 signs your SOPs are out of date",
        "Five warning signs, with a checklist readers can use in 15 minutes.",
        "published",
        70,
        (2_400, 312, 9, 4_000),
    ),
    DemoContent(
        "email",
        "newsletter",
        "November issue: closing the books faster",
        "How three clients cut month-end close from 10 days to 4.",
        "published",
        40,
        (2_650, 298, 7, 4_000),
    ),
    DemoContent(
        "email",
        "newsletter",
        "December issue: planning 2027 on one page",
        "A one-page annual plan template for SME owners.",
        "published",
        9,
        (2_800, 356, 11, 4_000),
    ),
    DemoContent(
        "email",
        "newsletter",
        "January issue: hiring your first operations manager",
        "Draft outline: role scope, salary bands, first 90 days.",
        "draft",
    ),
    DemoContent(
        "referral",
        "email",
        "Thank-you note to referring partners",
        "Thanks partners and explains the referral thank-you offer.",
        "published",
        60,
        (180, 64, 4, 0),
    ),
    DemoContent(
        "referral",
        "other",
        "One-page services sheet for BNI partners",
        "Services, typical client, and how to introduce us.",
        "approved",
    ),
    DemoContent(
        "referral",
        "linkedin",
        "Post: what a good referral looks like",
        "Describes our ideal client so partners can spot them.",
        "in_review",
    ),
    DemoContent(
        "social",
        "linkedin",
        "Post 1: The 3-page SOP rule",
        "Why the best SOPs fit on three pages.",
        "published",
        110,
        (9_800, 420, 6, 10_000),
    ),
    DemoContent(
        "social",
        "linkedin",
        "Post 2: Checklists beat manuals",
        "A logistics client's story of replacing a 60-page manual.",
        "published",
        95,
        (12_400, 515, 8, 10_000),
    ),
    DemoContent(
        "social",
        "linkedin",
        "Post 3: Owners should not be the bottleneck",
        "Delegation framework with a free template.",
        "published",
        80,
        (15_100, 690, 12, 10_000),
    ),
    DemoContent(
        "launch",
        "blog",
        "Is your business ready for AI? A 20-question check",
        "Launch article for the AI-readiness assessment.",
        "in_review",
    ),
    DemoContent(
        "launch",
        "email",
        "Launch email to existing clients",
        "Announces the assessment with an early-client price.",
        "draft",
    ),
    DemoContent(
        "launch",
        "linkedin",
        "Launch post with a short demo video",
        "Idea: a 60-second video walking through the assessment report.",
        "idea",
    ),
    DemoContent(
        "retention",
        "email",
        "Quarterly value review invitation",
        "Invites clients to a 30-minute review of results delivered.",
        "approved",
    ),
    DemoContent(
        "retention",
        "newsletter",
        "Client-only tips: preparing for audits",
        "Idea for a client-only newsletter section.",
        "idea",
    ),
]

# --- Workflows (manual only: nothing runs until a person starts it) ---------------------------

WORKFLOWS: list[tuple[str, str, list[tuple[str, str, str]]]] = [
    (
        "Weekly receivables review",
        "Finance checks unpaid and overdue invoices; nothing is sent to customers.",
        [
            (
                "Review receivables",
                "finance",
                "List unpaid and overdue invoices with amounts and days overdue, then suggest "
                "which to follow up first. Do not contact anyone.",
            )
        ],
    ),
    (
        "Monday pipeline and follow-ups",
        "Sales reviews the pipeline, then Customer Success lists follow-ups due this week.",
        [
            (
                "Pipeline review",
                "sales",
                "Summarise the open pipeline by stage and name the three deals most likely to "
                "close this month, using CRM records only.",
            ),
            (
                "Follow-ups due",
                "customer_success",
                "List contacts whose follow-up is overdue or due in the next 7 days. Propose next "
                "steps, but do not change any record.",
            ),
        ],
    ),
]

# --- Team (pending invitations; no accounts or passwords are created) -------------------------

INVITATIONS: list[tuple[str, str]] = [
    ("ops.manager@nexus-demo.example", "admin"),
    ("sales.lead@nexus-demo.example", "member"),
    ("finance.associate@nexus-demo.example", "viewer"),
]


@dataclass(frozen=True)
class DemoDocument:
    title: str
    text: str
    tags: list[str] = field(default_factory=list)
