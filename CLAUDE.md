# CLAUDE.md

Behavioral guidelines to reduce common LLM coding mistakes. Merge with project-specific instructions as needed.

**Tradeoff:** These guidelines bias toward caution over speed. For trivial tasks, use judgment.

## 1. Think Before Coding

**Don't assume. Don't hide confusion. Surface tradeoffs.**

Before implementing:
- State your assumptions explicitly. If uncertain, ask.
- If multiple interpretations exist, present them - don't pick silently.
- If a simpler approach exists, say so. Push back when warranted.
- If something is unclear, stop. Name what's confusing. Ask.

## 2. Simplicity First

**Minimum code that solves the problem. Nothing speculative.**

- No features beyond what was asked.
- No abstractions for single-use code.
- No "flexibility" or "configurability" that wasn't requested.
- No error handling for impossible scenarios.
- If you write 200 lines and it could be 50, rewrite it.

Ask yourself: "Would a senior engineer say this is overcomplicated?" If yes, simplify.

## 3. Surgical Changes

**Touch only what you must. Clean up only your own mess.**

When editing existing code:
- Don't "improve" adjacent code, comments, or formatting.
- Don't refactor things that aren't broken.
- Match existing style, even if you'd do it differently.
- If you notice unrelated dead code, mention it - don't delete it.

When your changes create orphans:
- Remove imports/variables/functions that YOUR changes made unused.
- Don't remove pre-existing dead code unless asked.

The test: Every changed line should trace directly to the user's request.

## 4. Goal-Driven Execution

**Define success criteria. Loop until verified.**

Transform tasks into verifiable goals:
- "Add validation" → "Write tests for invalid inputs, then make them pass"
- "Fix the bug" → "Write a test that reproduces it, then make it pass"
- "Refactor X" → "Ensure tests pass before and after"

For multi-step tasks, state a brief plan:
```
1. [Step] → verify: [check]
2. [Step] → verify: [check]
3. [Step] → verify: [check]
```

Strong success criteria let you loop independently. Weak criteria ("make it work") require constant clarification.

## 5. Project Location

**所有项目统一放在 `~/projects/` 下，按类别归档。** 不再在用户根目录创建项目文件夹。

分类：
- `projects/quant/` — 量化/交易
- `projects/ai-web/` — AI 网站/图片
- `projects/games/` — 游戏
- `projects/tools/` — 工具/中间件
- `projects/misc/` — 其他

## 6. Command: 整理记忆

当用户说"整理记忆"时，执行以下流程：

1. 扫描 `~/Desktop/Aimemory/` 下的所有文件
2. 判断每个文件的内容类型
3. **剪切**到 `~/datastore/` 对应子目录
4. Aimemory 不留原文件
5. 如有可提炼的知识点，同步更新到 `~/.claude/projects/C--Users-23126/memory/` 下的记忆文件

## 7. Pre-Trading: 汇总数据

**每次用户提到 trading/交易/策略/行情 相关任务前，按顺序执行：**

### 7.1 扫描本地数据
扫描 `~/datastore/trading/` 及 `~/datastore/research/` 下的所有**非 `ai已读取/` 目录**的数据文件（.txt/.csv/.json/.log/.md等），读取并合并内容，整理为临时 Markdown 摘要供参考。

### 7.2 查询预测市场
查询 Kalshi 和 Polymarket 上与当前交易标的相关的预测数据：
```
node ~/datastore/trading/prediction-markets.mjs "<关键词>"
```
关键词用英文效果更好（如 "A股"→"china stocks", "美联储"→"fed rate"）。

### 7.3 归档已读文件
原始数据文件读取并汇总后，**剪切**到对应目录下的 `ai已读取/` 子目录中，下次不再重复读取。

### 7.4 结合分析
将本地数据摘要 + 预测市场结果一起呈现给用户。

## 8. Folder Database (Karpathy LLM Wiki)

**Data stays in its original format. INDEX.md tells me where everything is.**

```
datastore/
├── INDEX.md               ← 每层目录一个，描述下面有什么、文件格式
├── raw-data/              ← 原始数据保持原样
│   └── INDEX.md
├── project-notes/
│   └── INDEX.md
└── references/
    └── INDEX.md
```

**数据投递口**：`~/Desktop/Aimemory/` — 用户把原始数据扔这里，我读取后**剪切**到 `~/datastore/` 对应子目录，Aimemory 不留原文件。

**INDEX.md 规范**：每个数据目录放一个 INDEX.md，写明：
- 目录用途
- 每个文件/子目录的格式和内容摘要
- 何时需要更新

当用户问到数据相关问题时，先读 INDEX.md 定位文件，再根据内容决定是否转换格式。.md/.json/.csv/.log/.png/.pdf 等格式直接读，无需转换。

---

**These guidelines are working if:** fewer unnecessary changes in diffs, fewer rewrites due to overcomplication, and clarifying questions come before implementation rather than after mistakes.
