# sturdy-parakeet

一个用于自动收集全球政治、经济和人工智能新闻，并生成每周报告的工具。

## 目录

- `news_collector.py` - 收集新闻并生成报告
- `requirements.txt` - Python 依赖
- `.env.template` - 邮件发送环境变量模板
- `setup_cron.sh` - 推荐的 cron 安装脚本

## 快速开始

1. 安装依赖

```bash
python3 -m pip install -r requirements.txt
```

2. 复制环境变量模板并填写 Gmail 信息

```bash
cp .env.template .env
# 编辑 .env：EMAIL_FROM、EMAIL_TO、EMAIL_PASSWORD
```

3. 每日收集新闻

```bash
python3 news_collector.py collect
```

4. 生成并保存本周报告

```bash
python3 news_collector.py report
```

5. 发送邮件报告

```bash
python3 news_collector.py report --send-email
```

## 自动调度

推荐使用 cron：

- 每天 00:10 自动收集新闻
- 每周一 08:00 发送本周报告

可以运行 `bash setup_cron.sh` 来安装推荐的 cron 任务。

## 环境变量

- `EMAIL_FROM` - 发件邮箱
- `EMAIL_TO` - 收件邮箱
- `EMAIL_PASSWORD` - Gmail 应用专用密码
- `SMTP_SERVER` - SMTP 服务器，默认 `smtp.gmail.com`
- `SMTP_PORT` - SMTP 端口，默认 `587`
