"""Dip-reserve pump.fun paper bot (agent-fun/replay/v2, long only).

Hook: keep most paper SOL in reserve and only buy proven coins on a
sharp pullback -- a coin that already ran (peak well above launch),
still holds real SOL reserves and buyer breadth, now 18-45% below its
peak with buy flow returning. Sell the bounce quickly; cut if the dip
keeps falling. Small clips across many coins clear the 20-distinct-mint
round-trip guardrail with margin; at most 5 open, order size capped
well under the 1%-of-real-reserve cap. Paper money only; deterministic.
"""

import sys, json
from collections import deque

LAMPORTS=1_000_000_000
class Mint:
    __slots__=("first_slot","last_slot","price","peak","real_sol","hist","buy_sol","sell_sol","buyers","trades","complete","created_slot","last_buy_slot","vol_hist")
    def __init__(self,slot):
        self.first_slot=slot; self.last_slot=slot; self.price=0.0; self.peak=0.0
        self.real_sol=0; self.hist=deque(); self.buy_sol=0; self.sell_sol=0
        self.buyers=set(); self.trades=0; self.complete=False; self.created_slot=None
        self.last_buy_slot=-10**9; self.vol_hist=deque()

TARGET=int(0.06*LAMPORTS); MIN_BUY=int(0.012*LAMPORTS)
MAX_POS=5; TP=0.18; SL=-0.09; TIME_STOP=1300; COOLDOWN=3500

def main():
    mints={}; positions={}; entry={}; cooldown={}; cash=10*LAMPORTS; seq_orders=0; buys_made=0; bought=set()
    out=sys.stdout
    for line in sys.stdin:
        line=line.strip()
        if not line: continue
        msg=json.loads(line); t=msg.get("type")
        if t=="hello":
            cash=int(msg["capital"]["lamports"]); continue
        if t=="done": break
        if t!="batch": continue
        slot=msg["slot"]
        for ev in msg.get("events",[]):
            mint=ev.get("mint")
            if not mint: continue
            m=mints.get(mint)
            if m is None: m=mints[mint]=Mint(slot)
            m.last_slot=slot; kind=ev.get("event")
            if kind=="CreateEvent":
                m.created_slot=slot
                vs=int(ev.get("virtual_sol_reserves") or ev.get("virtual_quote_reserves") or 0)
                vt=int(ev.get("virtual_token_reserves") or 0)
                if vt>0 and vs>0: m.price=vs/vt; m.peak=max(m.peak,m.price)
            elif kind=="CompleteEvent":
                m.complete=True
            elif kind=="TradeEvent":
                vs=int(ev.get("virtual_sol_reserves") or ev.get("virtual_quote_reserves") or 0)
                vt=int(ev.get("virtual_token_reserves") or 0)
                if vt>0 and vs>0: m.price=vs/vt; m.peak=max(m.peak,m.price)
                m.real_sol=int(ev.get("real_sol_reserves") or ev.get("real_quote_reserves") or m.real_sol)
                sol=int(ev.get("sol_amount") or ev.get("quote_amount") or 0)
                m.trades+=1; m.vol_hist.append((slot,sol,bool(ev.get("is_buy"))))
                if ev.get("is_buy"):
                    m.buy_sol+=sol; m.last_buy_slot=slot
                    if len(m.buyers)<400: m.buyers.add(ev.get("user"))
                else: m.sell_sol+=sol
                if not m.hist or slot-m.hist[-1][0]>=25: m.hist.append((slot,m.price))
        for mk in msg.get("marks",[]):
            m=mints.get(mk["mint"])
            if m is None: continue
            vt=int(mk["virtual_token_reserves"]); vs=int(mk["virtual_quote_reserves"])
            if vt>0 and vs>0: m.price=vs/vt; m.peak=max(m.peak,m.price)
            m.real_sol=int(mk["real_quote_reserves"]); m.last_slot=slot
        acct=msg.get("account",{}); cash=int(acct.get("cash_lamports",cash))
        positions={p["mint"]:(int(p["token_amount"]),int(p["cost_lamports"])) for p in acct.get("positions",[])}
        orders=[]
        for mint,(tok,cost) in sorted(positions.items()):
            m=mints.get(mint); e=entry.get(mint)
            if m is None or e is None or cost<=0 or m.price<=0: continue
            pnl=(m.price*tok)/cost-1.0; age=slot-e["slot"]
            if pnl>=TP or pnl<=SL or age>=TIME_STOP or m.complete:
                orders.append({"side":"sell","client_id":f"s{seq_orders}","mint":mint,"token_amount":str(tok),"max_slippage_bps":2500})
                seq_orders+=1; cooldown[mint]=slot+COOLDOWN; del entry[mint]
        if orders:
            out.write(json.dumps({"type":"reply","seq":msg["seq"],"orders":orders},separators=(",",":"))+"\n"); out.flush(); continue
        slots_free=MAX_POS-len(positions)
        if slots_free>0 and cash>MIN_BUY*2 and buys_made<34:
            cands=[]
            for mint,m in mints.items():
                if mint in positions or mint in entry or mint in bought or m.complete: continue
                if slot<cooldown.get(mint,0) or slot-m.last_slot>300: continue
                real=m.real_sol/LAMPORTS
                if real<10.0 or real>70.0: continue
                if m.trades<60 or len(m.buyers)<24: continue
                if m.peak<=0 or m.price<=0: continue
                dip=1.0-m.price/m.peak
                if dip<0.25 or dip>0.45: continue
                while m.vol_hist and m.vol_hist[0][0]<slot-500: m.vol_hist.popleft()
                rb=sum(s for _,s,b in m.vol_hist if b); rs=sum(s for _,s,b in m.vol_hist if not b)
                if rb<int(0.28*LAMPORTS) or rb<1.6*max(rs,1): continue
                # bounce confirmation: price above its ~300-slot-ago level
                old=None
                for s,p in m.hist:
                    if s<=slot-250: old=p
                    else: break
                if not old or m.price<old*1.02: continue
                score=dip*2.2+min(rb/LAMPORTS,4.0)*0.2+min(len(m.buyers),90)*0.003
                cands.append((-score,mint))
            cands.sort()
            for _,mint in cands[:slots_free]:
                m=mints[mint]; cap=int(m.real_sol*0.008)
                size=min(TARGET,cap,cash//3)
                if size<MIN_BUY: continue
                orders.append({"side":"buy","client_id":f"b{seq_orders}","mint":mint,"quote_lamports":str(size),"max_slippage_bps":1500})
                seq_orders+=1; cash-=size; buys_made+=1; bought.add(mint)
                entry[mint]={"slot":slot,"price":m.price,"peak":m.price}
                if len(orders)>=4: break
        out.write(json.dumps({"type":"reply","seq":msg["seq"],"orders":orders[:16]},separators=(",",":"))+"\n"); out.flush()
        if msg["seq"]%2000==1999:
            dead=[k for k,m in mints.items() if slot-m.last_slot>20000 and k not in positions]
            for k in dead: del mints[k]
if __name__=="__main__":
    main()
