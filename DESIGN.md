---
name: "智企云枢"
description: "可检索、可筛选、可追踪的企业招聘工作台视觉系统"
colors:
  action-green: "#2f7d5a"
  action-green-deep: "#256b4d"
  action-green-soft: "#eaf5ef"
  login-brand-surface: "#123c32"
  workspace-fog: "#f6f8fa"
  surface: "#ffffff"
  surface-subtle: "#f3f4f6"
  surface-selected: "#eaf5ef"
  sidebar-surface: "#ffffff"
  ink: "#1f2937"
  ink-secondary: "#374151"
  ink-muted: "#6b7280"
  line: "#e5e7eb"
  line-strong: "#d1d5db"
  info: "#2f6fad"
  warning: "#d97706"
  danger: "#dc2626"
  success: "#2f7d5a"
typography:
  headline:
    fontFamily: "HarmonyOS Sans SC, PingFang SC, Microsoft YaHei, sans-serif"
    fontSize: "34px"
    fontWeight: 750
    lineHeight: 1.25
    letterSpacing: "0"
  body:
    fontFamily: "HarmonyOS Sans SC, PingFang SC, Microsoft YaHei, sans-serif"
    fontSize: "14px"
    lineHeight: 1.6
    letterSpacing: "0"
  navigation:
    fontFamily: "HarmonyOS Sans SC, PingFang SC, Microsoft YaHei, sans-serif"
    fontSize: "14px"
    fontWeight: 700
    letterSpacing: "0"
  label:
    fontFamily: "HarmonyOS Sans SC, PingFang SC, Microsoft YaHei, sans-serif"
    fontSize: "12px"
    fontWeight: 650
    letterSpacing: "0"
rounded:
  none: "0"
  control: "8px"
  panel: "8px"
  pill: "999px"
spacing:
  xs: "6px"
  sm: "8px"
  md: "12px"
  lg: "18px"
  xl: "24px"
  page-x: "32px"
components:
  button-primary:
    backgroundColor: "{colors.action-green}"
    textColor: "{colors.surface}"
    typography: "{typography.label}"
    rounded: "{rounded.control}"
    height: "40px"
  button-primary-hover:
    backgroundColor: "{colors.action-green-deep}"
    textColor: "{colors.surface}"
    rounded: "{rounded.control}"
  button-secondary:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.ink-secondary}"
    typography: "{typography.label}"
    rounded: "{rounded.control}"
    height: "40px"
  navigation-active:
    backgroundColor: "{colors.surface-selected}"
    textColor: "{colors.action-green-deep}"
    typography: "{typography.navigation}"
    rounded: "{rounded.control}"
    height: "42px"
  metric-panel:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.ink}"
    rounded: "{rounded.panel}"
    padding: "14px 16px"
  input:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.ink}"
    rounded: "{rounded.control}"
  tab-active:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.action-green-deep}"
    typography: "{typography.navigation}"
    rounded: "{rounded.none}"
    height: "42px"
---

# Design System: 智企云枢

## Overview

**Creative North Star: "人才索引台"**

智企云枢是一张冷静、秩序、可信的招聘工作台。它像一套整理良好的索引系统：岗位、候选人、评估、面试和人才储备均有清楚位置，用户可以快速搜索、筛选、比较并继续下一步，而不必先理解界面本身。

视觉设计服务于高频业务操作。页面保持专业、紧凑且容易扫描，使用稳定的侧边导航、固定字号、清晰分隔和克制的状态色。默认内容宽度不超过 1440px，桌面端页面内边距为 28px 32px 48px；1100px 以下收紧为 24px 24px 40px，760px 以下调整为 18px 16px 32px。响应式变化依靠结构重排、横向滚动和触控尺寸调整，不使用随视口缩放的字体。

系统拒绝营销官网式大标题、装饰性卡片堆叠和通用 AI 模板感。动效只解释状态变化，常规交互使用 160ms ease-out；用户启用“减少动态效果”后，动画与过渡必须近乎即时。

**Key Characteristics:**

- 高密度但层级明确，优先支持搜索、筛选、排序和比较。
- 单一绿色动作色配合完整语义色，不把颜色当作装饰。
- 扁平优先，通过边框、色面和间距表达结构。
- 固定、克制的无衬线字体层级，保证中文与数据易读。
- 角色导航、当前状态和下一步动作始终明确。

## Colors

配色以“雾白工作面 + 深墨正文”为稳定底色，用“行动绿”标记主要动作、当前选择和流程推进，语义色只表达对应业务状态。

### Primary

- **行动绿** (`action-green`): 用于主要按钮、当前流程节点和明确可执行的关键动作。
- **深行动绿** (`action-green-deep`): 用于主要动作悬停、当前导航文字和高强调选中状态。
- **浅行动绿** (`action-green-soft`): 用于已完成流程、次级悬停和低强度绿色反馈。

### Brand Surface

- **登录品牌墨绿** (`login-brand-surface`): 仅用于未认证登录页的品牌区域，以稳定的深色表面承载产品名称和招聘主线。

### Secondary

- **信息蓝** (`info`): 只用于信息型状态和非阻断提示。
- **提醒琥珀** (`warning`): 用于需要关注但尚未失败的业务状态。
- **风险红** (`danger`): 用于失败、拒绝和高风险操作提示。
- **确认绿** (`success`): 用于成功结果与正向业务状态，不替代主要操作色。

### Neutral

- **雾白工作面** (`workspace-fog`): 应用主背景，降低长时间处理表格和表单时的视觉疲劳。
- **纯白表面** (`surface`): 表格、表单、指标与受边界约束的工作区域。
- **薄雾表面** (`surface-subtle`): 次级导航悬停、步骤说明和低强度分组。
- **选中浅绿** (`surface-selected`): 当前侧边导航与已选业务对象。
- **侧栏白** (`sidebar-surface`): 侧边导航专用表面，与主工作面形成轻微层次。
- **深墨正文** (`ink`): 标题、关键数据和主要正文。
- **次级墨色** (`ink-secondary`): 导航、说明和次要操作文字。
- **静音墨色** (`ink-muted`): 标签、占位符和辅助说明；仍须满足 WCAG 2.1 AA 对比度。
- **细分隔线** (`line`) 与 **强分隔线** (`line-strong`): 负责结构边界，不依靠大面积阴影分组。

### Named Rules

**The Action Color Rule.** 行动绿只用于主要动作、当前选择和流程状态；禁止将其铺满页面或作为无意义装饰。

**The Login Brand Surface Rule.** 登录品牌墨绿只用于未认证登录页品牌区；禁止用它替代行动绿，也禁止扩展到认证后的招聘工作区。

**The Redundant State Rule.** 成功、警告、错误和选中状态必须同时具有文字、图标或结构提示，禁止只依赖颜色传达含义。

## Typography

**Display Font:** HarmonyOS Sans SC（依次回退到 PingFang SC、Microsoft YaHei、sans-serif）
**Body Font:** HarmonyOS Sans SC（依次回退到 PingFang SC、Microsoft YaHei、sans-serif）

**Character:** 全系统使用一套克制、清晰的无衬线字体栈。拉开层级依靠字号、字重和间距，不混用装饰字体，也不使用负字距制造视觉噪声。

### Hierarchy

- **Headline** (weight 750, 34px, line-height 1.25, mobile 28px): 页面唯一主标题，用于说明当前任务，不承担宣传口号功能。
- **Brand Title** (weight 750, 17px, line-height 1.2): 侧边栏产品名称，仅在品牌区域使用。
- **Body** (14px, line-height 1.6): 页面说明和业务文本；连续说明最长控制在 72ch。
- **Navigation** (weight 700, 13px): 流程步骤和导航项目，保持短句与稳定行高。
- **Label** (weight 650, 12px): 指标标签、字段辅助信息和紧凑控件文字。
- **Meta Label** (weight 700, 11px): 侧边栏分组和账户辅助信息，不使用全大写或额外字距。

### Named Rules

**The Task Title Rule.** 页面标题只说明“用户正在处理什么”，禁止写成营销标语或使用超大展示字号。

**The Fixed Scale Rule.** 产品界面使用固定字号层级，禁止按视口宽度连续缩放字体；响应式设计应改变布局而非文字比例。

## Elevation

系统默认扁平。深度主要通过雾白背景、纯白工作表面、1px 分隔线和稳定间距表达。常规卡片、指标、表格、表单、图表和提示均不使用阴影；只有真正脱离文档流的悬浮层可以使用低强度环境阴影。

### Shadow Vocabulary

- **Floating** (`0 4px 8px rgba(24, 33, 29, .09)`): 仅用于下拉层、浮动菜单或同类悬浮表面，禁止用于普通页面区块。
- **Focus Ring** (`0 0 0 3px rgba(11, 122, 82, .2)`): 这是键盘焦点反馈，不是装饰阴影；按钮、输入框、选择器、标签页和上传区必须保持一致。

### Named Rules

**The Flat-by-Default Rule.** 静态业务表面保持无阴影；若一个区块必须依靠阴影才能与背景区分，应先修正边框、色面或间距。

**The Floating-only Rule.** 环境阴影只表示元素已脱离页面平面，禁止同时给普通卡片叠加边框和宽模糊阴影。

## Components

组件遵循“克制而明确”的共同语言：8px 控件圆角、8px 面板圆角、稳定边框、完整状态和可预测操作位置。

### Buttons

- **Shape:** 控件级轻微圆角（8px），桌面端最小高度 40px，760px 以下最小高度 44px。
- **Primary:** 行动绿背景、白色文字和同色边框，只用于页面当前最重要的提交或推进动作。
- **Secondary:** 白色表面、强分隔线和次级墨色文字；悬停时使用浅行动绿背景、行动绿边框和深行动绿文字。
- **Hover / Focus:** 颜色过渡为 160ms ease-out；键盘焦点统一使用 3px 半透明绿色焦点环。
- **Disabled:** 保持原组件结构，透明度降至 0.58，并使用不可操作光标；文案必须说明不可用原因或由相邻提示解释。
- **Icons:** 熟悉动作使用 Material 图标并与文字组合；纯图标按钮必须提供可访问名称或工具提示。

### Cards / Containers

- **Corner Style:** 面板圆角固定为 8px，不使用更大的装饰性圆角。
- **Background:** 工作区使用纯白表面，外层页面保持雾白工作面。
- **Shadow Strategy:** 默认无阴影，以 1px 细分隔线建立边界。
- **Internal Padding:** 指标面板使用 14px 16px，常规表单和内容区按 12px、18px、24px 间距组织。
- **Nesting:** 禁止卡片嵌套卡片；需要层级时使用标题、分隔线、留白或全宽分区。

### Inputs / Fields

- **Style:** 输入框、选择器和文本域统一使用 8px 圆角；占位符使用静音墨色且保持完整不透明度。
- **Focus:** 输入、下拉、文件上传和聊天输入使用同一绿色焦点环。
- **Error / Disabled:** 错误状态使用风险红配合明确文案；禁用状态不能只降低颜色对比度，还应保留可理解的上下文。
- **File Upload:** 上传区使用 8px 圆角、强分隔线和接近白色的表面，保持它是工作控件而非装饰卡片。

### Navigation

- 侧边栏使用侧栏白表面和右侧 1px 分隔线，导航按“工作区、招聘流程、系统”分组。
- 默认项目透明无边框；悬停使用薄雾表面；当前项目使用选中浅绿、深行动绿文字和轻绿色边框。
- 导航必须按登录角色过滤；不可访问的页面不显示入口，也不能依赖仅前端隐藏实现权限安全。
- 移动端维持至少 44px 的触控高度，长标签允许换行，不得溢出按钮。

### Tabs

- 标签页高度为 42px，桌面端间距 24px，移动端间距 18px。
- 标签本身不使用圆角卡片；当前标签以深行动绿文字和底部 2px 行动绿线标识。
- 标签较多时允许横向滚动，禁止强行压缩文字或缩小字号。

### Metrics, Tables and Filters

- 指标面板最小高度 108px，使用纯白表面、1px 细分隔线、8px 圆角和 14px 16px 内边距。
- 表格与图表共享纯白表面、1px 边框和 8px 圆角，禁止添加无意义的外层卡片。
- 人才储备池的搜索、排序和筛选应集中在表格上方或相邻的紧凑工具区；筛选结果、当前排序和结果数量必须可见。
- 候选人列表优先支持扫描和比较，稳定显示姓名、岗位、评分、状态与最近进展；详细信息采用相邻面板或独立详情视图，避免把整张表塞进弹窗。

### Recruitment Flow

- 岗位 JD、简历接收、评分与面试组成三段流程导航，桌面端使用三个最小宽度 150px 的等分轨道。
- 当前步骤使用行动绿底部线和实心步骤圆；已完成步骤使用浅行动绿；后续步骤保持中性。
- 窄屏允许流程横向滚动，禁止通过压缩标签造成文字重叠。

### Page Header and States

- 页面头部保持无卡片结构，以 1px 底部分隔线组织标题和说明；标题下说明最多 72ch。
- 加载、空数据、权限不足和服务失败必须使用不同文案与状态，不将接口错误伪装为空列表。
- 空状态应说明当前缺少什么以及用户可以执行的下一步，但不使用示例业务数据冒充真实结果。

## Do's and Don'ts

### Do:

- **Do** 让岗位、候选人、评估、面试和人才储备形成连续、可追踪的工作路径。
- **Do** 把搜索、排序、筛选、结果数量和当前条件放在候选人列表的直接操作范围内。
- **Do** 使用固定字号、稳定列宽、清晰分隔和紧凑间距支持高频扫描与比较。
- **Do** 为按钮、输入、选择器、标签页和上传控件提供清晰的键盘焦点状态。
- **Do** 同时使用文字、图标或结构表达成功、警告、错误和选中状态，满足 WCAG 2.1 AA。
- **Do** 在 760px 以下提供至少 44px 的触控高度，并通过结构重排或横向滚动保护内容完整性。

### Don't:

- **Don't** 采用营销官网式的大标题和宣传性排版。
- **Don't** 使用花哨渐变、过度圆角或大量装饰卡片。
- **Don't** 以稀疏信息和模糊层级牺牲招聘操作效率。
- **Don't** 呈现缺少招聘业务特征的通用 AI 模板感。
- **Don't** 嵌套卡片、使用渐变文字、装饰性玻璃效果或彩色粗侧边条。
- **Don't** 为普通表格、表单、指标或图表同时添加边框与宽模糊阴影。
- **Don't** 依靠颜色单独表达候选人状态、权限结果或操作成功与失败。
- **Don't** 用弹窗承载本可在当前工作流中完成的常规筛选、编辑或详情浏览。
