# -*- coding: utf-8 -*-
"""legu（乐咕乐股）盘面广度抓取 —— 适配 2026-12 页面改版。

背景
  改版前：<table> + <div class="metric-activity"> + <div class="market-activity-meta">
          akshare.stock_market_activity_legu() 用 pandas.read_html() 解析
  改版后：整页没有 table → akshare 该接口报 "No tables found"
          （且旧的 metric-activity / market-activity-meta 两个 div 也一起没了）
  新结构：10 张 <div class="ma-metric-card">
            <span class="ma-metric-label">上涨</span>
            <strong class="ma-metric-value is-up">1304</strong>
          </div>
          另有「更新时间：2026-12-30 15:00:00」「数据日期 2026-12-30」

对外只暴露 fetch_legu_breadth(timeout=25) -> (dict, date_str)：
  dict 键与 akshare 旧返回的 item 对齐（上涨/下跌/平盘/停牌/涨停/跌停/
  真实涨停/真实跌停/ST涨停/ST跌停 + 推导的 股票总数），值都是 int；
  日期形如 "2026-12-30"（拿不到为空串）。

解析不到（页面又改版 / 网络失败）时回退 akshare 旧接口；
两者都失败就抛异常 —— 调用方原有的「新浪 spot / 东财 spot」降级链照旧生效。
"""
import re

import requests
from bs4 import BeautifulSoup

_URL = "https://legulegu.com/stockdata/market-activity"
_HEADERS = {
    "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                   "(KHTML, like Gecko) Chrome/140.0.0.0 Safari/537.36"),
    "Referer": "https://legulegu.com/",
}


def _parse_cards(html):
    """解析改版后的 ma-metric-card 卡片。返回 (dict, "YYYY-MM-DD")。

    校验：上涨/下跌/涨停/跌停 四张卡必须都在，否则判解析失败（抛 ValueError）。
    """
    soup = BeautifulSoup(html, "lxml")
    out = {}
    for card in soup.select("div.ma-metric-card"):
        lab = card.select_one(".ma-metric-label")
        val = card.select_one(".ma-metric-value")
        if not lab or not val:
            continue
        txt = val.get_text(strip=True).replace(",", "").strip()
        try:
            out[lab.get_text(strip=True)] = int(float(txt))
        except ValueError:
            continue

    if sum(1 for k in ("上涨", "下跌", "涨停", "跌停") if k in out) < 4:
        raise ValueError("ma-metric-card 解析不足（命中 %s）" % list(out.keys()))

    # 股票总数：页面口径「含平盘、停牌股」→ 四者相加；页面本身不直接给这个数
    if "股票总数" not in out:
        parts = [out.get(k) for k in ("上涨", "下跌", "平盘", "停牌")]
        if all(v is not None for v in parts):
            out["股票总数"] = sum(parts)

    text = soup.get_text(" ", strip=True)
    m = (re.search(r"数据日期\s*(\d{4}-\d{2}-\d{2})", text)
         or re.search(r"更新时间：\s*(\d{4}-\d{2}-\d{2})", text))
    date = m.group(1) if m else ""
    return out, date


def fetch_legu_breadth(timeout=25):
    """抓 legu 盘面广度。成功返回 (dict, "YYYY-MM-DD")；
    新页面解析失败 → 回退 akshare 旧接口（若它还能跑）；都失败抛异常。"""
    try:
        r = requests.get(_URL, headers=_HEADERS, timeout=timeout)
        r.raise_for_status()
        return _parse_cards(r.text)
    except Exception as e:
        print(f"[warn] legu 新页面解析失败（{e}），回退 akshare 旧接口")

    import akshare as ak
    d = ak.stock_market_activity_legu()
    m = dict(zip(d["item"], d["value"]))
    return m, str(m.get("统计日期", "") or "")[:10]
