---
name: aios-demo-builder
description: Build customized AIOS (AI Operating System) intelligent management data platform demo websites for enterprises. Use when creating AIOS/AI data platform demo sites, enterprise digital twin dashboards, or AI agent showcase systems for any industry.
---

# AIOS Demo Builder

Build enterprise-customized AIOS intelligent management data platform demo websites. Each demo includes a management dashboard, AI agent matrix, functional modules, product architecture, and interactive agent conversations — all tailored to the target enterprise's business, data, and brand VI.

## Workflow

Building an AIOS demo involves these steps:

1. Research the target enterprise
2. Design the data architecture and content plan
3. Initialize the webdev project and design the visual style
4. Generate visual assets
5. Develop all page sections
6. Test, optimize, and deliver

### Step 1: Research the Target Enterprise

Gather comprehensive information about the enterprise:

| Category | Key Information |
|----------|----------------|
| Company profile | Name, English name, founding year, headquarters, scale, industry position |
| Business lines | Core products/services, revenue structure, market coverage |
| Organization | Key departments, employee count, management structure |
| Brand VI | Primary color, logo style, visual tone (from official website) |
| Industry context | Competitors, trends, regulatory environment |
| Digital needs | Pain points, existing systems, transformation goals |

**Sources**: Official website, Baidu Baike, annual reports, news, user-provided materials.

If the user provides company documents (PDF/images), extract key data first and save to `{company}_research.md`.

### Step 2: Design Data Architecture

Create a data plan covering six areas. See `references/data-architecture.md` for detailed field specifications and examples.

| Area | Content | Count |
|------|---------|-------|
| Company Info | name, englishName, slogan, description, founded, headquarters | 1 object |
| Hero Stats | Most impressive metrics (coverage, revenue, customers) | 4 items |
| Dashboard Cockpits | Business-line dashboards + CEO overview, each with KPIs and charts | 6 tabs |
| AI Agents | Key management domain agents with dialogue capabilities | 8 agents |
| Functional Modules | Major business systems with features and workflows | 5 categories |
| Architecture Modules | First-level system modules grid | 15 items |

### Step 3: Initialize Project and Design Style

1. Run `webdev_init_project` to create a static React + Tailwind project.
2. Brainstorm 3 design approaches in `ideas.md` — choose one matching the enterprise's brand VI.

**Theme selection guidance**:

| Enterprise Type | Recommended Theme | Primary Color Source |
|----------------|-------------------|---------------------|
| Tech/AI company | Dark space command center | Deep navy + cyan/teal accent |
| Healthcare/pharma | Dark or light with brand green | Enterprise VI green |
| Environmental/public service | Bright light theme | Enterprise VI green, vibrant |
| Finance/consulting | Dark premium | Deep blue + gold accent |
| Manufacturing | Industrial modern | Steel gray + brand accent |
| Consumer/retail | Bright and energetic | Brand primary color |

**Critical**: If user requests a specific tone (e.g., "not too dark", "vibrant"), override the default and comply.

3. Configure `index.css` with the chosen color palette using OKLCH format for Tailwind 4.
4. Set `defaultTheme` in `App.tsx` to match (dark/light).
5. Add Google Fonts in `client/index.html` — typically Space Grotesk (data) + Noto Sans SC (Chinese).

### Step 4: Generate Visual Assets

Use `generate_image` to create 3-5 images tailored to the enterprise:

| Asset | Purpose | Style Guide |
|-------|---------|-------------|
| Hero background | Full-screen hero section | Match industry (city for public service, lab for pharma, factory for manufacturing) |
| Dashboard background | Optional section texture | Subtle, low-opacity pattern |
| Agent card background | Agent section accent | Abstract, professional |
| Architecture background | Optional section accent | Tech/network pattern |

Upload all images via `manus-upload-file --webdev` and use CDN URLs in code.

**Text contrast rule**: Light background → dark text. Dark background → light text with semi-transparent overlay.

### Step 5: Develop All Page Sections

Build these components in order. See `references/component-structure.md` for detailed component architecture.

**5.1 Data file** (`lib/data.ts`): Single source of truth. Export: `companyInfo`, `heroStats`, `dashboardTabs`, `agents`, `moduleCategories`, `architectureModules`.

**5.2 Navbar**: Fixed top nav with company name + logo icon + 4 anchor links (驾驶舱/智能体/功能模块/产品架构).

**5.3 HeroSection**: Full-screen with background image + overlay, company name (large), English name, badge, subtitle, description, 2 CTA buttons, 4 stat cards with animated counters.

**5.4 DashboardSection**: Tab-based cockpits (6 tabs), time range filter, 4 KPI cards with trend indicators, 3 Recharts charts (LineChart for trends, AreaChart for rates, PieChart for structure).

**5.5 AgentsSection**: 8 agent cards in 2x4 grid with interactive dialog — user input, quick-question buttons, fuzzy keyword matching, typing animation.

**5.6 ModulesSection**: Tab-based (5 tabs), each with description, 6 features, linked agents, 6-step business flow.

**5.7 ArchitectureSection**: 15-item grid of system modules, color-coded by business domain.

**5.8 Footer**: Company branding, contact info, demo data disclaimer.

**5.9 Home page**: Compose all sections with proper `id` props for anchor navigation.

### Step 6: Test, Optimize, and Deliver

1. Check TypeScript errors: `grep -i "error" .manus-logs/devserver.log`
2. Verify all sections render in browser
3. Confirm hash navigation (#dashboard, #agents, #modules, #architecture)
4. Test agent dialog interaction
5. Save checkpoint via `webdev_save_checkpoint`
6. Deliver with `manus-webdev://{version_id}` attachment

## Key Patterns

### Agent Dialog Interaction

Each agent supports interactive conversation: pre-loaded sample dialogue on open, user types question → fuzzy match against `extraQA` keywords → return matched answer or fallback, 3 quick-question buttons, typing animation (bouncing dots) before AI response.

### Brand VI Adaptation Checklist

When switching between enterprises, update these files:

| File | What to Change |
|------|---------------|
| `lib/data.ts` | All business data |
| `index.css` | Color palette (primary, accent, chart colors) |
| `App.tsx` | Theme (dark/light) |
| `client/index.html` | Page title |
| `HeroSection.tsx` | Background image URL, company name styling |
| `Navbar.tsx` | Brand name and icon |
| `Footer.tsx` | Contact info and branding |
| All section descriptions | Enterprise-specific copy |

### Common Pitfalls

- **Invisible text**: Always pair background brightness with text color. Use overlays on hero images.
- **Chart data key mismatch**: Ensure Recharts `dataKey` props match exact keys in data arrays.
- **TypeScript curly quotes**: When pasting Chinese text with quotes, escape or replace with standard quotes.
- **Hash navigation**: Each section needs `id` prop matching the nav anchor.
- **Agent icon mapping**: Maintain an icon map in AgentsSection covering all icon names in data.ts.
