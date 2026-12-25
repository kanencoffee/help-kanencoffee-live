#!/usr/bin/env python3
"""Sets each <lastmod> in sitemap.xml to the day that page's content last really changed.

Google reads these dates to decide what to look at again, and ignores them if they are not accurate.
So only a change a reader or Google would care about counts: the title, description, main text, links,
images or structured data. Styling, tracking code, the menu and the page footer do not.
Needs the full git history. Run from the repository root: python3 scripts/update_sitemap_dates.py
"""
import re, subprocess, sys
from html.parser import HTMLParser

SITE = 'https://help.kanencoffee.com/'
IGNORE = ('script', 'style', 'noscript', 'svg', 'nav', 'footer')

def git(*a):
    return subprocess.run(['git', *a], capture_output=True, text=True, check=True).stdout

class Content(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.body = False; self.skip = 0; self.keep = None; self.out = []
    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == 'meta' and (a.get('name') == 'description' or a.get('name') == 'robots'):
            self.out.append('meta ' + (a.get('content') or ''))
        if tag == 'link' and a.get('rel') == 'canonical':
            self.out.append('canonical ' + (a.get('href') or ''))
        if tag == 'title' or (tag == 'script' and a.get('type') == 'application/ld+json'):
            self.keep = tag
        elif tag in IGNORE:
            self.skip += 1
        if tag == 'body': self.body = True
        if self.body and not self.skip:
            if tag == 'a': self.out.append('link ' + (a.get('href') or ''))
            if tag in ('img', 'iframe', 'video', 'source'): self.out.append('media ' + (a.get('src') or a.get('data-src') or ''))
    def handle_endtag(self, tag):
        if tag == self.keep: self.keep = None
        elif tag in IGNORE and self.skip: self.skip -= 1
    def handle_data(self, d):
        if self.keep or (self.body and not self.skip and d.strip() != 'Skip to content'): self.out.append(d)

def content(path, text):
    if not path.endswith('.html'): return text
    p = Content(); p.feed(text); p.close()
    return re.sub(r'\s+', ' ', ' '.join(p.out)).strip()

def last_change(path):
    """Day of the newest commit that changed the page's content."""
    log = [l.split() for l in git('log', '--first-parent', '--format=%H %cs', '--', path).splitlines()]
    if not log: return None
    def at(sha):
        r = subprocess.run(['git', 'show', f'{sha}:{path}'], capture_output=True, text=True)
        return content(path, r.stdout) if r.returncode == 0 else None
    now = at(log[0][0]); day = log[0][1]
    for sha, d in log[1:]:
        if at(sha) != now: break
        day = d
    return day

def main():
    if git('rev-parse', '--is-shallow-repository').strip() == 'true':
        sys.exit('The full git history is needed (fetch-depth: 0).')
    xml = open('sitemap.xml', encoding='utf-8').read(); changed = 0
    def fix(m):
        nonlocal changed
        loc = m[2]
        if not loc.startswith(SITE): return m[0]
        day = last_change(loc[len(SITE):] or 'index.html')
        if not day: sys.exit(f'{loc} is in sitemap.xml but its file is not in the repository.')
        if day != m[4]: changed += 1; print(f'{m[4]} -> {day}  {loc}')
        return m[1] + loc + m[3] + day + m[5]
    new = re.sub(r'(<loc>)([^<]+)(</loc>\s*<lastmod>)([^<]*)(</lastmod>)', fix, xml)
    if new != xml: open('sitemap.xml', 'w', encoding='utf-8').write(new)
    print(f'{changed} dates updated')

if __name__ == '__main__': main()
