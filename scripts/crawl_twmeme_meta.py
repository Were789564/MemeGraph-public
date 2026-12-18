"""Polite crawl of TWmeme meme-page metadata (text only) from sitemap.
Usage: python3 -I scripts/crawl_twmeme_meta.py <sitemap.xml | urls.txt> <out.jsonl>
"""
import sys, re, json, html, time, urllib.request
SITEMAP, OUT = sys.argv[1], sys.argv[2]
# accepts a sitemap (<loc>...</loc>) or any text with pasted meme URLs, one or many per line
urls = list(dict.fromkeys(re.findall(r'https://tw-meme\.com/meme/[0-9a-f-]{36}', open(SITEMAP, encoding='utf8').read())))
done = set()
try:
    done = {json.loads(l)['source_url'] for l in open(OUT, encoding='utf8')}
except FileNotFoundError:
    pass
def text(s):
    s = re.sub(r'<script.*?</script>|<style.*?</style>', '', s, flags=re.S)
    return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', s))).strip()
with open(OUT, 'a', encoding='utf8') as f:
    for i, u in enumerate(urls):
        if u in done: continue
        try:
            req = urllib.request.Request(u, headers={'User-Agent': 'Mozilla/5.0 (course research; non-commercial)'})
            page = urllib.request.urlopen(req, timeout=20).read().decode('utf8', 'replace')
            ld = [json.loads(m) for m in re.findall(r'<script type="application/ld\+json">(.*?)</script>', page, flags=re.S)]
            img = next((d for d in ld if d.get('@type') == 'ImageObject'), {})
            body = text(page)
            guide = re.search(r'推薦聊天場合與使用指南(.*?)📅', body)
            vis = re.search(r'視覺語意解析：(.*?)📅', body)
            tags = re.findall(r'#(\S+)', body.split('📖 迷因指南')[-1].split('複製連結')[0])
            rec = dict(source_url=u, source_id=u.rsplit('/', 1)[1], title=img.get('name'),
                       source_image_url=img.get('contentUrl'), date=img.get('datePublished'),
                       guide=guide.group(1).strip() if guide else None,
                       visual=vis.group(1).strip() if vis else None, tags=tags)
            f.write(json.dumps(rec, ensure_ascii=False) + '\n'); f.flush()
        except Exception as e:
            print('ERR', u, e, file=sys.stderr)
        time.sleep(1.0)
        if i % 100 == 0: print(i, file=sys.stderr, flush=True)
