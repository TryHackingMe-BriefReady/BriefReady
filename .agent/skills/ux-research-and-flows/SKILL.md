---
name: ux-research-and-flows
description: Applies the UX design process: user research, personas, journey maps, information architecture, user flows, wireframes, and usability heuristics. Use whenever the user asks about UX, user experience, user journeys, wireframes, navigation structure, onboarding, forms, usability, "how should this screen work", or before designing any new interface.
---

# UX Research & Flows

## Process (Double Diamond)
Discover -> Define -> Develop -> Deliver. Do not jump to visuals before Define is done.

## 1. Discover
- Identify users and their **jobs-to-be-done** ("When I ___, I want to ___, so I can ___").
- If no real research exists, create **assumption-based personas** and label them as hypotheses to validate. Persona: goals, frustrations, context/devices, tech comfort.
- Quick methods: interviews (5 users reveal ~85% of usability problems), competitor/heuristic audit, analytics review, support-ticket mining.

## 2. Define
- Problem statement and success criteria (task success rate, time on task, error rate, SUS score).
- **Journey map:** stages x (actions, thoughts, emotions, pain points, opportunities).
- **Information architecture:** card-sort style grouping, sitemap, navigation model (top nav, sidebar, tab bar). Keep primary navigation to 5-7 items. Label with user language, not internal jargon.

## 3. Develop
- **User flows:** entry point -> decisions -> success/error/empty states -> exit. Express as Mermaid flowcharts. Always include: first-time, returning, error, and edge-case paths.
- **Wireframes** low-fidelity first (ASCII, Mermaid, or simple HTML). Focus on layout, hierarchy, content, and interaction, not color.
- Define the screen states for every view: loading, empty, partial, error, success, offline, permission-denied.

## 4. Deliver & validate
- Clickable prototype or coded prototype; test with 3-5 users on realistic tasks; iterate.

## Nielsen's 10 heuristics (use as review checklist)
1. Visibility of system status (progress, saved confirmation)
2. Match between system and real world (plain language)
3. User control and freedom (undo, cancel, back)
4. Consistency and standards
5. Error prevention (constraints, confirmations for destructive actions)
6. Recognition over recall
7. Flexibility and efficiency (shortcuts, defaults)
8. Aesthetic and minimalist design
9. Help users recognize, diagnose, recover from errors (specific, actionable messages)
10. Help and documentation

## UX rules of thumb
- One primary action per screen; make it visually dominant.
- Reduce steps and fields; ask only what is needed now; use progressive disclosure.
- Forms: single column, labels above inputs, inline validation after blur, preserve input on error, correct input types/autocomplete, clear required/optional marking.
- Microcopy: buttons are verbs ("Save changes", not "Submit"); errors say what happened and how to fix it.
- Fitts's law (large, near targets; min 44x44px touch), Hick's law (fewer choices), Jakob's law (follow familiar patterns), Miller's law (chunk information).
- Onboarding: show value fast; defer account creation if possible; use empty states to teach.
- Destructive actions: confirm with specific consequences, or better, provide undo.

## Output format
Deliver: personas (if needed), flow diagrams, wireframes, screen-state inventory, copy for key microcopy, and open usability questions.
