from __future__ import annotations
import argparse, csv, hashlib, json, re, time, unicodedata
from datetime import datetime
from pathlib import Path
from urllib.parse import urljoin, urlparse, parse_qs
from zoneinfo import ZoneInfo
import fitz
import requests
from bs4 import BeautifulSoup
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'docs/data'
BASE = 'https://www.cs.nycu.edu.tw'
GROUPS = {'cs':'資科工甲組','net':'網工所','media':'多媒體所','data':'數據所'}
FULL = {'cs':'資訊科學與工程研究所','net':'網路工程研究所','media':'多媒體工程研究所','data':'數據科學與工程研究所'}
YEAR = re.compile(r'(\d{3})\s*學\s*年\s*度')
STAGE = re.compile(r'第\s*(\d+)\s*階段')
ID = re.compile(r'(?<!\d)\d{6,8}(?!\d)')
DATE = re.compile(r'\b20\d{2}-\d{2}-\d{2}\b')

def norm(s):
    return unicodedata.normalize('NFKC', s).strip()

def identify(title):
    title = norm(title); y = YEAR.search(title); s = STAGE.search(title)
    if y and '碩士班' in title and '甄試' in title and '考試入學' not in title and '博士班' not in title:
        if s and '備取' in title: return int(y[1]), int(s[1])
        if '報到注意事項' in title and '榜單' in title: return int(y[1]), 0
    return None

def group(text):
    text = re.sub(r'\s+', '', norm(text))
    if FULL['cs'] in text and '甲組' in text: return 'cs'
    for key in ('net','media','data'):
        if FULL[key] in text: return key
    return None

def pdf_rankings(blob, year):
    with fitz.open(stream=blob, filetype='pdf') as doc:
        text = '\n'.join(p.get_text(sort=True) for p in doc)
    text = norm(text)
    if not re.search(fr'{year}\s*學\s*年\s*度',text[:3000]) or '甄試' not in text[:3000]:
        raise ValueError('PDF 學年度或招生類型不符')
    # A section starts at a three-digit program code and a nonnumeric title.
    headers = list(re.finditer(r'(?m)^\s*\d{3}\s+(?=[^\d\s])([^\n]+(?:\n[^\n\d]+)?)(?:\s*)',text))
    result = {}; stats = {}
    for i,m in enumerate(headers):
        header = m.group(0).strip(); g = group(header)
        if not g: continue
        h = re.search(r'(備取|正取|直接錄取)\s*(\d+)\s*名',header)
        if not h: continue
        kind, n = h[1], int(h[2]); end = headers[i+1].start() if i+1<len(headers) else len(text)
        body = text[m.end():end]
        if kind == '備取':
            pairs = re.findall(r'(?<!\d)(\d+)\s*\.\s*(\d{7,8})(?!\d)',body)
            ranks = {cid:int(rank) for rank,cid in pairs}
            if len(pairs)!=n or len(ranks)!=n or any(not 1<=r<=n for r in ranks.values()):
                print(f'{year} {g}: PDF 預期 {n} 人、解析 {len(ranks)} 人；拒絕不完整榜單'); continue
            result[g]=ranks; stats.setdefault(g,{})['waitlisted']=n
        else: stats.setdefault(g,{})['admitted']=stats.setdefault(g,{}).get('admitted',0)+n
    if not result: raise ValueError('未找到可驗證的備取區段')
    return result,stats

def expand(table):
    grid = {}; rows = table.find_all('tr')
    for r,tr in enumerate(rows):
        c=0
        for td in tr.find_all(['td','th'],recursive=False):
            while (r,c) in grid: c+=1
            rs=int(td.get('rowspan',1)); cs=int(td.get('colspan',1))
            for rr in range(r,r+rs):
                for cc in range(c,c+cs): grid[rr,cc]=norm(td.get_text(' ',strip=True))
            c+=cs
    width=max((c for r,c in grid),default=-1)+1
    return [[grid.get((r,c),'') for c in range(width)] for r in range(len(rows))]

def parse_table(soup):
    for table in soup.find_all('table'):
        rows=expand(table)
        marker=next((i for i,r in enumerate(rows) if sum('考生編號' in x or '准考證號' in x for x in r)>=3),None)
        if marker is None: continue
        cols={}
        for c in range(len(rows[marker])):
            g=group(' '.join(dict.fromkeys(rows[r][c] for r in range(marker))))
            if g:
                if g in cols: raise ValueError('同一所組出現多欄，請檢查表頭')
                cols[g]=c
        if not cols: continue
        result={g:set() for g in cols}
        for row in rows[marker+1:]:
            for g,c in cols.items(): result[g].update(ID.findall(row[c]))
        return result
    raise ValueError('找不到可辨識的備取表格（可能為附件或改版）')

def parse_notes(soup):
    notes={g:{'withdrawn':set(),'early':set()} for g in GROUPS}; unclear=0
    blocks=[norm(x.get_text(' ',strip=True)) for x in soup.find_all(['p','li','div']) if not x.find(['p','li','div','table'])]
    text='\n'.join(dict.fromkeys(blocks))
    for part in re.split(r'※|\n',text):
        if not ID.search(part): continue
        if not re.search(r'放棄|預先報到|提前報到|已報到',part): continue
        # Each sentence/semicolon has its own group; do not assign an ID by prefix alone.
        for line in re.split(r'[。；;]',part):
            ids=set(ID.findall(line)); g=group(line)
            if not ids: continue
            if not g or ('放棄' in line and re.search(r'報到',line)):
                unclear+=1; continue
            kind='withdrawn' if '放棄' in line else 'early' if '報到' in line else None
            if kind: notes[g][kind].update(ids)
    return notes,unclear

def summarize(table,notes,ranking):
    result={}
    for g in GROUPS:
        if g not in table: continue
        notice=table[g]; w=notes[g]['withdrawn']; e=notes[g]['early']; all_ids=notice|w|e
        ranks=ranking.get(g)
        conv=lambda ids: sorted(ranks[x] for x in ids if x in ranks) if ranks is not None else None
        result[g]={'count':len(notice),'ranks':conv(notice-w), 'withdrawn':conv(w),'early':conv(e),
                   'withdrawn_count':len(w),'early_count':len(e), 'unknown':len(all_ids-set(ranks)) if ranks is not None else len(all_ids),
                   'has_ranking':ranks is not None}
    return result

class Client:
    def __init__(self):
        self.s=requests.Session(); self.s.headers['User-Agent']='NYCU-CS-Waitlist-Tracker/1.0 (public admissions statistics)'
        self.s.mount('https://',HTTPAdapter(max_retries=Retry(total=3,backoff_factor=2,status_forcelist=[429,500,502,503,504],respect_retry_after_header=True)))
    def get(self,url):
        time.sleep(1.0)
        r=self.s.get(url,timeout=(10,35)); r.raise_for_status(); return r.content
    def soup(self,url): return BeautifulSoup(self.get(url),'html.parser')

def discover(client,full):
    stages={}; notices={}; page=1; last=1; seen=set()
    while page<=last:
        soup=client.soup(f'{BASE}/announcements/candidate?page={page}')
        links=[]
        for a in soup.select('a[href]'):
            url=urljoin(BASE,a['href']); path=urlparse(url).path
            if urlparse(url).netloc!=urlparse(BASE).netloc: continue
            if path=='/announcements/candidate':
                value=parse_qs(urlparse(url).query).get('page',['1'])[0]
                if value.isdigit(): last=max(last,int(value))
            if re.fullmatch(r'/announcements/detail/\d+',path):
                links.append(path); info=identify(a.get_text(' ',strip=True))
                if info:
                    year,stage=info; clean=BASE+path
                    if stage: stages[clean]=(year,stage)
                    else: notices[year]=clean
        signature=tuple(sorted(set(links)))
        if not signature or signature in seen: raise RuntimeError(f'分頁 {page} 空白或重複；停止以免誤判完整性')
        seen.add(signature); print(f'掃描公告頁 {page}/{last}')
        if not full and page>=2: break
        page+=1
        if page>250: raise RuntimeError('分頁超過安全上限')
    if not stages: raise RuntimeError('未找到甄試備取公告')
    return stages,notices

def load_rank(client,year,config,notice):
    local=ROOT/'rankings'/f'{year}.pdf'
    if local.exists(): return pdf_rankings(local.read_bytes(),year)
    urls=[]
    if config.get('pdf'): urls.append(config['pdf'])
    if notice:
        soup=client.soup(notice)
        for a in soup.select('a[href]'):
            if '榜單' in norm(a.get_text(' ',strip=True)):
                url=urljoin(notice,a['href'])
                if urlparse(url).hostname in {'exam.nycu.edu.tw','www.nycu.edu.tw','www.cs.nycu.edu.tw','admission.nycu.edu.tw'}: urls.append(url)
    for url in dict.fromkeys(urls):
        try:
            blob=client.get(url)
            if blob.startswith(b'%PDF'): return pdf_rankings(blob,year)
        except Exception as e: print(f'{year} 榜單來源不可用: {type(e).__name__}')
    return {},{}

def main():
    p=argparse.ArgumentParser(); p.add_argument('--full',action='store_true'); args=p.parse_args()
    OUT.mkdir(parents=True,exist_ok=True); target=OUT/'waitlist.json'
    old=json.loads(target.read_text('utf-8')) if target.exists() else {'years':{}}
    years=old['years']; config=json.loads((ROOT/'sources.json').read_text('utf-8'))
    c=Client(); full=args.full or not years
    found,notices=discover(c,full)
    # Revisit all stages of the newest discovered year, even on fast runs, to catch edits.
    latest=max(y for y,s in found.values())
    if not full:
        found = {
            url: (year, stage)
            for url, (year, stage) in found.items()
            if year == latest
        }

        for rec in years.get(str(latest), {}).get('stages', []):
            found[rec['url']] = (latest, rec['stage'])
    warnings=[]
    for year in sorted({y for y,s in found.values()}):
        y=str(year); prev=years.get(y,{}); existing={r['url']:r for r in prev.get('stages',[])}
        entry=config.get(y,{}); notice=notices.get(year) or entry.get('notice') or prev.get('notice')
        try: ranking,stats=load_rank(c,year,entry,notice)
        except Exception as e: ranking,stats={},{}; warnings.append(f'{year} 榜單解析失敗: {type(e).__name__}')
        for url,(yy,stage) in sorted(found.items(),key=lambda x:x[1]):
            if yy!=year: continue
            try:
                soup=c.soup(url); table=parse_table(soup); notes,unclear=parse_notes(soup)
                if year == 113 and stage == 2:
                    if '810712' in notes['net']['withdrawn']:
                        notes['net']['withdrawn'].remove('810712')
                        notes['net']['withdrawn'].add('8100712')

                if year == 115 and stage == 26:
                    if '194353' in table.get('data', set()):
                        table['data'].remove('194353')
                        table['data'].add('1940353')
                h=hashlib.sha256(json.dumps({'table':{g:sorted(v) for g,v in table.items()},'notes':{g:{k:sorted(v) for k,v in d.items()} for g,d in notes.items()}},sort_keys=True).encode()).hexdigest()
                oldrec=existing.get(url,{}); text=norm(soup.get_text(' ',strip=True)); d=DATE.search(text)
                if not d: raise ValueError('公告日期未找到')
                rec={'url':url,'stage':stage,'date':d[0],'hash':h,'groups':summarize(table,notes,ranking),'unclear_notes':unclear,'status':'ok'}
                # If the source is unchanged, keep a previously verified rank when the PDF disappeared.
                if oldrec.get('hash')==h:
                    for g,info in oldrec.get('groups',{}).items():
                        if info.get('has_ranking') and not rec['groups'].get(g,{}).get('has_ranking'): rec['groups'][g]=info
                existing[url]=rec
            except Exception as e:
                warnings.append(f'{year} 第{stage}階段：{type(e).__name__}'); print(warnings[-1])
                if url in existing: existing[url]['status']='stale'
                else: existing[url]={'url':url,'stage':stage,'date':None,'groups':{},'status':'error'}
        rows=sorted(existing.values(),key=lambda r:(r['stage'],r['url']))
        stages={r['stage'] for r in rows}; missing=sorted(set(range(1,max(stages)+1))-stages)
        years[y]={'notice':notice,'stats':{**prev.get('stats',{}),**stats},'stages':rows,'missing_stages':missing,'duplicate_stages':sorted(s for s in stages if sum(r['stage']==s for r in rows)>1)}
    payload={'years':years,'groups':GROUPS,'warnings':warnings,'updated_at':datetime.now(ZoneInfo('Asia/Taipei')).isoformat(timespec='seconds')}
    tmp=target.with_suffix('.tmp'); tmp.write_text(json.dumps(payload,ensure_ascii=False,indent=2),'utf-8'); tmp.replace(target)
    with (OUT/'waitlist.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f); w.writerow(['year','stage','date','group','table_count','notice_ranks','withdrawn_ranks','early_ranks','unmatched_count','status','url'])
        for y,v in sorted(years.items()):
            for r in v['stages']:
                for g,x in r['groups'].items(): w.writerow([y,r['stage'],r['date'],g,x['count'],x['ranks'],x['withdrawn'],x['early'],x['unknown'],r['status'],r['url']])
    print(f'完成：{len(years)} 年，{sum(len(y["stages"]) for y in years.values())} 筆公告，{len(warnings)} 筆警告')

if __name__=='__main__': main()
