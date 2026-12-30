from config import RANKS,TIERS
def get_rank(member,mapping):
    ids={r.id for r in member.roles}
    return next((x for x in RANKS if mapping.get(x) in ids),None)
def get_tier(member,mapping):
    ids={r.id for r in member.roles}
    return next((x for x in TIERS if mapping.get(x) in ids),None)
def sort_entries(entries):
    tr={"TIER 1":0,"TIER 2":1,"TIER 3":2,None:3}
    rr={x:i for i,x in enumerate(RANKS)}; rr[None]=6
    return sorted(entries,key=lambda x:(tr.get(x["tier"],3),rr.get(x["rank"],6),x["registered_at"],x["user_id"]))
def split(entries):
    # Явно выбранный запасной состав не попадает в основной.
    main_pool=sort_entries([x for x in entries if x.get("slot", "main") != "backup"])
    reserve_pool=sort_entries([x for x in entries if x.get("slot", "main") == "backup"])
    main=main_pool[:35]
    reserve_candidates=reserve_pool + main_pool[35:]
    backup=reserve_candidates[:5]
    waiting=reserve_candidates[5:]
    return main,backup,waiting
