# Component Structure Reference

Detailed architecture for each AIOS demo component. All components live in `client/src/components/`.

## File Structure

```
client/src/
├── lib/data.ts              # All enterprise data (single source of truth)
├── components/
│   ├── Navbar.tsx            # Fixed top navigation
│   ├── HeroSection.tsx       # Full-screen hero with stats
│   ├── DashboardSection.tsx  # 6-tab management cockpit
│   ├── AgentsSection.tsx     # 8 AI agent cards + dialog
│   ├── ModulesSection.tsx    # 5-tab functional modules
│   ├── ArchitectureSection.tsx # 15-module grid
│   └── Footer.tsx            # Branding + disclaimer
└── pages/Home.tsx            # Compose all sections
```

## Navbar

- Fixed position, backdrop-blur, z-50
- Left: Company name + leaf/brand icon
- Right: 4 anchor links → `#dashboard`, `#agents`, `#modules`, `#architecture`
- Scroll detection: add shadow/background on scroll

## HeroSection

Key elements in order:
1. Background image (absolute, z-0) with CSS `backgroundSize: cover`
2. Overlay gradient (absolute, z-1): `from-white/80 via-white/60 to-white/90` for light theme, `from-black/70 via-black/50 to-black/80` for dark theme
3. Content container (relative, z-10, text-center)
4. Company name: `text-5xl sm:text-6xl lg:text-8xl font-extrabold` with gradient text effect
5. English name: `tracking-[0.3em]` with Space Grotesk font
6. Badge: inline-flex with pulse dot + "AIOS 智能经营数据中台 · [行业]版"
7. Subtitle: `text-3xl sm:text-4xl lg:text-5xl`
8. Description: `max-w-3xl mx-auto`
9. CTA buttons: primary filled + outline
10. Stats grid: `grid-cols-2 lg:grid-cols-4` with AnimatedNumber component
11. Scroll indicator: absolute bottom with bounce animation

**AnimatedNumber**: Uses IntersectionObserver to trigger fade-in + translate-y animation when visible.

## DashboardSection

Section `id="dashboard"`. Structure:

```
Section header (title + subtitle)
├── Tab bar (6 cockpit tabs, horizontal scroll on mobile)
├── Time range filter (今日/本周/本月/本季度 buttons)
├── KPI cards row (4 cards in grid)
│   └── Each: label, value, change percentage, trend arrow
└── Charts row (3 charts in grid)
    ├── LineChart: trend data (2 lines)
    ├── AreaChart: indicator data (area + reference line)
    └── PieChart: revenue structure
```

**Recharts configuration**:
- Use `ResponsiveContainer` with `width="100%"` and `height={250}`
- Dark theme: `stroke="#334155"` for CartesianGrid, light text for labels
- Light theme: `stroke="#e2e8f0"` for CartesianGrid, dark text for labels
- PieChart: use `COLORS` array matching the theme palette
- Tooltip: custom styled with `bg-card` and `border-border`

## AgentsSection

Section `id="agents"`. Structure:

```
Section header (title + subtitle)
├── Agent cards grid (2x4 on desktop, 1 col on mobile)
│   └── Each card:
│       ├── Icon (from lucide-react, mapped by name)
│       ├── Name + role badge
│       ├── Description
│       ├── 4 capability tags
│       └── "模拟对话" button → opens dialog
└── Dialog (modal)
    ├── Header: agent name + role
    ├── Chat messages (scrollable)
    │   ├── User message (right-aligned, primary bg)
    │   ├── AI message (left-aligned, muted bg)
    │   └── Typing indicator (3 bouncing dots)
    ├── Quick question buttons (3 buttons below chat)
    └── Input field + send button
```

**Dialog interaction logic**:
1. On open: show pre-loaded `sampleDialogue` (user + assistant messages)
2. User sends message → add to chat → show typing indicator (1.5s delay) → fuzzy match against `extraQA` keywords → show matched answer or fallback
3. Quick question click → same flow as user sending that question
4. Fuzzy matching: split user input into characters, check if any keyword is included in the input string
5. Fallback response: "这是一个很好的问题。作为[agent.name]，我会基于最新数据为您深入分析..."

**Icon mapping**: Create a `Map<string, LucideIcon>` or object mapping icon name strings to imported lucide-react components.

## ModulesSection

Section `id="modules"`. Structure:

```
Section header (title + subtitle)
├── Tab bar (5 module category tabs)
└── Active module content:
    ├── Left column (60%):
    │   ├── Module name + description
    │   ├── "核心功能" header + 6 feature items (with check icons)
    │   └── "关联智能体" header + agent name badges
    └── Right column (40%):
        └── "业务流程" header + 6 vertical flow steps
            └── Each step: number circle + title + description
```

**Flow steps visualization**: Vertical timeline with numbered circles connected by a vertical line. Use `border-l-2` with absolute positioned circles.

## ArchitectureSection

Section `id="architecture"`. Structure:

```
Section header (title + subtitle)
└── Grid (3x5 or responsive) of module cards
    └── Each card:
        ├── Color-coded left border or top accent
        ├── Module name
        └── "{count} 个功能模块" subtitle
```

**Color mapping**: Map color string names to Tailwind classes:
```typescript
const colorMap: Record<string, string> = {
  primary: "border-l-primary bg-primary/5",
  blue: "border-l-blue-500 bg-blue-50",
  green: "border-l-green-500 bg-green-50",
  // ...
};
```

For dark theme, adjust background opacity: `bg-primary/10` instead of `bg-primary/5`.

## Footer

- Company English name (large) + "AIOS 智能经营数据中台 · [行业]版"
- Contact info: email, phone, address (with lucide icons)
- Disclaimer: "本页面为产品功能演示，所有数据均为模拟数据，仅供展示使用"
- Copyright line with company full name + tagline

## Home Page

```tsx
export default function Home() {
  return (
    <div className="min-h-screen">
      <Navbar />
      <HeroSection />
      <DashboardSection />
      <AgentsSection />
      <ModulesSection />
      <ArchitectureSection />
      <Footer />
    </div>
  );
}
```

No additional wrappers needed. Each section manages its own padding and background.
