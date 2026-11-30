#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
国家队护盘追踪 · 纯计算（零网络）
============================================================================

输入：fetch_guard_akshare.build_guard_inputs() 的返回值
输出：guard_report.json（render_html.render_guard_card 消费）

判定只看两件可验证的事，不做加权总分：
  A. 行为（当日）：有没有 ≥2 只宽基 ETF 在**尾盘 14:45–15:00** 出现「占比 ≥50% 且金额 ≥20 亿」
  B. 事实（T-1）：份额日变化 × 均价 = 净申购（唯一能区分「真买」与「对倒」的口径）

三档结论：疑似买入·尾盘扫货 / 疑似买入·单只异动 / 未发现护盘
不做 0–100 总分——权重没有样本外验证，硬给分会让结论看起来比实际更确定。
"""
import os

# ---- 判定阈值（2026-11-30 由「只判尾盘」扩为「三段任一」） ----
# 回测 21 个交易日（10-30 ~ 11-30）标定：
#   闸门 2.0 倍 → 11-27 暴涨日误报 3 只（午后 2.4 倍）
#   闸门 2.5 倍 → 13 个 ETF-日 / 6 天，零误报
# 放量倍数是必需项：缩量日任何一段占比都会自然偏高（11-30 上午占比 57~66%，
# 但 11 只 ETF 全天合计仅 48 亿），只看占比会把「没人买」判成「上午扫货」。
SEG_MIN_PCT = 50.0
SEG_MIN_YI = 20.0
SEG_MIN_MULT = 2.5
STRONG_N = 2
TOP_N = 4

SEG_NAME = {"am": "上午", "md": "午后", "tl": "尾盘"}
SEG_WIN = {"am": "09:30–11:30", "md": "13:00–14:45", "tl": "14:45–15:00"}
SEG_AMT = {"am": "amt_am_yi", "md": "amt_md_yi", "tl": "amt_tail_yi"}
SEG_RET = {"am": "am_ret", "md": "md_ret", "tl": "tail_ret"}

# 兼容旧名（外部脚本可能还在引用）
TAIL_MIN_PCT = SEG_MIN_PCT
TAIL_MIN_YI = SEG_MIN_YI


def _fmt_hm(hm):
    """bar 结束时间 → 区间文本（bar 以结束时间标注）"""
    h, m = int(hm[:2]), int(hm[3:])
    tot = h * 60 + m - 5
    return "%02d:%02d–%s" % (tot // 60, tot % 60, hm)



def _segs(r):
    """三段 (key, 金额亿, 占比%)，按金额降序"""
    tot = r.get("amt_all_yi") or 0
    out = []
    for k in ("am", "md", "tl"):
        v = r.get(SEG_AMT[k], 0) or 0
        out.append((k, v, (v / tot * 100) if tot else 0.0))
    out.sort(key=lambda x: -x[1])
    return out


def _dominant(r):
    """当天占比最大的时段：返回 (段名, 金额亿, 占比%)"""
    k, v, p = _segs(r)[0]
    return SEG_NAME[k], round(v, 1), round(p, 1)


def _hit_of(r):
    """该 ETF 是否触发护盘形态：取金额最大的那段，三闸门同时满足

    一只 ETF 只记一次（取最强段），避免上午、午后都过线导致重复计数。
    展示层（role=watch）一律不参与判定。
    """
    if r.get("role") == "watch":
        return None
    mult = r.get("mult") or 0
    if mult < SEG_MIN_MULT:
        return None
    k, v, p = _segs(r)[0]
    if p >= SEG_MIN_PCT and v >= SEG_MIN_YI:
        return {"seg": k, "amt_yi": round(v, 1), "pct": round(p, 1), "mult": mult}
    return None


def _row(r):
    """统一行构造：卡片（rows）与详情页（rows_all）共用这一份"""
    k, dv, dp = _segs(r)[0]
    h = _hit_of(r)
    return {
        "code": r["code"], "label": r["label"], "group": r["group"],
        "role": r.get("role", "basket"),
        "am_yi": round(r.get("amt_am_yi", 0), 1),
        "md_yi": round(r.get("amt_md_yi", 0), 1),
        "tail_yi": round(r.get("amt_tail_yi", 0), 1),
        "am_pct": round(r.get("am_pct", 0), 1),
        "md_pct": round(r.get("md_pct", 0), 1),
        "tail_pct": round(r.get("tail_pct", 0), 1),
        "all_yi": round(r.get("amt_all_yi") or 0, 1),
        "mult": r.get("mult"),
        "am_ret": round(r.get("am_ret", 0) or 0, 2),
        "md_ret": round(r.get("md_ret", 0) or 0, 2),
        "tail_ret": round(r.get("tail_ret", 0) or 0, 2),
        "dom_seg": SEG_NAME[k], "dom_key": k,
        "dom_yi": round(dv, 1), "dom_pct": round(dp, 1),
        "hit": bool(h),
        "hit_seg": SEG_NAME[h["seg"]] if h else None,
        "hit_ret": round(r.get(SEG_RET[h["seg"]], 0) or 0, 2) if h else None,
    }


def _rows(etfs):
    """排序：命中的排前面（按段金额降序），其余按最大段金额降序"""
    ok = [e for e in etfs if not e.get("error") and e.get("amt_all_yi")]
    ok.sort(key=lambda e: (0 if _hit_of(e) else 1, -_segs(e)[0][1]))
    return ok


def _miss_reason(r):
    """「未发现护盘」时，说清最接近的那只差在哪一项"""
    k, v, p = _segs(r)[0]
    m = r.get("mult") or 0
    miss = []
    if p < SEG_MIN_PCT:
        miss.append("占比 %.0f%%（需 ≥%d%%）" % (p, SEG_MIN_PCT))
    if v < SEG_MIN_YI:
        miss.append("金额 %.0f 亿（需 ≥%d 亿）" % (v, SEG_MIN_YI))
    if m < SEG_MIN_MULT:
        miss.append("放量 %.1f 倍（需 ≥%.1f 倍）" % (m, SEG_MIN_MULT))
    return "%s %s %.0f 亿、%s" % (r["label"], SEG_NAME[k], v, "；".join(miss))


def _verdict(rows):
    """三段判定：返回 (kind, text, sub, hits, window)

    hits = [(row, hit_dict)]，同一只 ETF 最多出现一次。
    """
    if not rows:
        return "na", "暂未获取", "今日分时未取到，无法判断", [], ""

    hits = []
    for r in rows:
        h = _hit_of(r)
        if h:
            hits.append((r, h))

    if len(hits) >= STRONG_N:
        kind = "buy"
        cnt, amt_by_seg = {}, {}
        for _r, h in hits:
            cnt[h["seg"]] = cnt.get(h["seg"], 0) + 1
            amt_by_seg[h["seg"]] = amt_by_seg.get(h["seg"], 0) + h["amt_yi"]
        # 主段按**金额**加权（不是只数）：11-20 午后有 2 只但只有 110 亿，
        # 尾盘 2 只有 387 亿，按只数会把主战场判反
        order = sorted(amt_by_seg, key=lambda k: -amt_by_seg[k])
        main_seg = order[0]
        main_share = amt_by_seg[main_seg] / sum(amt_by_seg.values())
        if main_share >= 0.6:
            text = "疑似买入 · %s扫货" % SEG_NAME[main_seg]
        else:
            text = "疑似买入 · " + " + ".join("%s%d只" % (SEG_NAME[k], cnt[k]) for k in order)
        window = " · ".join(SEG_WIN[k] for k in order)

        avg_ret = sum((r.get(SEG_RET[h["seg"]], 0) or 0) for r, h in hits) / len(hits)
        if len(order) == 1:
            head = "%d 只宽基 ETF 在 %s 放巨量（%.0f 亿）" % (
                len(hits), SEG_WIN[main_seg], amt_by_seg[main_seg])
        else:
            desc = "、".join("%s %d 只 %.0f 亿" % (SEG_NAME[k], cnt[k], amt_by_seg[k])
                            for k in order)
            head = "%d 只宽基 ETF 放巨量：%s" % (len(hits), desc)
        if avg_ret >= 0.2:
            sub = "%s，%s平均拉升 %+.2f%%" % (head, SEG_NAME[main_seg], avg_ret)
        elif avg_ret <= -0.2:
            sub = "%s，但%s价格没拉起来 %+.2f%%" % (head, SEG_NAME[main_seg], avg_ret)
        else:
            sub = "%s，%s价格基本持平" % (head, SEG_NAME[main_seg])
    elif len(hits) == 1:
        kind = "weak"
        r, h = hits[0]
        ret = r.get(SEG_RET[h["seg"]], 0) or 0
        text = "疑似买入 · 单只异动"
        window = SEG_WIN[h["seg"]]
        sub = "只有 %s 一只在 %s 放巨量（%.0f 亿 · 占 %.0f%% · 放量 %.1f 倍），该时段 %+.2f%%" % (
            r["label"], SEG_NAME[h["seg"]], h["amt_yi"], h["pct"], h["mult"], ret)
    else:
        kind, text, window = "none", "未发现护盘", ""
        top = max(rows, key=lambda r: _segs(r)[0][1])
        sub = "最大的一笔是 " + _miss_reason(top)
    return kind, text, sub, hits, window


def _peak(rows, tail_only=False):
    """最集中的 5 分钟：tail_only=True 时只在 14:45–15:00 内找"""
    agg = {}
    for r in rows:
        for k, v in (r.get("buckets") or {}).items():
            if tail_only and k not in ("14:50", "14:55", "15:00"):
                continue
            agg[k] = agg.get(k, 0.0) + v
    if not agg:
        return None, 0.0
    k = max(agg.items(), key=lambda kv: kv[1])
    return _fmt_hm(k[0]), k[1]


def _share_block(share):
    hist = share.get("history") or []
    detail = share.get("detail") or {}
    pos = sum(1 for v in detail.values() if v.get("amt_yi", 0) > 0)
    cnt = len(detail)
    days_pos = 0
    for r in reversed(hist):
        if r.get("net_yi", 0) > 50:
            days_pos += 1
        else:
            break
    d5 = sum(r.get("net_yi", 0) for r in hist[-5:])
    return {
        "date": share.get("date"),
        "net_yi": share.get("net_yi", 0.0),
        "pos_cnt": pos,
        "basket_cnt": cnt,
        "days_pos": days_pos,
        "d5_yi": round(d5, 1),
        "series": [{"date": r["date"], "net_yi": r.get("net_yi", 0)} for r in hist],
        "src": share.get("src") or "live",
    }


def compute(inp):
    etfs = inp.get("etfs") or []
    ordered = _rows(etfs)
    rows_all = [_row(r) for r in ordered]
    rows = rows_all[:TOP_N]

    kind, text, sub, hits, window = _verdict(ordered)
    if kind in ("buy", "weak") and hits:
        peak_win, peak_yi = _peak([r for r, _h in hits], tail_only=False)
        peak_scope = "hit"
    else:
        peak_win, peak_yi = _peak(ordered, tail_only=False)
        peak_scope = "day"

    total_dom = sum(r["dom_yi"] for r in rows_all)
    total_tail = sum(r["tail_yi"] for r in rows_all)
    rest_n = max(0, len(rows_all) - len(rows))
    rest_dom = round(total_dom - sum(r["dom_yi"] for r in rows), 1)
    rest_tail = round(total_tail - sum(r["tail_yi"] for r in rows), 1)

    share = _share_block(inp.get("share") or {})
    missing = [e["label"] for e in etfs if e.get("error")]

    rep = {
        "_data_date": inp.get("date"),
        "_generated_at": inp.get("_generated_at"),
        "_src": inp.get("_src"),
        "_note": "旁挂参考卡，不参与 XXFI 计算；结论为形态推断，不是身份认定",
        "_rule": "三段任一：占比≥%d%% 且 金额≥%d 亿 且 放量≥%.1f 倍" % (
            SEG_MIN_PCT, SEG_MIN_YI, SEG_MIN_MULT),
        "verdict": kind,
        "verdict_text": text,
        "verdict_sub": sub,
        "window": window or "—",
        "peak_window": peak_win or "—",
        "peak_amt_yi": round(peak_yi, 0),
        "peak_scope": peak_scope,
        "rows": rows,
        "rows_all": rows_all,
        "rest_n": rest_n,
        "rest_dom_yi": rest_dom,
        "rest_tail_yi": rest_tail,
        "total_dom_yi": round(total_dom, 0),
        "total_tail_yi": round(total_tail, 0),
        "n_etf": len(rows_all),
        "n_basket": len([r for r in rows_all if r["role"] == "basket"]),
        "n_watch": len([r for r in rows_all if r["role"] == "watch"]),
        "hit_n": len(hits),
        "hits": [{"label": r["label"], "seg": SEG_NAME[h["seg"]],
                  "amt_yi": h["amt_yi"], "pct": h["pct"], "mult": h["mult"]}
                 for r, h in hits],
        "share": share,
        "missing": missing,
    }
    return rep


# ------------------------------------------------------------------ demo
def _demo(kind="buy"):
    def etf(code, label, group, tail, pct, am=6.0, md=30.0, ret=0.4):
        tot = tail + am + md
        return {"code": code, "label": label, "group": group,
                "amt_all_yi": tot, "amt_am_yi": am, "amt_md_yi": md, "amt_tail_yi": tail,
                "tail_pct": tail / tot * 100, "tail_ret": ret, "close": 1.0, "mult": 3.0,
                "buckets": {"14:50": tail * 0.4, "14:55": tail * 0.45, "15:00": tail * 0.15,
                            "10:00": am * 0.5, "13:30": md * 0.5}}

    if kind == "buy":
        etfs = [etf("sz159919", "300ETF·嘉实", "沪深300", 220.9, 94.1),
                etf("sh510050", "上证50ETF", "上证50", 165.9, 68.2),
                etf("sh510300", "300ETF·华泰", "沪深300", 30.7, 16.9, am=20, md=130, ret=0.1),
                etf("sh510500", "中证500ETF", "中证500", 28.9, 24.9, am=12, md=74, ret=-0.5),
                etf("sh588080", "科创50·易方达", "科创50", 11.1, 19.9, am=9, md=35, ret=-0.9)]
        share = {"date": "2026-11-19", "prev_date": "2026-11-18", "net_yi": 360.7,
                 "detail": {"510050": {"amt_yi": 5.2}, "510300": {"amt_yi": 75.4},
                            "510310": {"amt_yi": 14.8}, "510330": {"amt_yi": 96.7},
                            "510500": {"amt_yi": 78.6}, "588000": {"amt_yi": -10.1},
                            "588080": {"amt_yi": 100.2}},
                 "history": [{"date": "2026-11-%02d" % (5 + i), "net_yi": v} for i, v in enumerate(
                     [35.1, 17.2, 3.2, -14.6, -14.8, -108.8, -49.9, 139.6, 123.9, 93.9, 360.7])]}
    elif kind == "weak":
        etfs = [etf("sh510050", "上证50ETF", "上证50", 40.0, 55.0, am=10, md=22, ret=0.3),
                etf("sh510300", "300ETF·华泰", "沪深300", 15.0, 15.0, am=30, md=55, ret=-0.2)]
        share = {"date": "2026-11-19", "net_yi": 8.0, "detail": {"510050": {"amt_yi": 8.0}},
                 "history": [{"date": "2026-11-19", "net_yi": 8.0}]}
    else:
        etfs = [etf("sh510300", "300ETF·华泰", "沪深300", 8.0, 9.0, am=40, md=42, ret=-0.3),
                etf("sh510500", "中证500ETF", "中证500", 3.0, 8.0, am=20, md=14, ret=-0.6)]
        share = {"date": "2026-11-19", "net_yi": -60.0, "detail": {"510050": {"amt_yi": -30.0}},
                 "history": [{"date": "2026-11-19", "net_yi": -60.0}]}
    return {
        "date": "2026-11-20", "today": "2026-11-20", "is_trade_day": True,
        "etfs": etfs, "share": share,
        "szse": {"asof": "2026-11-19", "asof_inferred": True, "n_codes": 4, "n_hist_days": 11},
        "_src": "demo", "_generated_at": "demo",
    }


def _demo_degraded():
    return {"date": "2026-11-20", "today": "2026-11-20", "is_trade_day": True,
            "etfs": [{"code": "sh510050", "label": "上证50ETF", "group": "上证50",
                      "error": "分时暂未获取"}],
            "share": {"date": None, "net_yi": 0.0, "detail": {}, "history": []},
            "szse": {}, "_src": "", "_generated_at": "demo"}


if __name__ == "__main__":
    import json
    import sys
    kind = sys.argv[1] if len(sys.argv) > 1 else "buy"
    inp = _demo_degraded() if kind == "degraded" else _demo(kind)
    print(json.dumps(compute(inp), ensure_ascii=False, indent=2))
