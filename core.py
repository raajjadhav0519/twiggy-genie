import json,os,sqlite3,time,math,uuid,hashlib,secrets,datetime as dt
L=lambda n:json.load(open(f"data/{n}.json"))
R={r["id"]:r for r in L("restaurants")}; D={d["id"]:d for d in L("dishes")}
db=sqlite3.connect(os.getenv("DB","twiggy.db"),check_same_thread=False,isolation_level=None)
db.executescript("""create table if not exists users(id text primary key,email text unique,pw text,profile text);
create table if not exists tokens(hash text primary key,uid text);
create table if not exists carts(uid text,dish text,qty int,primary key(uid,dish));
create table if not exists confirms(id text primary key,uid text,cart text,expires real,used int default 0);
create table if not exists orders(id text primary key,uid text,cart text,total int,placed real,eta int,cancelled int default 0);""")
q=lambda s,*a:db.execute(s,a).fetchall()
H=lambda s:hashlib.sha256(s.encode()).hexdigest()
CITY={c:[sum(r[k] for r in R.values() if r["city"]==c)/sum(r["city"]==c for r in R.values()) for k in("lat","lng")] for c in {r["city"] for r in R.values()}}
class Refused(ValueError): pass
def new_user(p,email=None,pw=None):
    if p.get("diet") not in("veg","jain","eggetarian","nonveg"): raise Refused("invalid diet")
    if p.get("city") not in CITY: raise Refused("city must be one of "+", ".join(CITY))
    u=uuid.uuid4().hex; s=secrets.token_hex(16)
    h=s+":"+hashlib.scrypt(pw.encode(),salt=s.encode(),n=2**14,r=8,p=1).hex() if pw else None
    q("insert into users values(?,?,?,?)",u,email,h,json.dumps(p)); return token(u)
def token(u):
    t=secrets.token_urlsafe(32); q("insert into tokens values(?,?)",H(t),u); return t
def login(email,pw):
    x=q("select id,pw from users where email=?",email)
    if x:
        s,h=x[0][1].split(":")
        if secrets.compare_digest(h,hashlib.scrypt(pw.encode(),salt=s.encode(),n=2**14,r=8,p=1).hex()): return token(x[0][0])
    raise Refused("wrong email or password")
def uid(t):
    x=q("select uid from tokens where hash=?",H(t)); return x[0][0] if x else None
def profile(u): return json.loads(q("select profile from users where id=?",u)[0][0])
norm=lambda a:a.strip().lower().replace(" ","").rstrip("s")
def blocked(p,d):
    """The single allergen and diet gate used by search, cart, preview and place."""
    bad={norm(a) for a in p.get("allergens",[])}&{norm(a) for a in d["allergens"]}
    if bad: return "contains allergen: "+", ".join(bad)
    ok={"veg":d["veg_type"]=="veg","jain":d["veg_type"]=="veg" and d["jain_friendly"],"eggetarian":d["veg_type"]!="nonveg","nonveg":True}
    return None if ok[p["diet"]] else f"not allowed on a {p['diet']} diet"
def is_open(r):
    if not r["is_open"]: return False
    if os.getenv("IGNORE_HOURS"): return True
    now=(dt.datetime.now(dt.timezone.utc)+dt.timedelta(hours=5.5)).strftime("%H:%M")
    a,b=r["open_hours"].split("-")
    return a<=now<b if a<b else now>=a or now<b
def eta(p,r,prep):
    la,ln=(p["lat"],p["lng"]) if p.get("lat") is not None else CITY[p["city"]]
    km=111*math.hypot(r["lat"]-la,(r["lng"]-ln)*math.cos(math.radians(la)))
    return round(prep+km*3)
def card(p,d):
    r=R[d["restaurant_id"]]
    return {**{k:d[k] for k in("id","name","veg_type","spice_level","allergens","price","rating")},"restaurant_id":r["id"],"restaurant":r["name"],"cuisine":r["cuisine"],"eta_minutes":eta(p,r,d["prep_minutes"])}
def search(u,query="",cuisine="",max_price=None,min_rating=0,max_eta=None,min_spice=1,max_spice=5,veg_only=False,limit=10):
    p=profile(u); out=[]; words=query.lower().split()
    for d in D.values():
        r=R[d["restaurant_id"]]
        if r["city"]!=p["city"] or not is_open(r) or blocked(p,d): continue
        text=f"{d['name']} {r['name']} {r['cuisine']}".lower()
        if not all(w in text for w in words) or cuisine.lower() not in r["cuisine"].lower(): continue
        if (max_price and d["price"]>max_price) or d["rating"]<min_rating or not min_spice<=d["spice_level"]<=max_spice or (veg_only and d["veg_type"]!="veg"): continue
        c=card(p,d)
        if not max_eta or c["eta_minutes"]<=max_eta: out.append(c)
    return sorted(out,key=lambda c:(-c["rating"],c["eta_minutes"]))[:min(limit,20)]
def menu(u,rid):
    if rid not in R: raise Refused("unknown restaurant")
    p=profile(u); return [card(p,d) for d in D.values() if d["restaurant_id"]==rid and not blocked(p,d)]
def check(u,d):
    if d not in D: raise Refused("unknown dish")
    why=blocked(profile(u),D[d])
    if why: raise Refused(f"{D[d]['name']} {why}")
    if not is_open(R[D[d]["restaurant_id"]]): raise Refused("restaurant is closed")
def cart(u):
    p=profile(u); rows=q("select dish,qty from carts where uid=? order by dish",u)
    items=[{**card(p,D[d]),"quantity":n} for d,n in rows]
    total=sum(i["price"]*i["quantity"] for i in items)
    return {"items":items,"total":total,"eta_minutes":max([i["eta_minutes"] for i in items],default=0),"over_budget":bool(p.get("budget") and total>p["budget"]),"large_order":total>2000}
def set_item(u,d,n):
    if not 0<=n<=50: raise Refused("quantity must be 0 to 50")
    if n==0: q("delete from carts where uid=? and dish=?",u,d); return cart(u)
    check(u,d)
    other=q("select dish from carts where uid=?",u)
    if any(D[x]["restaurant_id"]!=D[d]["restaurant_id"] for x, in other): raise Refused("cart has another restaurant; set those quantities to 0 first")
    q("insert or replace into carts values(?,?,?)",u,d,n); return cart(u)
snap=lambda u:json.dumps(q("select dish,qty from carts where uid=? order by dish",u))
def preview(u):
    c=cart(u)
    if not c["items"]: raise Refused("cart is empty")
    for i in c["items"]: check(u,i["id"])
    cid=secrets.token_urlsafe(12)
    q("insert into confirms(id,uid,cart,expires) values(?,?,?,?)",cid,u,snap(u),time.time()+300)
    return {**c,"confirmation_id":cid,"expires_in_seconds":300}
def place(u,cid,large_ok=False):
    x=q("select cart,expires,used from confirms where id=? and uid=?",cid,u)
    if not x or x[0][2] or x[0][1]<time.time() or x[0][0]!=snap(u): raise Refused("invalid, used, expired or stale confirmation id; preview again")
    c=cart(u)
    for i in c["items"]: check(u,i["id"])
    if c["large_order"] and not large_ok: raise Refused(f"total ₹{c['total']} is above ₹2,000; ask the user again, then set confirm_large_order")
    q("update confirms set used=1 where id=?",cid); oid=uuid.uuid4().hex[:10]
    q("insert into orders(id,uid,cart,total,placed,eta) values(?,?,?,?,?,?)",oid,u,x[0][0],c["total"],time.time(),c["eta_minutes"])
    q("delete from carts where uid=?",u); return track(u,oid)
def track(u,oid):
    x=q("select total,placed,eta,cancelled from orders where id=? and uid=?",oid,u)
    if not x: raise Refused("order not found")
    total,t,e,c=x[0]; S=["PLACED","ACCEPTED","PREPARING","OUT_FOR_DELIVERY","DELIVERED"]
    s="CANCELLED" if c else S[min(4,int((time.time()-t)/float(os.getenv("STEP_SECONDS","30"))))]
    return {"order_id":oid,"status":s,"total":total,"eta_minutes":e}
def cancel(u,oid):
    if track(u,oid)["status"] not in("PLACED","ACCEPTED"): raise Refused("too late to cancel")
    q("update orders set cancelled=1 where id=?",oid); return track(u,oid)
