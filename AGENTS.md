# AGENTS.md — olympus 工作区指南

## 项目定位

olympus 是一个 AI 智能体（agent）自研项目，定位：**客户端智能体**——跑在用户自己的机器上，动本地文件、本地 shell、本地凭据；产品形态：**本地进程 + 浏览器 Web UI**（内核/UI 分离，桌面壳与 TUI 是后续可选升级路径，不动内核）。
语言选型已定：**Go 内核（单二进制，go:embed 内嵌前端构建产物）+ TypeScript 前端**（决策记录与对比表见 `notes/01-language.html` §11）。

- `notes/` — 手写静态 HTML 学习笔记站点《Agent 内核拆解》，当前仓库的全部实质内容（无构建步骤）
- `backend/`、`frontend/`、`protocol/` — 尚未创建。目标结构（protocol/ 单一 schema 源 → 双端 codegen；backend 的 internal/agent、internal/tool、internal/model 等）记录在 `notes/02-agent-loop.html` §10 与 `notes/03-model.html` §10，动手搭骨架前先读这两节

## 学习笔记站点（notes/）

手写 HTML 加一个 Python 外壳构建脚本，无 package.json / go.mod。页面不再依赖外部资源（字体用系统字体）。

从第 4 章起，章节结构（大章 + 小章）、图解规则、olympus 决策写法和协作流程见 `notes/WRITING.md`，写新章节前必读。

### 页面联动义务（改章节时必须全做）

1. `index.html` 首页：章节目录（`li.toc-dir-item`）新增章节行，NEW 只挂最新一章（`is-new`，旧章摘掉）；更新 `toc-more` 占位文本；按问题导航（`li.qa-item`）补入本章的问题。首页的数据格式见 `notes/WRITING.md` 第 2.3 节
1a. 大章总览页的"各家的出发点"表与五家速览（`notes/projects.html`）一致；新术语登记到术语表（`notes/glossary.html`）
2. 上一章的结尾预告段 + 底部翻页器（pager 的 next 链接从 disabled 换成真实链接）
3. 字数回填：章节头 `<span id="ch-meta-words">` 与首页 `chN-words`，口径为 CJK 字符数 + 拉丁词数，阅读分钟 = 字数 ÷ 500：

```bash
python3 -c "
import re, html
raw = open('notes/03-model.html', encoding='utf-8').read()
body = re.sub(r'<(style|script|head).*?</\1>', '', raw, flags=re.S)
text = html.unescape(re.sub(r'<[^>]+>', ' ', body))
cjk = len(re.findall(r'[\u4e00-\u9fff\u3000-\u303f\uff00-\uffef]', text))
latin = len(re.findall(r'[A-Za-z0-9]+(?:[_.\-/A-Za-z0-9]*[A-Za-z0-9])?', text))
print(cjk + latin, round((cjk + latin) / 500))"
```

### 样式与外壳（新版，全站统一）

- 所有页面共用 `notes/assets/site.css`（设计变量、版式、组件）和 `notes/assets/site.js`（主题、目录、搜索、阅读进度、键盘翻页）。**不要再在页面里内联 `<style>`**，也不要复制旧版的整块样式。
- 外壳由 `notes/_build/build.py` 生成：顶栏、左栏全书目录（可折叠）、右栏本页目录、正文 `<article class="prose">`、翻页器、页脚。改页面后运行 `python3 notes/_build/build.py site`，会重写所有页面并更新 `notes/assets/search-index.json`。
- 写新章节时只写正文内容，放进 `notes/_build/` 之外的片段或直接写页面都行；页面外壳以构建脚本为准，不要手改外壳部分。
- 设计：亮色默认，主色浅粉（`--accent` 等变量），中文用系统黑体；暗色通过 `data-theme="dark"` 切换，主题记在 localStorage 键 `agent-notes-theme`。
- 图用内联 SVG，颜色只用设计变量（`var(--ink)`、`var(--accent)` 等），这样明暗主题都能看清。
- 数据快照日期写进页脚与章节 meta（格式 `2026-12-15`）。

## 环境坑（本机）

- 预览站点：`cd notes && python3 -m http.server 8742 --bind 127.0.0.1`（浏览器自动化不能直接开 `file://`）
- 本机走公司代理（`http_proxy=proxyhk.zte.com.cn:80`），curl 本地端口必须加 `--noproxy '*'`
- 页面开了 `html{scroll-behavior:smooth}`，自动化滚动/截图要用 `window.scrollTo({top: el.offsetTop, behavior:"instant"})` 并等 400ms，否则截到过渡帧

## 源码分析素材（在工作区外）

笔记分析的五个智能体克隆在 `/media/vdc/10350207/workspace/python/my-clow/`：
`codex`、`hermes-agent`、`pi`、`ZCode`、`opencode`。
笔记中的 file:line 引用均实测自这些克隆；写新章节引用前必须抽查验证行号，仓库会演进。

## 已定架构决策（写 olympus 代码前先读）

- **产品形态**：客户端智能体，本地单进程（Go，`go:embed` 内嵌 TS 前端构建产物）+ 浏览器 Web UI；不做云端多租户，"backend" 即本地服务进程（2026-12-18 定）
- **agent loop**：pi 的纯函数循环形态 + codex 的信箱结构 + ZCode 的并行工具调度 + opencode 的审批挂起；事件统一为 text/thinking/toolcall/usage/error，错误编码进流不抛异常（`notes/02-agent-loop.html` §09–10）
- **模型层**：OpenAI Chat 形状当内部通用语 + pi 式 compat 声明式开关 + ZCode 式 JSON 目录（go:embed 内置 + 远端热更接口）+ opencode 式语义错误分类（429≠quota、ContextOverflow→触发压缩重试）（`notes/03-model.html` §09–10）
- **审批**：规则引擎 + 挂起恢复（opencode 骨架 + ZCode 两条铁律 + codex 会话内缓存）；规则表存本地用户级配置 `~/.olympus/`，跨设备同步暂缓（`notes/04-5-approval.html`）
- **沙箱**：第一版不做沙箱，审批与权限规则顶替；执行配置留 enabled/profile/dangerouslyDisableSandbox 接口位；OS 级沙箱（seccomp/Seatbelt）暂缓，触发条件是跑第三方代码或无人值守；容器隔离不采用（`notes/04-6-sandbox.html`）
- **两条铁律**：SDK/传输层重试一律归零，重试权归 loop 层（尊重 Retry-After）；厂商差异用数据（JSON 目录/开关）吸收，不写 if provider == "x"

## Git 约定

- remote：`github.com/xiaotuantuan5/olympus`（main 分支，仅 Initial commit）
- 只在用户明确要求时 commit/push；`notes/` 目前 untracked，除非用户要求，不要主动 add
