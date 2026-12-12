"""Fictional knowledge-base documents for Nexus Demo Enterprises (searchable by keyword)."""

from app.scripts.demo_data import DemoDocument

DOCUMENTS: list[DemoDocument] = [
    DemoDocument(
        "Company profile",
        """Nexus Demo Enterprises is a fictional business consulting firm based in Chennai, India.
It helps small and medium businesses with 10 to 200 employees run more smoothly and grow.

Founded: 2021. Team: 6 consultants and 2 support staff.
Head office: Anna Nagar, Chennai. Clients across Tamil Nadu, Karnataka and Kerala.

Mission: give growing businesses the processes, numbers and habits that larger companies take
for granted, at a price an SME can afford.

What makes us different:
- Fixed-price packages with clear deliverables, not open-ended hourly billing.
- Every engagement ends with written SOPs the client owns.
- We measure results: each project has two or three agreed success metrics.

Industries we know best: manufacturing, logistics, healthcare clinics, hospitality, education
and food exports.""",
    ),
    DemoDocument(
        "Products and services",
        """Our services fall into four practice areas.

1. Process and SOP design
   Map how work really happens, remove waste and write short SOPs and checklists.
   Typical outcome: fewer errors, faster onboarding of new staff.

2. Growth strategy
   Market review, customer segments, pricing and a 12-month growth plan with owners and dates.

3. Finance operations
   Faster month-end close, management reports, cash-flow forecasting and receivables control.

4. People operations
   Role descriptions, hiring process, HR policy handbook and performance reviews.

Also available:
- Workshops (half-day or full-day) for leadership teams.
- Advisory retainer: a monthly block of senior advisory hours.
- AI-readiness assessment (new): a fixed-price review of where automation and AI can help.""",
    ),
    DemoDocument(
        "Pricing and service packages",
        """All prices are in Indian rupees and exclude 18% GST.

Starter package - Rs 1,20,000
  For businesses under 25 people. One process area, discovery, SOPs for up to 5 processes,
  4 weeks.

Growth package - Rs 3,00,000
  Two practice areas, up to 12 SOPs, management dashboard, 8 to 10 weeks.

Transformation package - Rs 6,00,000 and above
  Multi-site programmes, change management and training, 3 to 6 months. Quoted per project.

Advisory retainer - Rs 1,20,000 per month
  Up to 20 senior advisory hours a month, monthly review meeting, priority support.
  Minimum term 6 months. Annual prepayment earns a 10% discount.

Workshops - Rs 40,000 (half day) or Rs 65,000 (full day), up to 20 participants.

AI-readiness assessment - Rs 50,000 fixed price, 2 weeks, written report and roadmap.

Payment terms: 50% on signing and 50% on delivery for packages; retainers billed monthly in
advance. Invoices are due within 15 days.""",
    ),
    DemoDocument(
        "Target customer profiles",
        """Ideal customer profile
- Owner-managed business with 10 to 200 employees and annual revenue of Rs 5 crore to
  Rs 100 crore.
- Growing quickly, and the owner is the bottleneck for decisions.
- Has repeatable operations: warehouses, clinics, hotels, schools, plants or export desks.

Personas
1. The founder-owner: wants time back and predictable growth. Cares about results and cost.
2. The operations head: wants fewer fires and clear SOPs. Cares about adoption by staff.
3. The finance controller: wants a faster close and reliable numbers. Cares about accuracy.

Good-fit signals: recent expansion, a second location, new funding, staff turnover above 20%.
Poor-fit signals: fewer than 5 employees, wants only software, expects results without staff
time.""",
    ),
    DemoDocument(
        "Sales policies",
        """1. Every new enquiry gets a reply within one business day.
2. A discovery call happens before any proposal. No proposals without a discovery call.
3. Proposals offer up to three options and are valid for 30 days.
4. Discounts: up to 10% may be approved by the account lead; anything above needs the
   managing partner. Never discount the AI-readiness assessment.
5. Follow up on a sent proposal after 3 business days, then after 7, then close as lost if
   there is no reply after 21 days.
6. BNI and partner referrals are contacted within 48 hours and the partner is thanked the same
   week.
7. Record every call, meeting and email in the CRM on the same day.
8. A deal moves to Won only when a signed proposal or purchase order is received.""",
    ),
    DemoDocument(
        "Customer support guidelines",
        """Response times
- Retainer clients: reply within 4 business hours.
- Project clients: reply within 1 business day.
- Former clients: reply within 2 business days.

Tone: friendly, direct and specific. Name the next step and who owns it.

Escalation
- Missed deadlines or quality complaints go to the account lead the same day.
- Billing disputes go to the finance team; do not promise credits without approval.

Quarterly value reviews: every active client gets a 30-minute review of results against the
agreed success metrics. Book these in the first two weeks of each quarter.

Never share one client's information with another client.""",
    ),
    DemoDocument(
        "Marketing strategy",
        """Positioning: practical consultants for growing SMEs, with fixed prices and written SOPs.

Channels, in order of results so far
1. Referrals: BNI Aurora chapter and channel partners bring most new clients.
2. LinkedIn: weekly posts on processes and growth by the managing partner.
3. Monthly SME Insights newsletter.
4. Events: speaking at the Chennai SME Summit with Saffron Events Co.

2027 priorities
- Launch the AI-readiness assessment to existing clients first.
- Double partner referrals with a one-page services sheet and a thank-you offer.
- Keep retainer renewals above 90% through quarterly value reviews.

Budget guide: about Rs 60,000 a month across all marketing, reviewed every quarter.
Measure: newsletter sign-ups, discovery calls booked, referrals received and cost per
discovery call.""",
    ),
    DemoDocument(
        "Refund and cancellation policy",
        """Packages
- Cancel before work starts: full refund of the signing payment, less Rs 5,000 admin fee.
- Cancel after discovery: the discovery work is billed at Rs 25,000; the rest is refunded.
- No refunds once final SOPs or reports have been delivered.

Advisory retainer
- Cancel with 30 days' written notice after the minimum 6-month term.
- Unused hours do not carry over and are not refundable.
- Annual prepayments are refunded pro rata for full unused months, minus the 10% discount.

Workshops
- Reschedule free of charge up to 7 days before. Cancellations within 7 days are billed at 50%.

Refunds are paid within 14 days to the original payment method.""",
    ),
    DemoDocument(
        "Frequently asked questions",
        """Do you work with small startups?
Yes, if you have at least 10 people. The Starter package is designed for teams under 25.

How long does a typical project take?
Starter: 4 weeks. Growth: 8 to 10 weeks. Transformation: 3 to 6 months.

Do you sell software?
No. We recommend tools when they help, but we are independent and take no commissions.

Can you work remotely?
Yes. Discovery is usually on site for one or two days; the rest can be remote.

What do we receive at the end?
Written SOPs and checklists you own, a results report and a 30-day support period.

Do prices include GST?
No. Prices exclude 18% GST.

How do invoices work?
Packages are billed 50% on signing and 50% on delivery, due within 15 days.""",
    ),
    DemoDocument(
        "Business operating procedures",
        """Engagement lifecycle
1. Enquiry logged in CRM the same day.
2. Discovery call within 5 business days.
3. Proposal within 3 business days of discovery.
4. Kick-off meeting within 10 days of signing.
5. Weekly status email every Friday during a project.
6. Close-out meeting, results report and invoice for the final 50%.

Month-end
- Record all income and expenses by the 3rd of the following month.
- Review receivables every Monday; send reminders on day 1, 7 and 15 after the due date.
- Compare spending with budgets by category on the 5th of each month.

Quality
- Every SOP is reviewed by a second consultant before delivery.
- Client feedback is collected at close-out and logged in the CRM.

AI assistants
- Agents may draft emails and content, but a person approves anything sent to a client.""",
    ),
]
