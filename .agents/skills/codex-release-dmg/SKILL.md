---
name: codex-release-dmg
description: 用户要求更新 CodexPlusPlus、合入上游并保留本地定制或重新打包 macOS DMG 时使用。确认线上 Release 后合并、测试并交付 DMG 链接，默认不启动、不安装、不推送、不发版。
---

# Codex++ 常用定制分支升级与 DMG 交付

目标：把用户确认的**线上 Release 标签**合入常用本地定制分支，保留其全部已提交定制，生成能拖入 Applications 安装的 DMG。不能用 `main`、某一个补丁提交或上次对话版本号代替本次确认的输入。

## 边界与本地资产

- 使用本 skill 所在仓库的根目录，先读 AGENTS.md 与 Git 状态，不写死用户名、工作树或工具路径。
- 固定远端：`origin` 是个人公开 fork `https://github.com/zhangwenjun11/codexpp-wenjun-personal.git`，`upstream` 是官方 `https://github.com/BigPizzaV3/CodexPlusPlus.git`。先核对 fetch URL，并确认 `upstream` 的 push URL 为 `DISABLED`。官方远端只读；默认不推送，用户明确要求时也只能推送 `origin` 的指定分支或标签，禁止向 `upstream` 写分支、PR、Release 或标签。
- 常用分支为 **`codex/local-customizations`**，用户明确指定其他分支时服从该选择。所有后续功能、界面、配置机制等定制均在此分支本地提交；不只限于桥接修复，也不硬编码提交列表。
- [定制分支维护说明](../../../docs/local-customizations.md) 保存定制清单及上游交付基线；以源分支实际提交历史和代码为准，清单不完整不能成为丢弃定制的理由。
- `codex/local-bridge-repair` / `c7161f59` 仅为第一项定制的历史线索，不能作为未来升级的唯一源。
- 不覆盖未提交文件，不对原工作树 stash/reset/clean；脏工作树使用新的隔离工作树，必要但未提交的功能改动先明确归属。
- **默认仅交付 DMG**。隔离 Git 工作树用于合并和构建，不需要隔离 GUI 实例。不要运行 `relaunch-local.mjs`、创建 `dist/local-build`、启动或重启应用、替换 `/Applications`、操作真实配置或干预日常进程。用户明确要求 GUI 验证时另按 AGENTS.md 固定实例规则执行，先核对运行路径，只退出本次启动的实例。
- 用户中途改要求时立即调整待办，更新本次 `build-input.json` 的最终交付范围与实际执行结果，保留变更记录。已验证且输入未变的合并和构建可复用。
- 仅维护技能时不触发升级。改打包脚本后用 `python3 -B <skill-dir>/scripts/test_package_dmg.py` 验证临时样包的成功、异常清理和拒绝覆盖行为，改配置检查后运行下方的 `check_config.py`。

## 1. 查询 Release 并等待选择

调用工作流时先执行以下只读步骤：

1. 查询 GitHub Releases API 的 `releases/latest` 与最近 `releases` 列表，或官方 Release 页面。取得最新正式版本及最近几个稳定候选；排除 draft，预发布另列且不默认推荐。比较发布时间，区分 Latest 标记与版本排序。网络失败时说明，不拿缓存冒充最新。
2. 核对当前运行程序路径、Info.plist 版本、常用定制分支及源 SHA、上次 Release 基线和完整定制清单。展示本次将保留哪些定制；版本号相同时用本地标记区别官方版与修订版，不输出凭据。
3. 复用当前 clone，用 `git fetch --no-tags upstream tag <候选tag>` 获取候选。不要盲目 `pull` 主分支、重新 clone 或下载 ZIP 代替 Git 历史。遇到同名标签变化先核对 `upstream`，禁止强制覆盖。此时不切换工作树、不合并、不编译。
4. 给出简短候选表：当前安装/基线、最新稳定候选与最近稳定备选、发布时间和时区、影响桥接/启动/构建的变更，以及 Release 链接。
5. **询问用户选择标签，并确认保留源分支全部定制、合并、测试、打包及成功后更新常用分支，然后停下等待。** 有异步询问工具时用它，否则在最终回复提问。无回复、只展示候选、含糊的“看一下”均不算确认。若同次请求已经明确选择标签并授权执行，核验它确为线上 Release 后可继续，不重复询问。

确认绑定仓库、Release URL、标签及解析后的提交 SHA、本地定制分支及源 SHA。截图中的版本号不算确认。之后不擅自换版，若标签 SHA 变化则重新确认。

GitHub API、Git 和 Cargo 分别检查连通性。查询设置超时，暂时性失败最多重试两次。直连超时时查看 `scutil --proxy` 中已启用的代理，仅在当前子进程使用已核实的代理并重试，不写全局配置、不硬编码端口、不打印凭据。按锁文件检查依赖缓存，缺失时按仓库授权处理，构建成功前不能拿历史产物交付。

## 2. 保留全部定制，将已确认 Release 合入

- 给已确认源 SHA 建不覆盖现有标签的本地快照。以 **源分支确认 SHA** 创建临时集成分支（如 `codex/integrate-vX.Y.Z-<唯一后缀>`）和隔离工作树，再将 **选定 Release SHA** merge 进来。不是从上游空树只挑几个已知功能，也不合并个人 fork 的 `origin/main`。
- 合并前执行 `git merge-base <源SHA> <ReleaseSHA>`。无共同祖先先检查 `git rev-parse --is-shallow-repository`，补齐必要历史后重试。若确认上游重写，按维护记录定位旧基线和对应新基线，核对各自祖先关系、两基线差异、旧基线至定制源的改动及交集。仅在基线可信时以旧基线、定制源、目标 Release 显式三方合并，保留后两者为父提交，复核结果相对双方的差异。基线不明时暂停，不能直接 `--allow-unrelated-histories` 或套用历史 SHA。
- 合并保留常用分支完整提交历史，包括后续定制、回归测试、skill 与维护文档。确认源 SHA 和 Release SHA 均为集成结果祖先。只处理选定 Release 引起的兼容冲突，不整理或删除用户未要求移除的定制。
- 先看上游是否已有等效实现；合并时消除重复代码但保留用户行为。任何定制拟移除、被替代或行为改变时明确列出，不能以“上游更新了”为由静默丢弃。
- 冲突按新源码手工整合，禁止整文件选择一侧覆盖。常规兼容调整在本次授权内；改变用户行为/范围时先说明并请求决定。
- 测试/构建/验包完成前，不移动常用分支。失败保留隔离分支与日志，常用分支仍在旧交付状态。
- 需要纳入 Git 的 Release 基线和定制清单先在隔离分支更新并提交，再构建验包；实际测试/交付结果写本机构建记录和 manifest，避免打包完成后又修改源码 HEAD。
- 全部成功后确认源分支仍停在用户确认 SHA；若有并发新提交则暂停，不覆盖它们。展示新增差异，重新绑定确认的源 SHA，将新增定制合入临时分支或重新集成，重新执行受影响验证和构建验包，不能交付遗漏新定制的旧包。
- 确认源分支所在源码工作树干净（明确排除依赖链接及忽略产物，不保留未提交业务改动），用 **`git merge --ff-only <已验证集成分支>`** 更新常用分支；未检出则切到适合的工作树再更新，不对已检出的分支 `branch -f`。ff 是最后一个必要的 Git 写动作，若失败则保留已验证集成分支，不声称常用分支已更新。
- 常用分支仍叫 `codex/local-customizations`，不要求用户改用每个版本的临时分支；不动原目录 main、不推送。
- 选定 Release 已在源分支历史内时，只验证/重新打包，不重复合并；用户选了低于既有基线的版本时明确提示，不通过向前 merge 冒充降级。

## 3. 磁盘预算、回归与 Release 构建

在本次集成工作树根目录运行 [build_budget.py](scripts/build_budget.py)。先执行无参数预检，核对输出的 `target` 为主工作树的 `target`，并确认没有其他构建在用它。`BUDGET` 设为脚本绝对路径，`LOG` 指向本次独立日志目录下全新的 `disk.jsonl`。日志放在交付目录外。示例中的 `codexpp_build_stage` 是当前终端的临时函数，每条命令单独执行并检查返回值。跨终端调用时直接使用函数体中的命令和本次相同的日志路径。

```sh
BUDGET="$PWD/.agents/skills/codex-release-dmg/scripts/build_budget.py"
python3 -B "$BUDGET"
codexpp_build_stage() {
  python3 -B "$BUDGET" --log "${LOG:?请先设置本次日志路径}" -- "$@"
}
```

- 仅在同一可信仓库内共享缓存，串行执行各阶段，沿用锁文件、架构和工具链。脚本为子进程设置 `CARGO_TARGET_DIR`、`CARGO_BUILD_JOBS=1`、`CARGO_INCREMENTAL=0` 和 `CARGO_PROFILE_RELEASE_INCREMENTAL=false`。不修改全局配置，不例行 `cargo clean`。若路径布局特殊，核实后用 `--target-dir` 明确指定。检查外部 `CARGO_BUILD_BUILD_DIR` 等覆盖项，避免另建缓存。
- 每阶段开始检查工作目录、缓存和临时目录所在卷，最低可用空间小于 30 GB 时返回 75，先排查空间。运行中约每 5 秒采样，不强制中止。活跃 `target` 以 3～5 GB 为目标，超过 5 GB 时检查旧版本、重复 profile 和遗留工作树，不自动删除。清理遵守 AGENTS.md，废纸篓仍占空间。
- `cargo --offline` 仍允许依赖的构建脚本自行联网。若包含 `sherpa-onnx-sys`，先核对共享 `target/sherpa-onnx-prebuilt/` 的版本、平台、架构和链接方式，匹配时为测试和构建进程设置 `SHERPA_ONNX_ARCHIVE_DIR` 指向压缩包目录。迁移后检查 `target/release/build/sherpa-onnx-sys-*/output` 中的 `rustc-link-search`。若仍指向旧工作树，确认新环境变量已生效并由 Cargo 重新运行相关构建脚本，核实新链接路径，不改 Cargo 指纹。
- 按完整定制清单与上游变更选择测试。Release 交付默认以同一 profile 回归，按包、测试目标合并筛选，保留必要的调试断言或专用 profile 测试。依次覆盖桥接默认兼容、自动修复关闭、手动一次恢复不重启、启动降级/退出及并发，同时覆盖两处会话删除模式。

```sh
codexpp_build_stage cargo test --release --locked -p codex-plus-core --lib -- bridge_ sync_adds_removes_and_preserves_foreign_hooks_stably normalize_duplicate_toml_text_keeps_array_table_parent_headers
codexpp_build_stage cargo test --release --locked -p codex-plus-launcher --lib
codexpp_build_stage cargo test --release --locked -p codex-plus-core --test all -- relay_config::apply_relay_files_preserves_live_desktop_personalization_settings relay_config::apply_relay_files_removes_stale_profile_hook_state_when_live_config_has_none
codexpp_build_stage python3 -B "$(dirname "$BUDGET")/check_config.py"
codexpp_build_stage node --test apps/codex-plus-manager/src/{enhancement-settings,renderer-inject,session-delete-runtime,session-management}.test.ts
codexpp_build_stage cargo test --release --locked -p codex-plus-manager --lib -- delete_local_session session_retention_batch_delete
```

检查 Rust 过滤器实际命中，覆盖拓展重复同步、数组父表和供应商切换时的 hooks 状态。[配置检查](scripts/check_config.py) 在独立 HOME、CODEX_HOME 和工作目录用桌面 CLI 加载合成样例，确认 `[[hooks.Stop]]` 与 `[[hooks.Stop.hooks]]` 配对时通过，缺父数组时能识别错误。可用 `--cli` 选择目标桌面端自带的可执行文件。无对应 CLI 时记录未验证项，不读取或修补真实配置，不把样例通过当成实际聊天验证或根因结论。

Node 按当前运行时选择支持的 TS 测试方式。通过 `codexpp_build_stage` 执行 TypeScript 检查及 Vite 构建，放在需要前端产物的管理器测试之前。分片变化先运行 `codexpp_build_stage node scripts/assemble-renderer-inject.mjs`，再 `--check`。上游路径变化时先定位，不机械照搬旧命令。

- 必须成功执行 `codexpp_build_stage cargo build --release --locked -p codex-plus-manager --bin codex-plus-plus`，核对实际输出路径、二进制时间、架构和哈希。测试和构建逐项检查退出码，通过 `tee` 保存日志时开启 `set -o pipefail`。缓存命中时核对 Cargo 的产物记录，禁止退用旧 binary/debug 产物。
- 先在独立构建日志目录保存本次记录：用户确认清单、定制源 SHA、迁移提交列表、构建开始/结束时间、工作树 HEAD、binary SHA256、测试结果和构建日志路径。**打包脚本要求输出目录不存在，不要提前在该目录写日志。** 打包成功后再把构建记录复制进交付目录。脚本只验证镜像和 bundle，不能凭文件存在证明源码与二进制的构建关系。
- 按阶段简报进展和阻塞，记录测试、编译和压缩耗时。

## 4. 打包、验证与文件链接

用 [scripts/package_dmg.py](scripts/package_dmg.py) 仅打包及验包，不安装或启动应用。必须传入本次成功构建的 binary，以及已确认标签和 SHA。默认本地 ad-hoc 签名，不能描述成官方或 Apple 公证包。

```text
codexpp_build_stage python3 -B "$(dirname "$BUDGET")/package_dmg.py" \
  --repo <本次Release补丁工作树> \
  --binary <本次实际Cargo输出目录>/release/codex-plus-plus \
  --version <已确认Release版本号> \
  --upstream-tag <已确认标签> --upstream-sha <已确认SHA> \
  --customizations-branch codex/local-customizations --customizations-sha <已确认源SHA> \
  --output-dir <常用仓库>/dist/local-release/<本次唯一名称>
```

输出目录必须全新，拒绝覆盖旧交付。DMG 使用正常 bundle ID 与 Applications 链接，不带测试 `LSEnvironment`、个人配置、密钥或日志。脚本在本次专用 `.noindex` 临时目录组装，验证镜像、只读挂载、签名与包内程序哈希后卸载，成功或异常均清理本次暂存文件。卸载失败时报告挂载点，禁止强退进程或卸载其他卷。

成功或失败均执行 `python3 -B "$BUDGET" --summary "$LOG"`。保留各次重试，报告 `cacheBefore`、`cacheAfter`、`minFreeSampled` 和所有串行阶段累计的 `deviceWriteBytes`（字节除以 10⁹ 为 GB）。超过 5 GB 写入时按阶段查原因。计数包括目标盘同期后台写入和交换，未覆盖阶段间隔、其他盘或 SSD 内部写放大。缺测时总量为 `null`，只报已测小计和覆盖阶段数，注明未包裹或中断的步骤。日志仅保留阶段名和计量信息，归档前脱敏本地路径。维护计量脚本时运行 `python3 -B <skill-dir>/scripts/test_build_budget.py`。

打包前核对所选版本的 Tauri 配置和打包脚本。若新增 sidecar、Resources、URL scheme、隐私声明或最低系统版本要求，先适配打包脚本。交付目录只保留 DMG、`manifest.json`、`SHA256SUMS` 和脱敏 `build-logs/`。核对清单中 `newIndexedApps`，`null` 表示 Spotlight 无法核对，若出现新增路径则查明来源，禁止自行删除。检查集成工作树、依赖链接和缓存占用，按需给出可恢复的清理建议。

最终回复优先给 **可点击的绝对 DMG 文件链接及体积**，按用户要求控制篇幅。默认简述版本、分支提交、定制与验证范围、尚未安装、本地签名未公证和未测事项。完整记录留在清单和日志中。官方更新可能覆盖定制。

不能只给 `.app`、目录或“构建成功”，不能声称根治全部卡顿或 Python 内存异常。
