# Design references for CrimeScope

These references inform decisions; they are not templates to reproduce. Prefer primary design systems and maintained repositories over roundups. Recheck links when a standard or API is important to implementation.

## Data journalism and chart choice

- [Our World in Data: redesigning interactive visualizations](https://ourworldindata.org/redesigning-our-interactive-data-visualizations) — useful reference for allowing people to inspect the same dataset as a chart, map, or table and for keeping downloadable data close to graphics.
- [Financial Times Visual Vocabulary](https://ft-interactive.github.io/visual-vocabulary/) — choose a chart by the relationship or question it needs to show, not by decoration.
- [FT Interactive chart templates](https://github.com/ft-interactive/visual-vocabulary-templates) — code examples for translating chart vocabulary into editorial graphics. Use as implementation reference only; do not transplant FT branding or content.
- [U.S. Web Design System: Data visualizations](https://designsystem.digital.gov/components/data-visualizations/) — chart familiarity, restrained color use, and accessible text/table descriptions.
- [WHO Data Design Language](https://data.who.int/about/datadot/data-design-language) — a useful model for treating color, typography, chart selection, accessibility, and localization as one coherent data-design system.

## Type, layout, and accessibility

- [GOV.UK Design System: Type scale](https://design-system.service.gov.uk/styles/type-scale/) — consistent text sizes and line heights create a scan-friendly rhythm.
- [GOV.UK Design System: Accessibility strategy](https://design-system.service.gov.uk/accessibility/accessibility-strategy/) — combine accessible components with manual review and user-centered acceptance criteria.
- [Home Office UCD Manual: Layout and typography](https://design.homeoffice.gov.uk/accessibility/page-structure/layout-typography) — flexible text and layouts must survive resize and zoom.
- [WCAG 2.2 understanding documents](https://www.w3.org/WAI/WCAG22/Understanding/) — use as the source for contrast, keyboard operation, focus, target size, and motion-related criteria.

## Motion and spatial interaction

- [MDN: Using media queries for accessibility](https://developer.mozilla.org/en-US/docs/Web/CSS/Guides/Media_queries/Using_for_accessibility) — honor `prefers-reduced-motion` and remove nonessential movement for people who request it.
- [Apple Human Interface Guidelines: Motion](https://developer.apple.com/design/human-interface-guidelines/motion) — short, precise motion can explain status and context; frequent UI actions should stay subdued.
- [Mapbox GL JS: Gestures and events](https://docs.mapbox.com/mapbox-gl-js/guides/user-interactions/gestures/) — camera moves can make a user-triggered geographic transition legible. CrimeScope uses Leaflet, so translate the interaction principle rather than copying the API.

## Reference products to inspect visually

- [Our World in Data](https://ourworldindata.org/) — data source notes, visual explanations, and transitions between chart, map, and table.
- [Financial Times Visual Journalism](https://www.ft.com/visual-and-data-journalism) — editorial hierarchy and focused explanatory graphics.
- [The New York Times Upshot](https://www.nytimes.com/section/upshot) — map and chart storytelling that places context alongside detail.
- [Reuters Graphics](https://www.reuters.com/graphics/) — restrained visual storytelling and clear source framing.

When a referenced site is unavailable, paywalled, or materially changed, use the maintained documentation above and do not infer undocumented behavior from screenshots alone.
