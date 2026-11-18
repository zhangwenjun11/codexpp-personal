# 本地桥接修复补丁维护

> 本文保留第一项桥接定制的历史记录。常用分支已统一为 `codex/local-customizations`，后续升级以 [通用维护说明](local-customizations.md) 和仓库 skill 为准；下文旧的单需求 cherry-pick 示例不再是默认流程。

此补丁仅保存在本机；未推送、未创建远程分支或 PR。本次整理未执行 fetch/pull 等联网操作。

## 已保存的内容

- 本地分支：`codex/local-bridge-repair`。
- 起点：上游 `7abbcf278dd15e713e3af68c5a089a45332bbf12`（2.7.1）。
- 功能提交：`c7161f59`，增加 `codexAppBridgeAutoRepair`、手动恢复连接入口、并发与退出保护，以及对应测试。
- 排查记录与本维护文档为单独的文档提交。跟进上游时可以只迁移功能提交。
- 固定本地标签：`local/bridge-repair-2.7.1`，保留本次交付快照，即使以后 rebase 改变提交号也能找回。

依赖链接 `apps/codex-plus-manager/node_modules`、`dist/` 下的 DMG、测试配置、运行日志、构建缓存均不纳入提交。原始工作目录的 `main` 和此前三个未提交代理改动没有改动。

## 以后跟进远端新版

优先使用仓库技能 [codex-release-dmg](../.agents/skills/codex-release-dmg/SKILL.md)：先查询线上 Release，让用户确认，再迁移本地补丁、测试和打包。**基线使用确认的 Release 标签，不跟随 origin/main。**

以下仅为手工操作示意，不是已经执行的升级。`origin` 当前指向 `https://github.com/BigPizzaV3/CodexPlusPlus.git`。`vX.Y.Z` 应替换成用户确认的标签；先核验标签 SHA 与补丁源 SHA，再在隔离工作树操作：

```sh
git status --short
git fetch origin tag vX.Y.Z
git worktree add -b codex/bridge-repair-vX.Y.Z <新工作树路径> vX.Y.Z
```

在新工作树里按顺序 cherry-pick 核对过的本地功能提交；排除文档、skill 和上游提交，包含后续功能修正。发生冲突时逐文件整合，再 `git cherry-pick --continue`；无法安全处理则 `git cherry-pick --abort`，不要覆盖选一侧。

`c7161f59` 是最初的功能提交，不是未来永远唯一的补丁。每次核验上一交付版本的提交和后续改动。若上游已经实现相同能力，比较行为与测试后跳过，避免重复应用。

更新后至少验证：

```sh
cargo test --locked -p codex-plus-core --lib bridge_
cargo test --locked -p codex-plus-launcher --lib
node scripts/assemble-renderer-inject.mjs --check
```

前端需执行 TypeScript 检查、设置/渲染测试及 Vite 构建；分片源码有修改时先重新组装。最后重新构建应用、制作 DMG，并验证自动修复关闭、手动单次恢复和连接失败提示。不要沿用旧 DMG 冒充新版。

## 离线备份

`dist/local-patches/` 保存本次两个提交的 `.patch` 及增量 Git bundle。bundle 以前述上游基线为前置提交，需要在已含该基线的仓库中恢复。它不包含应用配置、凭据或 DMG。

同一仓库内可直接通过分支或标签找回，不需要重新应用补丁。换到另一个已具备基线的仓库时，可先 `git bundle verify <bundle文件>`，再用 Git fetch 从本地 bundle 导入分支；或者用 `git am` 应用导出的补丁。

## 使用与边界

安装本地 DMG 后，关闭管理器「Codex → 内置拓展 → 断线后自动修复」，需要时点击「手动恢复连接」。配置保存在本机应用设置里，不跟随 Git 提交，也不放进安装包。

安装官方 DMG 会替换本地程序；即使设置文件保留，官方程序也可能不识别新增字段。要持续保留能力，需跟进源码并重编，或后续由用户决定是否向上游贡献补丁。

本次已有验证：core 桥接测试 22 项、launcher 测试 41 项、前端设置/渲染测试 208 项通过，类型检查、Vite 与 release 构建、DMG 签名和挂载校验通过。不能据此保证所有偶发卡顿消失，真实断线恢复仍需现场验证。
