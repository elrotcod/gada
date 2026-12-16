# Gantt Renderer Decision

## Decision

GADA uses a **tailored React/SVG/CSS timeline renderer** rather than a third-party Gantt package.

## Options considered

| Option | Licence | Assessment |
| --- | --- | --- |
| `@svar-ui/react-gantt` 2.8.5 | MIT | Credible MIT option, but the required visual model would need custom templates for company consolidation, notes beneath bars and grouping. Adds a dependency for behaviour we still have to customise. |
| `wx-react-gantt` (legacy) | GPLv3 | Rejected. GPLv3 is unsuitable for an independent commercial product without legal review. |
| Commercial Gantt suites | Paid | Rejected for Phase 1. No paid library without explicit approval. |
| Custom React/SVG/CSS renderer | GADA-owned | Chosen. Direct control over company-coloured bars, service labels, notes, grouping, sticky hierarchy labels and filtering. |

## Why a custom renderer fits GADA

The core requirement is not a generic project Gantt. It is an **operational service-company timeline**:

1. **One service company = one bar per activity window.** ML/MWD/LWD/DD/Others are grouped inside the bar, not rendered as separate tasks.
2. **Notes sit beneath each bar** and must remain aligned while scrolling and zooming.
3. **Company colours are user-configurable** in the directory (bar, accent and text colour).
4. **Hierarchy selection drives the data set** (Region → Country → Customer → Rig → Project).
5. **Views are planning scales** (Week/Month/Quarter/Year) rather than task-dependency workflows.

Most libraries model rows as tasks with dependencies and would require replacing their task templates, bar rendering and grouping. That removes much of the benefit while retaining upgrade and licence risk.

## What was built

- UTC date normalisation and day-snapped pointer drag/resize.
- Sticky company labels, row labels and timeline header.
- Primary/secondary scale segments for each view.
- Company grouping with legend, counts and inactive markers.
- Notes row beneath bars, truncated with a tooltip.
- Today marker and weekend shading.
- Zoom re-centering and responsive label width.
- Optimistic date persistence with rollback and toasts.

## Trade-offs accepted

- GADA owns the timeline code and must maintain it.
- No built-in dependency arrows, critical path, baselines or resource levelling. These are not Phase 1 requirements.
- More custom accessibility work than a mature library. Bars and row labels are keyboard-focusable and dialogs are labelled, but a full accessibility audit remains future work.
- Print/export is not included in Phase 1.

## Revisit triggers

Re-evaluate a library if GADA needs:

- Dependency links, critical path or baselines.
- Drag-to-create across arbitrary rows.
- Resource levelling or scheduling constraints.
- Print/PDF export with strict pagination.
- A large timeline performance profile that the custom renderer cannot meet.

Any paid or copyleft dependency requires explicit approval and a licence review before adoption.
