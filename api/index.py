#!/usr/bin/env python3
"""
围绝经期科普公众号 Agent - Vercel Serverless Function
基于 Flask 构建，适配 Vercel Python Runtime
"""

import json
import os
import urllib.request
import urllib.error
from datetime import datetime
from pathlib import Path

from flask import Flask, request, jsonify, redirect, url_for, render_template

# ============ 配置 ============
# Vercel 会将项目根目录作为 VERCEL_PROJECT_DIR
PROJECT_DIR = Path(os.environ.get("VERCEL_PROJECT_DIR", Path(__file__).parent.parent))
TEMPLATES_DIR = PROJECT_DIR / "templates"
DATA_DIR = PROJECT_DIR / "data"
KNOWLEDGE_FILE = DATA_DIR / "topic_knowledge.json"

# DeepSeek API 配置 - 从环境变量读取，避免泄露
DEEPSEEK_API_KEY = os.environ.get("DEEPSEEK_API_KEY", "")
DEEPSEEK_API_URL = "https://api.deepseek.com/chat/completions"

app = Flask(__name__, template_folder=str(TEMPLATES_DIR))
app.config['JSON_AS_ASCII'] = False  # 支持中文JSON


# ============ 数据加载 ============

def load_knowledge():
    """加载选题知识库"""
    try:
        with open(KNOWLEDGE_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return {"topic_categories": []}


# ============ 路由 ============

@app.route("/")
def index():
    """首页 - 显示选题方向卡片"""
    knowledge = load_knowledge()
    categories = knowledge.get("topic_categories", [])
    return render_template("index.html", categories=categories, article_count=0)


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
    """生成文章 API - 调用 DeepSeek API"""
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

    # 构建 prompt
    prompt = f"""你是围绝经期科普公众号的 Agent Manager（主编）。请严格按照以下6步工作流执行：

## === 第1步：选题（Topic）===
- 方向：{category['name']} {category['icon']}
- 具体题目：{subtopic['title']}
- 切入角度：{subtopic['angle']}
- 难度：{subtopic['difficulty']}
- SWAN数据支撑：{subtopic['swan_data']}
- 关键词：{', '.join(category['keywords'])}

## === 第2步：调研（Research）===
请基于以下数据源的知识生成内容：
1. SWAN研究发现: {category['swan_findings']}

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
5. 关键词标签（5-8个）"""

    # 调用 DeepSeek API
    if not DEEPSEEK_API_KEY:
        return jsonify({"success": False, "error": "未配置 DeepSeek API Key，请在 Vercel 环境变量中设置 DEEPSEEK_API_KEY"})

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

        with urllib.request.urlopen(req, timeout=60) as response:
            result = json.loads(response.read().decode('utf-8'))
            article_content = result['choices'][0]['message']['content']

            if article_content:
                return jsonify({
                    "success": True,
                    "message": "文章已生成",
                    "content": article_content,
                    "title": subtopic['title']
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
    """文章列表页 - Vercel 版本提示"""
    return render_template("articles.html", articles=[])


@app.route("/article/<filename>")
def article_detail(filename):
    """文章详情页"""
    return redirect(url_for("articles_list"))


# ============ Vercel 入口 ============
# Vercel Python Runtime 需要这个
app.debug = False
