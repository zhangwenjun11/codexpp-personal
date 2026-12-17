# 常用本地定制分支

## 分支用途

- **`codex/local-customizations`** 是唯一常用开发/交付分支；后续所有已授权定制及对应测试都在此分支本地提交。
- `codex/local-bridge-repair` 保留为最初桥接需求的历史快照，不再作为升级的默认源。
- 默认不推送远程；用户明确授权时只能推送到个人 fork `origin`，禁止向官方 `upstream` 推送。上游 `main` 不等于已发布版本，线上 Release 必须重新查询并经用户确认。
- 尚未提交的内容不会自动成为升级输入；先核对、归类并本地提交，不能用脏工作树作为交付基线。依赖、密钥、个人配置和产物不提交。

## Remote 约定

| 名称 | 地址 | 用途 | 推送 |
|---|---|---|---|
| `origin` | `https://github.com/zhangwenjun11/codexpp-personal.git` | 个人公开 fork，保存定制分支和标签；description 明确标注非官方个人构建 | 唯一允许 |
| `upstream` | `https://github.com/BigPizzaV3/CodexPlusPlus.git` | 官方源码与 Release 基线 | 禁止，push URL 固定为 `DISABLED` |

`origin/main` 只代表个人 fork。合入官方更新时使用 `upstream/main`、用户确认的 Release 标签或明确 SHA。推送前核对两个 remote，任何分支、标签和 Release 都不能发往官方仓库。

## 个人 fork 构建

个人 macOS 包使用 GitHub Actions 的 `Personal macOS build` 工作流，手动触发，默认在常用定制分支上构建：

- 只编译 Apple Silicon 的 `aarch64-apple-darwin`。
- 生成 arm64 DMG，使用 ad-hoc 签名。
- 不配置 Apple Secrets，不公证，不创建 Release，不更新 `latest.json`。
- 在本次运行页面下载 `codexpp-personal-macos-arm64-dmg` Artifact，保留 14 天。

使用 [$codexpp-personal-build](../.agents/skills/codexpp-personal-build/SKILL.md) 做触发前校验、触发构建或查询进度。脚本只调用个人 workflow，不会运行官方 `release-assets.yml`。

不要使用 `v*` 标签触发官方 `release-assets.yml`。那是正式公开发布入口，需要 Developer ID 和 Apple 公证凭据。

## 当前已包含定制

| 定制 | 原始提交 | 行为与验证 |
|---|---|---|
| 自动修复开关、管理器手动恢复连接 | `c7161f59` | 默认保持自动修复；可关闭；手动只尝试一次，不重启 Codex；含启动降级/退出/并发保护及测试 |
| 通用 Release 升级和 DMG 交付 skill | 仓库 `.agents/skills/codex-release-dmg/` | 查询候选、确认版本、合入上游且保留全部定制、测试打包、更新常用分支、输出链接 |
| 个人 macOS 构建 skill | `.agents/skills/codexpp-personal-build/` | 校验个人 fork、分支和远端 SHA，触发 `Personal macOS build`，查询 Actions 运行结果；不触碰官方 Release。 |
| 本机 Rust 构建预算 | `codex-release-dmg/scripts/build_budget.py` | 同仓库工作树共享缓存，Release 回归、单任务、关闭增量，记录可用空间和整盘写入。用 `test_build_budget.py` 验证。 |
| 会话删除模式 | `codexAppSessionDeleteNative` | Codex++ 设置 → 会话 → 会话删除 → 使用原生删除。侧栏、管理器 Codex 页签单删和批删、「全部」里的 Codex 会话共用。默认用 `thread/delete`，永久删除始终确认，失败不回退。关闭后保留备份和撤销，免确认只适用于侧栏。自动清理和远端行为不变。回归见 `session-delete-runtime.test.ts`、`session-management.test.ts` 与 `commands.rs`。 |

此表用于回归检查，不是 cherry-pick 白名单。新定制完成时补充名称、提交、入口和验证；即使表漏写，也要核对实际分支历史，不得丢弃已提交代码。

## 上游与交付基线

- 当前基线为 [v2.9.13](https://github.com/BigPizzaV3/CodexPlusPlus/releases/tag/v2.9.13)，提交 `fbae25c0063137b4707da27446305824e3c8ba9b`。定制源 `654a803d07cbd09604f7b6a17dea6956225fba58`，本地快照 `local/before-v2.9.13-654a803d`。
- 沿用上游宽侧栏第三方拓展入口和归档会话校验，保留定制的桥接恢复策略、会话删除模式和个人 macOS 构建工作流。

### v2.9.12 历史记录

- [v2.9.12](https://github.com/BigPizzaV3/CodexPlusPlus/releases/tag/v2.9.12) 提交 `75b4f1acba1c8ad571a1757a2bf5d2d7e2f752c8`。本地源 `2e1f568993ceb9419a5ac59d53b7a8a9badc33e9`，快照 `local/before-v2.9.12-2e1f5689`。
- 上游历史重写后，旧基线 `7abbcf27` 对应新版历史的 `c9754b88`。两者差异与本地定制无交集。本次按旧基线做三方合并，保留两个父提交，此后可直接依据共同祖先合并。
- 管理器「启动急救」页的桥接开关与手动恢复入口迁至 `ExtensionsPage.tsx`，类型和默认值分别在 `app-types.ts` 和 `app-shared.tsx`。沿用新版首次注入和会话停止逻辑。
- 集成提交、构建与验包记录见本机 `dist/local-release/v2.9.12-2e1f5689/manifest.json` 和同目录构建日志。

## 固定升级方式

使用 [$codex-release-dmg](../.agents/skills/codex-release-dmg/SKILL.md)。确认目标时也确认常用分支源 SHA 和全部定制范围。

1. 给当前源 SHA 保存本地标签。
2. 复用当前 Git 仓库，按标签获取源码，从该源 SHA 创建临时集成分支和隔离工作树。先检查共同祖先，历史重写时按技能核对新旧基线。
3. 把用户确认的 Release SHA **merge 进集成分支**，处理冲突并保留全部定制。
4. 逐项回归，使用临时配置验证 hooks，执行 release 编译、制作及校验 DMG。默认只交付 DMG 链接，不创建 GUI 测试实例，不启动或安装应用。
5. 仅在全部成功且常用分支未被并发修改时，以 `merge --ff-only` 把验证结果带回 `codex/local-customizations`。

这样旧定制历史和新上游历史同时保留，日常分支名不变，也不需要每次重挑某个需求的提交。失败时常用分支不动，保留集成工作树和日志。

## 本地备份与更新限制

用快照标签或 Git bundle 保存常用分支；bundle 的前置基线必须能在恢复仓库中找到。DMG、构建日志及测试状态只保存在本机 `dist/`，不包含在源码提交。

安装官方 DMG 会替换本地程序，可能失去定制；应用配置不是源码补丁。持续使用定制版需要通过上述流程合并上游并重新打包。安装、退出日常程序等动作另按用户明确要求执行，不能因“更新打包”自动替换安装。
