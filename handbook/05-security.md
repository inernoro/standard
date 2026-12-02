# 第 5 章 数据和账号安全

对应考核：5-01～5-12。其中 5-01、5-02 是红线。

## 为什么

密钥进了仓库就撤不回来；越权、注入、重复扣款都是“用户一操作就出事”的问题，而且往往在 AI 生成的代码里更常见。

## 最小做法

**1. 密钥扫描**（每个 PR 和推送都跑）：

```yaml
- uses: gitleaks/gitleaks-action@v2
  env: { GITHUB_TOKEN: "${{ secrets.GITHUB_TOKEN }}" }
```

同时开启 GitHub 的 Secret scanning 和 Push protection。已经入库的密钥：立刻轮换，再从配置里删掉，改为从环境变量或密钥管理读取。

**2. 运行时文件不入库**，`.gitignore` 至少包含：

```
*.log
*.rdb
*.aof
*.hprof
*.jfr
*.dump
logs/
bin/
obj/
.idea/workspace.xml
.vs/
```

已经入库的用 `git rm --cached` 移除。

**3. 鉴权只有一套**：放在共享模块或网关里，不要在每个服务里复制一份。

**4. 每个接口都校验数据归属**：带资源编号的接口，服务端检查“这条数据是不是当前用户可以访问的”，不要只靠前端隐藏按钮。

```java
Order o = repo.findById(id).orElseThrow();
if (!o.getTenantId().equals(currentUser.tenantId())) throw new ForbiddenException();
```

**5. 关键字段由服务端决定**：价格、角色、用户编号、租户编号都从服务端取，不信任请求里传来的值。

**6. 统一输入校验**：参数校验注解或校验中间件；非法请求返回 4xx，不要让它变成 5xx。

**7. 不拼接 SQL**：一律参数化查询或 ORM；动态排序字段用白名单。

**8. 依赖漏洞扫描与锁版本**：开启 Dependabot（或 OSV、`npm audit`、`dotnet list package --vulnerable`），高危漏洞限期处理；每个包管理器都有锁文件或固定版本。

**9. CI 权限最小**：每个工作流顶部写 `permissions: contents: read`，需要写权限的作业单独声明。

**10. 敏感数据存储**：密码用强哈希（bcrypt、argon2）；手机号、身份证加密存储或脱敏展示。

**11. 防重复执行**：资金、库存、发券类写接口，幂等键必填，或者数据库唯一约束兜底。幂等键可选、又没有唯一约束的不算。

## 常见坑

- 配置文件里留着测试环境的真实密码，以为“只是测试”。
- 扫描只在本地跑，CI 里没有。
- 幂等键做成可选参数，调用方不传就重复执行。

## 自查

```
gitleaks detect --source . --no-banner
git ls-files | grep -E "\.(log|rdb|aof|hprof|jfr|dump)$"
```
