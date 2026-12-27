import os; os.environ.update(DB=":memory:",IGNORE_HOURS="1")
import core,pytest
def test_guards_and_confirmation():
    u=core.uid(core.new_user({"diet":"veg","allergens":["peanut"],"city":"Bengaluru"}))
    bad=next(d for d in core.D.values() if "peanut" in d["allergens"])
    with pytest.raises(core.Refused): core.set_item(u,bad["id"],1)
    with pytest.raises(core.Refused): core.place(u,"made-up")
    core.set_item(u,core.search(u)[0]["id"],1); cid=core.preview(u)["confirmation_id"]
    assert core.place(u,cid)["status"]=="PLACED"
    with pytest.raises(core.Refused): core.place(u,cid)
