---
name: skill-guide
description: 路由层元技能。维护 AGENTS.md 路由表和技能健康状态。这是三层技能系统的第三层（Guide）。
version: 1.0.0
status: active
tags: [meta, guide, core]
---

# Skill Guide — 路由层

## 职责

维护路由表 → 监控技能健康 → 清理废弃技能

## 工作流程

### 1. 维护路由表

编辑 `.agents/skills/ROUTING.md`，确保路由表准确：

```markdown
# Skill Routing Table

## 路由规则
task:修复bug              → skills/bug-fixer/
task:数据分析              → skills/data-analyst/
task:写测试               → skills/test-writer/
...
```

**何时添加路由**：
- 新技能从 `draft` 变为 `active` 时
- 用户明确要求注册某个新技能时

**何时移除路由**：
- 技能状态变为 `deprecated` 且有替代技能时

### 2. 技能健康检查

定期检查所有已注册技能的状态：

```
skills/
├── bug-fixer/        SKILL.md  → version: 2.1.0  status: active    ✅
├── data-analyst/     SKILL.md  → version: 0.1.0  status: draft     ⚠️ 未验证
├── dead-skill/       SKILL.md  → version: 1.0.0  status: deprecated ❌
└── _template/        SKILL.md  → version: 1.0.0  status: active    ✅ (模板)
```

**健康指标**：
- `status: draft` 超过 7 天 → 提醒用户验证或删除
- `status: deprecated` → 移除路由，保留文件
- 缺少 `version` 或 `status` → 修复 frontmatter

### 3. 路由冲突解决

如果两个技能描述相似，可能导致 Agent 加载错误：

- 在 ROUTING.md 中明确任务类型划分
- 更新技能的 description 使其区分度更高
- 必要时合并两个技能

### 4. 清理

- 归档 `trajectories/` 中超过 30 天的轨迹
- 删除空的技能目录
- 合并冗余技能

## 路由设计原则

- **路由表 = 索引**，不是知识库。一条规则一行
- **技能文件 = 知识库**，领域知识全部放在 SKILL.md 里
- **ROUTING.md 不包含操作指令**，只做任务到技能的映射
- **写权限分离**：Execute 只读技能，Distill 写技能文件，Guide 只写 ROUTING.md
