---
name: requirements-and-planning
description: Turns a vague idea into a clear PRD, user stories with acceptance criteria, scope boundaries, and a prioritized roadmap. Use whenever the user describes a new product, feature, or app idea, asks for a plan, spec, scope, MVP, roadmap, backlog, user stories, or estimates, or when requirements are ambiguous before coding starts.
---

# Requirements & Planning

## Step 1: Understand the problem
Capture, asking only what is missing:
- **Problem** and who has it (target users, context)
- **Goal / success metric** (e.g., "checkout completion +10%")
- **Constraints**: deadline, budget, team skills, compliance (GDPR, HIPAA, PCI), existing systems
- **Non-goals**: what this explicitly will not do

## Step 2: Write the PRD (`docs/prd.md`)
Sections: Overview, Problem, Goals & Metrics, Non-goals, Personas, User Stories, Functional Requirements, Non-functional Requirements, Assumptions, Risks, Open Questions, Milestones.

## Step 3: User stories
Format: `As a <persona>, I want <capability>, so that <benefit>.`
Each story needs acceptance criteria in Given/When/Then:
```
Given a registered user on the login page
When they submit a wrong password 5 times
Then the account is locked for 15 minutes and an email is sent
```
Stories must satisfy INVEST: Independent, Negotiable, Valuable, Estimable, Small, Testable.

## Step 4: Non-functional requirements (never forget these)
Performance targets (p95 latency, page load), availability, scalability, security, privacy, accessibility (WCAG 2.2 AA), browser/device support, observability, data retention, i18n.

## Step 5: Prioritize
Use MoSCoW (Must/Should/Could/Won't) or RICE (Reach x Impact x Confidence / Effort). Define the **MVP** as the smallest set that validates the core hypothesis. Everything else goes to a "Later" list.

## Step 6: Break down and sequence
- Epic -> stories -> tasks (each task ≤ 1 day ideally)
- Identify dependencies and the critical path
- Slice vertically (each slice delivers user-visible value)
- Estimate in relative points; flag high-uncertainty items for a time-boxed spike

## Output checklist
- [ ] Every requirement is testable and unambiguous (no "fast", "easy", "modern" without numbers)
- [ ] MVP scope explicit; non-goals listed
- [ ] Risks and assumptions listed with owners/mitigations
- [ ] Open questions separated from decisions
