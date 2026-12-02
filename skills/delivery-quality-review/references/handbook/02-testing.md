# 第 2 章 测试能拦住问题

对应考核：2-01～2-14。其中 2-02 是红线。

## 为什么

测试写了不跑，等于没有；跑的是和生产不同的数据库，等于没测那一段；断言的是源码文字而不是行为，改个变量名就会失败、真出了错却拦不住。

## 最小做法

**1. 每个 PR 跑全量测试**（按语言选一段，放进 CI，并设为必需检查）：

```yaml
# Java / Maven
- run: mvn -B verify
# C# / .NET
- run: dotnet test --configuration Release --logger trx
# Node
- run: npm ci && npm test -- --ci
# Python
- run: pip install -r requirements.txt && pytest -q
# Go
- run: go test ./...
```

按改动范围裁剪测试时，要有书面规则，而且被改文件对应的测试必须在内。

**2. 测试数据库和生产同类型**。用服务容器，不要只用内存库：

```yaml
services:
  mysql:
    image: mysql:8.0
    env: { MYSQL_ROOT_PASSWORD: test, MYSQL_DATABASE: app }
    ports: ["3306:3306"]
    options: --health-cmd="mysqladmin ping" --health-interval=5s --health-retries=20
```

默认测试集就要连它；只在手动开关下才跑的 MySQL 测试不算。

**3. 失败不重试，不稳定用例登记隔离**：CI 里不要配置自动重试；发现不稳定用例，登记到一张表（编号、现象、负责人、期限），修好前单独隔离。

**4. 断言行为，不断言源码文字**：

```java
// 不要：读源文件，检查里面有没有某个字符串
assertTrue(Files.readString(path).contains("@Transactional"));
// 要：调用接口，检查结果
assertEquals(409, client.post("/orders", dup).status());
```

**5. 核心旅程有端到端测试，关键页面有截图对比**：至少 3 条核心旅程（如登录→下单→支付）每天或每个 PR 跑一遍；至少 5 个关键页面有截图基线，基线在 CI 的系统上生成。

**6. 覆盖率有报告、有门槛**：CI 产出覆盖率；新代码覆盖率不低于门槛，或总覆盖率只升不降。

## 常见坑

- 发布流程带 `-DskipTests`：测试写了不跑（见第 3 章，红线）。
- 只在开发机上跑测试，CI 只编译。
- 截图基线在 macOS 上生成、CI 跑在 Linux 上，字体不同，永远对不上。
- 鉴权、权限相关测试被排除在 PR 检查之外。

## 自查

```
python tools/qr.py <仓库路径> --current
```

看 2-01、2-06、2-07 的脚本结论；再打开 CI 最近一个 PR 的运行记录，确认全量测试真的执行了。
