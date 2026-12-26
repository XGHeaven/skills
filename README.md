# XGHeaven's Skills

我的个人 [Agent Skills](https://agentskills.io/) 集合，用于集中维护和分发可复用的 AI Agent 工作规范。

仓库只包含手工维护的个人 skills，不同步第三方仓库，也不使用 Git submodule。

## 目录结构

```text
.
├── AGENTS.md           # 仓库维护约定
└── skills/
    └── <name>/
        ├── SKILL.md    # Skill 清单与核心指令
        ├── agents/     # 可选的客户端展示元数据
        ├── references/ # 可选的按需参考资料
        ├── scripts/    # 可选的自动化脚本
        └── assets/     # 可选的模板和素材
```

## Skills

| Skill                                                   | 说明                                                                              |
| ------------------------------------------------------- | --------------------------------------------------------------------------------- |
| [xgheaven-design](skills/xgheaven-design)               | Xgheaven 的通用 UI 设计与交互规范，包括图标按钮提示和对浏览器原生弹窗的替代约束。 |
| [xgheaven-readme](skills/xgheaven-readme)               | 编写和优化面向使用者的 README，并将项目开发说明拆分到独立文档。                   |
| [qwen-token-plan-image](skills/qwen-token-plan-image)   | 通过千问 Token Plan 生成或编辑图片，并下载到本地。                                |
| [qwen-token-plan-video](skills/qwen-token-plan-video)   | 通过千问 Token Plan 使用 HappyWan 生成、编辑或延长视频，支持续查任务和下载。      |
| [qwen-token-plan-speech](skills/qwen-token-plan-speech) | 通过千问 Token Plan 将文本合成为语音，支持选择音色并下载音频。                    |

## 添加 Skill

1. 新建 `skills/<name>/SKILL.md`；
2. 使用与目录一致的 `kebab-case` 名称；
3. 在 YAML frontmatter 中填写明确的 `name` 和触发导向的 `description`；
4. 按需将详细内容拆分至 `references/`、`scripts/` 或 `assets/`；
5. 在上方 Skills 表格中登记。

## 开发检查

```bash
pnpm install
pnpm validate      # 校验全部 skills 的结构、元数据和相对链接
pnpm format        # 格式化 Markdown、YAML、JSON 和脚本
pnpm check         # 运行校验和格式检查
```

提交和推送时，GitHub Actions 会执行 `pnpm check`。

## 安装

通过 [skills CLI](https://github.com/vercel-labs/skills) 安装：

```bash
npx skills add XGHeaven/skills --skill '*'
npx skills add XGHeaven/skills --skill '*' -g
```

更新已安装的 skills：

```bash
npx skills update
```

## 约定

- skill 名称和目录使用 `kebab-case`；
- 每个 skill 必须包含带 `name`、`description` 的 `SKILL.md`；
- `SKILL.md` 保持精炼，按需加载的细节放入 `references/`；
- 不复制大段上游文档，面向 Agent 重写为任务流程、决策规则和可执行示例；
- 提交前运行 `pnpm check`。

## License

[MIT](LICENSE.md)
