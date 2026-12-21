"""Send a Feishu text digest only after a successful Pages deployment."""
import base64
import hashlib
import hmac
import json
import os
import re
import time
import urllib.request
from pathlib import Path


def message(issue, page, secret='', timestamp=None):
    lines = [f"拾知 · {issue['updated'][:10]} 选题早报"]
    for n, item in enumerate(issue['items'][:3], 1):
        lines.extend(['', f"{n}. {item['title']}", item['why']])
    lines.extend(['', f"查看全部 {len(issue['items'])} 条选题", page])
    body = {'msg_type': 'text', 'content': {'text': '\n'.join(lines)}}
    if secret:
        stamp = str(timestamp or int(time.time()))
        key = f'{stamp}\n{secret}'.encode()
        signature = hmac.new(key, b'', hashlib.sha256).digest()
        body.update(timestamp=stamp, sign=base64.b64encode(signature).decode())
    return body


def send():
    url = os.getenv('FEISHU_WEBHOOK', '').strip()
    if not url:
        print('未配置飞书，跳过推送。')
        return
    if not re.fullmatch(r'https://open\.feishu\.cn/open-apis/bot/v2/hook/[\w-]+', url):
        raise SystemExit('请检查飞书自定义机器人的 Webhook 地址。')
    issue = json.loads(Path('issue.json').read_text())
    body = message(issue, os.environ['PAGE_URL'], os.getenv('FEISHU_SECRET', '').strip())
    request = urllib.request.Request(url, json.dumps(body).encode(), {'Content-Type':'application/json'})
    try:
        with urllib.request.urlopen(request, timeout=15) as res:
            result = json.load(res)
    except (OSError, ValueError):
        raise SystemExit('未能确认推送结果，请检查飞书群后再决定是否重试。') from None
    code = result.get('code', result.get('StatusCode'))
    if code != 0:
        raise SystemExit(f'飞书返回错误 {code}，请核对签名、群权限及关键词。')
    print('已发送飞书早报。')


if __name__ == '__main__':
    send()
