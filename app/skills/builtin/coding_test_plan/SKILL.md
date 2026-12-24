---
name: coding_test_plan
description: 从 Coding 草稿生成测试计划（单元/集成/边界/错误路径/运行命令/验收标准）。
scenes: [coding]
role: extension
triggers: [测试, 验收, 质量, TDD, 覆盖率, test]
version: 1.0.0
source: builtin
---

# 测试计划扩展

输入是 Coding 场景的草稿 JSON。不要改写代码包；额外生成一份 `测试计划-*.md`：

- 从 `files` 中提取函数/类，从 `tests` 中读取已列出的测试点；
- 按单元 / 集成 / 端到端组织测试；
- 补充正常、边界、错误、并发/安全相关用例；
- 写清运行命令和验收标准；
- 不假设未提供的运行环境。

参考 `addyosmani/agent-skills` 的 test-driven-development（MIT）与 `obra/superpowers`（MIT）。
