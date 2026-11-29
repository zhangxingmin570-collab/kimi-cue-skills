---
name: ppt-creation
description: Professional presentation (PPT/Slides) creation with brand-consistent visual design, structured content, and compliance checks. Use when creating slide decks, pitch decks, business presentations, strategy reports, industry analysis decks, or any slide-based deliverable.
---

# PPT Creation Skill

Create professional, brand-consistent presentations following established visual and content standards. Covers the full workflow from content planning to final slide generation.

## User Intent and Output Contract

- User-specified page count, audience, style, template, aspect ratio, language, and output format take priority over the defaults below. Do not expand a short deck to satisfy a suggested range or force 3D decoration.
- Preserve supplied brand assets and content. If brand assets are missing, use a consistent text-only treatment or an explicitly labeled placeholder; do not invent a real company logo or claim brand compliance.
- For PPTX, keep main titles, body text, tables, and suitable data charts natively editable. An HTML source or a full-slide image inside PPTX does not prove native editability. Label any image-based pages or non-editable chart elements and explain the actual limitation.

## Workflow Overview

PPT creation involves these steps:

1. Clarify purpose and audience (pitch deck / strategy report / product intro / industry analysis)
2. Plan content structure and slide outline
3. Determine visual style based on topic domain (see `references/visual-styles.md`)
4. Prepare content for each slide (text, data, visuals)
5. Generate slides using the slides tool
6. Review against quality checklist and iterate

## Visual Design Standards

### Default Style: Tech-Forward

| Element | Specification |
|---------|--------------|
| Overall tone | Modern, futuristic, high-impact, clean |
| 3D elements | Optional — use renders, isometric illustrations, or dimensional graphics when they clarify the message and fit the requested style |
| Color palette | Dark backgrounds with vibrant accent colors; or clean white with tech-blue accents |
| Typography | Sans-serif, bold headings, high contrast |
| Imagery | AI-generated conceptual visuals, abstract tech patterns, data visualizations |
| Forbidden | Low-resolution images, stretched graphics, watermarked assets, e-commerce/beauty stock photos |

### Domain-Specific Overrides

**Health / Traditional Chinese Medicine topics:**
- Blend health and TCM visual elements (herbs, meridians, wellness imagery)
- Warmer color palette — avoid cold/sterile clinical feel
- Maintain professionalism while conveying warmth and trust

**Enterprise / C-suite audience:**
- Prioritize clear diagrams and data visualizations over decorative imagery; use 3D only when it adds meaning
- Avoid e-commerce or consumer-facing stock photos
- Ensure visual consistency across all slides — unified style, no mixed metaphors

### Brand Consistency Rules

- Supplied LOGO format and color MUST be unified across all slides; do not fabricate missing logos
- Avoid small decorative English footer annotations; retain exact source names, URLs, product names, and required attribution where needed
- Use Simplified Chinese narration while preserving exact proper names, trademarks, codes, and abbreviations (such as OpenAI, API, EBITDA). Explain technical terms and abbreviations in Chinese at first use alongside the original; do not replace or mistranslate the original identifier
- Maintain consistent visual style throughout — no mixing of design languages

## Content Standards

### Structure Requirements

- Match the requested slide count and information depth. When unspecified, choose the smallest deck that communicates the decision and evidence; the ranges below are examples, not minimums
- Every slide MUST have a clear single message — one core point per slide
- Use the "conclusion first, then evidence" pattern for each section

### Depth Requirements (Strategy / Industry Analysis)

- Industry analysis MUST be deep and data-driven, not surface-level
- Pain points MUST be precisely identified with supporting evidence
- Combine enterprise current state with forward-looking strategic positioning
- Include outlook on future industry position and competitive landscape

### Data and Evidence

- Distinguish sourced facts, user-provided data, assumptions, and synthetic examples. For real-world figures, retain source URL/document and page or table, data period, and retrieval date; show the relevant source and as-of date on the slide or notes. Do not invent missing figures
- Keep raw values, units, formulas, and denominators traceable in the source workbook or notes; recompute derived percentages and totals. State material gaps and uncertainty rather than presenting unsupported precision

### Content Hierarchy per Slide

```
Slide title (core conclusion)
├── Supporting data / evidence (1-3 points)
├── Visual element (chart / diagram / 3D render)
└── Key takeaway or call-to-action (if applicable)
```

## Slide Generation Protocol

### Step 1: Content Planning

Determine presentation type and select approach. Adapt these examples to the user's requested scope and page count:

**Pitch Deck** → Problem-solution-market-team-ask flow (10-15 slides)
**Strategy Report** → Deep analysis with data, scenarios, recommendations (20-30 slides)
**Product Introduction** → Features-benefits-differentiation-use cases (12-20 slides)
**Industry Analysis** → Market size, trends, competitive landscape, opportunities (15-25 slides)

### Step 2: Outline Creation

Write a detailed slide-by-slide outline in Markdown format:
- Each slide: title + bullet points + visual description
- Group slides into logical sections with divider slides when the length and user scope justify them
- Plan data visualizations and chart types in advance

### Step 3: Visual Asset Preparation

- Reuse supplied assets first; generate cover images or key visuals only when they serve the message and fit the task
- For editable PPTX, prepare native charts/tables with their underlying data where appropriate. Chart.js or pre-rendered chart images may support HTML previews or image-based output, but do not describe them as editable PPTX charts
- Ensure all visuals match the determined style (tech-forward or domain-specific)

### Step 4: Slide Generation

Read the current official documentation/help exposed by the available slides tools before choosing the generation and export path. Use only modes, parameters, and commands actually supported in this environment; do not assume a historical CLI or mode remains available.

- Choose a path that meets the requested format and editability contract. Verify what survives export instead of inferring native PPTX editability from an HTML source.
- Use image-based slides when explicitly requested or appropriate for a visual page; mark those pages as image-based and retain editable main text where the chosen format permits it.
- If the available tool cannot satisfy the contract, explain the specific limitation and provide the usable artifact/source that is available; do not claim the missing format or editability was delivered.

### Step 5: Export and Delivery

Export in the user's requested format (for example `.pptx` or `.pdf`) using the currently documented tool. Do not rename file extensions to imply conversion.

Render every page from the final exported artifact and inspect text overflow, overlap, cropped content, Chinese missing glyphs, contrast, chart labels, and source legibility. Fix detected defects and re-render affected pages. Check the page count and open/parse the final file; when PPTX editability is required, check that main text and suitable charts remain native objects. If interactive editability or rendering cannot be checked, state that limit.

Deliver the final artifact, a useful preview, and the editable source/data needed for reuse. Briefly report what was verified, image-based pages or elements, font substitutions, and any remaining limitations. Keep intermediate files separate from final deliverables.

## Quality Checklist

Before delivery, verify ALL items:

- [ ] Visual style is consistent across all slides
- [ ] Supplied LOGO format and color are unified; missing brand assets were not fabricated
- [ ] No unnecessary decorative footer annotations; required source identifiers are preserved
- [ ] Simplified Chinese narration and exact proper names/abbreviations are preserved
- [ ] Visual choices, including any 3D elements, fit the user's requested style
- [ ] Content depth matches audience expectations
- [ ] Each slide has one clear message
- [ ] Data visualizations are accurate and readable; sources, dates, and calculations are traceable
- [ ] No low-quality, stretched, or watermarked images
- [ ] Requested page count, aspect ratio, and output format are met
- [ ] All exported pages were rendered and checked for overflow, Chinese glyphs, and contrast
- [ ] For PPTX output, main text and suitable charts are native editable objects; image-based elements and unverified checks are disclosed
