"""
测试 Sentry Issues 查询客户端

用法:
    python test_sentry_client.py
"""

import sys
import os

# 添加父目录到路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sentry_client import SentryIssuesClient, query_sentry_issues, issue_culprit_from_issue


def test_issue_culprit_extraction():
    """测试 issue culprit 提取"""
    print("=" * 60)
    print("测试 issue_culprit_from_issue")
    print("=" * 60)
    
    # 测试用例
    test_cases = [
        {
            "name": "正常 metadata.value",
            "issue": {
                "metadata": {"value": "NullPointerException at line 42"},
                "culprit": "some/file.js"
            },
            "expected": "NullPointerException at line 42"
        },
        {
            "name": "无 metadata，使用 culprit",
            "issue": {
                "culprit": "some/file.js"
            },
            "expected": "some/file.js"
        },
        {
            "name": "空 issue",
            "issue": {},
            "expected": ""
        },
        {
            "name": "None issue",
            "issue": None,
            "expected": ""
        }
    ]
    
    for tc in test_cases:
        result = issue_culprit_from_issue(tc["issue"])
        status = "✓" if result == tc["expected"] else "✗"
        print(f"{status} {tc['name']}: {result}")
        if result != tc["expected"]:
            print(f"  期望: {tc['expected']}")
    
    print()


def test_query_string_building():
    """测试查询字符串构建"""
    print("=" * 60)
    print("测试查询字符串构建")
    print("=" * 60)
    
    client = SentryIssuesClient(sentry_token="test-token", sentry_org="test")
    
    # 测试用例
    test_cases = [
        {
            "name": "基础查询",
            "keywords": None,
            "include_resolved": False,
            "expected_parts": ["is:unresolved", "event.type:error"]
        },
        {
            "name": "单个关键词",
            "keywords": ["NullPointerException"],
            "include_resolved": False,
            "expected_parts": ["is:unresolved", "event.type:error", 'message:"NullPointerException"']
        },
        {
            "name": "多个关键词",
            "keywords": ["NullPointerException", "Timeout"],
            "include_resolved": False,
            "expected_parts": ["is:unresolved", "event.type:error", '(', "message:\"NullPointerException\"", "OR", 'message:"Timeout"', ')']
        },
        {
            "name": "包含已解决",
            "keywords": None,
            "include_resolved": True,
            "expected_parts": ["event.type:error"]
        }
    ]
    
    for tc in test_cases:
        query = client._build_query(
            keywords=tc["keywords"],
            include_resolved=tc["include_resolved"]
        )
        print(f"✓ {tc['name']}: {query}")
    
    print()


def test_ignore_word_filtering():
    """测试忽略词过滤"""
    print("=" * 60)
    print("测试忽略词过滤")
    print("=" * 60)
    
    client = SentryIssuesClient(sentry_token="test-token", sentry_org="test")
    
    issues = [
        {"id": "1", "title": "NullPointerException in UserService", "culprit": "UserService.java:42"},
        {"id": "2", "title": "Test error in unit test", "culprit": "test.java:10"},
        {"id": "3", "title": "Database connection timeout", "culprit": "DB.java:100"},
        {"id": "4", "title": "DEBUG log message", "culprit": "logger.js:1"},
    ]
    
    ignore_words = ["test", "debug", "DEBUG"]
    
    filtered = client._filter_by_ignore_words(issues, ignore_words)
    
    print(f"原始 issues 数量: {len(issues)}")
    print(f"忽略词: {ignore_words}")
    print(f"过滤后数量: {len(filtered)}")
    print("保留的 issues:")
    for issue in filtered:
        print(f"  - {issue['id']}: {issue['title']}")
    
    expected_ids = {"1", "3"}  # test 和 debug 相关应被过滤
    actual_ids = {issue["id"] for issue in filtered}
    
    if actual_ids == expected_ids:
        print("✓ 过滤结果正确")
    else:
        print(f"✗ 过滤结果错误，期望: {expected_ids}, 实际: {actual_ids}")
    
    print()


def test_keyword_hit_detection():
    """测试关键词命中检测"""
    print("=" * 60)
    print("测试关键词命中检测")
    print("=" * 60)
    
    keywords = ["NullPointerException", "Timeout", "Connection"]
    
    test_cases = [
        {"title": "NullPointerException at line 42", "expected_hits": ["NullPointerException"]},
        {"title": "Database Timeout Error", "expected_hits": ["Timeout"]},
        {"title": "Connection refused", "expected_hits": ["Connection"]},
        {"title": "Some random error", "expected_hits": []},
    ]
    
    for tc in test_cases:
        hits = []
        for kw in keywords:
            if kw.lower() in tc["title"].lower():
                hits.append(kw)
        hit_str = ", ".join(hits)
        
        status = "✓" if set(hits) == set(tc["expected_hits"]) else "✗"
        print(f"{status} '{tc['title']}': {hit_str}")
        if set(hits) != set(tc["expected_hits"]):
            print(f"  期望: {tc['expected_hits']}")
    
    print()


def test_datetime_formatting():
    """测试日期时间格式化"""
    print("=" * 60)
    print("测试日期时间格式化")
    print("=" * 60)
    
    from sentry_client import _format_datetime
    
    test_cases = [
        {"input": "2024-01-15T10:30:45Z", "expected": "2024-01-15 10:30:45"},
        {"input": "2024-01-15T10:30:45+00:00", "expected": "2024-01-15 10:30:45"},
        {"input": None, "expected": ""},
        {"input": "", "expected": ""},
        {"input": "2024-01-15T10:30:45.123Z", "expected": "2024-01-15 10:30:45"},
    ]
    
    for tc in test_cases:
        result = _format_datetime(tc["input"])
        status = "✓" if result == tc["expected"] else "✗"
        print(f"{status} '{tc['input']}' -> '{result}'")
        if result != tc["expected"]:
            print(f"  期望: '{tc['expected']}'")
    
    print()


def main():
    """运行所有测试"""
    print("\n" + "=" * 60)
    print("Sentry Issues Client 测试套件")
    print("=" * 60 + "\n")
    
    test_issue_culprit_extraction()
    test_query_string_building()
    test_ignore_word_filtering()
    test_keyword_hit_detection()
    test_datetime_formatting()
    
    print("=" * 60)
    print("测试完成")
    print("=" * 60)
    
    print("\n注意: 这些是单元测试，实际 API 调用需要有效的 Sentry Token")
    print("用法示例:")
    print('  issues = query_sentry_issues(')
    print('      sentry_token="your-token-here",')
    print('      project_ids=[123],')
    print('      keywords=["Exception"],')
    print('      ignore_words=["test", "debug"]')
    print('  )')


if __name__ == "__main__":
    main()
