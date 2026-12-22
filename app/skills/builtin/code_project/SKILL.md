---
name: code_project
description: 当需要输出代码实现、接口服务、脚本、项目脚手架或测试文件时使用本技能。输入 Coding 初稿 JSON（files/plan/tests），把文件安全写入工作区并打包为可下载的 zip。
scenes: [coding]
version: 1.0.0
input: coding draft JSON
output: outputs/<项目名>_code.zip
---

## 使用步骤

1. 读取 `files` 数组，逐项校验相对路径，拒绝绝对路径与 `..`。
2. 把文件写入工作区的 `work/code/<项目名>/`，同时生成 `README.md`（若初稿未提供）。
3. 把整个项目目录打包为 `outputs/<项目名>_code.zip`。
4. 返回 zip 产物与文件清单预览。

## 约束

- 不执行用户代码；只做静态落盘与打包。
- 跳过空文件与超出大小限制的文件；路径必须位于项目目录内。
