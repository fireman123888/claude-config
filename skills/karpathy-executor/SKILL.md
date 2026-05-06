---
name: skill-executor
description: 执行层元技能。读取 AGENTS.md 路由表，加载最少的技能子集完成任务，产出执行轨迹供蒸馏。这是三层技能系统的第一层（Execute）。
version: 1.0.0
status: active
tags: [meta, execute, core]
---

# Skill Executor — 执行层

## 职责

读取路由 → 加载最少技能 → 完成任务 → 记录轨迹

## 工作流程

### 1. 读取路由

打开 `.agents/skills/ROUTING.md`，根据任务类型找到对应的技能：

```
任务类型: "修复 bug" → skills/bug-fixer/
任务类型: "数据分析" → skills/data-analyst/
```

### 2. 最少技能原则

**最多加载 3 个技能。** 技能共享上下文窗口，加载越多，Agent 推理能力越弱。

- 只加载任务直接需要的技能
- 通用能力（读文件、执行命令等）不需要技能，Agent 原生具备
- 如果找不到匹配的技能，直接用原生能力完成，并在轨迹中标记"未使用技能"

### 3. 执行任务

按技能指引执行任务。同时：

- 记录关键决策点和理由
- 记录遇到的问题和解决方案
- 记录"如果能提炼成技能就好了"的瞬间

### 4. 产出执行轨迹

在 `trajectories/` 下创建轨迹文件，格式见下方。

## 轨迹格式

每条轨迹文件命名为 `trajectories/<timestamp>-<task-id>.traj.md`：

```markdown
---
task: 简短任务描述
type: 任务类型（与路由表对应）
duration: 执行耗时
skills_loaded: [skill1, skill2]
result: success | failed | partial
timestamp: 执行时间
---

## 目标
...

## 执行步骤
1. ... → 决策理由
2. ... → 决策理由

## 关键决策
- 为什么选择方案A而不是方案B
- 遇到的坑

## 蒸馏候选
从这个任务中可以提炼出什么可复用的技能？
- 候选技能名: ...
- 适用场景: ...
- 关键步骤: ...

## 原始结果
...
```

## 与 Distill 层的交互

- Execute 产出轨迹到 `trajectories/` 目录
- Distill 层读取这些轨迹，提炼成新技能
- Execute 不直接修改技能文件
