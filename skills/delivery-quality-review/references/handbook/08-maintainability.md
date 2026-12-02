# 第 8 章 代码好改

对应考核：8-01～8-08。

## 为什么

规范不统一、文件越写越大、接口契约靠手写，改一处坏一片，AI 也更容易照着坏例子写。

## 最小做法

**1. 代码规范和格式化配置入库**，并在 PR 上设为必须通过：

| 语言 | 规范检查 | 格式化 |
|---|---|---|
| Java / Kotlin | Checkstyle、PMD、Detekt | Spotless |
| C# | .editorconfig ＋ 分析器（`<AnalysisLevel>latest</AnalysisLevel>`、`<EnforceCodeStyleInBuild>true</EnforceCodeStyleInBuild>`） | `dotnet format` |
| TypeScript / JavaScript | ESLint | Prettier 或 Biome |
| Python | Ruff | Ruff format 或 Black |
| Go | golangci-lint | gofmt |

**2. 告警只减不增**：存量告警太多时，生成一份基线文件入库，新增告警让 CI 失败，基线只允许变小。

**3. 前端有类型检查**：`tsc --noEmit` 或 `vue-tsc --noEmit` 放进 CI。

**4. 控制文件大小和复杂度**：主代码里超过 1000 行的文件不超过 2%；开启方法复杂度或重复代码检查（PMD CPD、jscpd、Sonar 等）。

**5. 接口契约入库，客户端由契约生成**：OpenAPI 文件入库（或由 CI 生成为制品），调用方用生成的客户端，或者跑契约测试（按契约校验请求和响应）。只比对源码文字的检查不算契约测试。

## 常见坑

- 规范检查在 CI 里跑，但不是必需检查，红了也能合并。
- 接口文档只在服务运行时生成，仓库和 CI 产物里都没有：评审看不到，判未达标。

## 自查

```
python tools/qr.py <仓库路径> --current
```

看 8-01、8-05 的脚本结论。
