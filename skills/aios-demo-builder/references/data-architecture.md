# Data Architecture Reference

Detailed field specifications for `lib/data.ts`. All data exports from a single file.

## companyInfo

```typescript
export const companyInfo = {
  name: "企业中文名",
  englishName: "ENGLISH NAME",
  slogan: "AI 驱动的 [行业]智能经营中枢",
  description: "一句话描述企业定位+AIOS系统能力（50-80字）",
  founded: "成立年份",
  headquarters: "总部城市",
  scale: "企业规模描述",
  certification: "核心资质/荣誉",
};
```

## heroStats (4 items)

Pick the enterprise's 4 most impressive metrics. Format:

```typescript
export const heroStats = [
  { value: "22", label: "覆盖省份", desc: "全国服务网络" },
  { value: "44", label: "运营城市", desc: "深耕城市服务" },
  { value: "2100万+", label: "服务人口", desc: "守护千万市民" },
  { value: "360亿+", label: "合同总额", desc: "行业领先规模" },
];
```

## dashboardTabs (6 tabs)

Each tab represents a business-line cockpit:

```typescript
export const dashboardTabs = [
  {
    name: "运营驾驶舱",
    kpis: [
      { label: "在管项目数", value: "46", change: "+8.7%", trend: "up" },
      { label: "月度营收", value: "2.68亿", change: "+12.3%", trend: "up" },
      { label: "项目达标率", value: "96.8%", change: "+1.2%", trend: "up" },
      { label: "客户满意度", value: "94.5分", change: "+2.1%", trend: "up" },
    ],
    trendData: [
      { month: "7月", revenue: 22000, cost: 16500 },
      // ... 6 months of data
    ],
    indicatorData: [
      { month: "7月", rate: 95.2, target: 95 },
      // ... 6 months of data
    ],
    revenueData: [
      { name: "业务板块A", value: 45 },
      { name: "业务板块B", value: 25 },
      // ... 4-5 segments
    ],
  },
  // ... 5 more tabs
];
```

**Tab naming convention**: Map to the enterprise's actual business lines. Always include a "CEO 决策驾驶舱" as the last tab.

**Chart data keys**: The `dataKey` props in Recharts components MUST match the exact property names in the data arrays. Common pattern:
- trendData: `{ month, [metric1Name], [metric2Name] }` → LineChart with two lines
- indicatorData: `{ month, [rateName], target }` → AreaChart with rate + target line
- revenueData: `{ name, value }` → PieChart

## agents (8 agents)

```typescript
export const agents = [
  {
    name: "CEO 经营参谋",
    role: "战略决策 / 经营",
    domain: "经营管理",
    icon: "brain",
    description: "基于全域运营数据，为管理层提供经营分析...",
    capabilities: ["经营数据汇总", "市场洞察分析", "投标策略建议", "风险预警"],
    sampleDialogue: {
      user: "本月整体经营情况如何？",
      assistant: "本月经营数据汇总如下：...(200-300字专业回复)",
    },
    extraQA: [
      {
        question: "快捷问题1",
        keywords: ["关键词1", "关键词2"],
        answer: "专业回复...",
      },
      // 3 extra Q&A pairs
    ],
  },
  // ... 7 more agents
];
```

**Agent role mapping by industry**:

| Industry | Recommended 8 Agents |
|----------|---------------------|
| Public service | CEO参谋, 项目运营, 环卫管理, 政府事务, 财务分析, 人力资源, 数智创新, 质量安全 |
| Pharma/biotech | CEO参谋, 研发管线, 生产指挥, 质量合规, MAH服务, 商务拓展, 财务分析, 供应链 |
| Medical device | CEO参谋, 招商参谋, 生产指挥, 质量合规, 财务分析, 供应链, 健康服务, 会员运营 |
| Manufacturing | CEO参谋, 生产调度, 质量管理, 供应链, 销售管理, 财务分析, 人力资源, 研发创新 |

**Icon mapping**: Use lucide-react icon names: `brain`, `target`, `truck`, `landmark`, `calculator`, `users`, `cpu`, `shield`, `flask`, `package`, `heart`, `megaphone`, `settings`, `clipboard`, `zap`.

## moduleCategories (5 categories)

```typescript
export const moduleCategories = [
  {
    name: "AI 智慧环卫管控系统",
    description: "基于IoT+AI技术，实现环卫作业全流程数字化管控...",
    features: [
      "车辆GPS实时追踪与智能调度",
      "AI视频巡检与道路积尘检测",
      // ... 6 features total
    ],
    linkedAgents: ["环卫作业管理官", "项目运营指挥官"],
    flowSteps: [
      { step: 1, title: "数据采集", desc: "IoT设备实时采集车辆、人员、设施数据" },
      // ... 6 steps total
    ],
  },
  // ... 4 more categories
];
```

## architectureModules (15 items)

```typescript
export const architectureModules = [
  { name: "数据中台与AI引擎", count: 10, color: "primary" },
  { name: "智慧环卫 MES", count: 6, color: "blue" },
  // ... 15 items total
];
```

**Color values**: Use semantic names mapped to Tailwind classes in the component: `primary`, `blue`, `green`, `amber`, `purple`, `cyan`, `rose`, `indigo`.
