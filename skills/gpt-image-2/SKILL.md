---
name: gpt-image-2
description: 使用 OpenAI gpt-image-2 模型（经 APIYI 代理）生成图片。当用户要求"画/生成/创建一张图片/海报/插图/封面/Logo"时使用此技能。需要本机已设置 APIYI_API_KEY 环境变量。不用于编辑已有图片。
---

# gpt-image-2 图像生成

## 何时使用

用户用自然语言要求生成新图片，例如：

- "画一只戴墨镜的橘猫"
- "生成一张写着 'HELLO 2026' 的极简海报"
- "做一个 1536x1024 的博客封面，主题是冬日咖啡馆"

不适用：编辑已有图片（暂未实现）、视频、3D 模型。

## 执行步骤

1. 从用户描述里提炼出一段英文 prompt（gpt-image-2 对英文提示更敏感，但中文也支持）。如果用户已经给了完整 prompt 就直接用。
2. 决定参数：
   - `--size`：默认 `1024x1024`。横版用 `1536x1024`，竖版用 `1024x1536`。最大 `3840x3840`。
   - `--quality`：默认 `medium`（约 $0.05/张）。文字密集场景（海报/信息图）用 `high`。仅做草稿用 `low`。
   - `--n`：默认 1。需要变体时最多 4。
   - `--out`：除非用户指定，默认输出到 `C:\Users\23126\image-test\<语义化文件名>.png`（用 ASCII 文件名，避免中文路径问题）。
3. 调用脚本（路径用绝对路径）：

```powershell
python C:\Users\23126\.claude\skills\gpt-image-2\generate.py `
  --prompt "<英文 prompt>" `
  --size 1024x1024 `
  --quality medium `
  --out "C:\Users\23126\image-test\<name>.png"
```

注意：bash 终端里执行时把反引号续行换成 `\` 或写成单行。

4. 脚本输出包含 `saved -> <path>`，把该路径用 Read 工具读回展示给用户确认效果。
5. 把 `usage` 行里的 token 数顺带告诉用户（input + output token，便于估算成本）。

## 失败处理

- HTTP 401 → 提示用户 key 失效或额度耗尽，到 https://www.apiyi.com 控制台检查
- HTTP 429 → 提示限流，建议切到 `https://vip.apiyi.com/v1`（设置 `APIYI_BASE_URL` 环境变量）
- HTTP 400 含 "size" → 尺寸不是 16 的倍数，自动调整后重试
- 网络超时 → 单次重试一次，仍失败如实告知用户

## 不要做

- 不要把 prompt 里的用户敏感信息（密码、身份证、未公开商业方案）发给 APIYI 中转
- 不要在没有用户确认的前提下批量生成（n > 1 或循环调用），先生成 1 张让用户审稿
- 不要修改 generate.py 里的 base_url 默认值；如需切换让用户改 `APIYI_BASE_URL` 环境变量
