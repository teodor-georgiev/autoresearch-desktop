---
name: research-ui-design
description: Use when adding or revising research IDE navigation, chat, project management, forms, scientific writing, visualizations, agent controls, or desktop themes.
---

# Research UI design

## Goal
Prioritize the research question, current evidence, and next meaningful action. Build a coherent research IDE, not a collection of separate forms. Preserve canonical engine behavior, stored projects, explicit provider consent and artifact provenance.

## Design contract
- Start from the existing interface. Recover the actual task flow and capture a synthetic before screenshot. Write a measurable usability target before implementation.
- Use one clear heading and one primary action per workflow. Replace repeated explanations with short labels, help text only where necessary, and details for advanced settings.
- Use the existing theme tokens (--bg, --fg, --surface, --panel, --line, --muted, --accent, --primary, --on-primary) and spacing scale 4/8/12/16px. No fixed colors for text or controls that break the opposite theme. Radius 8px for controls, 12px for cards, 16–20px for chat.
- Use responsive minmax(0,1fr) grids for related short fields. Full width for manuscript prose, long paths, evidence and code. One scroll owner per pane; no overlay over reachable actions.
- Use existing inline Icon component. Icon-only buttons must have a meaningful accessible name and tooltip, visible focus, and at least 28px target. Default 32–36px desktop action size. Use text labels for unfamiliar or consequential actions.
- Chat: maintain conversation as the central surface. Compact composer, attachments/context pills, provider/model, send and note actions. Keep full message bodies, selected context and confirmation before transmission. Avoid repeated empty-state panels.
- Project management: searchable file/project lists, counts, meaningful names, compact file rows and separate context pane. Never discard drafts or user data to reduce visual clutter.
- Research activity: actual running/queued/failed/completed states, evidence and checkpoint references. Collapse logs; do not imply configured agents are running. Do not expose private reasoning.
- No new icon/font/framework dependency for routine UI changes. Maintain bounded pagination and visibility-aware polling.
- Preserve keyboard accessibility, readable focus, contrast and meaningful empty/error/loading states. Do not hide required features merely to meet density targets.

## Deliver
Use the companion research-ui-verification skill. Record measured improvements, changed workflows, limitations and screenshots. No visual improvement claim without rendered evidence.
