# 微信公众号自动发布接口指南

## 概述

本文档说明如何将 Agent 生成的文章自动发布到微信公众号草稿箱，实现"生成→审核→发布"的完整闭环。

## 方案对比

| 方案 | 难度 | 费用 | 稳定性 | 推荐度 |
|------|------|------|--------|--------|
| **微信公众号官方API** | 高 | 免费 | 高 | ⭐⭐⭐⭐⭐ |
| **第三方平台（微擎等）** | 中 | 付费 | 中 | ⭐⭐⭐ |
| **浏览器自动化（Playwright）** | 中 | 免费 | 低 | ⭐⭐ |
| **手动复制粘贴** | 低 | 免费 | 高 | ⭐⭐⭐⭐ |

## 推荐方案：微信公众号官方API

### 前提条件

1. **已注册微信公众号**（订阅号/服务号）
2. **已开通开发者模式**
3. **已获取 AppID 和 AppSecret**

### 接入步骤

#### 第1步：注册公众号

1. 访问 https://mp.weixin.qq.com/
2. 点击"立即注册" → 选择"订阅号"
3. 按提示填写信息，完成注册
4. 注意：个人只能注册订阅号，企业可注册服务号

#### 第2步：开通开发者模式

1. 登录公众号后台
2. 左侧菜单：开发 → 基本配置
3. 点击"成为开发者"（如果还没开通）
4. 记录 **AppID** 和 **AppSecret**

#### 第3步：获取 Access Token

```python
import requests

def get_access_token(appid, appsecret):
    """获取微信公众号 Access Token"""
    url = f"https://api.weixin.qq.com/cgi-bin/token"
    params = {
        "grant_type": "client_credential",
        "appid": appid,
        "secret": appsecret
    }
    response = requests.get(url, params=params)
    data = response.json()
    return data.get("access_token")

# 使用示例
APPID = "your_appid"
APPSECRET = "your_appsecret"
token = get_access_token(APPID, APPSECRET)
print(f"Access Token: {token}")
```

#### 第4步：上传封面图片

```python
import requests

def upload_image(access_token, image_path):
    """上传图片到微信素材库"""
    url = f"https://api.weixin.qq.com/cgi-bin/media/uploadimg"
    params = {"access_token": access_token}
    
    with open(image_path, "rb") as f:
        files = {"media": f}
        response = requests.post(url, params=params, files=files)
    
    data = response.json()
    return data.get("url")  # 返回图片URL
```

#### 第5步：创建草稿

```python
import requests
import json

def create_draft(access_token, title, content, thumb_media_id=None, digest=""):
    """
    创建图文消息草稿
    
    参数:
        access_token: 接口调用凭证
        title: 文章标题
        content: 文章内容（支持HTML）
        thumb_media_id: 封面图片素材ID（可选）
        digest: 文章摘要（可选）
    """
    url = f"https://api.weixin.qq.com/cgi-bin/draft/add"
    params = {"access_token": access_token}
    
    data = {
        "articles": [
            {
                "title": title,
                "content": content,
                "digest": digest,
                "thumb_media_id": thumb_media_id,
                "show_cover_pic": 1,
                "need_open_comment": 1,
                "only_fans_can_comment": 0
            }
        ]
    }
    
    response = requests.post(
        url,
        params=params,
        data=json.dumps(data, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json"}
    )
    
    return response.json()
```

#### 第6步：完整发布流程

```python
# wechat_publisher.py
import requests
import json
from pathlib import Path

class WeChatPublisher:
    def __init__(self, appid, appsecret):
        self.appid = appid
        self.appsecret = appsecret
        self.access_token = self._get_access_token()
    
    def _get_access_token(self):
        """获取Access Token"""
        url = "https://api.weixin.qq.com/cgi-bin/token"
        params = {
            "grant_type": "client_credential",
            "appid": self.appid,
            "secret": self.appsecret
        }
        response = requests.get(url, params=params)
        return response.json().get("access_token")
    
    def upload_image(self, image_path):
        """上传图片"""
        url = f"https://api.weixin.qq.com/cgi-bin/media/uploadimg"
        params = {"access_token": self.access_token}
        
        with open(image_path, "rb") as f:
            files = {"media": f}
            response = requests.post(url, params=params, files=files)
        
        return response.json().get("url")
    
    def create_draft(self, title, content, digest="", thumb_media_id=None):
        """创建草稿"""
        url = f"https://api.weixin.qq.com/cgi-bin/draft/add"
        params = {"access_token": self.access_token}
        
        # 将Markdown转换为HTML（简单转换）
        html_content = self._markdown_to_html(content)
        
        data = {
            "articles": [
                {
                    "title": title,
                    "content": html_content,
                    "digest": digest,
                    "thumb_media_id": thumb_media_id,
                    "show_cover_pic": 1,
                    "need_open_comment": 1,
                    "only_fans_can_comment": 0
                }
            ]
        }
        
        response = requests.post(
            url,
            params=params,
            data=json.dumps(data, ensure_ascii=False).encode("utf-8"),
            headers={"Content-Type": "application/json"}
        )
        
        return response.json()
    
    def _markdown_to_html(self, markdown_text):
        """简单Markdown转HTML"""
        import re
        
        html = markdown_text
        # 标题
        html = re.sub(r'^### (.+)$', r'<h3>\1</h3>', html, flags=re.MULTILINE)
        html = re.sub(r'^## (.+)$', r'<h2>\1</h2>', html, flags=re.MULTILINE)
        html = re.sub(r'^# (.+)$', r'<h1>\1</h1>', html, flags=re.MULTILINE)
        # 粗体
        html = re.sub(r'\*\*(.+?)\*\*', r'<strong>\1</strong>', html)
        # 段落
        html = re.sub(r'\n\n', '</p><p>', html)
        html = '<p>' + html + '</p>'
        
        return html


# 使用示例
if __name__ == "__main__":
    publisher = WeChatPublisher(
        appid="your_appid",
        appsecret="your_appsecret"
    )
    
    # 读取生成的文章
    with open("output/2026-05-29-hot_flashes.md", "r", encoding="utf-8") as f:
        content = f.read()
    
    # 创建草稿
    result = publisher.create_draft(
        title="潮热突然袭来？围绝经期最常见的信号",
        content=content,
        digest="约80%的围绝经期女性会经历潮热，这不是你的错..."
    )
    
    print(f"草稿创建结果: {result}")
```

## 与 Agent 集成

### 修改 daily_health.py

在文章生成后，添加自动发布到草稿箱的功能：

```python
# 在 daily_health.py 中添加
from wechat_publisher import WeChatPublisher

def publish_to_wechat(article_path, title, digest=""):
    """发布到微信公众号草稿箱"""
    # 从环境变量读取配置
    appid = os.environ.get("WECHAT_APPID")
    appsecret = os.environ.get("WECHAT_APPSECRET")
    
    if not appid or not appsecret:
        print("⚠️ 未配置微信公众号API，跳过发布")
        return False
    
    publisher = WeChatPublisher(appid, appsecret)
    
    with open(article_path, "r", encoding="utf-8") as f:
        content = f.read()
    
    result = publisher.create_draft(title, content, digest)
    
    if result.get("media_id"):
        print(f"✅ 已发布到微信公众号草稿箱")
        print(f"   草稿ID: {result['media_id']}")
        return True
    else:
        print(f"❌ 发布失败: {result.get('errmsg')}")
        return False
```

### 环境变量配置

创建 `.env` 文件：

```
WECHAT_APPID=your_appid_here
WECHAT_APPSECRET=your_appsecret_here
```

## 注意事项

1. **订阅号限制**：订阅号每天只能群发1条消息，但草稿箱没有限制
2. **内容审核**：微信有内容审核机制，医学内容需注意合规性
3. **图片规范**：封面图建议尺寸 900×383 像素
4. **原创声明**：可在发布时添加原创声明
5. **API调用频率**：注意不要超过微信API的调用频率限制

## 替代方案：手动发布

如果API接入太复杂，可以：

1. Agent 生成文章后保存到 `output/` 目录
2. 打开 `dashboard.html` 查看文章列表
3. 复制文章内容到微信公众号编辑器
4. 手动添加封面图和排版

## 下一步

1. 注册微信公众号
2. 获取 AppID 和 AppSecret
3. 配置环境变量
4. 测试发布功能
5. 完善自动发布流程

---

**文档版本**: v1.0
**更新日期**: 2026-05-29
**状态**: 待接入
