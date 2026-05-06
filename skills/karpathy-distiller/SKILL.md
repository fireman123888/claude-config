---
name: skill-distiller
description: 蒸馏层元技能。从执行轨迹中提炼可复用的技能定义，按契约生成 SKILL.md 文件。这是三层技能系统的第二层（Distill）。
version: 1.0.0
status: active
tags: [meta, distill, core]
---

# Skill Distiller — 蒸馏层

## 职责

读取轨迹 → 提炼模式 → 生成/更新技能

## 工作流程

### 1. 扫描轨迹

读取 `trajectories/` 目录，找到标记了 `distill_candidates` 的轨迹文件。

### 2. 分析蒸馏候选

对每条轨迹的"蒸馏候选"部分进行分析：

- **这个模式是否已经存在技能？** 查 `skills/` 目录
- **复用价值有多高？** 高 → 创建技能；低 → 放弃
- **确定性如何？** 高确定性 → 给精确脚本；低确定性 → 给宽松指引

### 3. 生成技能

创建或更新 `skills/<name>/SKILL.md`：

```markdown
---
name: skill-name
description: 清晰的触发描述（Agent 靠这个判断何时加载）
version: 0.1.0
status: draft          # draft → active → deprecated
tags: [相关标签]
---
```

**版本规则**：
- `0.1.x` → 草稿，未验证
- `1.x.x` → 稳定版
- 每次内容变更递增版本号

**状态规则**：
- `draft` → 刚创建，需要验证
- `active` → 验证通过，可正常使用
- `deprecated` → 已废弃，但还是保留供参考

### 4. 通知 Guide 层

在蒸馏完成后，更新 `trajectories/` 中对应轨迹文件的状态：

```markdown
## 蒸馏结果
- 创建技能: skill-name (v0.1.0)
- 状态: draft
- 待 Guide 层确认路由
```

同时清理 `trajectories/` 中已处理过的旧轨迹（或归档）。

## 蒸馏原则

### 什么时候该创建技能？

| 条件 | 决定 |
|------|------|
| 同一个模式出现 2+ 次 | 创建技能 |
| 流程复杂且容易出错 | 创建技能（哪怕只出现一次） |
| Agent 原生能力就做得很好 | 不创建 |
| 任务太简单（一句命令的事） | 不创建 |

### 技能粒度

- **太大**：一个技能做了太多事，难以复用 → 拆
- **太小**：一个技能只有一句话 → 合并到父技能或放弃
- **合适**：技能描述能在一句话内说清做什么和何时用

### 质量检查

- frontmatter 的 description 是否足够清晰让 Agent 自行判断触发时机？
- 技能主体是否只包含 Agent 不知道的信息？
- 有没有不必要的冗余解释？
- 是否遵循了 _template 的规范？
