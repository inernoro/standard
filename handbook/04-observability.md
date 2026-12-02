# 第 4 章 出了问题能及时发现

对应考核：4-01～4-08。

## 为什么

没有监控和告警，线上问题只能等用户反馈；日志串不起一次请求，排查只能靠猜。

## 最小做法

**1. 日志带请求编号**：每个请求生成或透传一个编号，写进每条日志，跨服务调用放在请求头里传下去。

```java
// Spring：过滤器里放进 MDC，日志格式里输出 %X{traceId}
MDC.put("traceId", Optional.ofNullable(req.getHeader("X-Request-Id")).orElse(UUID.randomUUID().toString()));
```

```csharp
// ASP.NET Core：使用 Activity / TraceIdentifier，Serilog 输出 {TraceId}
app.Use(async (ctx, next) => { using (LogContext.PushProperty("TraceId", ctx.TraceIdentifier)) await next(); });
```

**2. 日志不打敏感信息**：密码、令牌、手机号、身份证、银行卡在日志里一律打码。统一用脱敏工具或日志过滤器，不靠每个人记得。

**3. 健康检查**：每个服务提供 `/health`（或 `/actuator/health`、`/healthz`），并在部署配置里使用（存活检查、就绪检查）。

**4. 指标与告警**：至少采集接口错误率、响应时间和资源使用；告警规则入库，配置接收人。示例（Prometheus）：

```yaml
- alert: HighErrorRate
  expr: sum(rate(http_requests_total{status=~"5.."}[5m])) / sum(rate(http_requests_total[5m])) > 0.02
  for: 5m
  labels: { severity: page }
  annotations: { summary: "错误率超过 2%" }
```

**5. 全局异常处理**：未捕获的异常一律记日志，并返回统一的错误格式（错误码、用户可读的提示、请求编号）。

**6. 定时任务失败有人知道**：任务失败写记录并告警，不只打一行日志。

## 常见坑

- 监控和告警只在平台上点出来，仓库里没有配置：考核时评审看不到，判证据未提供。可以把告警规则导出入库。
- 告警发到没人看的群。

## 自查

找一次线上请求，用请求编号能不能在所有相关服务的日志里串起来。
