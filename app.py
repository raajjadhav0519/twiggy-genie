import json,os,contextlib
from typing import Any
from fastapi import FastAPI,Request
from fastapi.responses import JSONResponse,FileResponse,StreamingResponse
from mcp.server.fastmcp import FastMCP,Context
from mcp.server.transport_security import TransportSecuritySettings
import core,agent
mcp=FastMCP("twiggy",stateless_http=True,json_response=True,transport_security=TransportSecuritySettings(enable_dns_rebinding_protection=False))
def U(c:Context): return core.uid(c.request_context.request.headers["authorization"][7:])
@mcp.tool()
def search_restaurants(ctx:Context,query:str="",cuisine:str="",max_price:int|None=None,min_rating:float=0,max_eta:int|None=None,min_spice:int=1,max_spice:int=5,veg_only:bool=False)->list[dict[str,Any]]:
    """Search dishes at open restaurants in the user's city. Already filtered by diet and allergens. query matches dish, restaurant or cuisine words."""
    return core.search(U(ctx),query,cuisine,max_price,min_rating,max_eta,min_spice,max_spice,veg_only)
@mcp.tool()
def get_menu(ctx:Context,restaurant_id:str)->list[dict[str,Any]]:
    """Safe dishes of one restaurant."""
    return core.menu(U(ctx),restaurant_id)
@mcp.tool()
def add_to_cart(ctx:Context,dish_id:str,quantity:int=1)->dict[str,Any]:
    """Set a dish's quantity in the cart (not an increment). 0 removes it."""
    return core.set_item(U(ctx),dish_id,quantity)
@mcp.tool()
def view_cart(ctx:Context)->dict[str,Any]:
    """Current cart."""
    return core.cart(U(ctx))
@mcp.tool()
def preview_order(ctx:Context)->dict[str,Any]:
    """Preview the cart and get a confirmation_id. Show it to the user and wait for yes."""
    return core.preview(U(ctx))
@mcp.tool()
def place_order(ctx:Context,confirmation_id:str,confirm_large_order:bool=False)->dict[str,Any]:
    """Place a previewed order after the user says yes."""
    return core.place(U(ctx),confirmation_id,confirm_large_order)
@mcp.tool()
def track_order(ctx:Context,order_id:str)->dict[str,Any]:
    """Order status."""
    return core.track(U(ctx),order_id)
@mcp.tool()
def cancel_order(ctx:Context,order_id:str)->dict[str,Any]:
    """Cancel before preparation starts."""
    return core.cancel(U(ctx),order_id)
inner=mcp.streamable_http_app()
@contextlib.asynccontextmanager
async def life(_):
    async with mcp.session_manager.run(): yield
app=FastAPI(lifespan=life)
def bearer(r): return core.uid(r.headers.get("authorization","")[7:])
@app.middleware("http")
async def auth(r:Request,nxt):
    if r.url.path.startswith(("/mcp","/chat","/cart")) and not bearer(r): return JSONResponse({"error":"unauthorized"},401)
    return await nxt(r)
@app.exception_handler(core.Refused)
async def refused(_,e): return JSONResponse({"error":str(e)},400)
@app.post("/api/eval/token")
def eval_token(p:dict): return {"token":core.new_user(p)}
@app.post("/signup")
def signup(b:dict):
    if not b.get("email") or len(b.get("password",""))<8 or core.q("select 1 from users where email=?",b["email"]): raise core.Refused("need a new email and a password of 8+ characters")
    return {"token":core.new_user(b["profile"],b["email"],b["password"])}
@app.post("/login")
def login(b:dict): return {"token":core.login(b.get("email",""),b.get("password",""))}
@app.get("/cart")
def cart(r:Request): return core.cart(bearer(r))
@app.get("/cart/order/{oid}")
def order(r:Request,oid:str): return core.track(bearer(r),oid)
@app.post("/chat")
async def chat(r:Request,b:dict):
    t=r.headers["authorization"][7:]
    async def gen():
        async for e in agent.run(t,b["message"]): yield f"data: {json.dumps(e)}\n\n"
    return StreamingResponse(gen(),media_type="text/event-stream")
@app.get("/")
def home(): return FileResponse("static/index.html")
app.mount("/",inner)
