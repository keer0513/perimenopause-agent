#!/usr/bin/env python3
"""
围绝经期科普公众号 Agent - Web 应用
基于 Flask 构建，提供可视化选题、写作、审核工作流界面
"""

import json
import os
import subprocess
import sys
import urllib.request
import urllib.error
from datetime import datetime
from pathlib import Path

from flask import Flask, render_template, request, jsonify, redirect, url_for

# ============ 配置 ============
PROJECT_DIR = Path(__file__).parent.resolve()
OUTPUT_DIR = PROJECT_DIR / "output"
KNOWLEDGE_FILE = PROJECT_DIR / "data" / "topic_knowledge.json"
PYTHON_PATH = r"C:\Users\Aa317\.workbuddy\binaries\python\versions\3.13.12\python.exe"
CLAUDE_PATH = r"C:\Users\Aa317\AppData\Roaming\npm\claude.cmd"

# DeepSeek API 配置
DEEPSEEK_API_KEY = "sk-3ade88e65d5142fc81254ed239f5f9a3"
DEEPSEEK_API_URL = "https://api.deepseek.com/chat/completions"

# 确保输出目录存在
OUTPUT_DIR.mkdir(exist_ok=True)

app = Flask(__name__)
app.config['JSON_AS_ASCII'] = False  # 支持中文JSON


# ============ 数据加载 ============

def load_knowledge():
    """加载选题知识库"""
    try:
        with open(KNOWLEDGE_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return {"topic_categories": []}


def get_generated_articles():
    """获取已生成的文章列表"""
    articles = []
    if not OUTPUT_DIR.exists():
        return articles

    for f in sorted(OUTPUT_DIR.glob("*.md"), key=lambda x: x.stat().st_mtime, reverse=True):
        # 读取文件前20行获取元数据
        metadata = {"title": f.stem, "date": "", "category": "", "filepath": str(f)}
        try:
            with open(f, "r", encoding="utf-8") as fp:
                lines = fp.readlines()[:30]
                for line in lines:
                    if line.startswith("title:"):
                        metadata["title"] = line.replace("title:", "").strip()
                    elif line.startswith("date:"):
                        metadata["date"] = line.replace("date:", "").strip()
                    elif line.startswith("category:"):
                        metadata["category"] = line.replace("category:", "").strip()
                    elif not line.startswith("---") and not line.startswith("title") and not line.startswith("category") and not line.startswith("date"):
                        break
        except:
            pass

        stat = f.stat()
        metadata["size_kb"] = round(stat.st_size / 1024, 1)
        metadata["modified"] = datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d %H:%M")
        metadata["filename"] = f.name
        articles.append(metadata)

    return articles


# ============ 路由 ============

@app.route("/")
def index():
    """首页 - 显示选题方向卡片"""
    knowledge = load_knowledge()
    categories = knowledge.get("topic_categories", [])
    articles = get_generated_articles()
    return render_template("index.html", categories=categories, article_count=len(articles))


@app.route("/topic/<topic_id>")
def topic_detail(topic_id):
    """选题详情页 - 显示子话题列表"""
    knowledge = load_knowledge()
    category = None
    for cat in knowledge.get("topic_categories", []):
        if cat["id"] == topic_id:
            category = cat
            break

    if not category:
        return redirect(url_for("index"))

    return render_template("topic.html", category=category, topic_id=topic_id)


@app.route("/generate", methods=["POST"])
def generate_article():
    """生成文章 API - 调用 Claude Code"""
    data = request.get_json()
    topic_id = data.get("topic_id", "")
    subtopic_index = data.get("subtopic_index", 0)

    knowledge = load_knowledge()

    # 找到选题方向
    category = None
    for cat in knowledge.get("topic_categories", []):
        if cat["id"] == topic_id:
            category = cat
            break

    if not category:
        return jsonify({"success": False, "error": "未找到选题方向"})

    # 获取子话题
    subtopics = category.get("subtopics", [])
    if not subtopics:
        return jsonify({"success": False, "error": "没有可用的子话题"})

    subtopic_index = min(subtopic_index, len(subtopics) - 1)
    subtopic = subtopics[subtopic_index]

    # 构建 Claude Code 的 prompt
    prompt = f"""你是围绝经期科普公众号的 Agent Manager（主编）。请严格按照以下6步工作流执行：

## === 第1步：选题（Topic）===
- 方向：{category['name']} {category['icon']}
- 具体题目：{subtopic['title']}
- 切入角度：{subtopic['angle']}
- 难度：{subtopic['difficulty']}
- SWAN数据支撑：{subtopic['swan_data']}
- 关键词：{', '.join(category['keywords'])}

## === 第2步：调研（Research）===
请使用 WebFetch 访问以下数据源获取最新研究信息：
1. SWAN研究官网: https://www.swanstudy.org/swan-research/
2. NACDA数据: https://www.icpsr.umich.edu/web/NACDA/cms/129

记录关键数据点：
- {category['swan_findings']}

## === 第3步：结构（Structure）===
规划文章结构（适合移动端阅读）：
- 标题（3个备选）
- 开头：场景代入（1-2句话）
- 科普核心：3-5个小节
- 行动建议：3-5条tips
- 结语：温暖收束
- 声明：不构成医疗建议

## === 第4步：撰写（Write）===
风格要求：
- 段落简短（每段不超过3句）
- 术语白话化
- 数据场景化
- 情感温度
- 字数：1500-2500字

## === 第5步：审核（Review）===
- SWAN数据引用是否准确
- 医学术语使用是否规范
- 因果关系表述是否严谨
- 是否有"不构成医疗建议"声明
- 专业术语是否有白话解释

## === 第6步：包装（Package）===
输出完整Markdown格式，包含：
1. 文章标题（3个备选）
2. 正文内容
3. 封面图提示词
4. 摘要（50字以内）
5. 关键词标签（5-8个）

请将文章保存到 output/ 目录，文件名格式：YYYY-MM-DD-{topic_id}.md"""

    # 调用 DeepSeek API 生成文章
    try:
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {DEEPSEEK_API_KEY}"
        }

        payload = {
            "model": "deepseek-chat",
            "messages": [
                {"role": "system", "content": "你是一位专业的女性健康科普作者，擅长将医学研究转化为温暖、易懂的中文科普文章。你的文章适合微信公众号发布，风格亲切、数据准确、语言生动。"},
                {"role": "user", "content": prompt}
            ],
            "temperature": 0.7,
            "max_tokens": 4000
        }

        req = urllib.request.Request(
            DEEPSEEK_API_URL,
            data=json.dumps(payload, ensure_ascii=False).encode('utf-8'),
            headers=headers,
            method='POST'
        )

        with urllib.request.urlopen(req, timeout=300) as response:
            result = json.loads(response.read().decode('utf-8'))
            article_content = result['choices'][0]['message']['content']

            # 保存生成的文章到文件
            timestamp = datetime.now().strftime("%Y-%m-%d")
            safe_title = subtopic['title'][:20].replace(" ", "_").replace("?", "").replace("？", "")
            filename = f"{timestamp}_{topic_id}_{safe_title}.md"
            filepath = OUTPUT_DIR / filename

            if article_content:
                with open(filepath, "w", encoding="utf-8") as f:
                    f.write(article_content)
                return jsonify({
                    "success": True,
                    "message": f"文章已生成并保存: {filename}",
                    "filename": filename
                })
            else:
                return jsonify({
                    "success": False,
                    "error": "DeepSeek API 没有返回内容"
                })

    except urllib.error.HTTPError as e:
        error_body = e.read().decode('utf-8')
        return jsonify({"success": False, "error": f"DeepSeek API 错误: {error_body[:300]}"})
    except Exception as e:
        return jsonify({"success": False, "error": f"生成出错: {str(e)}"})


@app.route("/articles")
def articles_list():
    """文章列表页"""
    articles = get_generated_articles()
    return render_template("articles.html", articles=articles)


@app.route("/article/<filename>")
def article_detail(filename):
    """文章详情页"""
    filepath = OUTPUT_DIR / filename
    if not filepath.exists():
        return redirect(url_for("articles_list"))

    with open(filepath, "r", encoding="utf-8") as f:
        content = f.read()

    return render_template("article.html", content=content, filename=filename)


@app.route("/api/articles")
def api_articles():
    """API - 获取文章列表"""
    articles = get_generated_articles()
    return jsonify(articles)


@app.route("/api/article/<filename>")
def api_article(filename):
    """API - 获取文章内容"""
    filepath = OUTPUT_DIR / filename
    if not filepath.exists():
        return jsonify({"error": "文章不存在"}), 404

    with open(filepath, "r", encoding="utf-8") as f:
        content = f.read()

    return jsonify({"filename": filename, "content": content})


# ============ 启动 ============

if __name__ == "__main__":
    print("=" * 50)
    print("🌅 围绝经期科普公众号 Agent")
    print("🌐 Web 管理界面启动中...")
    print("=" * 50)
    print()
    print("📱 请在浏览器中打开: http://127.0.0.1:5000")
    print("⏹️  按 Ctrl+C 停止服务器")
    print()

    app.run(debug=True, host="127.0.0.1", port=5000)
