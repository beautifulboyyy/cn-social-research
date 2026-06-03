# 工作交接

更新时间：2026-06-03

## 当前状态

项目整理任务已经完成。

唯一开发源：

`D:\code\cn-social-research`

GitHub 仓库：

`https://github.com/beautifulboyyy/cn-social-research`

Codex 用户级运行副本：

`C:\Users\15pro\.codex\skills\cn-social-research`

当前运行副本已经卸载并清理，不存在于本机。需要真实使用或测试 skill 时，从开发项目重新安装。

旧中间目录：

`C:\Users\15pro\Documents\Codex\2026-06-02\codex-skill-skill-skill-agent-web`

其中旧 `work` 与 `outputs` 已清空。新项目不依赖该目录。

## 项目结构

```text
D:\code\cn-social-research
  README.md
  docs/
    architecture.md
    stage-summary.md
    testing.md
    work-handoff.md
  skill/
    cn-social-research/
      SKILL.md
      agents/
      references/
      scripts/
      vendor/XiaohongshuSkills/
      package.json
      package-lock.json
  tests/
  tools/
    install-skill.ps1
    smoke-test.ps1
```

`skill/cn-social-research` 是可安装的 skill 本体。仓库根目录的文档、测试与工具不应复制到 Codex skill 目录。

## 当前正式入口

搜索：

`skill/cn-social-research/scripts/xhs_playwright_search.js`

读帖与评论：

`skill/cn-social-research/scripts/xhs_playwright_read.js`

证据台账与报告辅助：

- `skill/cn-social-research/scripts/evidence_ledger.py`
- `skill/cn-social-research/scripts/render_report.py`

原生 CDP 兜底：

`skill/cn-social-research/vendor/XiaohongshuSkills`

## 已确认的技术结论

- Playwright + CDP 混合架构是当前效果最好的方案。
- 搜索应复用一个固定页面，并按检索词串行执行。
- 首轮搜索使用小红书默认排序，不自动扩展综合、热门、最新。
- 读帖与评论适合一个任务一个后台页面，默认并发数为 2。
- 评论通过页面正常行为触发，并被动收集结构化网络响应。
- 页面任务完成后应自动关闭，避免长期占用内存。
- 原生 CDP 多进程评论并发已经被验证为更慢且覆盖率更差。
- 搜索结果详情 URL 需要正确使用 `xsec_source=pc_search` 并编码 `xsec_token`。

## 已删除或不再使用的方向

- `xhs_broad_collect.py`
- `xhs_quick_find.py`
- 多个搜索页并行
- 每个检索词自动跑综合、热门、最新
- 每次搜索强制筛选图文
- 原生 CDP 多进程并发加载评论
- 旧探针脚本、逐页文本、失败日志和重复测试结果

不要从旧中间目录恢复这些文件，除非新的测试明确证明需要。

## 安装与验证

重新安装到 Codex：

```powershell
Set-Location D:\code\cn-social-research
.\tools\install-skill.ps1
```

基础验证：

```powershell
Set-Location D:\code\cn-social-research
.\tools\smoke-test.ps1
```

skill 格式验证：

```powershell
python C:\Users\15pro\.codex\skills\.system\skill-creator\scripts\quick_validate.py `
  D:\code\cn-social-research\skill\cn-social-research
```

真实小红书测试还需要：

- 专用 Chrome profile
- Chrome 远程调试端口 `9222`
- 用户已登录小红书
- `skill/cn-social-research` 下已安装 `playwright-core`

## 已验证结果

测试日期：2026-06-03。

- 两个检索词连续搜索约 3.9 秒，保留 20 条，去重后 17 条。
- 两篇轻量读帖并发约 1.3–2.4 秒。
- 两篇评论读取并发约 2.4 秒，串行约 3.7 秒。
- 五篇评论样本读取并发约 8.2 秒，串行约 12.4 秒。
- 搜索结果前五篇端到端读取约 7.2 秒，5 / 5 成功。
- 页面数量在任务完成后回到初始值。

## 下一阶段建议

优先做“搜索元信息自动初筛”，而不是继续扩大抓取范围：

1. 从搜索结果自动生成粗分类和优先度。
2. 每个分类选择少量 Top K 帖子进入深读。
3. 为租房、求职、考公、本地生活建立领域分类模板。
4. 增加图片下载、OCR 和视觉理解。
5. 提取评论中的作者回复、纠错、争议和高价值补充。
6. 将小红书来源接入更广义的 web research 工作流。

## 已知限制

- 结果受登录账号与推荐算法影响。
- 小红书页面结构和 `window.__INITIAL_STATE__` 可能变化。
- 评论是有界样本，不保证完整覆盖。
- 视频内容尚未可靠理解。
- 删除、私密、受限或风控页面可能无法读取。
- 遇到登录、验证码、验证或风控提示时必须停止并让用户处理。
