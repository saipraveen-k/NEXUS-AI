"""Industry packs: a starting set of agents and manual workflows for a type of business.

Applying a pack copies built-in agent templates (with a short industry focus added to their
instructions) and creates workflows that run only when someone starts them. Nothing runs on a
schedule or reacts to outside events until an admin changes the trigger, and every external
write still goes through approvals. Packs contain no sample business data.
"""

from dataclasses import dataclass

from app.agents.templates import AgentType


@dataclass(frozen=True, slots=True)
class PackAgent:
    type: AgentType
    focus: str  # appended to the template's instructions


@dataclass(frozen=True, slots=True)
class PackStep:
    name: str
    agent: AgentType  # resolved to the pack's agent of this type
    instruction: str


@dataclass(frozen=True, slots=True)
class PackWorkflow:
    name: str
    description: str
    steps: tuple[PackStep, ...]


@dataclass(frozen=True, slots=True)
class IndustryPack:
    key: str
    name: str
    description: str
    agents: tuple[PackAgent, ...]
    workflows: tuple[PackWorkflow, ...]


_REVIEW = "Write a draft only; a person reviews it before anything is sent."

PACKS: tuple[IndustryPack, ...] = (
    IndustryPack(
        key="professional_services",
        name="Professional services",
        description="Consultancies, agencies and firms that sell expertise by the project or hour.",
        agents=(
            PackAgent(
                AgentType.SALES,
                "The organization sells professional services. Qualify leads on budget, "
                "decision-maker, scope and timing, and propose a discovery call.",
            ),
            PackAgent(
                AgentType.CUSTOMER_SUCCESS,
                "Clients buy projects and retainers. Watch for scope creep, slipping "
                "deadlines and unanswered client messages.",
            ),
            PackAgent(
                AgentType.FINANCE,
                "Revenue comes from invoices for projects and retainers. Focus on overdue "
                "receivables and utilisation of billable time.",
            ),
        ),
        workflows=(
            PackWorkflow(
                name="Qualify a new enquiry",
                description="Assess an enquiry and draft a reply proposing next steps.",
                steps=(
                    PackStep(
                        "Qualify",
                        AgentType.SALES,
                        "Assess the enquiry in the run input: budget, decision-maker, scope and "
                        "timing. List what is unknown.",
                    ),
                    PackStep(
                        "Draft reply",
                        AgentType.SALES,
                        "Draft a short reply to the enquiry proposing a discovery call. " + _REVIEW,
                    ),
                ),
            ),
            PackWorkflow(
                name="Receivables review",
                description="Review overdue invoices and draft polite reminders.",
                steps=(
                    PackStep(
                        "Review",
                        AgentType.FINANCE,
                        "List overdue invoices from the finance records, oldest first, with "
                        "amounts exactly as recorded.",
                    ),
                    PackStep(
                        "Draft reminders",
                        AgentType.CUSTOMER_SUCCESS,
                        "Draft a polite payment reminder for each overdue client. " + _REVIEW,
                    ),
                ),
            ),
        ),
    ),
    IndustryPack(
        key="ecommerce",
        name="E-commerce",
        description="Online shops selling physical or digital products to consumers.",
        agents=(
            PackAgent(
                AgentType.CUSTOMER_SUCCESS,
                "Customers are online shoppers. Common issues are delivery, returns, refunds "
                "and product questions. Refunds always need human approval.",
            ),
            PackAgent(
                AgentType.MARKETING,
                "The organization sells online. Focus on product launches, seasonal campaigns, "
                "email newsletters and repeat purchases.",
            ),
            PackAgent(
                AgentType.OPERATIONS,
                "Operations means orders, stock and fulfilment. Flag delays and exceptions.",
            ),
        ),
        workflows=(
            PackWorkflow(
                name="Triage a customer message",
                description="Classify a customer message and draft a reply.",
                steps=(
                    PackStep(
                        "Classify",
                        AgentType.CUSTOMER_SUCCESS,
                        "Classify the customer message in the run input as delivery, return, "
                        "refund, product question or other, and rate its urgency.",
                    ),
                    PackStep(
                        "Draft reply",
                        AgentType.CUSTOMER_SUCCESS,
                        "Draft a helpful reply. Never promise a refund; say it will be "
                        "reviewed. " + _REVIEW,
                    ),
                ),
            ),
            PackWorkflow(
                name="Campaign brief",
                description="Turn a product or offer into a campaign brief and email draft.",
                steps=(
                    PackStep(
                        "Brief",
                        AgentType.MARKETING,
                        "Write a campaign brief for the product or offer in the run input: "
                        "audience, message, channels and timing.",
                    ),
                    PackStep(
                        "Email draft",
                        AgentType.MARKETING,
                        "Draft the campaign email from the brief. " + _REVIEW,
                    ),
                ),
            ),
        ),
    ),
    IndustryPack(
        key="saas",
        name="Software (SaaS)",
        description="Subscription software companies with trials, renewals and churn to manage.",
        agents=(
            PackAgent(
                AgentType.SALES,
                "The organization sells software subscriptions. Focus on trial conversion, "
                "expansion and renewals.",
            ),
            PackAgent(
                AgentType.CUSTOMER_SUCCESS,
                "Customers subscribe to software. Watch adoption, support load and renewal "
                "dates for churn risk.",
            ),
            PackAgent(
                AgentType.EXECUTIVE,
                "Leadership tracks recurring revenue, pipeline and churn. Only use figures "
                "from the organization's records.",
            ),
        ),
        workflows=(
            PackWorkflow(
                name="Churn risk review",
                description="Find at-risk accounts in the CRM and draft check-in emails.",
                steps=(
                    PackStep(
                        "Find risks",
                        AgentType.CUSTOMER_SUCCESS,
                        "From CRM records, list accounts with signs of churn risk and say "
                        "which recorded facts point to each.",
                    ),
                    PackStep(
                        "Draft check-ins",
                        AgentType.CUSTOMER_SUCCESS,
                        "Draft a short check-in email for each at-risk account. " + _REVIEW,
                    ),
                ),
            ),
            PackWorkflow(
                name="Weekly leadership summary",
                description="Summarise pipeline and customer health for leadership.",
                steps=(
                    PackStep(
                        "Summarise",
                        AgentType.EXECUTIVE,
                        "Summarise this week's pipeline and customer health from the "
                        "organization's records. Separate recorded facts from suggestions.",
                    ),
                ),
            ),
        ),
    ),
    IndustryPack(
        key="real_estate",
        name="Real estate agency",
        description="Agencies handling property listings, buyer enquiries and viewings.",
        agents=(
            PackAgent(
                AgentType.SALES,
                "The organization is a real-estate agency. Enquiries come from buyers and "
                "tenants; qualify them on budget, area and timing.",
            ),
            PackAgent(
                AgentType.MARKETING,
                "Write property listings that are accurate and specific. Never invent "
                "features, sizes or prices that aren't in the input.",
            ),
            PackAgent(
                AgentType.COMPLIANCE,
                "Check property marketing for misleading claims and for anything that could "
                "discriminate against buyers or tenants.",
            ),
        ),
        workflows=(
            PackWorkflow(
                name="Listing description",
                description="Draft a listing from property facts and check it before use.",
                steps=(
                    PackStep(
                        "Draft listing",
                        AgentType.MARKETING,
                        "Draft a property listing using only the facts in the run input.",
                    ),
                    PackStep(
                        "Compliance check",
                        AgentType.COMPLIANCE,
                        "Review the draft listing for misleading or discriminatory wording and "
                        "list required changes.",
                    ),
                ),
            ),
            PackWorkflow(
                name="Buyer enquiry reply",
                description="Qualify a buyer enquiry and draft a reply offering a viewing.",
                steps=(
                    PackStep(
                        "Draft reply",
                        AgentType.SALES,
                        "Qualify the enquiry in the run input and draft a reply offering a "
                        "viewing. " + _REVIEW,
                    ),
                ),
            ),
        ),
    ),
)

_BY_KEY = {pack.key: pack for pack in PACKS}


def get_pack(key: str) -> IndustryPack | None:
    return _BY_KEY.get(key)
