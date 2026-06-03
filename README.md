# cn-social-research

面向中文互联网问题的小红书只读检索 skill。用户给出一句话话题后，它会复用已登录的小红书 Chrome，后台搜索、去重、读取少量重点帖子和评论，并输出方便用户继续打开查看的来源索引。

当前默认实现是 Playwright + CDP 混合架构：

- Playwright 负责任务编排、后台页面、等待、并发和清理。
- CDP 与页面状态负责读取小红书页面中的结构化数据。
- `vendor/XiaohongshuSkills` 保留为 Chrome 启动、登录态支持和原生 CDP 兜底。

## 目录

```text
cn-social-research/
  skill/cn-social-research/   可安装到 Codex 的 skill
  docs/                       架构、测试和阶段总结
  tools/                      安装与验证工具
  tests/                      后续测试入口
  work/                       本地运行中间结果，不提交
  outputs/                    本地报告，不提交
```

## 开发

所有后续开发都在本仓库进行，不再直接修改 `C:\Users\15pro\.codex\skills\cn-social-research`。

安装或更新 Codex 运行副本：

```powershell
.\tools\install-skill.ps1
```

运行基础检查：

```powershell
.\tools\smoke-test.ps1
```

需要真实小红书测试时，先启动并登录专用 Chrome，再按照 `skill\cn-social-research\SKILL.md` 中的命令运行。

## 文档

- [阶段总结](docs/stage-summary.md)
- [架构说明](docs/architecture.md)
- [测试说明](docs/testing.md)
- [工作交接](docs/work-handoff.md)

## 安全边界

本项目只用于用户本人登录态下的只读资料检索。不执行点赞、收藏、评论、关注、发布，也不绕过登录、验证码、风控或其他访问限制。
