#!/usr/bin/env python3
"""
围绝经期科普公众号 Agent 调度脚本
使用 Claude Code CLI 自动执行选题-调研-写作-审核-包装流程

使用方式:
  python daily_health.py --now          # 立即执行一次
  python daily_health.py --time 09:00   # 每天早上9点执行
  python daily_health.py --count 2      # 每次生成2篇文章
  python daily_health.py --topic hot_flashes  # 指定选题方向
  python daily_health.py --list         # 列出所有选题
  python daily_health.py --web          # 启动Web管理界面
"""

import argparse
import json
import os
import subprocess
import sys
import webbrowser
from datetime import datetime
from pathlib import Path

# ============ 配置 ============
PROJECT_DIR = Path(__file__).parent.resolve()
OUTPUT_DIR = PROJECT_DIR / "output"
KNOWLEDGE_FILE = PROJECT_DIR / "data" / "topic_knowledge.json"
CLAUDE_CMD = "claude"

# 确保输出目录存在
OUTPUT_DIR.mkdir(exist_ok=True)


def load_knowledge():
    """加载选题知识库"""
    try:
        with open(KNOWLEDGE_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        print(f"❌ 找不到知识库文件: {KNOWLEDGE_FILE}")
        print("   请确保 data/topic_knowledge.json 存在")
        sys.exit(1)
    except json.JSONDecodeError:
        print(f"❌ 知识库文件格式错误")
        sys.exit(1)


def get_topic_list(knowledge):
    """获取所有可选选题方向"""
    return [cat["id"] for cat in knowledge["topic_categories"]]


def pick_topic(knowledge, topic_id=None):
    """选择一个选题方向（随机或指定）"""
    import random
    categories = knowledge["topic_categories"]
    if topic_id:
        for cat in categories:
            if cat["id"] == topic_id:
                return cat
        print(f"⚠️ 未找到选题方向 '{topic_id}'，将随机选择")
        print(f"   可用选题: {', '.join([c['id'] for c in categories])}")
    return random.choice(categories)


def pick_subtopic(topic_cat):
    """从选题方向中选择一个子话题"""
    import random
    subtopics = topic_cat["subtopics"]
    return random.choice(subtopics)


def generate_master_prompt(topic_cat, subtopic, knowledge):
    """生成主编（Agent Manager）的完整 Prompt"""

    prompt = f"""你是围绝经期科普公众号的 Agent Manager（主编）。请严格按照以下6步工作流执行：

## === 第1步：选题（Topic）===
- 方向：{topic_cat['name']} {topic_cat['icon']}
- 具体题目：{subtopic['title']}
- 切入角度：{subtopic['angle']}
- 难度：{subtopic['difficulty']}
- SWAN数据支撑：{subtopic['swan_data']}
- 关键词：{', '.join(topic_cat['keywords'])}

## === 第2步：调研（Research）===
请使用 WebFetch 访问以下数据源获取最新研究信息：
1. SWAN研究官网: https://www.swanstudy.org/swan-research/
2. NACDA数据: https://www.icpsr.umich.edu/web/NACDA/cms/129
3. 搜索相关中文医学科普资料作为补充

记录关键数据点：
- {topic_cat['swan_findings']}

## === 第3步：结构（Structure）===
规划文章结构（适合移动端阅读）：
```
【标题】{subtopic['title']}（提供3个备选）
【开头】场景代入（1-2句话描述典型场景，引发共鸣）
【科普核心】3-5个小节，每节解释一个知识点
  - 小标题用问句
  - 先给结论，再解释原理
  - 用日常比喻辅助理解
  - 引用SWAN数据时标注"根据SWAN研究..."
【行动建议】3-5条实用tips
【结语】温暖收束，传递"你不是一个人"
【声明】本文基于SWAN研究数据科普，不构成医疗建议
```

## === 第4步：撰写（Write）===
请扮演资深科普写手，严格遵循以下风格：
- 段落简短（每段不超过3句）
- 术语白话化（专业术语后跟括号白话解释）
- 数据场景化（不直接甩数字，用"大约每3位女性中就有1位..."）
- 情感温度（用"姐妹们"替代"患者"，用"经历"替代"症状"）
- 每篇文章包含1个SWAN研究发现作为科学背书
- 文末提供实用行动建议
- 字数：1500-2500字

## === 第5步：审核（Review）===
请扮演医学编辑，对文章进行事实核查：
- ✅ SWAN数据引用是否准确
- ✅ 医学术语使用是否规范
- ✅ 因果关系表述是否严谨
- ✅ 是否有"不构成医疗建议"声明
- ✅ 是否可能误导读者自行用药
- ✅ 专业术语是否有白话解释

如有问题，请列出修改建议。

## === 第6步：包装（Package）===
输出完整Markdown格式，包含：
1. **文章标题**（3个备选）
2. **正文内容**（完整文章）
3. **封面图提示词**（描述建议的封面图画面，50字以内）
4. **摘要**（50字以内，用于分享卡片）
5. **关键词标签**（5-8个）
6. **推荐阅读**（同主题的其他2篇文章标题）

## 输出要求
- 文件名格式：YYYY-MM-DD-{topic_cat['id']}.md
- 文件保存到：{OUTPUT_DIR}
- 使用 Write 工具保存文件

现在开始执行！先调研，再写作，再审核，最后包装输出。"""

    return prompt


def run_claude_full_workflow(prompt, topic_id):
    """调用 Claude Code CLI 执行完整6步工作流"""
    print(f"🚀 启动 Claude Code Agent...")
    print(f"📁 项目目录: {PROJECT_DIR}")
    print(f"🕐 执行时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"📝 选题方向: {topic_id}")
    print("-" * 60)

    # 使用 claude --print 模式，将prompt作为输入
    try:
        result = subprocess.run(
            [CLAUDE_CMD, "--print", prompt],
            cwd=str(PROJECT_DIR),
            capture_output=True,
            text=True,
            timeout=900,  # 15分钟超时（6步工作流需要更长时间）
            encoding="utf-8"
        )

        if result.returncode == 0:
            print("✅ Agent 执行完成！")
            if result.stdout:
                print("\n📄 输出内容:")
                print(result.stdout[:2000] + "..." if len(result.stdout) > 2000 else result.stdout)
            return True, result.stdout
        else:
            print(f"❌ Agent 执行出错 (返回码: {result.returncode})")
            if result.stderr:
                print(f"错误信息: {result.stderr[:500]}")
            return False, result.stderr

    except subprocess.TimeoutExpired:
        print("⏰ Agent 执行超时（15分钟）")
        return False, "超时"
    except FileNotFoundError:
        print("❌ 找不到 claude 命令，请确认 Claude Code CLI 已安装")
        print("   安装方式: npm install -g @anthropic-ai/claude-code")
        return False, "找不到claude命令"


def save_article_manually(topic_cat, subtopic, content):
    """如果Claude没有自动保存，手动保存文章"""
    date_str = datetime.now().strftime("%Y-%m-%d")
    filename = f"{date_str}-{topic_cat['id']}.md"
    filepath = OUTPUT_DIR / filename

    # 如果文件已存在，添加序号
    counter = 1
    original_filepath = filepath
    while filepath.exists():
        filename = f"{date_str}-{topic_cat['id']}-{counter}.md"
        filepath = OUTPUT_DIR / filename
        counter += 1

    # 构建文章头部元数据
    header = f"""---
title: {subtopic['title']}
category: {topic_cat['name']}
topic_id: {topic_cat['id']}
date: {date_str}
difficulty: {subtopic['difficulty']}
angle: {subtopic['angle']}
swan_data: {subtopic['swan_data']}
keywords: {', '.join(topic_cat['keywords'])}
status: draft
---

"""

    full_content = header + content

    with open(filepath, "w", encoding="utf-8") as f:
        f.write(full_content)

    print(f"📄 文章已保存: {filepath}")
    return filepath


def list_topics(knowledge):
    """列出所有可选选题"""
    print("\n📋 可选选题方向：")
    print("=" * 70)
    for cat in knowledge["topic_categories"]:
        sub_count = len(cat["subtopics"])
        print(f"\n  {cat['icon']} {cat['id']:<20} {cat['name']} ({sub_count}个子选题)")
        print(f"     关键词: {', '.join(cat['keywords'][:5])}...")
        for i, sub in enumerate(cat["subtopics"][:3], 1):
            print(f"     {i}. {sub['title']}")
        if len(cat["subtopics"]) > 3:
            print(f"     ... 还有 {len(cat['subtopics'])-3} 个选题")
    print("=" * 70)
    print(f"\n💡 使用 --topic <id> 指定选题，如: python daily_health.py --topic hot_flashes")


def list_generated_articles():
    """列出已生成的文章"""
    print("\n📄 已生成的文章：")
    print("=" * 70)

    if not OUTPUT_DIR.exists():
        print("  还没有生成任何文章")
        return

    articles = sorted(OUTPUT_DIR.glob("*.md"), key=lambda x: x.stat().st_mtime, reverse=True)

    if not articles:
        print("  还没有生成任何文章")
        return

    for article in articles[:20]:  # 只显示最近20篇
        stat = article.stat()
        size_kb = stat.st_size / 1024
        mtime = datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d %H:%M")
        print(f"  📄 {article.name:<50} {size_kb:.1f}KB  {mtime}")

    if len(articles) > 20:
        print(f"  ... 还有 {len(articles)-20} 篇")

    print("=" * 70)


def open_web_interface():
    """打开Web管理界面"""
    web_file = PROJECT_DIR / "dashboard.html"
    if web_file.exists():
        webbrowser.open(f"file://{web_file}")
        print("🌐 已打开Web管理界面")
    else:
        print("❌ 找不到 dashboard.html，请先创建Web管理界面")
        print("   文件位置:", web_file)


def main():
    parser = argparse.ArgumentParser(
        description="围绝经期科普公众号 Agent 调度器",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  python daily_health.py --now                    # 立即生成一篇文章
  python daily_health.py --now --topic hot_flashes # 指定选题生成
  python daily_health.py --now --count 2          # 生成2篇文章
  python daily_health.py --list                   # 查看所有选题
  python daily_health.py --articles               # 查看已生成文章
  python daily_health.py --web                    # 打开Web管理界面
  python daily_health.py --time 09:00             # 每天早上9点自动执行
        """
    )
    parser.add_argument("--now", action="store_true", help="立即执行")
    parser.add_argument("--time", type=str, help="定时执行 (格式: HH:MM)")
    parser.add_argument("--count", type=int, default=1, help="每次生成文章数量 (默认1)")
    parser.add_argument("--topic", type=str, help="指定选题方向ID")
    parser.add_argument("--list", action="store_true", help="列出所有可选选题")
    parser.add_argument("--articles", action="store_true", help="列出已生成的文章")
    parser.add_argument("--web", action="store_true", help="打开Web管理界面")
    parser.add_argument("-v", "--verbose", action="store_true", help="详细日志")

    args = parser.parse_args()

    # 加载知识库
    knowledge = load_knowledge()

    # 列出选题
    if args.list:
        list_topics(knowledge)
        return

    # 列出已生成文章
    if args.articles:
        list_generated_articles()
        return

    # 打开Web界面
    if args.web:
        open_web_interface()
        return

    # 选择选题
    topic_cat = pick_topic(knowledge, args.topic)
    subtopic = pick_subtopic(topic_cat)

    print(f"\n📝 今日选题：{topic_cat['icon']} {topic_cat['name']}")
    print(f"   题目：{subtopic['title']}")
    print(f"   角度：{subtopic['angle']}")
    print()

    # 立即执行
    if args.now:
        for i in range(args.count):
            if i > 0:
                # 多篇时换选题
                topic_cat = pick_topic(knowledge, args.topic)
                subtopic = pick_subtopic(topic_cat)
                print(f"\n📝 第{i+1}篇选题：{topic_cat['icon']} {topic_cat['name']}")
                print(f"   题目：{subtopic['title']}")
                print()

            # 生成完整prompt
            prompt = generate_master_prompt(topic_cat, subtopic, knowledge)

            if args.verbose:
                print("=" * 60)
                print("📝 发送给Claude的Prompt（前500字）:")
                print(prompt[:500] + "...")
                print("=" * 60)

            # 执行
            success, output = run_claude_full_workflow(prompt, topic_cat['id'])

            if success:
                # 如果Claude没有自动保存，尝试手动保存
                # 注意：Claude Code通常会自己用Write工具保存
                print(f"\n✅ 第{i+1}篇文章生成完成！")
            else:
                print(f"\n❌ 第{i+1}篇文章生成失败")
                if not args.verbose:
                    print("💡 使用 -v 参数查看详细日志")

            # 多篇之间间隔一下
            if i < args.count - 1:
                print("\n" + "=" * 60)
                print("⏳ 准备生成下一篇...")
                print("=" * 60 + "\n")

    # 定时执行
    elif args.time:
        try:
            import schedule
        except ImportError:
            print("❌ 需要安装 schedule 库: pip install schedule")
            print("   或者使用 --now 参数立即执行")
            return

        print(f"⏰ 已设置每天 {args.time} 执行")

        def job():
            tc = pick_topic(knowledge)
            st = pick_subtopic(tc)
            p = generate_master_prompt(tc, st, knowledge)
            run_claude_full_workflow(p, tc['id'])

        schedule.every().day.at(args.time).do(job)

        print("🔄 调度器运行中，按 Ctrl+C 停止")
        try:
            import time
            while True:
                schedule.run_pending()
                time.sleep(60)
        except KeyboardInterrupt:
            print("\n⏹️ 调度器已停止")

    else:
        parser.print_help()
        print("\n💡 快速开始: python daily_health.py --now")
        print("📋 查看选题: python daily_health.py --list")
        print("📄 查看文章: python daily_health.py --articles")


if __name__ == "__main__":
    main()
