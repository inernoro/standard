# 附录 H 每一条的依据

<!-- 由 tools/render_standard.py 从 standard/sources.json 生成，不要手工改 -->

共 123 条：89 条有公开来源，34 条是自定的。自定的写明为什么这样定、有什么局限。数字门槛（百分比、抽几个、几天内）大多是自定的，公开来源给的是做法，不是数字。

收录前核对过网址能打开、条款编号或章节名存在，核对日期 2026-12-02。来源更新后，以本标准写的版本为准，升级时再核对。

## 来源、版本和适用范围

| 来源 | 版本 | 适用范围 |
|---|---|---|
| [OpenSSF Scorecard](https://github.com/ossf/scorecard/blob/v5.7.0/docs/checks.md) | v5.7.0 | 托管在代码平台上的软件仓库 |
| [OWASP ASVS（应用安全验证标准）](https://github.com/OWASP/ASVS/tree/v5.0.0_release/5.0/en) | 5.0.0 | 网页应用和接口服务 |
| [DORA 能力目录](https://dora.dev/capabilities/) | 网页版（2026-12-02 核对） | 软件交付团队的做法，来自多年调查研究 |
| [Google《站点可靠性工程》](https://sre.google/sre-book/table-of-contents/) | 网页版（2026-12-02 核对） | 长期在线运行的服务 |
| [十二要素应用](https://12factor.net/) | 网页版（2026-12-02 核对） | 以服务方式交付的应用 |
| [W3C WCAG 2.2](https://www.w3.org/TR/WCAG22/) | 2.2 | 给人用的网页 |
| [Google Web Vitals](https://web.dev/articles/vitals) | 网页版（2026-12-02 核对） | 给人用的网页 |
| [GitHub 受保护分支说明](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches) | 网页版（2026-12-02 核对） | 使用 GitHub 的仓库；其他平台按同等功能判 |
| [Google 工程实践：小改动](https://google.github.io/eng-practices/review/developer/small-cls.html) | 网页版（2026-12-02 核对） | 需要代码评审的团队 |
| [Martin Fowler：消除测试的不确定性](https://martinfowler.com/articles/nonDeterminism.html) | 网页版（2026-12-02 核对） | 有自动测试的项目 |
| [Martin Fowler：功能开关](https://martinfowler.com/articles/feature-toggles.html) | 网页版（2026-12-02 核对） | 持续发布的应用 |
| [Martin Fowler：演进式数据库设计](https://martinfowler.com/articles/evodb.html) | 网页版（2026-12-02 核对） | 使用关系型数据库的应用 |
| [架构决策记录（ADR）](https://adr.github.io/) | 网页版（2026-12-02 核对） | 有长期维护需要的项目 |
| [AGENTS.md](https://agents.md/) | 网页版（2026-12-02 核对） | 使用 AI 编码工具的仓库 |
| [OpenTelemetry 上下文传播](https://opentelemetry.io/docs/concepts/context-propagation/) | 网页版（2026-12-02 核对） | 有多个服务互相调用的系统 |
| [OpenAPI 规范](https://spec.openapis.org/oas/latest.html) | 最新版（2026-12-02 核对） | HTTP 接口 |
| [AWS 建设者文库：超时、重试和退避](https://aws.amazon.com/builders-library/timeouts-retries-and-backoff-with-jitter/) | 网页版（2026-12-02 核对） | 有远程调用的系统 |
| [AWS 建设者文库：用幂等接口让重试变安全](https://aws.amazon.com/builders-library/making-retries-safe-with-idempotent-APIs/) | 网页版（2026-12-02 核对） | 会被重试的写接口 |

## 1 改代码有人把关吗

| 编号 | 问题 | 依据 | 适用范围 | 自定的部分和局限 |
|---|---|---|---|---|
| 1-01 | 代码合进主线前，必须有另一个人点头吗？ | [OpenSSF Scorecard](https://github.com/ossf/scorecard/blob/v5.7.0/docs/checks.md) Branch-Protection、Code-Review；[GitHub 受保护分支说明](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches) 合并前要求评审 | 所有项目 | 至少 1 人是最低要求；人少的团队可能互相走过场，所以另有 1-09 看实际记录 |
| 1-02 | 合并前，自动检查必须通过吗？ | [OpenSSF Scorecard](https://github.com/ossf/scorecard/blob/v5.7.0/docs/checks.md) Branch-Protection、CI-Tests；[GitHub 受保护分支说明](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches) 合并前要求状态检查 | 所有项目 | 要求检查里必须有构建和测试，是自定的 |
| 1-03 | 检查被跳过时，还能合并吗？ | 自定 | 所有项目 | 自定。来自真实教训：作业被跳过时，平台可能按通过处理。局限：只看配置，不证明历史上没发生过 |
| 1-04 | 能绕过评审直接往主线推代码吗？ | [OpenSSF Scorecard](https://github.com/ossf/scorecard/blob/v5.7.0/docs/checks.md) Branch-Protection；[GitHub 受保护分支说明](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches) 限制推送和绕过 | 所有项目 | 只允许发布机器人绕过，是自定的；管理员的放行名单可能需要管理员权限才看得到 |
| 1-05 | 迁移、权限、资金这些高风险目录，有指定的人必须看吗？ | [OpenSSF Scorecard](https://github.com/ossf/scorecard/blob/v5.7.0/docs/checks.md) Branch-Protection；[GitHub 受保护分支说明](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches) 要求代码所有者评审 | 所有项目 | 选迁移、鉴权、资金三类目录，是自定的：它们出错损失最大。别的高风险目录由项目自己加 |
| 1-06 | 新建 PR 时有统一的说明模板吗？ | 自定 | 所有项目 | 自定。模板只能提醒，不能保证写得认真，所以权重最低 |
| 1-07 | 每个 PR 能对上需求或工单吗？ | 自定 | 所有项目 | 自定。追溯到需求没有统一的公开门槛；80% 给紧急小改动留了余地 |
| 1-08 | PR 改动小到能看得过来吗？ | [Google 工程实践：小改动](https://google.github.io/eng-practices/review/developer/small-cls.html) 100 行通常合适，1000 行通常太大；[DORA 能力目录](https://dora.dev/capabilities/) 小批量工作 | 所有项目 | 400 行和 80% 是在两端之间取的，自定。行数少不等于改动简单 |
| 1-09 | 实际合并时真的有人审过吗？ | [OpenSSF Scorecard](https://github.com/ossf/scorecard/blob/v5.7.0/docs/checks.md) Code-Review；[DORA 能力目录](https://dora.dev/capabilities/) 精简变更审批 | 所有项目 | 90% 是自定的，给机器人提交和紧急修复留了余地 |
| 1-10 | 开发分支修好的问题，会不会漏发到正式版？ | 自定 | 开发和发布分开的项目 | 自定，只适用于开发和发布分开的项目。来自真实教训：修好的问题没有合到正式版 |

## 2 测试能拦住问题吗

| 编号 | 问题 | 依据 | 适用范围 | 自定的部分和局限 |
|---|---|---|---|---|
| 2-01 | 每个后端模块、每个前端应用都有自动测试吗？ | [DORA 能力目录](https://dora.dev/capabilities/) 测试自动化；[OpenSSF Scorecard](https://github.com/ossf/scorecard/blob/v5.7.0/docs/checks.md) CI-Tests | 所有项目 | 只要求有测试，不看够不够；够不够由 2-08、2-10、2-14 看 |
| 2-02 | 每个 PR 都会跑全量测试吗？ | [DORA 能力目录](https://dora.dev/capabilities/) 测试自动化、持续集成；[OpenSSF Scorecard](https://github.com/ossf/scorecard/blob/v5.7.0/docs/checks.md) CI-Tests | 所有项目 | 全部 PR 都要有记录，是自定的：漏一次就可能把问题带进去 |
| 2-03 | 现在的测试是全绿的吗？ | [DORA 能力目录](https://dora.dev/capabilities/) 持续集成 | 所有项目 | 允许登记存量失败、只减不增，是自定的：老项目不可能一次修完 |
| 2-04 | 测试用的数据库和生产一样吗？ | [十二要素应用](https://12factor.net/) 第十条，开发和生产环境等价；[DORA 能力目录](https://dora.dev/capabilities/) 测试数据管理 | 所有项目 | — |
| 2-05 | 时好时坏的测试有人管吗？ | [Martin Fowler：消除测试的不确定性](https://martinfowler.com/articles/nonDeterminism.html) 隔离不稳定的测试 | 所有项目 | 不允许自动重试，是自定的：重试会把真问题盖住 |
| 2-06 | 测试是在检查程序行为，还是在检查源码文字？ | 自定 | 所有项目 | 自定。10% 参考了实际项目的分布。局限：少数场景确实要检查源码文字 |
| 2-07 | 有没有不检查任何结果的“空测试”？ | 自定 | 所有项目 | 自定。2% 给“只确认不报错”的测试留了余地。局限：有断言不等于断言有意义 |
| 2-08 | 产品要求的“必须”都有测试对应吗？ | 自定 | 所有项目 | 自定。80% 没有公开依据；目的是让“必须”有人验 |
| 2-09 | 权限相关的测试每次都跑吗？ | [OWASP ASVS（应用安全验证标准）](https://github.com/OWASP/ASVS/tree/v5.0.0_release/5.0/en) 8.2.1、8.2.2 | 所有项目 | 每个 PR 都跑，是自定的 |
| 2-10 | 核心用户旅程有端到端测试吗？ | [DORA 能力目录](https://dora.dev/capabilities/) 测试自动化；[Google《站点可靠性工程》](https://sre.google/sre-book/table-of-contents/) 第 17 章 可靠性测试 | 所有项目 | 每天至少一次，是自定的 |
| 2-11 | 页面改坏了能被自动发现吗？ | 自定 | 有前端的项目 | 自定。5 个页面是起步数量。局限：截图对比发现不了逻辑错误 |
| 2-12 | 截图对比在 CI 上能稳定复现吗？ | 自定 | 有前端的项目 | 自定。不同系统的字体会造成截图差异 |
| 2-13 | 测试覆盖率有人看吗？ | [DORA 能力目录](https://dora.dev/capabilities/) 测试自动化 | 所有项目 | 只要求有报告，不设覆盖率目标：覆盖率高不等于测得好 |
| 2-14 | 覆盖率会不会越来越低？ | 自定 | 所有项目 | 自定。只升不降比固定数字更适合不同阶段的项目 |

## 3 上线和回滚安全吗

| 编号 | 问题 | 依据 | 适用范围 | 自定的部分和局限 |
|---|---|---|---|---|
| 3-01 | 发版时测试有没有真的跑？ | [十二要素应用](https://12factor.net/) 第五条，严格分开构建、发布、运行；[DORA 能力目录](https://dora.dev/capabilities/) 部署自动化 | 所有项目 | 不允许带跳过测试的参数，是自定的。局限：脚本只能看到仓库里的发布流程 |
| 3-02 | 每个上线的版本能对上具体代码吗？ | [Google《站点可靠性工程》](https://sre.google/sre-book/table-of-contents/) 第 8 章 发布工程；[十二要素应用](https://12factor.net/) 第五条，每个发布有唯一编号 | 所有项目 | — |
| 3-03 | 有写清楚的分支和发布流程吗？ | [DORA 能力目录](https://dora.dev/capabilities/) 文档质量 | 所有项目 | — |
| 3-04 | 正式分支的代码都先经过开发分支吗？ | 自定 | 开发和发布分开的项目 | 自定，只适用于开发和发布分开的项目。90% 给热修复留了余地 |
| 3-05 | 数据库变更都有版本记录、发布后不再改吗？ | [DORA 能力目录](https://dora.dev/capabilities/) 数据库变更管理；[Martin Fowler：演进式数据库设计](https://martinfowler.com/articles/evodb.html) 每次变更都是一个迁移 | 所有项目 | 已发布的脚本不允许修改，是自定的：改了以后各环境会不一致 |
| 3-06 | 数据库迁移在和生产一样的数据库上跑过吗？ | [DORA 能力目录](https://dora.dev/capabilities/) 数据库变更管理；[十二要素应用](https://12factor.net/) 第十条，开发和生产环境等价 | 所有项目 | — |
| 3-07 | 发版出错能退回去吗？ | [Google《站点可靠性工程》](https://sre.google/sre-book/table-of-contents/) 第 8 章 发布工程、第 27 章 可靠地发布产品 | 所有项目 | 最近 3 个月内演练过，是自定的 |
| 3-08 | 测试环境和生产环境的配置分开了吗？ | [十二要素应用](https://12factor.net/) 第三条，配置存放在环境里；[OWASP ASVS（应用安全验证标准）](https://github.com/OWASP/ASVS/tree/v5.0.0_release/5.0/en) 13.4.2、15.2.3 | 所有项目 | — |
| 3-09 | 运行需要的配置都能查到吗？ | [十二要素应用](https://12factor.net/) 第三条，配置存放在环境里 | 所有项目 | 依赖库默认值不算，是自定的：升级依赖时默认值会变 |
| 3-10 | 新功能能先小范围放出、出问题能关掉吗？ | [Martin Fowler：功能开关](https://martinfowler.com/articles/feature-toggles.html) 发布开关；[Google《站点可靠性工程》](https://sre.google/sre-book/table-of-contents/) 第 27 章 可靠地发布产品 | 所有项目 | 最近 3 个月用过一次，是自定的 |

## 4 出了问题能及时发现吗

| 编号 | 问题 | 依据 | 适用范围 | 自定的部分和局限 |
|---|---|---|---|---|
| 4-01 | 日志能按一次请求追查吗？ | [OWASP ASVS（应用安全验证标准）](https://github.com/OWASP/ASVS/tree/v5.0.0_release/5.0/en) 16.2.1、16.2.4；[十二要素应用](https://12factor.net/) 第十一条，日志 | 所有项目 | 必须带请求编号，是自定的 |
| 4-02 | 日志里会不会打出密码、手机号这类敏感信息？ | [OWASP ASVS（应用安全验证标准）](https://github.com/OWASP/ASVS/tree/v5.0.0_release/5.0/en) 16.2.5 | 所有项目 | 抽查 5 处，是自定的。局限：没抽到的地方仍可能有 |
| 4-03 | 系统还活着吗，有地方能看吗？ | [Google《站点可靠性工程》](https://sre.google/sre-book/table-of-contents/) 第 6 章 监控分布式系统；[DORA 能力目录](https://dora.dev/capabilities/) 监控和可观测性 | 所有项目 | — |
| 4-04 | 关键指标有监控吗？ | [Google《站点可靠性工程》](https://sre.google/sre-book/table-of-contents/) 第 6 章，四个黄金信号；[DORA 能力目录](https://dora.dev/capabilities/) 监控和可观测性 | 所有项目 | 三类指标里至少有一项，是起步要求 |
| 4-05 | 出问题会有人收到告警吗？ | [Google《站点可靠性工程》](https://sre.google/sre-book/table-of-contents/) 第 10 章 实用告警、第 11 章 值班；[DORA 能力目录](https://dora.dev/capabilities/) 主动故障通知 | 所有项目 | — |
| 4-06 | 跨服务的调用能串起来查吗？ | [OpenTelemetry 上下文传播](https://opentelemetry.io/docs/concepts/context-propagation/) 在服务之间传递上下文 | 所有项目 | 只适用于有多个服务的系统；单个服务时看它的外部调用 |
| 4-07 | 程序出错时有统一处理吗？ | [OWASP ASVS（应用安全验证标准）](https://github.com/OWASP/ASVS/tree/v5.0.0_release/5.0/en) 16.5.1、16.5.4 | 所有项目 | — |
| 4-08 | 定时任务失败了有人知道吗？ | [Google《站点可靠性工程》](https://sre.google/sre-book/table-of-contents/) 第 24 章 分布式定时任务 | 所有项目 | — |

## 5 数据和账号安全吗

| 编号 | 问题 | 依据 | 适用范围 | 自定的部分和局限 |
|---|---|---|---|---|
| 5-01 | 仓库里有没有密码和密钥？ | [OWASP ASVS（应用安全验证标准）](https://github.com/OWASP/ASVS/tree/v5.0.0_release/5.0/en) 13.3.1；[十二要素应用](https://12factor.net/) 第三条，配置存放在环境里 | 所有项目 | 命中必须为 0，是自定的：一个有效密钥就够造成损失。局限：扫描会漏掉不常见格式 |
| 5-02 | 仓库里有没有混进日志、缓存快照这类运行时文件？ | [OpenSSF Scorecard](https://github.com/ossf/scorecard/blob/v5.7.0/docs/checks.md) Binary-Artifacts（相近） | 所有项目 | 自定。按扩展名清单检查，来自真实教训：缓存快照里带着登录数据。清单外的格式发现不了 |
| 5-03 | 登录和权限校验只有一套实现吗？ | 自定 | 所有项目 | 自定。复制的鉴权代码会各改各的。局限：只有一套不等于这一套正确 |
| 5-04 | 每个接口都检查了“这是不是你的数据”吗？ | [OWASP ASVS（应用安全验证标准）](https://github.com/OWASP/ASVS/tree/v5.0.0_release/5.0/en) 8.2.2、8.3.1、8.4.1 | 所有项目 | 抽 5 个接口，是自定的。局限：没抽到的不能算验过 |
| 5-05 | 价格、角色、用户编号这类关键字段由服务端决定吗？ | [OWASP ASVS（应用安全验证标准）](https://github.com/OWASP/ASVS/tree/v5.0.0_release/5.0/en) 2.2.2、8.2.3、15.3.3 | 所有项目 | 抽 3 个接口，是自定的 |
| 5-06 | 输入有统一校验吗？ | [OWASP ASVS（应用安全验证标准）](https://github.com/OWASP/ASVS/tree/v5.0.0_release/5.0/en) 2.2.1、2.2.2 | 所有项目 | 返回 4xx 而不是 5xx，按 HTTP 的含义 |
| 5-07 | SQL 有没有被拼接注入的风险？ | [OWASP ASVS（应用安全验证标准）](https://github.com/OWASP/ASVS/tree/v5.0.0_release/5.0/en) 1.2.4 | 所有项目 | — |
| 5-08 | 用到的第三方库有没有已知漏洞？ | [OWASP ASVS（应用安全验证标准）](https://github.com/OWASP/ASVS/tree/v5.0.0_release/5.0/en) 15.1.1、15.2.1；[OpenSSF Scorecard](https://github.com/ossf/scorecard/blob/v5.7.0/docs/checks.md) Vulnerabilities | 所有项目 | 高危必须处理完，是自定的 |
| 5-09 | 依赖版本锁定了吗？ | [OpenSSF Scorecard](https://github.com/ossf/scorecard/blob/v5.7.0/docs/checks.md) Pinned-Dependencies；[十二要素应用](https://12factor.net/) 第二条，显式声明依赖 | 所有项目 | — |
| 5-10 | 自动化流水线的权限是最小的吗？ | [OpenSSF Scorecard](https://github.com/ossf/scorecard/blob/v5.7.0/docs/checks.md) Token-Permissions；[OWASP ASVS（应用安全验证标准）](https://github.com/OWASP/ASVS/tree/v5.0.0_release/5.0/en) 13.2.2 | 所有项目 | — |
| 5-11 | 密码、手机号、身份证这类数据存得安全吗？ | [OWASP ASVS（应用安全验证标准）](https://github.com/OWASP/ASVS/tree/v5.0.0_release/5.0/en) 11.4.2、14.2.4、14.2.6 | 所有项目 | — |
| 5-12 | 资金、库存、发券类操作会不会被重复执行？ | [AWS 建设者文库：用幂等接口让重试变安全](https://aws.amazon.com/builders-library/making-retries-safe-with-idempotent-APIs/) 请求编号和唯一约束；[OWASP ASVS（应用安全验证标准）](https://github.com/OWASP/ASVS/tree/v5.0.0_release/5.0/en) 2.3.3 | 所有项目 | 编号必填或有唯一约束，是自定的：可选的编号等于没有 |

## 6 用户能顺利用吗

| 编号 | 问题 | 依据 | 适用范围 | 自定的部分和局限 |
|---|---|---|---|---|
| 6-01 | 产品做什么、给谁用，写清楚了吗？ | [DORA 能力目录](https://dora.dev/capabilities/) 文档质量 | 所有项目 | 至少 3 条流程，是自定的 |
| 6-02 | 验收标准是在测试前定好的吗？ | 自定 | 所有项目 | 自定。先定标准再测试，避免按结果改标准。抽最近 3 个需求 |
| 6-03 | 核心流程最近一次验收通过了吗？ | [Google《站点可靠性工程》](https://sre.google/sre-book/table-of-contents/) 第 27 章 可靠地发布产品 | 所有项目 | 覆盖项目约定的全部核心流程，是自定的 |
| 6-04 | 验收发现的严重问题都解决了吗？ | 自定 | 所有项目 | 自定。“阻断级”的含义由项目在验收前写明 |
| 6-05 | 用户操作出错时，提示能看懂吗？ | [W3C WCAG 2.2](https://www.w3.org/TR/WCAG22/) 3.3.1 错误识别、3.3.3 错误建议 | 所有项目 | 抽查 3 个接口，是自定的 |
| 6-06 | 在常用的浏览器和手机上能用吗？ | [W3C WCAG 2.2](https://www.w3.org/TR/WCAG22/) 1.4.10 重排 | 有前端的项目 | 支持哪些浏览器和设备由项目自己定，考核看有没有写明并测过 |
| 6-07 | 关键页面打开快吗？ | [Google Web Vitals](https://web.dev/articles/vitals) 最大内容绘制 2.5 秒以内 | 有前端的项目 | 目标由项目自己定，公开数值只作参考 |
| 6-08 | 用户有操作说明可看吗？ | 自定 | 所有项目 | 自定。看有没有覆盖核心流程，不评价写得好不好 |
| 6-09 | 新人能照着文档把项目跑起来吗？ | [DORA 能力目录](https://dora.dev/capabilities/) 文档质量、持续集成；[十二要素应用](https://12factor.net/) 第二条，显式声明依赖 | 所有项目 | — |
| 6-10 | 用户反馈的问题有人管、有时限吗？ | [DORA 能力目录](https://dora.dev/capabilities/) 客户反馈 | 所有项目 | 最近 10 条反馈，是自定的；处理时限由项目自己定 |

## 7 架构和性能撑得住吗

| 编号 | 问题 | 依据 | 适用范围 | 自定的部分和局限 |
|---|---|---|---|---|
| 7-01 | 要扛多大量、多快响应，有数字目标吗？ | [Google《站点可靠性工程》](https://sre.google/sre-book/table-of-contents/) 第 4 章 服务质量目标 | 所有项目 | 数字由项目自己定，考核只看有没有数字 |
| 7-02 | 系统有哪些入口、数据存在哪、依赖了谁，有一张全图吗？ | [OWASP ASVS（应用安全验证标准）](https://github.com/OWASP/ASVS/tree/v5.0.0_release/5.0/en) 13.1.1 | 所有项目 | 入口、存储和依赖放在一份清单里，是自定的 |
| 7-03 | 重大技术决定有记录吗？ | [架构决策记录（ADR）](https://adr.github.io/) 记录背景、备选和理由 | 所有项目 | 抽最近 3 条，是自定的。局限：平稳期没有重大决定时，要写明“本期没有” |
| 7-04 | 分层规则有机器检查吗？ | [DORA 能力目录](https://dora.dev/capabilities/) 代码可维护性 | 所有项目 | 必须有专门的依赖检查，是自定的：编译只能拦住一部分 |
| 7-05 | 模块之间干净吗？ | [DORA 能力目录](https://dora.dev/capabilities/) 代码可维护性、松耦合的团队 | 所有项目 | 允许存量、只减不增，是自定的 |
| 7-06 | 业务代码绕过数据层直接写 SQL 吗？ | 自定 | 所有项目 | 自定。业务代码直接写 SQL，会让换库、分库和权限过滤难以统一。例外登记即可 |
| 7-07 | 事务里会不会去调外部接口？ | 自定 | 所有项目 | 自定。事务里等外部系统，会长时间占住连接和锁。抽 5 个方法，没抽到的不能算验过 |
| 7-08 | 外部接口、数据库、缓存的调用都设了超时吗？ | [AWS 建设者文库：超时、重试和退避](https://aws.amazon.com/builders-library/timeouts-retries-and-backoff-with-jitter/) 每个远程调用都设超时；[OWASP ASVS（应用安全验证标准）](https://github.com/OWASP/ASVS/tree/v5.0.0_release/5.0/en) 13.1.3、13.2.6 | 所有项目 | — |
| 7-09 | 线程池、队列、缓存都有上限吗？ | [Google《站点可靠性工程》](https://sre.google/sre-book/table-of-contents/) 第 21 章 应对过载；[OWASP ASVS（应用安全验证标准）](https://github.com/OWASP/ASVS/tree/v5.0.0_release/5.0/en) 13.1.2 | 所有项目 | — |
| 7-10 | 高频查询有索引吗？ | 自定 | 所有项目 | 自定。“高频”由项目约定的核心流程决定。局限：有索引不等于查询计划一定用上 |
| 7-11 | 大批量写入会不会长时间锁住数据？ | 自定 | 所有项目 | 自定。1000 行来自实际项目的经验值，不同数据库差别很大 |
| 7-12 | 列表和导出有分页或上限吗？ | [OWASP ASVS（应用安全验证标准）](https://github.com/OWASP/ASVS/tree/v5.0.0_release/5.0/en) 2.4.1、15.1.3 | 所有项目 | 抽 5 个接口，是自定的 |
| 7-13 | 流水、日志这类越来越大的表有清理吗？ | [OWASP ASVS（应用安全验证标准）](https://github.com/OWASP/ASVS/tree/v5.0.0_release/5.0/en) 14.2.7 | 所有项目 | 每张按请求写入的表都要有，是自定的 |
| 7-14 | 性能目标实际测过吗？ | [Google《站点可靠性工程》](https://sre.google/sre-book/table-of-contents/) 第 17 章 可靠性测试、第 27 章 可靠地发布产品 | 所有项目 | 至少两次，是自定的：一次可能是碰巧 |

## 8 代码好改吗

| 编号 | 问题 | 依据 | 适用范围 | 自定的部分和局限 |
|---|---|---|---|---|
| 8-01 | 有统一的代码规范检查吗？ | [DORA 能力目录](https://dora.dev/capabilities/) 代码可维护性 | 所有项目 | — |
| 8-02 | 代码规范检查在 PR 上必须通过吗？ | [DORA 能力目录](https://dora.dev/capabilities/) 持续集成；[GitHub 受保护分支说明](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches) 合并前要求状态检查 | 所有项目 | — |
| 8-03 | 规范问题会不会越积越多？ | 自定 | 所有项目 | 自定。允许存量、只减不增 |
| 8-04 | 前端有类型检查吗？ | 自定 | 有前端的项目 | 自定，只适用于有前端的项目 |
| 8-05 | 超大的代码文件多不多？ | 自定 | 所有项目 | 自定。1000 行和 2% 是经验值。文件短不等于好懂，所以权重最低 |
| 8-06 | 有复杂度或重复代码检查吗？ | [DORA 能力目录](https://dora.dev/capabilities/) 代码可维护性 | 所有项目 | 只要求有检查，不规定门槛 |
| 8-07 | 前后端之间的接口有机器能读的说明吗？ | [OpenAPI 规范](https://spec.openapis.org/oas/latest.html) 机器可读的接口描述 | 所有项目 | 80% 是自定的；其他机器可读的格式也算 |
| 8-08 | 接口改坏了能被发现吗？ | [OpenAPI 规范](https://spec.openapis.org/oas/latest.html) 机器可读的接口描述 | 所有项目 | 生成客户端或契约测试二选一，是自定的 |

## 9 AI 写的代码管得住吗

| 编号 | 问题 | 依据 | 适用范围 | 自定的部分和局限 |
|---|---|---|---|---|
| 9-01 | 有给 AI 看的总规则吗？ | [AGENTS.md](https://agents.md/) 给 AI 编码工具的说明文件 | 所有项目 | — |
| 9-02 | AI 规则里的“必须／不得”有自动检查吗？ | 自定 | 所有项目 | 自定。写了但没人检查的规则，AI 会漏。取前 20 条、50% 是起步要求 |
| 9-03 | AI 碰到关键操作时会被拦住吗？ | 自定 | 所有项目 | 自定。至少一项能拦住，是起步要求 |
| 9-04 | AI 规则和代码现状一致吗？ | 自定 | 所有项目 | 自定。抽查 5 条，没抽到的仍可能过期 |
| 9-05 | AI 写的 PR 和人写的走同一套门槛吗？ | 自定 | 所有项目 | 自定。只看门槛是否相同，不评价代码是谁写的 |
| 9-06 | 能分清哪些代码是 AI 写的吗？ | 自定 | 所有项目 | 自定。靠标记识别，没标记的识别不出来 |
| 9-07 | AI 规则的效果验证过吗？ | 自定 | 所有项目 | 自定。AI 输出不稳定，至少重复 3 次才能比较 |

## 10 同样的问题会反复出现吗

| 编号 | 问题 | 依据 | 适用范围 | 自定的部分和局限 |
|---|---|---|---|---|
| 10-01 | 缺陷关闭时写了原因和修复版本吗？ | 自定 | 所有项目 | 自定。80% 给重复单和误报留了余地；抽最近 10 条 |
| 10-02 | 能分清哪些是修缺陷、哪些是改需求吗？ | 自定 | 所有项目 | 自定。90% 给临时改动留了余地 |
| 10-03 | 修一个问题时，同类问题一起查了吗？ | [Google《站点可靠性工程》](https://sre.google/sre-book/table-of-contents/) 第 15 章 事后复盘文化 | 所有项目 | 抽最近 3 个修复，是自定的 |
| 10-04 | 出了事故有复盘吗？ | [Google《站点可靠性工程》](https://sre.google/sre-book/table-of-contents/) 第 15 章 事后复盘文化 | 所有项目 | 抽最近 3 次，是自定的 |
| 10-05 | 复盘后加了自动检查吗？ | [Google《站点可靠性工程》](https://sre.google/sre-book/table-of-contents/) 第 15 章 事后复盘文化、第 17 章 可靠性测试 | 所有项目 | 必须加上自动检查，是自定的：只改文档和培训，容易再犯 |
| 10-06 | 同一个问题再次发生，有人统计吗？ | [Google《站点可靠性工程》](https://sre.google/sre-book/table-of-contents/) 第 16 章 跟踪故障 | 所有项目 | — |
| 10-07 | 质量好坏按月看吗？ | [DORA 能力目录](https://dora.dev/capabilities/) 软件交付表现指标 | 所有项目 | 连续 3 个月，是自定的 |

## 上线必考项

| 编号 | 问题 | 依据 | 适用范围 | 自定的部分和局限 |
|---|---|---|---|---|
| L-01 | 换一个账号，能看到别人的数据吗？ | [OWASP ASVS（应用安全验证标准）](https://github.com/OWASP/ASVS/tree/v5.0.0_release/5.0/en) 8.2.2、8.4.1 | 有用户账号或权限区分的项目 | 在运行中的版本上实测，是自定的 |
| L-02 | 没登录的人和普通账号，进得了后台或测试入口吗？ | [OWASP ASVS（应用安全验证标准）](https://github.com/OWASP/ASVS/tree/v5.0.0_release/5.0/en) 8.2.1、8.4.2、13.4.5 | 有用户账号或权限区分的项目 | — |
| L-03 | 用户输入能变成数据库命令或系统命令吗？ | [OWASP ASVS（应用安全验证标准）](https://github.com/OWASP/ASVS/tree/v5.0.0_release/5.0/en) 1.2.4、1.2.5 | 所有准备上线的版本 | 局限：扫描发现不了所有注入 |
| L-04 | 这个版本里有没有还能用的密码、密钥或会话数据？ | [OWASP ASVS（应用安全验证标准）](https://github.com/OWASP/ASVS/tree/v5.0.0_release/5.0/en) 13.3.1、13.4.1 | 所有准备上线的版本 | 历史提交也要扫，是自定的：删掉文件不等于作废密钥 |
| L-05 | 用到的第三方库有没有已知高危漏洞？ | [OWASP ASVS（应用安全验证标准）](https://github.com/OWASP/ASVS/tree/v5.0.0_release/5.0/en) 15.2.1；[OpenSSF Scorecard](https://github.com/ossf/scorecard/blob/v5.7.0/docs/checks.md) Vulnerabilities | 所有准备上线的版本 | 只看能被利用的高危漏洞，是否能利用要写理由 |
| L-06 | 同一个请求发两次，会重复扣款或重复下发吗？ | [AWS 建设者文库：用幂等接口让重试变安全](https://aws.amazon.com/builders-library/making-retries-safe-with-idempotent-APIs/) 请求编号和唯一约束；[OWASP ASVS（应用安全验证标准）](https://github.com/OWASP/ASVS/tree/v5.0.0_release/5.0/en) 2.3.3 | 有资金、券、额度等有价值的东西的项目 | — |
| L-07 | 很多人同时抢同一份库存或名额，数量对得上吗？ | [OWASP ASVS（应用安全验证标准）](https://github.com/OWASP/ASVS/tree/v5.0.0_release/5.0/en) 2.3.4、15.4.2 | 有库存、名额等有限资源的项目 | — |
| L-08 | 外部系统变慢或超时，结果会记错吗？ | [OWASP ASVS（应用安全验证标准）](https://github.com/OWASP/ASVS/tree/v5.0.0_release/5.0/en) 16.5.2；[AWS 建设者文库：超时、重试和退避](https://aws.amazon.com/builders-library/timeouts-retries-and-backoff-with-jitter/) 超时不等于失败 | 有核心流程依赖的外部系统的项目 | 延迟 3 秒是自定的测试值 |
| L-09 | 项目约定的业务规则都做到了吗？ | [OWASP ASVS（应用安全验证标准）](https://github.com/OWASP/ASVS/tree/v5.0.0_release/5.0/en) 2.1.3、2.3.2 | 所有准备上线的版本 | 规则由项目约定提供，考核不替项目定业务规则 |
| L-10 | 核心流程连续 3 次都走得通吗？ | 自定 | 所有准备上线的版本 | 自定。连续 3 次不重试，用来发现时好时坏的问题 |
| L-11 | 用户不按套路操作，会出问题吗？ | [Google《站点可靠性工程》](https://sre.google/sre-book/table-of-contents/) 第 17 章 可靠性测试 | 所有准备上线的版本 | 抽检数量是自定的。局限：抽检通过不代表没抽到的场景也没问题 |
| L-12 | 我们默认成立的前提，万一不成立，兜得住吗？ | 自定 | 所有准备上线的版本 | 自定。来自真实教训：部署方式变了，代码没变，系统就不安全了 |
| L-13 | 扛得住约定的访问量吗？ | [Google《站点可靠性工程》](https://sre.google/sre-book/table-of-contents/) 第 27 章 可靠地发布产品、第 21 章 应对过载 | 所有准备上线的版本 | 两次都达标，是自定的 |
| L-14 | 备份真的能恢复出来吗？ | [Google《站点可靠性工程》](https://sre.google/sre-book/table-of-contents/) 第 26 章 数据完整性 | 有需要长期保存的数据的项目 | 90 天内做过，是自定的 |
| L-15 | 这个版本出了问题，退得回上一版吗？ | [Google《站点可靠性工程》](https://sre.google/sre-book/table-of-contents/) 第 8 章 发布工程；[Martin Fowler：演进式数据库设计](https://martinfowler.com/articles/evodb.html) 新旧版本同时可用 | 所有准备上线的版本 | — |
| L-16 | 出事时，告警真的有人收到吗？ | [Google《站点可靠性工程》](https://sre.google/sre-book/table-of-contents/) 第 10 章 实用告警、第 11 章 值班 | 所有准备上线的版本 | 90 天内触发过，是自定的 |
| L-17 | 出了事，知道先做什么、找谁吗？ | [Google《站点可靠性工程》](https://sre.google/sre-book/table-of-contents/) 第 13 章 应急响应、第 14 章 管理事故 | 所有准备上线的版本 | 5 类事故和 90 天，是自定的 |
| L-18 | 会不会带着测试配置上线？ | [OWASP ASVS（应用安全验证标准）](https://github.com/OWASP/ASVS/tree/v5.0.0_release/5.0/en) 13.4.2、15.2.3；[十二要素应用](https://12factor.net/) 第三条，配置存放在环境里 | 所有准备上线的版本 | — |
| L-19 | 这个版本的全量测试都通过了吗？ | [DORA 能力目录](https://dora.dev/capabilities/) 持续集成；[OpenSSF Scorecard](https://github.com/ossf/scorecard/blob/v5.7.0/docs/checks.md) CI-Tests | 所有准备上线的版本 | — |
| L-20 | 上个月底之后合进来的改动，都有人复核过吗？ | [OpenSSF Scorecard](https://github.com/ossf/scorecard/blob/v5.7.0/docs/checks.md) Code-Review | 所有准备上线的版本 | 补上月末到上线之间的空档，是自定的 |
| L-21 | 还有没解决的严重问题吗？ | [Google《站点可靠性工程》](https://sre.google/sre-book/table-of-contents/) 第 27 章 可靠地发布产品 | 所有准备上线的版本 | 三类严重问题是自定的 |
| L-23 | Daybreak 多轮审核和上线覆盖都有证据吗？ | 自定 | 所有准备上线的版本 | 自定。三轮分别留存基线、整改复核和候选版本终审证据，防止拿早期报告代替发布版本。附录 K 汇总团队上线清单和《网络安全紧急提醒函》的四类要求。脚本核对记录的一致性，真实范围、执行结果和生产生效由人复核。 |
| L-22 | 谁对这个版本负责？ | 自定 | 所有准备上线的版本 | 自定。谁有权决定上线由各公司自己规定；AI 和评审不能代签 |

## 同一件事，不重复扣分

两条都没做到、而且是同一件事造成的，只扣权重高的一条；权重相同，扣编号小的。一条最多免掉不超过自己权重的同源条目，保证改好任何一条，分数都不会变低。已经因为同源没扣分的，不再作为别的条目的理由。

| 两条都没做到时 | 为什么是同一件事 |
|---|---|
| 1-01、1-09 | 没有要求别人批准，实际也就没人批 |
| 1-01、9-05 | 没有合并门槛，AI 写的也没有门槛 |
| 1-02、9-05 | 没有合并门槛，AI 写的也没有门槛 |
| 1-02、1-03 | 没有必须通过的检查，也就谈不上跳过 |
| 1-02、8-02 | 没有必须通过的检查，规范检查也就不是必须 |
| 8-01、8-02 | 没有规范配置，也就没有规范检查 |
| 8-01、8-03 | 没有规范配置，也就没有告警基线 |
| 2-02、2-09 | 全量测试没跑，权限测试也没跑 |
| 2-13、2-14 | 没有覆盖率报告，也就没有覆盖率门槛 |
| 2-11、2-12 | 没有截图对比，也就没有截图基线 |
| 4-04、4-05 | 没有监控，也就没有告警 |
| 6-03、6-04 | 没有做过验收，也就没有关闭验收问题 |
| 7-01、7-14 | 没有目标，也就没有按目标压测 |
| 8-07、8-08 | 没有接口契约，也就没有契约测试 |
| 9-01、9-02 | 没有给 AI 的总规则，也就没有规则检查 |
| 9-01、9-04 | 没有给 AI 的总规则，也就谈不上和代码一致 |
| 9-01、9-07 | 没有给 AI 的总规则，也就没有验证效果 |
| 10-04、10-05 | 没有复盘，也就没有复盘后的检查 |
