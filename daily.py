"""Build one portable HTML issue. No API keys or third-party packages required."""
import html
import hashlib
import json
import re
import sys
import tempfile
import subprocess
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode

ROOT = Path(__file__).resolve().parent
TOPICS = json.loads((ROOT / 'topics.json').read_text())
CST = timezone(timedelta(hours=8))
# Publisher, feed, first-party release
FEEDS = [
    ("Apple 中国", "https://www.apple.com.cn/newsroom/rss-feed.rss", True),
    ("OpenAI", "https://openai.com/news/rss.xml", True),
    ("Google", "https://blog.google/rss/", True),
    ("少数派", "https://sspai.com/feed", False),
    ("IT之家", "https://www.ithome.com/rss/", False),
    ("cnBeta", "https://www.cnbeta.com.tw/backend.php", False),
]
# Match the editorial angle to the subject. Specific patterns beat broad categories.
ANGLES = [
    (r"视频|影像|相机|照片|画面|图像|video|image|自拍", "画面变化可以直接做成前后对照。", "先给两秒成片，再把同一素材的原版和结果并排。最后说清哪些设备能用。"),
    (r"机器人|机械臂|无人机|robot", "机器能做到哪一步，镜头比参数更有说服力。", "把动作拆成感知、判断和执行。定格最难的一步，区分现场演示和日常可用。"),
    (r"测试|提升|降低|节省|效率|性能|倍|更快", "数字能制造反差，关键在于比较条件。", "把基准值、测试条件和结果放在同一张图里。只展示有出处的数字，注明适用范围。"),
    (r"智能|AI|GPT|Gemini|Claude|Grok|DeepSeek|Codex|模型|agent", "把新能力放进日常任务，观众更容易判断自己用不用得上。", "挑一个实际任务，给出相同输入，对比新旧做法。标出开放范围和一个仍需人工检查的步骤。"),
    (r"发现|研究|太空|星球|地球|科学|材料|月球", "从一个具体的观察结果切入，可以让观众先猜原因。", "先展示观察到的现象，再画出可能的解释。把实验条件和还没证实的推测分开。"),
    (r"手机|应用|输入法|功能|设置|工具|App", "观众可以对照自己的设备判断是否值得试。", "从最常遇到的操作开始，录下关键一步。最后列出支持的版本和限制。"),
    (r".", "从事件前后的变化切入，观众能直接看到影响。", "用两张图讲清变化前后，再选一个受影响的人，说明具体改变了哪一步。"),
]


def clean(text):
    return ' '.join(html.unescape(re.sub(r'<[^>]+>', ' ', text or '')).split())


def read_feed(xml, source, official, now):
    root = ET.fromstring(xml)
    if root.tag.split('}')[-1] not in {'rss', 'feed'}:
        raise ValueError('不是 RSS 或 Atom')
    for item in (root.findall('.//{*}item') or root.findall('{*}entry'))[:100]:
        def field(key):
            return item.findtext('{*}' + key) or ''
        link = item.find('{*}link')
        url = (field('link') or link.get('href', '')).strip() if link is not None else ''
        if not url.startswith('https://') or not urlsplit(url).hostname:
            continue
        try:
            when = (parsedate_to_datetime(field('pubDate')) if field('pubDate')
                    else datetime.fromisoformat((field('published') or field('updated')).replace('Z', '+00:00')))
            age = (now - when).total_seconds() / 86400
        except (TypeError, ValueError, OverflowError):
            continue
        title = clean(field('title'))
        if not 0 <= age < 8 or not 6 <= len(title) <= 115:
            continue
        if re.search(r'风波|争议|离婚|婚外|起诉|监管|罚款|政治|选举|军方|军用|内幕|股市|股东|人事|传闻|匿名|身亡|指控|优惠|直降|开售|补贴|预售|降价|股价|涨价|融资|财报|汇总|谣传|消息称|爆料|据传|早报|疑似|/prime/|致辞|疗效|算命|裁员|漏洞|安全限制|绕过', title + url):
            continue
        ai = re.search(r'\bAI\b|人工智能|智能体|大模型|ChatGPT|GPT-|Gemini|Claude|Codex|机器学习|Grok|DeepSeek|神经网络|生成式', title, re.I)
        if source in ('Google', 'OpenAI') and not (ai and re.search('introduc|launch|available|releas|video|image|update',title,re.I)):
            continue
        if source in ('Google', 'OpenAI'):
            title = re.sub('^Introducing ', source+' 推出 ',title)
        science = re.search(r'研究人员|科学家|太空|天文|月球|行星|宇宙|海洋|物理学|动物|材料|恐龙|天体|卫星|化石|鳄类', title)
        practical = re.search(r'如何|怎么|工具|输入法|指南|教程|技巧|自拍|应用|功能|设置',title)
        cat = 'AI 前沿' if ai else '科学趣闻' if science else '数字生活' if practical else '新鲜事'
        _, why, angle = next(a for a in ANGLES if re.search(a[0],title,re.I))
        fact = clean(field('description') or field('summary') or field('content'))
        fact = re.sub(r'^IT之家\s*\d+\s*月\s*\d+\s*日消息[，： ]*', '', fact)
        fact = re.split(r'(?<=[。！？])|(?<=\.) ', fact)[0]
        if len(fact) > 125 or len(fact.split()) > 22 or fact in title or re.search('hero image|^a photo of', fact, re.I):
            fact = ''
        interest = bool(re.search('首次|第一次|竟|首个|为什么|如何|挑战|发现|突破|视频|复活|拍摄|自拍|video|image',title,re.I))
        score = 8 - age + 5*official + 3*interest + 2*bool(practical) + bool(fact) + bool(ai or science)
        yield dict(title=title, category=cat, source=source, url=url, date=str(when.astimezone(CST).date()),
                   kind='官方发布' if official else '媒体线索', fact=fact, why=why, angle=angle, score=score)


def collect(feed, now):
    name, url, official = feed
    try:
        # A real file lets curl truncate partial responses before a retry.
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'feed.xml'
            subprocess.run([
                'curl', '-fsSL', '--proto', '=https', '--max-time', '35', '--retry', '2',
                '--max-filesize', '4000000', '-o', str(path), url
            ], check=True)
            data = path.read_bytes()
        return list(read_feed(data, name, official, now))
    except (OSError, ValueError, ET.ParseError, subprocess.CalledProcessError) as err:
        print(f'{name} 获取失败: {err}', file=sys.stderr)
        return None


def distinct(rows):
    seen, fingerprints = set(), []
    for row in sorted(rows, key=lambda x: -x['score']):
        url = row['url'].split('?')[0]
        title = re.sub(r'\W', '', row['title'].lower())
        grams = {title[i:i+2] for i in range(len(title)-1)}
        if url in seen or any(len(g & grams) / max(1,min(len(g),len(grams))) >= .55 for g in fingerprints):
            continue
        seen.add(url)
        fingerprints.append(grams)
        yield row


def select(rows, day):
    # Reserve room for two different evergreen subjects. Rotate independently of news volume.
    library = TOPICS['evergreen']
    offset = day.toordinal()
    groups = [[x for x in library if x['category'] == cat] for cat in ('科学趣闻', '生活妙招')]
    rotating = []
    for i in range(max(map(len, groups))):
        for group in groups:
            if i < len(group):
                rotating.append(dict(group[(offset+i) % len(group)], kind='常青知识', date=''))
    fresh = []
    for item in distinct(rows):
        if sum(x['source'] == item['source'] for x in fresh) < 4:
            fresh.append(item | TOPICS['notes'].get(item['url'], {}))
    lead = fresh[0]
    picks = [lead, *rotating[:2]]
    picks.extend(fresh[1:3] + rotating[2:4] + fresh[3:])
    if len(picks) < 10:
        picks += rotating[4:4+10-len(picks)]
    return picks[:15]


def build():
    now = datetime.now(CST)
    with ThreadPoolExecutor(max_workers=len(FEEDS)) as pool:
        batches = list(pool.map(lambda f: collect(f, now), FEEDS))
    rows = [row for batch in batches if batch for row in batch]
    if not rows:
        sys.exit('没有有效的近期动态，停止部署并保留上期网页。')
    items = select(rows, now.date())
    for item in items:
        item.pop('score', None)
        print(item['category'], item['source'], item['title'])
    issue = dict(updated=now.strftime('%Y-%m-%d %H:%M'), items=items,
                 missing=[f[0] for f,b in zip(FEEDS,batches) if b is None])
    render(issue)


def item_id(item):
    """Stable source identity; query parameters may identify different articles."""
    if item.get('id'):
        return item['id']
    parts = urlsplit(item['url'])
    query = [(k, v) for k, v in parse_qsl(parts.query, keep_blank_values=True)
             if not k.lower().startswith('utm_') and k.lower() not in {'fbclid', 'gclid'}]
    canonical = urlunsplit((parts.scheme.lower(), parts.netloc.lower(), parts.path,
                           urlencode(sorted(query)), ''))
    return 'news-' + hashlib.sha256(canonical.encode()).hexdigest()[:32]


def render(issue):
    updated = datetime.strptime(issue['updated'], '%Y-%m-%d %H:%M').replace(tzinfo=CST)
    issue = dict(issue, schemaVersion=1, issueId=updated.strftime('%Y%m%d-%H%M'),
                 updatedAt=updated.isoformat(),
                 items=[dict(item, id=item_id(item), script=item.get('script', ''))
                        for item in issue['items']])
    if len({item['id'] for item in issue['items']}) != len(issue['items']):
        raise ValueError('选题 ID 重复，停止发布')
    data = json.dumps(issue, ensure_ascii=False).replace('<', r'\u003c')
    page = (ROOT/'site/index.html').read_text()
    for filename in ('style.css', 'app.js'):
        page = page.replace('{{'+filename+'}}', (ROOT/'site'/filename).read_text())
    out = ROOT / 'dist'
    out.mkdir(exist_ok=True)
    (out/'index.html').write_text(page.replace('{{issue}}', data))
    (out/'issue.json').write_text(data, encoding='utf-8')
    (ROOT/'issue.json').write_text(data)


if __name__ == '__main__':
    build()
