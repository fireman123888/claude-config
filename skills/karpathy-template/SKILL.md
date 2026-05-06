---
name: _template
description: 技能模板。复制此目录创建新技能。
version: 1.0.0
status: active
tags: [template, meta]
---

# 技能模板

复制此目录 (`skills/_template/`) 创建新技能。修改以下内容：

## 1. 修改 Frontmatter

```yaml
---
name: your-skill-name
description: 一句话描述这个技能做什么
version: 0.1.0
status: draft
tags: [tag1, tag2]
---
```

## 2. 编写技能主体

### 触发条件
什么情况下应该加载这个技能？Agent 根据 frontmatter 的 description 和 tags 判断。

### 工作流程
1. 步骤一：...
2. 步骤二：...
3. 步骤三：...

### 产出规范
- 任务完成的标准是什么
- 输出格式要求

### 注意事项
- 已知的限制
- 常见的坑

## 设计原则

- **上下文是公共资源**：只写 Agent 不知道的信息，每个字都要问自己"值得花这个 token 吗"
- **自由度匹配**：确定性操作给精确脚本，创造性任务给宽松指引
- **版本管理**：每次重大更新递增 `version`
