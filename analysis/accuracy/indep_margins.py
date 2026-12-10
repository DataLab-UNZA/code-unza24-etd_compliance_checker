import sys, pdfplumber, re, statistics
MM=25.4/72
for f in sys.argv[1:]:
    pdf=pdfplumber.open(f); out=[]
    lowL=lowO=0; n=0; worst=[]
    for i,p in enumerate(pdf.pages):
        W,H=p.width,p.height
        words=[w for w in p.extract_words() if w['text'].strip()]
        if not words: continue
        # drop page-number-only words near the bottom/top
        words=[w for w in words if not (re.fullmatch(r'[ivxlcdm]+|\d+|p\.\d+',w['text'],re.I) and (w['top']>H*0.88 or w['bottom']<H*0.1))]
        if not words: continue
        n+=1
        l=min(w['x0'] for w in words)*MM; r=(W-max(w['x1'] for w in words))*MM
        t=min(w['top'] for w in words)*MM; b=(H-max(w['bottom'] for w in words))*MM
        imgs=[im for im in p.images if (im['x1']-im['x0'])>20]
        il=min([im['x0'] for im in imgs],default=W)*MM; ir=(W-max([im['x1'] for im in imgs],default=0))*MM
        # median left edge of lines (robust)
        if l<38: lowL+=1
        o=min(r,t,b,ir)
        if o<24: lowO+=1; worst.append((i+1,round(l),round(r),round(t),round(b),round(ir)))
    print(f.split('/')[-1], 'pages',n,'left<38mm',lowL,'other<24mm',lowO, 'eg(pdfpage,L,R,T,B,imgR)',worst[:6])
