"""
Sentry Issues 查询客户端

从 Sentry API 获取 issues 列表，支持关键词过滤、忽略词排除和统计数据补充。
"""

import requests
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from typing import List, Optional, Dict, Any


def issue_culprit_from_issue(issue: dict) -> str:
    """从 issue 对象中提取 culprit 信息"""
    if not issue:
        return ""
    meta = issue.get("metadata")
    if isinstance(meta, dict):
        v = meta.get("value")
        if v is not None and str(v).strip():
            return str(v).strip()
    return str((issue.get("culprit") or "") or "")


def _format_datetime(dt_str: Optional[str]) -> str:
    """格式化 datetime 字符串为 MySQL 兼容格式"""
    if not dt_str:
        return ""
    try:
        dt_str = dt_str.replace("Z", "+00:00")
        if "T" in dt_str:
            dt_str = dt_str.replace("T", " ", 1)
        if "+" in dt_str:
            dt_str = dt_str.split("+")[0]
        return dt_str[:19]
    except Exception:
        return str(dt_str)[:19]


class SentryIssuesClient:
    """Sentry Issues 查询客户端"""
    
    def __init__(
        self,
        sentry_token: str,
        sentry_org: str = "test",
        base_url: str = "https://sentry.io/api/0"
    ):
        """
        初始化 Sentry 客户端
        
        Args:
            sentry_token: Sentry API Token
            sentry_org: Sentry 组织名称
            base_url: API 基础 URL
        """
        self.sentry_token = sentry_token
        self.sentry_org = sentry_org
        self.base_url = base_url
        self.headers = {
            "Authorization": f"Bearer {sentry_token}",
            "Content-Type": "application/json"
        }
    
    def _build_query(
        self,
        keywords: List[str] = None,
        include_resolved: bool = False
    ) -> str:
        """
        构建查询字符串
        
        Args:
            keywords: 关键词列表
            include_resolved: 是否包含已解决的 issues
        
        Returns:
            查询字符串
        """
        query_parts = []
        
        if include_resolved:
            query_parts.append("event.type:error")
        else:
            query_parts.append("is:unresolved")
            query_parts.append("event.type:error")
        
        if keywords:
            keyword_queries = [f'message:"{kw}"' for kw in keywords if kw]
            if keyword_queries:
                query_parts.append(f"({' OR '.join(keyword_queries)})")
        
        return " ".join(query_parts)
    
    def list_issues(
        self,
        project_ids: List[int],
        keywords: List[str] = None,
        ignore_words: List[str] = None,
        stats_period: str = "24h",
        limit: int = 100
    ) -> List[Dict[str, Any]]:
        """
        获取 issues 列表
        
        Args:
            project_ids: 项目ID列表
            keywords: 关键词列表
            ignore_words: 忽略词列表
            stats_period: 时间周期
            limit: 每页数量
        
        Returns:
            issues 列表
        """
        if not project_ids:
            raise ValueError("project_ids is required")
        
        all_issues = []
        
        for project_id in project_ids:
            issues = self._fetch_project_issues(
                project_id=project_id,
                keywords=keywords,
                stats_period=stats_period,
                limit=limit
            )
            all_issues.extend(issues)
        
        # 去重
        seen_ids = set()
        unique_issues = []
        for issue in all_issues:
            if issue["id"] not in seen_ids:
                seen_ids.add(issue["id"])
                unique_issues.append(issue)
        
        # 过滤忽略词
        if ignore_words:
            unique_issues = self._filter_by_ignore_words(unique_issues, ignore_words)
        
        return unique_issues
    
    def _fetch_project_issues(
        self,
        project_id: int,
        keywords: List[str] = None,
        stats_period: str = "24h",
        limit: int = 100
    ) -> List[Dict[str, Any]]:
        """获取单个项目的 issues"""
        query = self._build_query(keywords=keywords)
        
        params = {
            "project": project_id,
            "statsPeriod": stats_period,
            "query": query,
            "limit": limit,
            "shortIdLookup": "false"
        }
        
        all_issues = []
        cursor = None
        max_retries = 3
        
        for attempt in range(max_retries):
            try:
                if cursor:
                    params["cursor"] = cursor
                
                response = requests.get(
                    f"{self.base_url}/organizations/{self.sentry_org}/issues/",
                    headers=self.headers,
                    params=params,
                    timeout=30
                )
                
                if response.status_code != 200:
                    print(f"API请求失败 (attempt {attempt + 1}): {response.status_code}")
                    if attempt < max_retries - 1:
                        time.sleep(2 ** attempt)
                        continue
                    break
                
                issues = response.json()
                if not issues:
                    break
                
                all_issues.extend(issues)
                
                # 检查分页
                cursor = response.headers.get("X-Sentry-Driven-Cursor")
                if not cursor or len(issues) < limit:
                    break
                
            except requests.RequestException as e:
                print(f"请求异常 (attempt {attempt + 1}): {e}")
                if attempt < max_retries - 1:
                    time.sleep(2 ** attempt)
                    continue
                break
        
        return all_issues
    
    def _filter_by_ignore_words(
        self,
        issues: List[Dict[str, Any]],
        ignore_words: List[str]
    ) -> List[Dict[str, Any]]:
        """根据忽略词过滤 issues"""
        filtered = []
        
        for issue in issues:
            title = issue.get("title", "").lower()
            culprit = issue_culprit_from_issue(issue).lower()
            
            should_ignore = False
            for word in ignore_words:
                word = word.lower().strip()
                if word and (word in title or word in culprit):
                    should_ignore = True
                    break
            
            if not should_ignore:
                filtered.append(issue)
        
        return filtered
    
    def get_issues_stats(
        self,
        issue_ids: List[str],
        project_id: int,
        deploy: bool = False
    ) -> Dict[str, Dict[str, Any]]:
        """
        获取 issues 统计数据
        
        Args:
            issue_ids: issue ID 列表
            project_id: 项目ID
            deploy: 是否为部署相关查询
        
        Returns:
            统计数据字典 {issue_id: {count_24h, count_30d, first_seen, last_seen}}
        """
        if not issue_ids:
            return {}
        
        stats = {}
        chunk_size = 25
        
        for i in range(0, len(issue_ids), chunk_size):
            chunk = issue_ids[i:i + chunk_size]
            
            params = {
                "groups": chunk,
                "project": project_id
            }
            
            if deploy:
                from datetime import timedelta, timezone
                now = datetime.now(timezone.utc)
                start = (now - timedelta(minutes=15)).isoformat()
                end = now.isoformat()
                params["start"] = start
                params["end"] = end
            
            try:
                response = requests.get(
                    f"{self.base_url}/organizations/{self.sentry_org}/issues-stats/",
                    headers=self.headers,
                    params=params,
                    timeout=30
                )
                
                if response.status_code != 200:
                    continue
                
                data = response.json()
                if isinstance(data, dict) and "detail" in data:
                    continue
                
                for item in data:
                    uid = str(item.get("id"))
                    lifetime = item.get("lifetime", {})
                    
                    # 获取 countHistoricalShorthand 中的 24h 数据
                    count_historical = item.get("countHistoricalShorthand", {})
                    count_24h = 0
                    if isinstance(count_historical, dict):
                        count_24h = count_historical.get("24h", 0)
                    
                    stats[uid] = {
                        "count_24h": item.get("count", count_24h),
                        "count_30d": lifetime.get("count", 0),
                        "first_seen": _format_datetime(lifetime.get("firstSeen")),
                        "last_seen": _format_datetime(lifetime.get("lastSeen"))
                    }
                    
            except requests.RequestException as e:
                print(f"获取统计数据异常: {e}")
                continue
        
        return stats
    
    def query_sentry_issues(
        self,
        project_ids: List[int],
        keywords: List[str] = None,
        ignore_words: List[str] = None,
        stats_period: str = "24h"
    ) -> List[Dict[str, Any]]:
        """
        查询 Sentry Issues 并返回标准化数据
        
        Args:
            project_ids: 项目ID列表
            keywords: 关键词列表
            ignore_words: 忽略词列表
            stats_period: 时间周期
        
        Returns:
            标准化的 issues 列表
        """
        # 获取 issues 列表
        issues = self.list_issues(
            project_ids=project_ids,
            keywords=keywords,
            ignore_words=ignore_words,
            stats_period=stats_period
        )
        
        if not issues:
            return []
        
        # 获取统计数据
        issue_ids = [str(issue["id"]) for issue in issues]
        stats = self.get_issues_stats(issue_ids, project_ids[0])
        
        # 构建返回结果
        result = []
        for issue in issues:
            issue_id = str(issue["id"])
            stat = stats.get(issue_id, {})
            
            # 检查关键词命中
            hit_keywords = ""
            if keywords:
                title = issue.get("title", "")
                culprit = issue_culprit_from_issue(issue)
                hits = []
                for kw in keywords:
                    if kw.lower() in title.lower() or kw.lower() in culprit.lower():
                        hits.append(kw)
                hit_keywords = ", ".join(hits)
            
            item = {
                "id": issue_id,
                "title": issue.get("title", ""),
                "culprit": culprit or issue_culprit_from_issue(issue),
                "status": issue.get("status", "unknown"),
                "platform": issue.get("platform", ""),
                "permalink": issue.get("permalink", ""),
                "count_24h": stat.get("count_24h", 0),
                "count_30d": stat.get("count_30d", 0),
                "first_seen": stat.get("first_seen", ""),
                "last_seen": stat.get("last_seen", ""),
            }
            
            if keywords:
                item["hit_keywords"] = hit_keywords
            
            result.append(item)
        
        return result


def query_sentry_issues(
    sentry_token: str,
    sentry_org: str = "test",
    project_ids: List[int] = None,
    keywords: List[str] = None,
    ignore_words: List[str] = None,
    stats_period: str = "24h"
) -> List[Dict[str, Any]]:
    """
    查询 Sentry Issues 并返回标准化数据（便捷函数）
    
    Args:
        sentry_token: Sentry API Token
        sentry_org: Sentry 组织名称
        project_ids: 项目ID列表
        keywords: 关键词列表
        ignore_words: 忽略词列表
        stats_period: 时间周期
    
    Returns:
        issues 列表
    """
    client = SentryIssuesClient(sentry_token=sentry_token, sentry_org=sentry_org)
    return client.query_sentry_issues(
        project_ids=project_ids,
        keywords=keywords,
        ignore_words=ignore_words,
        stats_period=stats_period
    )
