import sys, pdfplumber, re, statistics, collections
NUMW=r'(one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|fifteen|twenty|thirty|forty|fifty|hundred)'
US=r'\b(behavior|behaviors|color|colors|favor|favorable|center|centers|analyze|analyzed|analyzing|modeling|modeled|labor|organization|organizations|program|utilize|utilized|utilization|recognize|recognized|realize|realized|defense|license|catalog|artifact|artifacts|fulfill|enrollment)\b'
for f in sys.argv[1:]:
    pdf=pdfplumber.open(f); sizes=collections.Counter(); ratios=[]; nonum=[]; txt=[]
    for i,p in enumerate(pdf.pages):
        H=p.height; ws=p.extract_words()
        if not ws: nonum.append(i+1); continue
        bot=[w['text'] for w in ws if w['top']>H*0.85]
        if not any(re.fullmatch(r'[ivxlcdm]+|\d+',t,re.I) for t in bot): nonum.append(i+1)
        t=p.extract_text() or ''; txt.append(t)
        if 15<i<len(pdf.pages)-25:
            lines=[l for l in p.extract_text_lines() if len(l['text'])>70]
            for l in lines:
                for c in l['chars'][:3]: sizes[round(c['size'])]+=1
            g=[b['top']-a['top'] for a,b in zip(lines,lines[1:]) if 0<b['top']-a['top']<45]
            if len(g)>4: ratios.append(statistics.median(g)/statistics.median([c['size'] for l in lines for c in l['chars'][:3]]))
    all_='\n'.join(txt)
    nw=re.findall(NUMW+r'\s*\(\d+\)',all_,re.I)
    us=collections.Counter(m.lower() for m in re.findall(US,all_,re.I))
    tp=pdf.pages[0].extract_text() or ''
    print(f.split('/')[-1],'| body sizes',sizes.most_common(3),'| pitch med %.2f'%statistics.median(ratios),
          '| unnumbered pdf pages',nonum[:12],len(nonum),'| word(num)',len(nw),nw[:3],'| US',dict(us.most_common(6)),
          '| title: THESIS' if re.search(r'\bTHESIS\b',tp,re.I) else '| title: DISS' if re.search('DISSERTATION',tp,re.I) else '| title: ?',
          '| by' if re.search(r'^\s*by\b',tp,re.I|re.M) else '| no-by')
