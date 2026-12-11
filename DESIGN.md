# AutoResearch design system

## Product direction
An instrument for scientific work, not a marketing dashboard. Operate mode: quiet, clear, dense enough for prolonged research sessions. The project is the persistent scope; chat and evidence are the primary work, not decorative metrics. Scientific claims must trace to evidence and actual experiment receipts.

## Visual system
Use the existing light/dark/system semantic CSS tokens. Neutral work surfaces, a restrained blue selection/action accent, no gradients or ornamental shadows. System interface font for working text; monospace only for code and measurements. Maintain 4/8/12/16px spacing, 8px controls, 12px panels, restrained rounded chat. Prefer rows, separators and typography to stacked card grids. Reserve colors for meaningful state. Preserve normal text contrast >=4.5:1.

## Interactions
Use accessible native React controls; compose local components following shadcn/ui patterns (dialog, command, message, trace, code block). Keyboard navigation, escape dismissal, visible focus, disabled/empty/loading/error states. Chat timing measures actual observable responses, not hidden reasoning or estimates. Keep context, model and provider consent explicit. Use a single scroll owner per pane.

## Design review workflow
Read the repository skills, then the pinned Impeccable reference material under docs/design-reference/impeccable. Apply the Operate and craft-floor principles to actual rendered screenshots; use the existing Playwright regression harness. No external runtime hooks or automatic third-party executable installation. Use the documented real-product interaction catalog in docs/design-reference/PRODUCT_PATTERNS.md and patterns.json. Consult official shadcn documentation for new component patterns. This project has not adopted Tailwind/shadcn CLI or registry components wholesale; native components preserve its small dependency footprint. Revisit selective adoption in an isolated branch when a real interaction requires a dependency.
