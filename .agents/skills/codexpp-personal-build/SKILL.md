---
name: codexpp-personal-build
description: 当用户要求触发 Codex++ 个人 fork 的 macOS 构建、查询构建进度或获取个人 DMG 时使用。只操作个人仓库的 Personal macOS build，不触达官方 Release。
---

# Codex++ 个人 macOS 构建

个人仓库固定为 `zhangwenjun11/codexpp-personal`，默认分支和构建分支固定为 `codex/local-customizations`。唯一允许触发的 workflow 是 `Personal macOS build`，它只为 Apple Silicon 生成 ad-hoc 签名的 arm64 DMG Artifact，不读取 Apple Secrets，不创建 Release，也不更新 `latest.json`。

## 操作

在仓库根目录执行：

```bash
node .agents/skills/codexpp-personal-build/scripts/personal_build.mjs check
node .agents/skills/codexpp-personal-build/scripts/personal_build.mjs trigger --version 2.9.12-personal.1
node .agents/skills/codexpp-personal-build/scripts/personal_build.mjs trigger --wait
node .agents/skills/codexpp-personal-build/scripts/personal_build.mjs status [RUN_ID]
```

- `check` 只读验证本地工作树、远端 SHA、远端地址和 workflow 状态。
- 用户明确要求构建后才执行 `trigger`。版本号可省略，省略时使用项目版本加 Actions 构建号。
- `--wait` 会等待到成功、失败或超时，并输出本次运行链接。
- 结果在 Actions 运行页面的 `codexpp-personal-macos-arm64-dmg` Artifact 中，保留 14 天。

脚本从 `GH_TOKEN`、`GITHUB_TOKEN` 或 macOS Git 钥匙串读取 GitHub 凭据，仅在子进程内使用。失败时不要打印 token、credential 配置或认证头。

## 边界

- 禁止触发 `Release assets`、推送 `v*` 标签或创建公开 Release。
- 禁止向 `upstream` 推送。`origin` 必须是 `https://github.com/zhangwenjun11/codexpp-personal.git`。
- 构建成功不等于 Apple 公证。首次下载安装可能出现 Gatekeeper 提示。
- Artifact 过期后只能重新触发构建，不能把历史 Actions 链接当作永久下载地址。
