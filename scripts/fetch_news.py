import os
import requests
import json
from datetime import datetime
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
import subprocess

# 配置
NEWSAPI_KEY = os.getenv('NEWSAPI_KEY')
RECIPIENT_EMAIL = os.getenv('RECIPIENT_EMAIL')
SENDGRID_API_KEY = os.getenv('SENDGRID_API_KEY')

CATEGORIES = {
    'AI': ['artificial intelligence', 'machine learning', 'ChatGPT', 'GPT', 'deep learning', 'LLM', 'neural network', 'AI'],
    'Politics': ['politics', 'government', 'election', 'parliament', 'congress', 'diplomatic', 'politics'],
    'Economy': ['economy', 'finance', 'market', 'inflation', 'GDP', 'trade', 'commerce', 'economy'],
    'Investment': ['investment', 'stock market', 'cryptocurrency', 'Bitcoin', 'trading', 'stock']
}

# 创建日志目录
os.makedirs('logs', exist_ok=True)

def fetch_news(query, max_articles=100):
    """从 NewsAPI 获取新闻"""
    url = "https://newsapi.org/v2/everything"
    params = {
        'q': query,
        'sortBy': 'publishedAt',
        'language': 'en',
        'pageSize': max_articles,
        'apiKey': NEWSAPI_KEY
    }
    
    try:
        response = requests.get(url, params=params, timeout=10)
        response.raise_for_status()
        return response.json().get('articles', [])
    except Exception as e:
        print(f"Error fetching news for '{query}': {e}")
        return []

def score_article(article):
    """计算文章重要度评分"""
    score = 0
    
    # 优先级：标题权重更高
    title = (article.get('title') or '').lower()
    description = (article.get('description') or '').lower()
    
    for category, keywords in CATEGORIES.items():
        for keyword in keywords:
            if keyword.lower() in title:
                score += 10
            elif keyword.lower() in description:
                score += 5
    
    # 时间因素：越新的文章越高分
    try:
        published = datetime.fromisoformat(article.get('publishedAt', '').replace('Z', '+00:00'))
        hours_ago = (datetime.now(published.tzinfo) - published).total_seconds() / 3600
        score += max(0, 10 - hours_ago / 2)
    except:
        pass
    
    return score

def categorize_articles(articles):
    """将文章分类"""
    categorized = {cat: [] for cat in CATEGORIES}
    
    for article in articles:
        if not article.get('title') or not article.get('description'):
            continue
        
        text = (article.get('title', '') + ' ' + article.get('description', '')).lower()
        found = False
        
        for category, keywords in CATEGORIES.items():
            for keyword in keywords:
                if keyword.lower() in text:
                    categorized[category].append(article)
                    found = True
                    break
            if found:
                break
    
    return categorized

def generate_html_email(categorized_articles):
    """生成 HTML 格式的邮件"""
    current_date = datetime.now().strftime('%Y年%m月%d日')
    
    html = f"""
    <html>
        <head>
            <meta charset="UTF-8">
            <style>
                body {{
                    font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
                    background-color: #f5f5f5;
                    padding: 20px;
                }}
                .container {{
                    max-width: 800px;
                    margin: 0 auto;
                    background-color: white;
                    border-radius: 8px;
                    box-shadow: 0 2px 8px rgba(0,0,0,0.1);
                    padding: 30px;
                }}
                .header {{
                    text-align: center;
                    border-bottom: 3px solid #2196F3;
                    padding-bottom: 20px;
                    margin-bottom: 30px;
                }}
                .header h1 {{
                    color: #333;
                    margin: 0;
                    font-size: 28px;
                }}
                .header p {{
                    color: #999;
                    margin: 5px 0 0 0;
                    font-size: 14px;
                }}
                .category {{
                    margin-bottom: 30px;
                    page-break-inside: avoid;
                }}
                .category-title {{
                    background-color: #2196F3;
                    color: white;
                    padding: 10px 15px;
                    border-radius: 4px;
                    font-size: 18px;
                    font-weight: bold;
                    margin-bottom: 15px;
                    display: inline-block;
                }}
                .article {{
                    margin-bottom: 20px;
                    padding: 15px;
                    background-color: #f9f9f9;
                    border-left: 4px solid #2196F3;
                    border-radius: 4px;
                }}
                .article-title {{
                    font-size: 16px;
                    font-weight: bold;
                    color: #2196F3;
                    margin-bottom: 8px;
                }}
                .article-title a {{
                    text-decoration: none;
                    color: #2196F3;
                }}
                .article-title a:hover {{
                    text-decoration: underline;
                }}
                .article-description {{
                    color: #555;
                    font-size: 14px;
                    line-height: 1.6;
                    margin-bottom: 8px;
                }}
                .article-meta {{
                    font-size: 12px;
                    color: #999;
                    border-top: 1px solid #eee;
                    padding-top: 8px;
                }}
                .source {{
                    color: #2196F3;
                    font-weight: bold;
                    margin-right: 10px;
                }}
                .time {{
                    color: #999;
                }}
                .footer {{
                    margin-top: 30px;
                    padding-top: 20px;
                    border-top: 1px solid #eee;
                    text-align: center;
                    color: #999;
                    font-size: 12px;
                }}
                .stats {{
                    background-color: #e3f2fd;
                    padding: 15px;
                    border-radius: 4px;
                    margin-bottom: 20px;
                    text-align: center;
                }}
            </style>
        </head>
        <body>
            <div class="container">
                <div class="header">
                    <h1>🦜 每日新闻摘要</h1>
                    <p>{current_date}</p>
                </div>
    """
    
    total_articles = 0
    
    for category, articles in categorized_articles.items():
        if not articles:
            continue
        
        # 按重要度排序并限制数量
        sorted_articles = sorted(articles, key=score_article, reverse=True)[:5]
        total_articles += len(sorted_articles)
        
        html += f"""
        <div class="category">
            <div class="category-title">{category} ({len(sorted_articles)})</div>
        """
        
        for article in sorted_articles:
            title = article.get('title', 'N/A')
            description = article.get('description', '')[:150] + '...'
            url = article.get('url', '#')
            source = article.get('source', {}).get('name', 'Unknown')
            published_at = article.get('publishedAt', 'N/A')
            
            html += f"""
            <div class="article">
                <div class="article-title">
                    <a href="{url}" target="_blank">{title}</a>
                </div>
                <div class="article-description">{description}</div>
                <div class="article-meta">
                    <span class="source">📰 {source}</span>
                    <span class="time">⏰ {published_at}</span>
                </div>
            </div>
            """
        
        html += "</div>"
    
    html += f"""
    <div class="stats">
        <strong>📊 本期摘要：共 {total_articles} 篇新闻</strong>
    </div>
    <div class="footer">
        <p>由鹦鹉螺日报系统自动生成 | 每日北京时间 08:00 准时发送</p>
    </div>
            </div>
        </body>
    </html>
    """
    
    return html, total_articles

def send_email_via_sendgrid(subject, html_content):
    """通过 SendGrid 发送邮件"""
    url = "https://api.sendgrid.com/v3/mail/send"
    headers = {
        "Authorization": f"Bearer {SENDGRID_API_KEY}",
        "Content-Type": "application/json",
    }
    
    data = {
        "personalizations": [{"to": [{"email": RECIPIENT_EMAIL}]}],
        "from": {"email": "noreply@dailynews.bot", "name": "🦜 鹦鹉螺日报"},
        "subject": subject,
        "content": [{"type": "text/html", "value": html_content}],
    }
    
    try:
        response = requests.post(url, json=data, headers=headers)
        if response.status_code == 202:
            print(f"✅ 邮件已发送到 {RECIPIENT_EMAIL}")
            return True
        else:
            print(f"❌ 发送失败: {response.text}")
            return False
    except Exception as e:
        print(f"❌ 邮件发送错误: {e}")
        return False

def main():
    print("🦜 开始生成每日新闻摘要...")
    print(f"📅 时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    
    all_articles = []
    
    # 从各个分类获取新闻
    for category, keywords in CATEGORIES.items():
        print(f"\n📚 正在获取 {category} 新闻...")
        for keyword in keywords:
            articles = fetch_news(keyword, max_articles=50)
            all_articles.extend(articles)
            print(f"  ✓ {keyword}: 获取 {len(articles)} 篇")
    
    # 去重
    unique_articles = []
    seen_titles = set()
    for article in all_articles:
        title = article.get('title', '')
        if title not in seen_titles and title:
            unique_articles.append(article)
            seen_titles.add(title)
    
    print(f"\n📊 总共获取 {len(all_articles)} 篇新闻，去重后 {len(unique_articles)} 篇")
    
    # 分类
    categorized = categorize_articles(unique_articles)
    
    # 生成 HTML 邮件
    html_content, total = generate_html_email(categorized)
    
    # 保存日报到文件
    log_file = f"logs/news_{datetime.now().strftime('%Y%m%d')}.html"
    with open(log_file, 'w', encoding='utf-8') as f:
        f.write(html_content)
    print(f"\n📄 日报已保存到 {log_file}")
    
    # 发送邮件
    subject = f"🦜 每日新闻摘要 - {datetime.now().strftime('%Y年%m月%d日')} ({total} 篇)"
    send_email_via_sendgrid(subject, html_content)
    
    print("\n✅ 任务完成！")

if __name__ == "__main__":
    main() 
