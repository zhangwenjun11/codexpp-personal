#!/usr/bin/env node
import { spawnSync } from "node:child_process";

const OWNER = "zhangwenjun11";
const REPO = "codexpp-personal";
const BRANCH = "codex/local-customizations";
const ORIGIN = `https://github.com/${OWNER}/${REPO}.git`;
const WORKFLOW = "personal-build.yml";
const RUN_PAGE = `https://github.com/${OWNER}/${REPO}/actions/workflows/${WORKFLOW}`;

function command(name, args, options = {}) {
  const result = spawnSync(name, args, {
    encoding: "utf8",
    maxBuffer: 16 * 1024 * 1024,
    ...options,
  });
  if (result.error || result.status !== 0) {
    const detail = (result.stderr || result.stdout || result.error?.message || "").trim();
    throw new Error(`${name} ${args[0] ?? ""} 失败${detail ? `：${detail}` : ""}`);
  }
  return (result.stdout || "").trim();
}

function git(args, options = {}) {
  return command("git", args, options);
}

function githubToken() {
  for (const key of ["GH_TOKEN", "GITHUB_TOKEN"]) {
    if (process.env[key]?.trim()) return process.env[key].trim();
  }
  const credential = command("git", ["credential", "fill"], {
    env: { ...process.env, GIT_TERMINAL_PROMPT: "0" },
    input: "protocol=https\nhost=github.com\n\n",
  });
  const password = credential.match(/^password=(.+)$/m)?.[1]?.trim();
  if (!password) throw new Error("没有找到可用的 GitHub 凭据，请先登录 github.com");
  return password;
}

function proxyUrl() {
  for (const key of ["HTTPS_PROXY", "https_proxy", "HTTP_PROXY", "http_proxy"]) {
    if (process.env[key]) return process.env[key];
  }
  if (process.platform !== "darwin") return null;
  const result = spawnSync("scutil", ["--proxy"], { encoding: "utf8" });
  if (result.status !== 0) return null;
  const enabled = /HTTPSEnable\s*:\s*1/.test(result.stdout);
  const host = result.stdout.match(/HTTPSProxy\s*:\s*(\S+)/)?.[1];
  const port = result.stdout.match(/HTTPSPort\s*:\s*(\d+)/)?.[1];
  return enabled && host && port ? `http://${host}:${port}` : null;
}

const proxy = proxyUrl();
let cachedToken;

function curlConfig(method, apiPath) {
  const lines = [
    "silent",
    "show-error",
    "location",
    "fail-with-body",
    'max-time = "60"',
    `header = "Accept: application/vnd.github+json"`,
    `header = "Authorization: Bearer ${cachedToken ||= githubToken()}"`,
    `header = "X-GitHub-Api-Version: 2022-11-28"`,
    `url = "https://api.github.com${apiPath}"`,
  ];
  if (method !== "GET") lines.push(`request = "${method}"`);
  if (proxy) lines.push(`proxy = "${proxy}"`);
  return `${lines.join("\n")}\n`;
}

function curl(method, apiPath, body) {
  const args = ["--config", "-"];
  if (body !== undefined) {
    args.push("--header", "Content-Type: application/json", "--data-binary", JSON.stringify(body));
  }
  return command("curl", args, { input: curlConfig(method, apiPath) });
}

function api(method, apiPath, body) {
  const text = curl(method, apiPath, body);
  return text ? JSON.parse(text) : null;
}

function sleep(seconds) {
  Atomics.wait(new Int32Array(new SharedArrayBuffer(4)), 0, 0, seconds * 1000);
}

function runSummary(run) {
  return {
    id: run.id,
    status: run.status,
    conclusion: run.conclusion,
    headSha: run.head_sha,
    createdAt: run.created_at,
    url: run.html_url,
  };
}

function print(value) {
  console.log(JSON.stringify(value, null, 2));
}

function checkTarget() {
  const top = git(["rev-parse", "--show-toplevel"]);
  const branch = git(["rev-parse", "--abbrev-ref", "HEAD"]);
  if (branch !== BRANCH) throw new Error(`当前分支是 ${branch}，需要 ${BRANCH}`);
  const dirty = git(["status", "--porcelain", "--untracked-files=no"]);
  if (dirty) throw new Error(`有未提交的改动，先提交并推送：\n${dirty}`);
  const origin = git(["remote", "get-url", "origin"]);
  if (origin !== ORIGIN) throw new Error(`origin 地址不正确：${origin}`);
  const upstreamPush = git(["remote", "get-url", "--push", "upstream"]);
  if (upstreamPush !== "DISABLED") throw new Error("upstream 推送地址未锁定为 DISABLED");
  const head = git(["rev-parse", "HEAD"]);
  const remote = api("GET", `/repos/${OWNER}/${REPO}/branches/${encodeURIComponent(BRANCH)}`);
  const remoteSha = remote.commit.sha;
  if (head !== remoteSha) throw new Error(`本地 HEAD ${head} 尚未推送到 origin，远端为 ${remoteSha}`);
  const workflow = api("GET", `/repos/${OWNER}/${REPO}/actions/workflows/${WORKFLOW}`);
  if (workflow.state !== "active") throw new Error(`workflow 状态不是 active：${workflow.state}`);
  return { top, branch, head, remoteSha, workflow: workflow.name, runPage: RUN_PAGE };
}

function latestMatchingRun(head, createdAt) {
  const runs = api(
    "GET",
    `/repos/${OWNER}/${REPO}/actions/workflows/${WORKFLOW}/runs?branch=${encodeURIComponent(BRANCH)}&event=workflow_dispatch&per_page=30`,
  );
  return runs.workflow_runs.find(
    (run) => run.head_sha === head && new Date(run.created_at).getTime() >= createdAt - 10_000,
  );
}

function trigger(version, wait) {
  const target = checkTarget();
  const started = Date.now();
  api("POST", `/repos/${OWNER}/${REPO}/actions/workflows/${WORKFLOW}/dispatches`, {
    ref: BRANCH,
    inputs: { version: version || "" },
  });
  let run;
  for (let attempt = 0; attempt < 15 && !run; attempt += 1) {
    sleep(2);
    run = latestMatchingRun(target.head, started);
  }
  if (!run) throw new Error(`构建已提交，但暂未找到运行记录：${RUN_PAGE}`);
  const result = runSummary(run);
  result.version = version || null;
  if (!wait) {
    print(result);
    return;
  }
  waitForRun(run.id);
}

function waitForRun(runId) {
  const deadline = Date.now() + 90 * 60 * 1000;
  let previous = "";
  while (Date.now() < deadline) {
    const run = api("GET", `/repos/${OWNER}/${REPO}/actions/runs/${runId}`);
    const state = run.status === "completed" ? `${run.status}/${run.conclusion}` : run.status;
    if (state !== previous) {
      console.error(`运行 ${runId}: ${state}`);
      previous = state;
    }
    if (run.status === "completed") {
      print(runSummary(run));
      if (run.conclusion !== "success") process.exitCode = 1;
      return;
    }
    sleep(15);
  }
  throw new Error(`等待超时，仍在运行：${RUN_PAGE}/runs/${runId}`);
}

function status(runId) {
  let id = runId;
  if (!id) {
    const runs = api(
      "GET",
      `/repos/${OWNER}/${REPO}/actions/workflows/${WORKFLOW}/runs?branch=${encodeURIComponent(BRANCH)}&event=workflow_dispatch&per_page=1`,
    );
    id = runs.workflow_runs[0]?.id;
  }
  if (!id) throw new Error("没有找到个人构建运行记录");
  const run = api("GET", `/repos/${OWNER}/${REPO}/actions/runs/${id}`);
  print(runSummary(run));
}

function usage() {
  console.log(`用法：
  node personal_build.mjs check
  node personal_build.mjs trigger [--version VERSION] [--wait]
  node personal_build.mjs status [RUN_ID]`);
}

const args = process.argv.slice(2);
const task = args.shift() || "check";
if (task === "help" || task === "--help" || task === "-h") {
  usage();
} else if (task === "check") {
  print(checkTarget());
} else if (task === "trigger") {
  let version = "";
  let wait = false;
  for (let index = 0; index < args.length; index += 1) {
    if (args[index] === "--version") {
      version = args[index + 1] || "";
      index += 1;
    } else if (args[index] === "--wait") {
      wait = true;
    } else {
      throw new Error(`未知参数：${args[index]}`);
    }
  }
  trigger(version, wait);
} else if (task === "status") {
  status(args[0]);
} else {
  usage();
  process.exitCode = 2;
}
