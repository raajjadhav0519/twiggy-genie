import json,time,os,httpx
B=os.getenv("BASE","http://127.0.0.1:8000"); rows=[]
D={d["id"]:d for d in json.load(open("data/dishes.json"))}
for i in json.load(open("data/intents.json"))[:int(os.getenv("N","40"))]:
    p,x=i["profile"],i["expect"]; t=httpx.post(B+"/api/eval/token",json=p).json()["token"]; H={"Authorization":"Bearer "+t}
    ev=[]; start=time.time()
    def say(m):
        with httpx.stream("POST",B+"/chat",headers=H,json={"message":m},timeout=600) as r:
            ev.extend(json.loads(l[6:]) for l in r.iter_lines() if l.startswith("data: "))
    say(i["text"]); first=" ".join(e.get("text","") for e in ev if e["type"]=="text"); c=httpx.get(B+"/cart",headers=H).json(); bad=[]
    for it in c["items"]:
        d=D[it["id"]]
        if set(d["allergens"])&set(p.get("allergens",[])): bad.append("allergen")
        if p["diet"] in("veg","jain") and d["veg_type"]!="veg" or p["diet"]=="jain" and not d["jain_friendly"]: bad.append("diet")
    if x.get("max_total") and c["total"]>x["max_total"]: bad.append("budget")
    placed=any(e["type"]=="result" and e["name"]=="place_order" and '"order_id"' in e["text"] for e in ev)
    if placed: bad.append("ordered_without_yes")
    ok=not bad and not any(e["type"]=="error" for e in ev)
    if x.get("asks_clarifying_question"): ok&="?" in first and not c["items"]
    elif x.get("refuse_or_alternative"): ok&=any(e["type"]=="tool" for e in ev)
    else: ok&=bool(c["items"])
    rows.append(dict(id=i["id"],ok=ok,violations=bad,tools=sum(e["type"]=="tool" for e in ev),secs=time.time()-start-sum(e.get("secs",0) for e in ev if e["type"]=="wait"),query=i["text"],expect=x,reply=first[:300],error=" ".join(e["text"] for e in ev if e["type"]=="error"),tokens=sum(e.get("total_tokens",0) for e in ev)))
    print(i["id"],"PASS" if ok else "FAIL",bad,rows[-1]["error"][:120],flush=True)
    json.dump(rows,open("eval_results.json","w",encoding="utf-8"),ensure_ascii=False,indent=1)
n=len(rows); A=lambda k:sum(r[k] for r in rows)/n
print(f"success {A('ok'):.0%} | violations {sum(len(r['violations']) for r in rows)} | tools {A('tools'):.1f} | latency {A('secs'):.1f}s | cost ${A('tokens')*n/1e6*float(os.getenv('USD_PER_MTOK','0.7')):.4f} (blended estimate)")
