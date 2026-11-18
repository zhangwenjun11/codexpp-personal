---
name: codex-release-dmg
description: 查询 CodexPlusPlus 线上 Release，让用户确认版本后，将上游版本合入常用本地定制分支，保留全部已提交定制，测试并交付 macOS DMG。用于持续维护任意本地功能和界面定制；不推送远程、不发版、不自动安装。
---

# Codex++ 常用定制分支升级与 DMG 交付

目标：把用户确认的**线上 Release 标签**合入常用本地定制分支，保留其全部已提交定制，生成能拖入 Applications 安装的 DMG。不能用 `main`、某一个补丁提交或上次对话版本号代替本次确认的输入。

## 边界与本地资产

- 使用本 skill 所在仓库的根目录，先读 AGENTS.md 与 Git 状态，不写死用户名、工作树或工具路径。
- 默认上游为 `https://github.com/BigPizzaV3/CodexPlusPlus`，先核对 remote。只做必要的远端只读查询/下载及本地 Git 操作；禁止 push、远程分支/PR/Release/标签写入，不改 origin。
- 常用分支为 **`codex/local-customizations`**，用户明确指定其他分支时服从该选择。所有后续功能、界面、配置机制等定制均在此分支本地提交；不只限于桥接修复，也不硬编码提交列表。
- [定制分支维护说明](../../../docs/local-customizations.md) 保存定制清单及上游交付基线；以源分支实际提交历史和代码为准，清单不完整不能成为丢弃定制的理由。
- `codex/local-bridge-repair` / `c7161f59` 仅为第一项定制的历史线索，不能作为未来升级的唯一源。
- 不覆盖未提交文件，不对原工作树 stash/reset/clean；脏工作树使用新的隔离工作树，必要但未提交的功能改动先明确归属。
- 不安装 DMG、不替换 `/Applications`、不结束或接管用户正在用的 Codex。确需 GUI 验证时遵守固定 `dist/local-build/Codex++.app` 规则，标明测试实例并在结束后退出；不能把空白测试配置当成日常安装。

## 1. 查询 Release 并等待选择

调用工作流时先执行以下只读步骤：

1. 查询 GitHub Releases API 的 `releases/latest` 与最近 `releases` 列表，或官方 Release 页面。取得最新正式版本及最近几个稳定候选；排除 draft，预发布另列且不默认推荐。比较发布时间，区分 Latest 标记与版本排序。网络失败时说明，不拿缓存冒充最新。
2. 核对当前运行程序路径、Info.plist 版本、常用定制分支及源 SHA、上次 Release 基线和完整定制清单。展示本次将保留哪些定制；版本号相同时用本地标记区别官方版与修订版，不输出凭据。
3. 可 `git fetch <已核对remote> tag <候选tag>` 把候选源码拉到本机。此时不切换工作树、不合并、不 cherry-pick、不编译。
4. 给出简短候选表：当前安装/基线、最新稳定候选与最近稳定备选、发布时间和时区、影响桥接/启动/构建的变更，以及 Release 链接。
5. **询问用户选择标签，并确认保留源分支全部定制、合并、测试、打包及成功后更新常用分支，然后停下等待。** 有异步询问工具时用它，否则在最终回复提问。无回复、只展示候选、含糊的“看一下”均不算确认。若同次请求已经明确选择标签并授权执行，核验它确为线上 Release 后可继续，不重复询问。

确认绑定仓库、Release URL、标签及解析后的 SHA、本地补丁源分支及源 SHA。之后不擅自换成又出现的新版；若标签 SHA 变化，重新确认。

## 2. 保留全部定制，将已确认 Release 合入

- 给已确认源 SHA 建不覆盖现有标签的本地快照。以 **源分支确认 SHA** 创建临时集成分支（如 `codex/integrate-vX.Y.Z-<唯一后缀>`）和隔离工作树，再将 **选定 Release SHA** merge 进来。不是从上游空树只挑几个已知功能，也不合并 `origin/main`。
- 合并保留常用分支完整提交历史，包括后续定制、回归测试、skill 与维护文档。确认源 SHA 和 Release SHA 均为集成结果祖先。只处理选定 Release 引起的兼容冲突，不整理或删除用户未要求移除的定制。
- 先看上游是否已有等效实现；合并时消除重复代码但保留用户行为。任何定制拟移除、被替代或行为改变时明确列出，不能以“上游更新了”为由静默丢弃。
- 冲突按新源码手工整合，禁止整文件选择一侧覆盖。常规兼容调整在本次授权内；改变用户行为/范围时先说明并请求决定。
- 测试/构建/验包完成前，不移动常用分支。失败保留隔离分支与日志，常用分支仍在旧交付状态。
- 需要纳入 Git 的 Release 基线和定制清单先在隔离分支更新并提交，再构建验包；实际测试/交付结果写本机构建记录和 manifest，避免打包完成后又修改源码 HEAD。
- 全部成功后确认源分支仍停在用户确认 SHA；若有并发新提交则暂停，不覆盖它们。展示新增差异，重新绑定确认的源 SHA，将新增定制合入临时分支或重新集成，重新执行受影响验证和构建验包，不能交付遗漏新定制的旧包。
- 确认源分支所在源码工作树干净（明确排除依赖链接及忽略产物，不保留未提交业务改动），用 **`git merge --ff-only <已验证集成分支>`** 更新常用分支；未检出则切到适合的工作树再更新，不对已检出的分支 `branch -f`。ff 是最后一个必要的 Git 写动作，若失败则保留已验证集成分支，不声称常用分支已更新。
- 常用分支仍叫 `codex/local-customizations`，不要求用户改用每个版本的临时分支；不动原目录 main、不推送。
- 选定 Release 已在源分支历史内时，只验证/重新打包，不重复合并；用户选了低于既有基线的版本时明确提示，不通过向前 merge 冒充降级。

## 3. 验证与 release 构建

按完整定制清单与上游变更选择测试，逐项确认本地功能仍在，不只运行桥接测试。当前桥接定制需验证默认兼容、自动修复关闭、手动一次恢复不重启、启动降级/退出及并发；已有路径参考：

```text
cargo test --locked -p codex-plus-core --lib bridge_
cargo test --locked -p codex-plus-launcher --lib
node --test apps/codex-plus-manager/src/enhancement-settings.test.ts apps/codex-plus-manager/src/renderer-inject.test.ts
```

Node 按当前运行时选择支持的 TS 测试方式。执行 TypeScript 检查及 Vite 构建；分片变化先运行 `node scripts/assemble-renderer-inject.mjs`，再 `--check`。上游路径变化时先定位，不机械照搬旧命令。

- 复用已有运行时和匹配版本的依赖/构建缓存，不另装 Rust 工具链。缺依赖按仓库约定和授权处理。
- 16 GB Mac 默认 `CARGO_BUILD_JOBS=2`；可设置 `CARGO_PROFILE_RELEASE_INCREMENTAL=true`，不为此改 Cargo.toml。
- 必须成功执行新鲜的 `cargo build --release --locked -p codex-plus-manager --bin codex-plus-plus`，核对二进制时间与架构，保留日志。禁止退用旧 binary/debug 产物冒充本次 release。
- 先在独立构建日志目录保存本次记录：用户确认清单、定制源 SHA、迁移提交列表、构建开始/结束时间、工作树 HEAD、binary SHA256、测试结果和构建日志路径。**打包脚本要求输出目录不存在，不要提前在该目录写日志。** 打包成功后再把构建记录复制进交付目录。脚本只验证镜像和 bundle，不能凭文件存在证明源码与二进制的构建关系。
- 区分编译、测试、压缩的耗时，构建中每约一分钟给有意义的进展。失败说明阻塞，不承诺未经验证的 ETA。

## 4. 打包、验证与文件链接

用 [scripts/package_dmg.py](scripts/package_dmg.py) 仅打包及验包，不安装或启动应用。必须传入本次成功构建的 binary，以及已确认标签和 SHA。默认本地 ad-hoc 签名，不能描述成官方或 Apple 公证包。

```text
python3 <skill-dir>/scripts/package_dmg.py \
  --repo <本次Release补丁工作树> \
  --binary <本次工作树>/target/release/codex-plus-plus \
  --version <已确认Release版本号> \
  --upstream-tag <已确认标签> --upstream-sha <已确认SHA> \
  --customizations-branch codex/local-customizations --customizations-sha <已确认源SHA> \
  --output-dir <本次工作树>/dist/local-release/<本次唯一名称>
```

输出目录必须全新，拒绝覆盖旧交付。DMG 使用正常 bundle ID 与 Applications 链接，不带测试 `LSEnvironment`、个人配置、密钥或日志。脚本显式分配镜像容量，完成镜像校验、只读挂载、签名与包内程序哈希核验后卸载。失败保留实际状态，不声称成功。

每次先核对所选上游版本的 Tauri 配置和打包脚本：若新增 sidecar、Resources、URL scheme、隐私声明或最低系统版本要求，先适配打包 helper 再用，不能只复制旧版 plist。遵循 AGENTS.md 的构建启动要求：验证时只启动固定测试 bundle，明确隔离身份，检查目标功能后退出并恢复测试环境，不接管用户日常进程。

最终回复必须包含：已选 Release、已更新常用分支及提交、保留的定制清单、**可点击的绝对 DMG 文件链接及体积**、各项验证和使用入口。说明默认尚未安装、本地签名未公证、官方更新可能覆盖定制，及未验证的实机行为。用 `manifest.json`、`SHA256SUMS` 保存代码和交付身份。

不能只给 `.app`、目录或“构建成功”；不能声称根治全部卡顿或 Python 内存异常。此 skill 的创建/修改请求只维护技能本身，不自动触发线上查询和升级。
