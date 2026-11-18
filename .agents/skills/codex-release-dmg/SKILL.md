---
name: codex-release-dmg
description: 查询 CodexPlusPlus 线上 Release，让用户选择并确认版本后，迁移本仓库本地补丁、测试、构建并交付 macOS DMG。用于保留自动修复开关及手动恢复入口的升级；不推送远程、不发版、不自动替换正在使用的应用。
---

# Codex++ 本地补丁升级与 DMG 交付

目标：以用户确认的**线上 Release 标签**迁移本地功能补丁，生成能拖入 Applications 安装的 DMG，最后提供绝对文件链接。不能用 `main`、最新提交、已下载的官方安装包或上次对话版本号代替本次 Release 查询。

## 边界与本地资产

- 使用本 skill 所在仓库的根目录，先读 AGENTS.md 与 Git 状态，不写死用户名、工作树或工具路径。
- 默认上游为 `https://github.com/BigPizzaV3/CodexPlusPlus`，先核对 remote。只做必要的远端只读查询/下载及本地 Git 操作；禁止 push、远程分支/PR/Release/标签写入，不改 origin。
- 本地维护分支 `codex/local-bridge-repair`；初始功能提交 `c7161f59`，初始快照标签 `local/bridge-repair-2.7.1`。这些只用于定位，必须核验当前 refs 及后续功能提交，不能每次只搬最初那笔。
- [本地维护说明](../../../docs/local-bridge-repair-maintenance.md) 提供历史基线；代码差异决定当前补丁范围。排查报告、skill 维护和构建产物不当作功能提交迁移。
- 不覆盖未提交文件，不对原工作树 stash/reset/clean；脏工作树使用新的隔离工作树，必要但未提交的功能改动先明确归属。
- 不安装 DMG、不替换 `/Applications`、不结束或接管用户正在用的 Codex。确需 GUI 验证时遵守固定 `dist/local-build/Codex++.app` 规则，标明测试实例并在结束后退出；不能把空白测试配置当成日常安装。

## 1. 查询 Release 并等待选择

调用工作流时先执行以下只读步骤：

1. 查询 GitHub Releases API 的 `releases/latest` 与最近 `releases` 列表，或官方 Release 页面。取得最新正式版本及最近几个稳定候选；排除 draft，预发布另列且不默认推荐。比较发布时间，区分 Latest 标记与版本排序。网络失败时说明，不拿缓存冒充最新。
2. 核对当前运行程序路径、Info.plist 版本、本地补丁分支与交付清单；版本号相同时用本地补丁标记区别官方版与修订版，不输出凭据。
3. 可 `git fetch <已核对remote> tag <候选tag>` 把候选源码拉到本机。此时不切换工作树、不合并、不 cherry-pick、不编译。
4. 给出简短候选表：当前安装/基线、最新稳定候选与最近稳定备选、发布时间和时区、影响桥接/启动/构建的变更，以及 Release 链接。
5. **询问用户选择标签并确认迁移补丁、测试与打包，然后停下等待。** 有异步询问工具时用它，否则在最终回复提问。无回复、只展示候选、含糊的“看一下”均不算确认。若同次请求已经明确选择标签并授权执行，核验它确为线上 Release 后可继续，不重复询问。

确认绑定仓库、Release URL、标签及解析后的 SHA、本地补丁源分支及源 SHA。之后不擅自换成又出现的新版；若标签 SHA 变化，重新确认。

## 2. 在已确认 Release 上迁移补丁

- 基线使用选定标签的 SHA，**不是 `origin/main`**。创建如 `codex/bridge-repair-vX.Y.Z` 的新本地分支和隔离工作树，不改写唯一的旧补丁分支。
- 给旧分支做不覆盖现有标签的本地快照，核对 merge-base 与提交列表。按序迁移原基线以后属于本地功能的提交，保留后续修正，排除上游提交、文档和 skill 提交。
- 先检查新版是否已包含等效功能；行为和测试一致则跳过对应补丁。cherry-pick 为空时查原因，不重复添加。
- 冲突按新源码手工整合，禁止整文件选择一侧覆盖。常规兼容调整在本次迁移授权内；改变用户行为或范围时先说明并请求决定。
- 验证后的兼容调整提交到新本地分支，不合入原目录 main、不推送。记录新基线和功能提交，下一次从该版本的功能差异继续维护。

## 3. 验证与 release 构建

按实际文件位置运行项目测试，至少验证开关缺省兼容、关闭后无自动重注入、手动恢复一次且不重启、启动降级/退出和并发保护。已有路径参考：

```text
cargo test --locked -p codex-plus-core --lib bridge_
cargo test --locked -p codex-plus-launcher --lib
node --test apps/codex-plus-manager/src/enhancement-settings.test.ts apps/codex-plus-manager/src/renderer-inject.test.ts
```

Node 按当前运行时选择支持的 TS 测试方式。执行 TypeScript 检查及 Vite 构建；分片变化先运行 `node scripts/assemble-renderer-inject.mjs`，再 `--check`。上游路径变化时先定位，不机械照搬旧命令。

- 复用已有运行时和匹配版本的依赖/构建缓存，不另装 Rust 工具链。缺依赖按仓库约定和授权处理。
- 16 GB Mac 默认 `CARGO_BUILD_JOBS=2`；可设置 `CARGO_PROFILE_RELEASE_INCREMENTAL=true`，不为此改 Cargo.toml。
- 必须成功执行新鲜的 `cargo build --release --locked -p codex-plus-manager --bin codex-plus-plus`，核对二进制时间与架构，保留日志。禁止退用旧 binary/debug 产物冒充本次 release。
- 在交付目录保存本次构建记录：用户确认清单、补丁源 SHA、迁移提交列表、构建开始/结束时间、工作树 HEAD、binary SHA256、测试结果和构建日志路径。打包脚本只验证镜像和 bundle，不能凭文件存在证明源码与二进制的构建关系。
- 区分编译、测试、压缩的耗时，构建中每约一分钟给有意义的进展。失败说明阻塞，不承诺未经验证的 ETA。

## 4. 打包、验证与文件链接

用 [scripts/package_dmg.py](scripts/package_dmg.py) 仅打包及验包，不安装或启动应用。必须传入本次成功构建的 binary，以及已确认标签和 SHA。默认本地 ad-hoc 签名，不能描述成官方或 Apple 公证包。

```text
python3 <skill-dir>/scripts/package_dmg.py \
  --repo <本次Release补丁工作树> \
  --binary <本次工作树>/target/release/codex-plus-plus \
  --version <已确认Release版本号> \
  --upstream-tag <已确认标签> --upstream-sha <已确认SHA> \
  --output-dir <本次工作树>/dist/local-release/<本次唯一名称>
```

输出目录必须全新，拒绝覆盖旧交付。DMG 使用正常 bundle ID 与 Applications 链接，不带测试 `LSEnvironment`、个人配置、密钥或日志。脚本显式分配镜像容量，完成镜像校验、只读挂载、签名与包内程序哈希核验后卸载。失败保留实际状态，不声称成功。

每次先核对所选上游版本的 Tauri 配置和打包脚本：若新增 sidecar、Resources、URL scheme、隐私声明或最低系统版本要求，先适配打包 helper 再用，不能只复制旧版 plist。遵循 AGENTS.md 的构建启动要求：验证时只启动固定测试 bundle，明确隔离身份，检查目标功能后退出并恢复测试环境，不接管用户日常进程。

最终回复必须包含：已选 Release 标签、本地补丁分支/提交、**可点击的绝对 DMG 文件链接及体积**、验证结果、安装后开关与手动恢复入口。说明默认尚未安装、本地签名未公证、官方更新可能覆盖补丁，及未验证的实机行为。用 `manifest.json`、`SHA256SUMS` 保存代码和交付身份。

不能只给 `.app`、目录或“构建成功”；不能声称根治全部卡顿或 Python 内存异常。此 skill 的创建/修改请求只维护技能本身，不自动触发线上查询和升级。
