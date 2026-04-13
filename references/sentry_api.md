# Sentry API 参考文档

## 认证

所有 Sentry API 请求需要 `Authorization: Bearer {token}` 头部。

## Issues API

### 获取 Issues 列表

```
GET /api/0/organizations/{org}/issues/
```

**参数:**
| 参数 | 类型 | 描述 |
|------|------|------|
| project | int[] | 项目ID列表 |
| statsPeriod | string | 时间周期 (24h, 30d, 90d) |
| query | string | 查询字符串 |
| limit | int | 每页数量 (最大100) |
| cursor | string | 分页游标 |

**查询语法:**
- `is:unresolved` - 未解决的 issues
- `is:resolved` - 已解决的 issues
- `event.type:error` - 错误类型
- `message:"keyword"` - 消息内容匹配

**响应示例:**
```json
[
  {
    "id": "123456789",
    "title": "NullPointerException: Cannot read property 'x'",
    "culprit": "at Object.handle (/app/user.js:42)",
    "status": "unresolved",
    "platform": "javascript",
    "permalink": "https://sentry.io/organizations/org/issues/123456789/",
    "metadata": {
      "value": "Cannot read property 'x'"
    }
  }
]
```

### Issues 统计

```
GET /api/0/organizations/{org}/issues-stats/
```

**参数:**
| 参数 | 类型 | 描述 |
|------|------|------|
| groups | string[] | Issue ID列表 |
| project | int | 项目ID |
| start | string | 开始时间 (ISO 8601) |
| end | string | 结束时间 (ISO 8601) |

**响应示例:**
```json
[
  {
    "id": "123456789",
    "count": 150,
    "lifetime": {
      "count": 1500,
      "firstSeen": "2024-01-01T00:00:00Z",
      "lastSeen": "2024-01-15T12:30:00Z"
    }
  }
]
```

## 常见使用场景

### 1. 获取项目所有未解决错误
```
GET /api/0/organizations/zhihu/issues/
?project=123
&statsPeriod=24h
&query=is:unresolved event.type:error
```

### 2. 按关键词搜索
```
GET /api/0/organizations/zhihu/issues/
?project=123
&query=is:unresolved message:"NullPointerException"
```

### 3. 多关键词 OR 查询
```
GET /api/0/organizations/zhihu/issues/
?project=123
&query=is:unresolved (message:"NullPointerException" OR message:"Timeout")
```

### 4. 获取统计数据
```
GET /api/0/organizations/zhihu/issues-stats/
?groups=123456789&groups=987654321
&project=123
```

## 错误处理

| 状态码 | 说明 |
|--------|------|
| 200 | 成功 |
| 400 | 请求参数错误 |
| 401 | 认证失败 |
| 403 | 权限不足 |
| 429 | 请求频率超限 |

## 速率限制

- 默认: 1000 请求/分钟
- Issues API: 100 请求/分钟
