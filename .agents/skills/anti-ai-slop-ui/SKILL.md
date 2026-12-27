---
name: anti-ai-slop-ui
description: Design or remodel CrimeScope pages and interactions in its no-build HTML, CSS, and JavaScript app, with an editorial civic-data style and usable charts, maps, and responsive controls.
user-invocable: true
---

# CrimeScope interface design

Use this skill for visual design, UI implementation, or review of CrimeScope. Aim for a clear, trustworthy district-data tool with a distinct editorial voice. Keep it lightweight and native to the existing HTML/CSS/JavaScript project.

Read [design references](references/design-references.md) when choosing a new pattern, chart, map treatment, or animation. Use the sources as guidance; do not copy another publication's page, artwork, branding, or prose.

## Product truths

- This is a public-data explorer and a statistical lab. Give everyday users a short path to the map, and give technical users clear routes to methods and diagnostics.
- NCRB counts are recorded cases, not crime prevalence, personal risk, or safety scores. Do not imply otherwise through labels, rankings, copy, or color.
- Keep IPC (2021–2023), BNS (2024), and SLL (2021–2024) visibly distinct. Explain the legal-code change where comparisons could otherwise imply continuity.
- Show real project data and source context. Never add sample figures, placeholder districts, or decorative charts that resemble findings.

## CrimeScope visual language

- Continue the warm paper, ink, and terracotta palette already in `frontend/css/styles.css`: `#F7F4ED`, `#24211E`, `#A94025`, and supporting warm neutrals. Keep chart colors tied to their meanings and the existing palettes. Do not add a second brand accent without a data reason.
- Use Source Serif 4 for editorial headings, IBM Plex Sans for interface and body text, and IBM Plex Mono for compact metadata and aligned figures. Respect existing font loading and provide sensible fallbacks.
- Prefer open space, strong type hierarchy, thin rules, and flat surfaces. Use cards when they group a real task or data unit; do not put every paragraph in a card. Avoid generic SaaS dashboards, gradients, glass panels, ornamental metric tiles, stock icon bundles, and decorative noise.
- Keep the current vanilla stack and existing shared shell. Do not add a framework, build step, dependency, or remote asset without a clear product need.

## Design workflow

1. Read the target page, shared shell, styles, and relevant interaction code before editing. Identify the page's main user task and the information needed to complete it.
2. Inspect screenshots or the rendered page at desktop and narrow widths when available. Check nearby pages that share components so a local improvement does not make the product inconsistent.
3. Establish hierarchy before decoration: page purpose, primary action, main visualization or evidence, interpretation, then supporting details. Use concise labels that say what the number or chart measures and which year/law family it covers.
4. Select the simplest representation that answers the question. Keep legends, units, source, time period, and caveats close to a chart. Preserve a readable textual or tabular route to chart information where feasible.
5. Make keyboard, touch, focus, hover, empty, loading, and error states part of the design. Ensure controls have visible labels and clear focus. Do not rely on color alone for meanings.
6. Add motion only when it explains a state change, establishes spatial context, or confirms an action. Keep it brief and restrained. Use map close-ups to connect India → state → district, preserve a clear way back, and avoid zooming when a static change is clearer. Honor `prefers-reduced-motion`; do not animate continuously or merely to make a page feel lively.
7. Keep responsive layouts readable at 320px wide and usable at browser zoom. Let tables scroll within their own region, keep map controls reachable, and avoid horizontal page overflow.
8. Review changed screens for contrast, text hierarchy, semantic headings, source/caveat visibility, responsive behavior, and data integrity. Do not run tests unless asked; visual inspection is appropriate for UI work.

## Implementation rules

- Reuse existing tokens and components before creating variants. Consolidate shared page changes in `frontend/css/styles.css` and `frontend/js/ui.js` rather than adding page-specific overrides without need.
- Keep explanatory text in the interface, but do not expose internal implementation jargon to everyday users unless it helps them interpret the data.
- Do not silently alter calculations, data coverage, law-family separation, or map matching during a visual redesign. If a design issue depends on data semantics, inspect its source and preserve the project's documented behavior.
- Use semantic HTML and real links for navigation. Use buttons for actions. Give icon-only controls accessible names and mark decorative graphics as hidden from assistive technology.
- Keep interactions progressive and reversible: map reset/return, clear selection, and browser navigation should remain understandable.

## Review checklist

- Can a first-time visitor tell what CrimeScope shows and how to get to the map?
- Are year, law family, unit, source, and caveat visible at the point of use?
- Is the visual hierarchy clear without color or animation?
- Does the main task remain straightforward with keyboard and touch input?
- Does the page remain readable on narrow screens and with reduced-motion enabled?
- Does the change fit the existing editorial system instead of introducing a generic dashboard pattern?
