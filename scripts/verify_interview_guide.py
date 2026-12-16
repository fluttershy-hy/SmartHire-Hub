"""Validate guide facts/source snapshots and exercise its offline UI in Chromium.

Requires playwright and Chromium. Example:
  python scripts/verify_interview_guide.py --browser-path /usr/bin/chromium
"""
from pathlib import Path
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from html.parser import HTMLParser
import argparse
import html
import json
import re
import tempfile
import threading
from playwright.sync_api import sync_playwright, expect

ROOT=Path(__file__).resolve().parents[1]
GUIDE=ROOT/'docs/interview-guide.html'

class Structure(HTMLParser):
    def __init__(self):
        super().__init__();self.ids=[];self.anchors=[];self.external_assets=[]
    def handle_starttag(self,tag,attrs):
        attrs=dict(attrs)
        if 'id' in attrs:self.ids.append(attrs['id'])
        if tag=='a' and attrs.get('href','').startswith('#'):self.anchors.append(attrs['href'][1:])
        if tag in {'script','link','img'}:
            value=attrs.get('src') or attrs.get('href') or ''
            if value.startswith(('http:','https:','//')):self.external_assets.append(value)

class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self,*args):pass


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--browser-path')
    parser.add_argument('--output-dir',default=str(Path(tempfile.gettempdir())/'smarthire-guide-checks'))
    args=parser.parse_args();out=Path(args.output_dir);out.mkdir(parents=True,exist_ok=True)
    source=GUIDE.read_text();structure=Structure();structure.feed(source)
    assert len(structure.ids)==len(set(structure.ids))
    assert all(a in structure.ids for a in structure.anchors)
    assert not structure.external_assets,structure.external_assets
    qa,_=json.JSONDecoder().raw_decode(source.split('const qaData = ',1)[1])
    assert len(qa)==72 and len({q['question'] for q in qa})==72
    assert all(q['chapter'] in structure.ids for q in qa)
    snippets=0
    for match in re.finditer(r'<details class="source"><summary>阅读代码 · (.*?) · L(\d+)</summary><pre><code>(.*?)</code></pre></details>',source,re.S):
        lines=(ROOT/match[1]).read_text().splitlines()
        for row in html.unescape(match[3]).splitlines():
            parsed=re.match(r'^\s*(\d+)(?:  (.*))?$',row);assert parsed,(match[1],row)
            number,text=parsed.groups();assert lines[int(number)-1].rstrip()==(text or ''),(match[1],number)
        snippets+=1
    assert snippets==27
    cache=json.loads((ROOT/'docs/evaluations/recruitment-cache-results.json').read_text())
    assert sum(row['requests'] for row in cache['measurements'])==218482
    assert cache['passedChecks']==cache['totalChecks']==8
    checks=['static anchors, 72 questions, 27 exact source snapshots and saved report facts']
    handler=partial(QuietHandler,directory=str(ROOT/'docs'))
    server=ThreadingHTTPServer(('127.0.0.1',0),handler)
    threading.Thread(target=server.serve_forever,daemon=True).start()
    url=f'http://127.0.0.1:{server.server_port}/interview-guide.html'
    errors=[]
    try:
        with sync_playwright() as playwright:
            options={'headless':True}
            if args.browser_path:options['executable_path']=args.browser_path
            browser=playwright.chromium.launch(**options)
            context=browser.new_context(viewport={'width':1440,'height':1000})
            page=context.new_page();page.on('pageerror',lambda error:errors.append(str(error)))
            page.goto(url)
            expect(page.locator('.chapter')).to_have_count(18)
            expect(page.locator('.qa-card')).to_have_count(72)
            expect(page.locator('.hero-foot')).to_contain_text('18 个章节 · 72 道追问')
            expect(page.locator('#current-scenario-body tr')).to_have_count(17)
            page.locator('[data-component="redis"]').click()
            expect(page.locator('#component-detail')).to_contain_text('最终一致')
            page.locator('[data-component="worker"]').click()
            expect(page.locator('#component-detail')).to_contain_text('generation')
            checks.append('current metadata, embedded scenario table and architecture')
            expect(page.locator('#score-total')).to_have_text('76.25')
            page.locator('#demo-role').select_option('employee');page.locator('#plan-create').click()
            expect(page.locator('#plan-result')).to_contain_text('缺少排期权限')
            page.locator('#demo-role').select_option('hr');page.locator('#plan-create').click()
            page.locator('#demo-time').fill('14:00');page.locator('#demo-candidate').fill('另一个候选人')
            page.locator('#plan-confirm').click();expect(page.locator('#plan-result')).to_contain_text('10:00')
            page.locator('#plan-replay').click();expect(page.locator('#plan-count')).to_have_text('1')
            page.locator('#plan-reset').click();page.locator('#plan-create').click()
            page.locator('#demo-version').fill('99');page.locator('#plan-confirm').click()
            expect(page.locator('#plan-result')).to_contain_text('版本不一致')
            page.locator('#demo-version').fill('1');page.locator('#demo-expired').check();page.locator('#plan-confirm').click()
            expect(page.locator('#plan-result')).to_contain_text('已过期')
            checks.append('score, approval identity/version/expiry and replay')
            page.locator('#overlap-start').fill('660');expect(page.locator('#overlap-result')).to_contain_text('可衔接')
            page.locator('#overlap-buffer').select_option('10');expect(page.locator('#overlap-result')).to_contain_text('资源冲突')
            for _ in range(6):page.locator('#race-next').click()
            expect(page.locator('#race-next')).to_be_disabled();checks.append('overlap and resource lock sequence')
            page.locator('#async-takeover').click();page.locator('#async-old').click()
            expect(page.locator('#async-demo-result')).to_contain_text('generation')
            page.locator('#async-current').click();expect(page.locator('#async-demo-count')).to_have_text('1')
            page.locator('#async-current').click();expect(page.locator('#async-demo-result')).to_contain_text('不会重复发布')
            page.locator('#async-reset').click();page.locator('#async-replace').click()
            expect(page.locator('#async-demo-state')).to_contain_text('SUPERSEDED')
            page.locator('#async-old').click();expect(page.locator('#async-demo-result')).to_contain_text('旧任务或输入版本')
            page.locator('#async-latest').click();page.locator('#async-current').click()
            expect(page.locator('#async-demo-count')).to_have_text('1')
            checks.append('old Worker generation, duplicate publish and latest-input simulation')
            page.locator('#cache-old').click();expect(page.locator('#cache-demo-state')).to_contain_text('Redis data=10')
            page.locator('#cache-write').click();page.locator('#cache-old').click()
            expect(page.locator('#cache-demo-result')).to_contain_text('拒绝旧回填')
            expect(page.locator('#cache-demo-state')).to_contain_text('Redis data=未命中')
            page.locator('#cache-fresh').click();expect(page.locator('#cache-demo-state')).to_contain_text('Redis data=11')
            page.locator('#cache-old').click();expect(page.locator('#cache-demo-state')).to_contain_text('Redis data=11')
            checks.append('commit invalidation and stale cache fill simulation')
            for topic in ['异步任务','Redis 缓存','本地运行']:
                page.locator('#qa-topic').select_option(topic)
                expect(page.locator('.qa-card:visible')).to_have_count(sum(item['topic']==topic for item in qa))
            page.locator('#random-question').click();expect(page.locator('.qa-card:visible')).to_have_count(1)
            page.locator('#show-all-answers').click();expect(page.locator('.qa-card:visible')).to_have_attribute('open','')
            page.locator('#search').fill('epoch');expect(page.locator('#search-results button').first).to_be_visible()
            page.locator('#search').fill('not-found-unique-token');expect(page.locator('#search-results')).to_contain_text('没有匹配')
            page.locator('#search').fill('');checks.append('new quiz topic filters, random answer and search')
            page.locator('#recruitment-cache .mastery input').check();page.reload()
            expect(page.locator('#progress-label')).to_contain_text('1 / 18')
            expect(page.locator('#recruitment-cache .mastery input')).to_be_checked()
            checks.append('progress persistence after new chapters')
            context.set_offline(True)
            page.locator('#cache-write').click();page.locator('#cache-old').click()
            expect(page.locator('#cache-demo-result')).to_contain_text('拒绝旧回填')
            page.locator('#qa-topic').select_option('Redis 缓存')
            expect(page.locator('.qa-card:visible')).to_have_count(12)
            context.set_offline(False);checks.append('offline interactions without external assets')
            page.evaluate('window.scrollTo(0,0)');page.screenshot(path=str(out/'desktop.png'))
            page.locator('#resume-async').scroll_into_view_if_needed();page.screenshot(path=str(out/'async.png'))
            mobile=browser.new_page(viewport={'width':390,'height':844})
            mobile.on('pageerror',lambda error:errors.append(str(error)));mobile.goto(url)
            mobile.locator('#menu-toggle').click();expect(mobile.locator('#sidebar')).to_have_class('sidebar mobile-open')
            mobile.locator('nav a[href="#local-run"]').click();expect(mobile.locator('#sidebar')).to_have_class('sidebar')
            mobile.locator('#async-takeover').click();mobile.locator('#async-old').click()
            expect(mobile.locator('#async-demo-result')).to_contain_text('generation')
            assert mobile.evaluate('document.documentElement.scrollWidth')<=390
            mobile.evaluate('window.scrollTo(0,0)');mobile.screenshot(path=str(out/'mobile.png'))
            before_print=page.locator('.qa-card').first.get_attribute('open')
            page.evaluate("window.dispatchEvent(new Event('beforeprint'))")
            expect(page.locator('.qa-card').first).to_have_attribute('open','')
            page.evaluate("window.dispatchEvent(new Event('afterprint'))")
            assert page.locator('.qa-card').first.get_attribute('open')==before_print
            page.emulate_media(media='print');expect(page.locator('#sidebar')).to_be_hidden()
            page.emulate_media(media='screen');checks.append('mobile menu, new simulation, no horizontal overflow and print layout')
            assert not errors,errors;browser.close()
    finally:
        server.shutdown();server.server_close()
    result={'chapters':18,'questions':72,'interactivePanels':6,'sourceSnippets':snippets,'passed':True,'checks':checks,'scriptErrors':errors,'scope':'documentation UI only; does not rerun Java, model or performance benchmarks'}
    (out/'results.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps(result,ensure_ascii=False))

if __name__=='__main__':main()
