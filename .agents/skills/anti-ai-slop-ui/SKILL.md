---
name: anti-ai-slop-ui
description: Anti-AI-slop editorial and civic-data design protocol for CrimeScope. Bans generic Inter/purple-gradient/glowing-orb/over-carded AI UI tells in favor of crisp journalism-grade typography, flat hairline surfaces, disciplined color roles, and purposeful interaction.
user-invocable: true
---

# Anti-AI-Slop UI Protocol (CrimeScope)

Reference benchmarks: **Our World in Data**, **Financial Times Visual Journalism**, **The Upshot (NYT)**, **Linear**.

## 1. Banned AI-Slop Patterns (Never Introduce)
1. **Universal `Inter` / `Roboto` font stack** — lacks visual identity.
2. **Purple / indigo / teal-to-blue gradients** on buttons, logos, pills, or hero headings.
3. **Floating radial glow blobs** or glassmorphic neon blur backgrounds.
4. **Over-carding** (wrapping every sentence inside nested `rounded-2xl shadow-lg` cards).
5. **Gimmicky motion** (3D card tilt on data tiles, pulsing dots, bouncing icons).
6. **Low-contrast washed-out grey text** on pale surfaces.
7. **Marketing buzzwords or fake numbers** — use plain, direct civic language and real NCRB data only.

## 2. CrimeScope Editorial Design System
- **Typography:**
  - Headings: `Source Serif 4` (editorial authority, crisp `-0.02em` tracking).
  - Body & UI: `IBM Plex Sans` (legible, technical, structured).
  - Numbers & tables: `IBM Plex Mono` with `font-variant-numeric: tabular-nums`.
- **Palette (1 primary accent, warm paper neutrals):**
  - Light canvas: `#f7f6f2` (warm archival paper), surface `#ffffff`, ink `#171715`, hairline `#e3e0d8`.
  - Dark canvas: `#121210` (true charcoal ink), surface `#1a1a18`, ink `#eceae4`, hairline `#2c2b27`.
  - Primary accent: `#0f5c54` (deep forest-teal; `#4db6a9` in dark mode).
  - Semantic alert colors reserved strictly for data meaning (rising/falling trends, choropleth bins, test decisions).
- **Geometry & Depth:**
  - Tight, purposeful radii (`4px`–`8px`), hairline `1px` borders instead of heavy drop shadows.
  - Clear visual separation via whitespace and horizontal rules (`border-bottom`) rather than nested boxes.
- **Navigation Structure:**
  - Instant top-level mode swap in the sidebar: **`Explore`** (citizen map, compare, rankings) vs **`Behind the Scenes`** (methodology, cleaning, outliers, transformations, t-SNE, clustering, rules, hypothesis tests).
- **Motion Discipline:**
  - Only purposeful motion: smooth `flyToBounds()` close-up zooms on the India map, crisp `160ms` border/color transitions, subtle fade swap when switching `Explore ↔ Behind the Scenes`. Respect `prefers-reduced-motion`.

## 3. Self-Audit Checklist Before Shipping UI Changes
- [ ] Zero `Inter`, zero purple/indigo gradients, zero glowing background blobs.
- [ ] Greyscale test: hierarchy is obvious purely from weight, size, spacing, and hairlines.
- [ ] Every numeric column aligns with `tabular-nums`.
- [ ] Interactive controls have crisp `:hover` and `:focus-visible` states.
- [ ] Works cleanly in both Light and Dark themes and on mobile widths.
