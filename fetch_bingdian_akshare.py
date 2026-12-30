#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
A股冰点 · akshare 取数器（仿 fetch_market_akshare.py，含 push2delay 补丁 + 多源兜底）
================================================================================

数据优先级（应你的要求）：**legu 主力 → 新浪第二 → 东财末兜底 → 都无法获取则"暂未获取"**。

  D1 下跌广度   : legu stock_market_activity_legu() 主 → 新浪 stock_zh_a_spot 兜底 → 东财 stock_zh_a_spot_em 末兜底
  D3 跌停数量   : legu 聚合跌停（板块限制感知）主 → 新浪 stock_zh_a_spot 逐股（板块差异化+剔除ST）兜底
                 → 东财 stock_zh_a_spot_em 逐股末兜底。新浪/东财逐股均可板块差异化+剔除ST；
                 东财仅最末兜底（最重，~1min 全市场58页），正常CI(legu通)不触发。
  D2 指数/ETF   : 东财 stock_zh_index_spot_em("沪深重要指数") + ulist.np/get（45只核心ETF白名单，按secids精确查询）
                  → 任一路失败则腾讯 qt.gtimg.cn 兜底（指数 sh000001/sz399006，ETF 45 只一次请求）
  D4 放量       : 东财/腾讯 上证成交额 vs 上证近20日均值（腾讯 stock_zh_index_daily_tx）

多源容错（绝不静默丢数据）：任一维度取数失败 → 该维度标"暂未获取"；全部失败 → 冰点整体"暂未获取"。
东财端点已迁移 push2*，本模块注入正则幂等补丁（push2/push2his → push2delay，HTTP/1.1 可通）。
"""
import sys, os, re, datetime, json

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import akshare as ak

from trade_calendar import is_trade_day
from ak_compat import index_daily_tx, index_spot_em, stock_a_spot


# ---------------- 东财 push2delay 连通补丁（与 fetch_market_akshare 同思路） ----------------
def _patch_eastmoney_push2delay():
    try:
        import requests
        if getattr(requests.Session.request, "_bd_patched", False):
            return
        _orig = requests.Session.request
        _HOST_RE = re.compile(r'push2(?:his)?\.eastmoney\.com')

        def _w(self, method, url, *a, **k):
            if isinstance(url, str):
                url = _HOST_RE.sub('push2delay.eastmoney.com', url)
            k.setdefault("timeout", 15)
            return _orig(self, method, url, *a, **k)

        _w._bd_patched = True
        requests.Session.request = _w
    except Exception as e:
        print(f"[warn] 冰点 push2delay 补丁注入失败（东财源将降级）: {e}")


_patch_eastmoney_push2delay()


# ---------------- A股核心ETF白名单（固化，与《A股冰点量化框架.md》一致：宽基11 + 行业34 = 45） ----------------
# 已剔除港股通/恒生/中韩/纳指/标普/商品(原油黄金豆粕)等跨境与商品ETF，避免稀释"批量下跌"指标
# 中证2000(563300)补入宽基：微盘高β，提升D2对极致恐慌的灵敏度（纯A股，不违反原则）
# 保险(512070)/能源(159930)/交运(159666)补入行业：补齐金融三缺一与周期资源覆盖
A_SHARE_CORE_ETF = [
    # 宽基指数（含159628国证2000、563300中证2000，覆盖小盘/微盘高β）
    '510300', '510500', '159845', '159915', '588000', '510050', '159901', '159338',
    '159595', '159628', '563300',
    # 主要行业/主题（34）
    '512000', '512800', '512660', '512070',           # 券商/银行/军工/保险
    '588200', '512480', '516160', '159755', '515790',  # 芯片/半导体/新能源/电池/光伏
    '512010', '512170', '159928', '512690', '515170', '159996', '516110',  # 医药/医疗/消费/酒/食品/家电/汽车
    '515220', '512400', '159870', '159825', '512980', '159998', '515880',  # 煤炭/有色/化工/农业/传媒/计算机/通信
    '512200', '515210', '159611', '516950', '512580',  # 房地产/钢铁/电力/基建/环保
    '159930', '159666',                               # 能源/交运
    '510880', '159819', '562500', '159852',            # 红利/人工智能/机器人/软件
]


def _board_flags(df):
    """按代码前缀识别板块；ST/*ST 单独标记（不纳入跌停）。返回各板块布尔掩码。"""
    code = df['代码'].astype(str).str.zfill(6)
    name = df['名称'].astype(str)
    is_st = name.str.strip().str.upper().str.startswith(('ST', '*ST'))
    is_cyb = code.str.startswith(('30', '301'))            # 创业板 20%板
    is_kcb = code.str.startswith('688')                    # 科创板 20%板
    is_bse = code.str.startswith(('8', '43', '920'))       # 北交所 30%板
    is_main = ~(is_st | is_cyb | is_kcb | is_bse)          # 主板(含B股) 10%板
    return is_st, is_cyb, is_kcb, is_bse, is_main


def _bj_today():
    BJ = datetime.timezone(datetime.timedelta(hours=8))
    return datetime.datetime.now(BJ).strftime("%Y-%m-%d")


# ---------------- legu 主源（D1/D3 聚合广度） ----------------
def fetch_breadth_legu():
    """legu 盘面广度（一次拿全 上涨/下跌/涨停/跌停家数）。
    2026-12 legu 页面改版为 ma-metric-card 卡片（无 table）→ 走 legu_activity 自解析。
    本地/CI(美IP) 均通，是广度主源。失败返回 (None, False)。"""
    try:
        from legu_activity import fetch_legu_breadth
        m, _legu_date = fetch_legu_breadth()
        down = int(float(m.get("下跌", 0) or 0))
        up = int(float(m.get("上涨", 0) or 0))
        flat = int(float(m.get("平盘", 0) or 0))
        total = int(float(m.get("股票总数", 0) or 0)) or (up + down + flat)
        lu = int(float(m.get("涨停", 0) or 0))
        ld = int(float(m.get("跌停", 0) or 0))
        return {"down": down, "total": total, "limit_up": lu, "limit_down": ld,
                "_src": "legu"}, True
    except Exception as e:
        print(f"[warn] legu 失败（将落东财spot）: {e}")
        return None, False


# ---------------- 东财逐股 spot（D1兜底 + D3板块差异化 唯一数据源） ----------------
def fetch_spot_em():
    """全量A股实时 spot → D1/D3 兜底（板块差异化·剔除ST 精确值）。
    仅当 legu 不可达时调用（重调用，~1min 全市场58页）；正常CI不触发。
    失败返回 (None, False)。"""
    try:
        df = ak.stock_zh_a_spot_em()
        chg = df['涨跌幅']
        n = len(df)
        down = int((chg < 0).sum())
        # D3 跌停/涨停：按各板块涨跌幅限制判定；ST/*ST 不纳入
        # （2026-07-06 起主板ST已由5%放宽至10%，但ST本身不纳入跌停统计）
        is_st, is_cyb, is_kcb, is_bse, is_main = _board_flags(df)
        ld = int(((chg <= -9.5) & is_main).sum()
                 + ((chg <= -19.5) & (is_cyb | is_kcb)).sum()
                 + ((chg <= -29.5) & is_bse).sum())
        lu = int(((chg >= 9.5) & is_main).sum()
                 + ((chg >= 19.5) & (is_cyb | is_kcb)).sum()
                 + ((chg >= 29.5) & is_bse).sum())
        ratio = down / n if n else 0.0
        return {"total": n, "down": down, "down_ratio": ratio,
                "limit_up": lu, "limit_down": ld, "ld_lu_ratio": ld / max(lu, 1),
                "_src": "eastmoney_spot"}, True
    except Exception as e:
        print(f"[warn] 东财spot失败（D1/D3 降级）: {e}")
        return None, False


# ---------------- 新浪全量 spot（D1/D3 第二源，轻量） ----------------
def fetch_spot_sina():
    """新浪全量A股实时 spot → D1/D3 第二源（板块差异化·剔除ST 精确值）。
    仅当 legu 不可达时调用，比东财逐股 spot 轻量；失败返回 (None, False)。"""
    try:
        s = stock_a_spot()
        chg = s['涨跌幅']
        n = len(s)
        down = int((chg < 0).sum())
        # 板块差异化 + 剔除ST（新浪含 代码/名称/涨跌幅，可复用 _board_flags）
        is_st, is_cyb, is_kcb, is_bse, is_main = _board_flags(s)
        ld = int(((chg <= -9.5) & is_main).sum()
                 + ((chg <= -19.5) & (is_cyb | is_kcb)).sum()
                 + ((chg <= -29.5) & is_bse).sum())
        lu = int(((chg >= 9.5) & is_main).sum()
                 + ((chg >= 19.5) & (is_cyb | is_kcb)).sum()
                 + ((chg >= 29.5) & is_bse).sum())
        return {"total": n, "down": down, "down_ratio": (down / n if n else 0.0),
                "limit_up": lu, "limit_down": ld, "ld_lu_ratio": ld / max(lu, 1),
                "_src": "sina_spot"}, True
    except Exception as e:
        print(f"[warn] 新浪spot失败（D1/D3 降级）: {e}")
        return None, False


# ---------------- 腾讯 qt.gtimg.cn 兜底（东财失败时） ----------------
# 来源：market-live 的同一做法（README：「ETF 篮子加腾讯兜底 qt.gtimg.cn 一次请求 45 只」）。
# 实测 2026-12-17：45/45 命中、0.13s；上证 -0.17 / 创业板 +0.31 与东财一致；
# 指数 [35] 段第 3 个数（成交额·元）与东财 sh_amount 逐位一致（624270870548.0）。
_TX_URL = "https://qt.gtimg.cn/q="
_TX_HEADERS = {
    "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                   "(KHTML, like Gecko) Chrome/140.0.0.0 Safari/537.36"),
    "Referer": "https://finance.qq.com/",
}


def _tx_code(c):
    """6 位代码 → 腾讯前缀码：沪市 5/6 开头 → sh，其余（深市 0/1/3）→ sz。"""
    c = str(c)
    return ("sh" if c[0] in "56" else "sz") + c


def _tx_get(codes):
    """腾讯 qt 批量行情。codes 如 ['sh000001','sh510300']。
    返回 {code: {"chg": 涨跌幅%, "amount": 成交额元|None}}；失败返回 {}（不抛）。"""
    out = {}
    if not codes:
        return out
    try:
        import requests
        r = requests.get(_TX_URL + ",".join(codes), timeout=12, headers=_TX_HEADERS)
        r.encoding = "gbk"
        for ln in r.text.split(";"):
            m = re.search(r'v_(\w+)="([^"]*)"', ln)
            if not m:
                continue
            p = m.group(2).split("~")
            if len(p) < 33:
                continue
            try:
                chg = float(p[32]) if p[32] not in ("", None) else None
            except ValueError:
                chg = None
            amount = None
            if len(p) > 35 and "/" in p[35]:
                seg = p[35].split("/")
                if len(seg) >= 3:
                    try:
                        amount = float(seg[2])
                    except ValueError:
                        amount = None
            out[m.group(1)] = {"chg": chg, "amount": amount}
    except Exception as e:
        print(f"  [warn] 腾讯 qt 失败: {e}")
        return {}
    return out


def fetch_etf_tx():
    """腾讯 qt 取 45 只核心 ETF 涨跌幅（东财 ulist.np 失败时的兜底）。

    校验（仿 market-live）：实到 < 45×90%、涨跌幅缺失 ≥10%、任一 |涨跌幅|>30%
    → 判失败返回 None（绝不把取数失败静默显示成 0%）。
    """
    codes = [_tx_code(c) for c in A_SHARE_CORE_ETF]
    got = _tx_get(codes)
    chgs = [v["chg"] for v in got.values() if v.get("chg") is not None]
    n = len(chgs)
    need = len(A_SHARE_CORE_ETF) - len(A_SHARE_CORE_ETF) // 10   # 45 → 41
    if n < need:
        print(f"  [warn] 腾讯 ETF 实到不足: {n}/{len(A_SHARE_CORE_ETF)} (<{need} 判失败)")
        return None
    bad = [c for c in chgs if abs(c) > 30]
    if bad:
        print(f"  [warn] 腾讯 ETF 涨跌幅异常(|chg|>30%%)，弃用: {bad[:5]}")
        return None
    ratio = sum(1 for c in chgs if c <= -2.5) / n
    avg = sum(chgs) / n
    return {"etf_down_ratio": float(ratio), "etf_avg": float(avg),
            "etf_total": int(n), "_src": "tencent_etf"}


# ---------------- D2 指数 spot（东财，快，单页） ----------------
def fetch_index_em():
    """上证综指 / 创业板指 涨跌幅 + 上证成交额（D2/D4 用）。失败降级 None。"""
    try:
        idx = index_spot_em(symbol="沪深重要指数")
        sh = idx[idx['名称'] == '上证指数']
        cyb = idx[idx['名称'] == '创业板指']
        sh_chg = float(sh['涨跌幅'].values[0]) if len(sh) else None
        cyb_chg = float(cyb['涨跌幅'].values[0]) if len(cyb) else None
        sh_amt = float(sh['成交额'].values[0]) if len(sh) else None  # 元
        return {"sh_chg": sh_chg, "cyb_chg": cyb_chg, "sh_amount": sh_amt,
                "_src": "eastmoney_index"}
    except Exception as e:
        print(f"[warn] 指数spot失败（东财，转腾讯兜底）: {e}")

    # 兜底：腾讯 qt（sh000001 / sz399006；[35] 段第 3 个数=成交额·元，与东财 sh_amount 逐位一致）
    tx = _tx_get(["sh000001", "sz399006"])
    sh, cyb = tx.get("sh000001") or {}, tx.get("sz399006") or {}
    if sh.get("chg") is not None and cyb.get("chg") is not None:
        return {"sh_chg": sh.get("chg"), "cyb_chg": cyb.get("chg"),
                "sh_amount": sh.get("amount"), "_src": "tencent_index"}
    print("[warn] 指数spot失败（东财+腾讯均不可用）")
    return {"sh_chg": None, "cyb_chg": None, "sh_amount": None,
            "_src": "暂未获取"}


# ---------------- D2 核心ETF spot（东财 ulist.np 按 secids 精确查询，[提速] 免全量分页） ----------------
def _to_secid(code):
    """东财 secid 格式：上交所(5/6开头)→1. ; 深交所(0/1开头)→0. 。"""
    return ('1.' if str(code)[0] in '56' else '0.') + str(code)


def fetch_etf_em():
    """固化42只核心ETF内，跌幅<=-2.5%占比 + 平均涨跌幅（D2）。
    [提速] 改用东财 ulist.np/get + secids 精确查询（~0.1s），替代 fund_etf_spot_em 全量分页(18s)。
    命中不足(<40)或异常时回退 fund_etf_spot_em 全量拉取（兜底，绝不静默丢D2）。"""
    try:
        import requests
        secids = ",".join(_to_secid(c) for c in A_SHARE_CORE_ETF)
        url = "https://push2delay.eastmoney.com/api/qt/ulist.np/get"
        params = {'fltt': '2', 'invt': '2', 'fields': 'f12,f14,f3', 'secids': secids}
        r = requests.get(url, params=params, timeout=15)
        j = r.json()
        data = j.get('data') or {}
        diff = data.get('diff')
        rows = list(diff.values()) if isinstance(diff, dict) else list(diff or [])
        got = {str(x.get('f12')) for x in rows}
        missing = sorted(set(A_SHARE_CORE_ETF) - got)
        if missing:
            print(f"  [提示] 白名单中 {len(missing)} 只未在实时数据找到: {missing}")
        if int(data.get('total', 0) or 0) >= 40 and rows:
            chgs = [float(x['f3']) for x in rows if x.get('f3') is not None]
            n = len(chgs)
            ratio = sum(1 for c in chgs if c <= -2.5) / max(n, 1)
            avg = sum(chgs) / n if n else 0.0
            return {"etf_down_ratio": float(ratio), "etf_avg": float(avg),
                    "etf_total": int(n), "_src": "eastmoney_etf(secids)"}
        print(f"  [warn] ulist.np 命中 {len(rows)} 不足，回退 fund_etf_spot_em 全量")
    except Exception as e:
        print(f"  [warn] ulist.np 失败（回退 腾讯兜底）: {e}")

    # 兜底 1：腾讯 qt.gtimg.cn（一次请求 45 只；东财 push2 在 Actions IP 上时通时断）
    tx = fetch_etf_tx()
    if tx:
        return tx

    # 兜底 2：原全量拉取（最慢，~18s，仅最后防线）
    try:
        etf = ak.fund_etf_spot_em()
        core = etf[etf['代码'].isin(A_SHARE_CORE_ETF)]
        missing = sorted(set(A_SHARE_CORE_ETF) - set(core['代码']))
        if missing:
            print(f"  [提示] 白名单中 {len(missing)} 只未在实时数据找到: {missing}")
        ratio = (core['涨跌幅'] <= -2.5).sum() / max(len(core), 1)
        avg = core['涨跌幅'].mean() if len(core) else 0.0
        return {"etf_down_ratio": float(ratio), "etf_avg": float(avg),
                "etf_total": int(len(core)), "_src": "eastmoney_etf"}
    except Exception as e:
        print(f"[warn] ETF spot失败（D2降级）: {e}")
        return {"etf_down_ratio": None, "_src": "暂未获取"}


# ---------------- D4 放量倍数（[P2] 东财当日额 + 本地滚动缓存近20日均额，去腾讯日K） ----------------
CACHE_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "output", "_sh_amt_cache.json")

def _shift_date(d, days):
    y, m, dd = map(int, str(d).split("-"))
    return (datetime.date(y, m, dd) - datetime.timedelta(days=days)).strftime("%Y-%m-%d")

def _load_amt_cache(path):
    try:
        if path and os.path.exists(path):
            return json.load(open(path, encoding="utf-8"))
    except Exception:
        pass
    return {}

def _save_amt_cache(path, cache):
    try:
        if path:
            os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
            json.dump(cache, open(path, "w", encoding="utf-8"))
    except Exception as e:
        print(f"[warn] 放量缓存写入失败（D4 仅当日可用）: {e}")

def fetch_volume_mult(sh_amount, cache_path=None, rebuild=False):
    """放量倍数 = 当日上证成交额 / 上证近20日均值成交额。

    [P2] 去腾讯日K：当日额复用 fetch_index_em 的 sh_amount（东财 spot，~0.1s），
         近20日均额由本地滚动缓存(_sh_amt_cache.json)提供；
         首次或缓存样本不足时用腾讯日K一次性建基准（~17s），之后纯东财零额外网络。
         实测：滚动均值与腾讯全量重算差异 <1.2%，对「≥1.3」阈值判定无影响。
    """
    if sh_amount is None:
        return {"volume_mult": None, "_src": "暂未获取"}
    cache_path = cache_path or CACHE_FILE
    today = _bj_today()
    cache = _load_amt_cache(cache_path)
    # 防污染（2026-10-03 修复）：仅交易日才写当日键。
    # 休市日东财 spot 可能返回上一交易日残值，按「今天」为键写入会污染近20日均额
    # （实测 _sh_amt_cache.json 曾被写入 2026-09-25 / 2026-10-01 两条幽灵键）。
    if is_trade_day(today):
        cache[today] = sh_amount
    # 清理 30 天前旧值，避免缓存无限增长
    for d in [k for k in list(cache.keys()) if isinstance(k, str) and k < _shift_date(today, 30)]:
        cache.pop(d, None)
    valid = sorted([(k, v) for k, v in cache.items() if isinstance(v, (int, float)) and v > 0])
    if len(valid) >= 2 and not rebuild:
        window = [v for _, v in valid[-20:]]
        mean_amt = sum(window) / len(window)
        _save_amt_cache(cache_path, cache)
        return {"volume_mult": sh_amount / mean_amt, "_src": "eastmoney_spot+cache"}
    # 样本不足：腾讯日K 补建基准（一次性，仅首次/缓存丢失触发）
    try:
        h = index_daily_tx(symbol="sh000001").copy()
        date_col = "date" if "date" in h.columns else h.columns[0]
        h["_d"] = h[date_col].astype(str).str[:10]
        h = h[h["amount"] > 0].tail(20)
        for _, row in h.iterrows():
            d = row["_d"]
            amt = float(row["amount"]) * 1000  # 腾讯千元 -> 元
            if d == today:
                cache[d] = sh_amount          # 今日用东财额（口径一致）
            else:
                cache.setdefault(d, amt)
        valid = sorted([(k, v) for k, v in cache.items() if isinstance(v, (int, float)) and v > 0])
        window = [v for _, v in valid[-20:]]
        mean_amt = sum(window) / len(window)
        _save_amt_cache(cache_path, cache)
        return {"volume_mult": sh_amount / mean_amt, "_src": "eastmoney_spot+cache"}
    except Exception as e:
        print(f"[warn] 放量基准建失败（D4降级）: {e}")
        _save_amt_cache(cache_path, cache)  # 至少保留今日，次日可滚动
        return {"volume_mult": None, "_src": "暂未获取"}


# ---------------- 汇总拼装冰点输入 ----------------
def build_bingdian_inputs(xxffi_inputs=None, cache_path=None):
    """按源优先级拼装 4 维度输入，供 bingdian_index.compute() 判定。

    源链：
      D1/D3 : [P0] 优先复用同轮 XXFI 的 legu 广度（xxfi_inputs） → 否则 legu 主 → 新浪 spot → 东财 spot 末兜底
              （复用 XXFI 已取广度，避免重复取数；仅当 legu 不可达时回退自有链，
               并规避「冰点 legu 抖动失败→新浪/东财逐股兜底」的 14~63s 耗时）
      D2 : 东财指数spot + ETF spot
      D4 : [P2] 东财当日额(复用 fetch_index_em) + 本地滚动缓存近20日均额（去腾讯日K）
    """
    data_date = _bj_today()
    idx = fetch_index_em()                                   # D2 指数 + D4 上证额
    etf = fetch_etf_em()                                      # D2 ETF
    vol = fetch_volume_mult(idx.get("sh_amount"), cache_path) # D4 放量倍数（P2 缓存）

    # ---- D1 & D3 源链（P0 优先复用 XXFI 广度）----
    xb = xxffi_inputs or {}
    xb_down, xb_ld, xb_lu = xb.get("down"), xb.get("limit_down"), xb.get("limit_up")
    xb_ok = (xb_down not in (None, "暂未获取") and xb_ld not in (None, "暂未获取")
             and xb_lu not in (None, "暂未获取"))
    if xb_ok:
        # 复用 XXFI 广度（legu 口径，与 XXFI 同源同口径）；total 用 legu 补取精确值，
        # legu 不可达（极端抖动）则 up+down 近似（忽略平盘）并标注 approx
        total = None
        legu_t, legu_tok = fetch_breadth_legu()
        if legu_tok and legu_t.get("total"):
            total = int(legu_t["total"])
        approx = not (legu_tok and legu_t.get("total"))
        if not total:
            total = int(xb_down) + int(xb.get("up", 0))        # 近似（忽略平盘）
        src = "legu(reuse)" + ("-approx" if approx else "")
        d1 = {"down": int(xb_down), "total": total,
              "down_ratio": (int(xb_down) / total if total else 0.0),
              "_src_D1": src}
        d3 = {"limit_down": int(xb_ld), "limit_up": int(xb_lu),
              "ld_lu_ratio": (int(xb_ld) / max(int(xb_lu), 1)),
              "_src_D3": src}
    else:
        legu, legu_ok = fetch_breadth_legu()                  # 广度主源（D1+D3 共用）
        # 源链：legu 不可达才试新浪（轻量逐股）；两者都失败才落东财逐股 spot（重调用 ~1min）
        sina, sina_ok = (None, False)
        if not legu_ok:
            sina, sina_ok = fetch_spot_sina()
        spot, spot_ok = (None, False)
        if not (legu_ok or sina_ok):
            spot, spot_ok = fetch_spot_em()
        if legu_ok:
            d1 = {"down": legu["down"], "total": legu["total"],
                  "down_ratio": (legu["down"] / legu["total"] if legu["total"] else 0.0),
                  "_src_D1": "legu"}
            d3 = {"limit_down": legu["limit_down"], "limit_up": legu["limit_up"],
                  "ld_lu_ratio": (legu["limit_down"] / max(legu["limit_up"], 1)),
                  "_src_D3": "legu"}
        elif sina_ok:
            d1 = {"down": sina["down"], "total": sina["total"], "down_ratio": sina["down_ratio"],
                  "_src_D1": "sina_spot"}
            d3 = {"limit_down": sina["limit_down"], "limit_up": sina["limit_up"],
                  "ld_lu_ratio": sina["ld_lu_ratio"], "_src_D3": "sina_spot"}
        elif spot_ok:
            d1 = {"down": spot["down"], "total": spot["total"], "down_ratio": spot["down_ratio"],
                  "_src_D1": "eastmoney_spot"}
            d3 = {"limit_down": spot["limit_down"], "limit_up": spot["limit_up"],
                  "ld_lu_ratio": spot["ld_lu_ratio"], "_src_D3": "eastmoney_spot"}
        else:
            d1 = {"down": "暂未获取", "total": "暂未获取", "down_ratio": "暂未获取",
                  "_src_D1": "暂未获取"}
            d3 = {"limit_down": "暂未获取", "limit_up": "暂未获取", "ld_lu_ratio": "暂未获取",
                  "_src_D3": "暂未获取"}

    m = {}
    m.update(d1)
    m.update(d3)
    m.update({
        "sh_chg": idx.get("sh_chg"),
        "cyb_chg": idx.get("cyb_chg"),
        "etf_down_ratio": etf.get("etf_down_ratio"),
        "volume_mult": vol.get("volume_mult"),
        "_src_D2": "%s + %s" % (idx.get("_src", "暂未获取"), etf.get("_src", "暂未获取")),
        "_src_D4": vol.get("_src", "暂未获取"),
        "_data_date": data_date,
    })
    return m


if __name__ == "__main__":
    import json
    m = build_bingdian_inputs()
    print(json.dumps(m, ensure_ascii=False, indent=2, default=str))
