# 小旭恐惧指数 · XiaoXu Fear Index (XXFI)

把当前 A 股市场数据映射为一个 **0–100 的反向情绪指标**（类似 VIX/VXN 的散户行为版），用于判断市场情绪极端点并给出反向操作参考。灵感来自朋友"小旭" 2024–2026 的真实炒股实录：反复"卖飞""买在山顶""恐慌割肉在底部"。

> **核心思想**：散户（尤其小旭式）的"恐惧"常出现在阶段底部、"贪婪"常出现在阶段顶部。把市场当下的恐惧/贪婪量化 → 反向参考：越恐惧越该买、越贪婪越该卖。

### 四个指标（一主三挂）

| 指标 | 角色 | 判定 | 产物 |
|---|---|---|---|
| **XXFI 小旭恐惧指数** | **主指标**，决定信号 | 0–100 反向情绪分 → BUY / ACCUMULATE / HOLD / REDUCE / SELL | `xxfi_report.json` |
| **❄ 冰点参考** | 旁挂，不影响 XXFI | 4 维度（下跌广度 / 指数·ETF跌幅 / 跌停数量 / 放量恐慌）**全部满足**才判冰点（一年 ≤3 次） | `bingdian_report.json` |
| **📐 850天线抄底坐标** | 旁挂，不影响 XXFI | plutus 观点：四大指数收盘跌破 / 盘中跌破后收回 **850日线**（近850交易日收盘均价） | `ma850_report.json` |
| **🌱 底部区域判断** | 旁挂，不影响 XXFI | 地量：当日全市场成交额 **≤ 近90日峰值 × 50%** | `dibudian_report.json` + `dibudian_state.json` |

三个旁挂指标**只做展示与参考**，绝不修改 XXFI 的任何原始计算与输出；任一旁挂取数失败只标「暂未获取」，不拖累主指标。

## 实时结果（GitHub Actions 自动更新）

每个交易日 **16:20（北京时间）** 由 Cloudflare Worker qdii-dispatch 触发（心跳每 5 分钟，到点 workflow_dispatch），产物提交到 `output/`。16:20 触发恰在盘后数据（16:00+ 定稿）之后，非交易日由下方 check 门控跳过：

- 📄 [`output/xxfi_report.md`](output/xxfi_report.md) — 当日人类可读报告
- 🧾 [`output/xxfi_report.json`](output/xxfi_report.json) — 当日结构化结果（含 `_breadth_source` / `_retail_net_source` 溯源字段、`_generated_at` 更新时间（北京时间，精确到秒）、`_data_date` 数据日期）
- 📈 [`output/history.jsonl`](output/history.jsonl) — 每日一行历史：`{date, xxfi, greed, signal, level}`（由每日 cron 自动累积）
- ❄ [`output/bingdian_report.json`](output/bingdian_report.json) — 冰点参考结构化结果（4 维度明细 + 判定标准 + 溯源标记），旁挂展示、不影响 XXFI
- 🌱 [`output/dibudian_report.json`](output/dibudian_report.json) — 底部区域判断（地量）结构化结果（当日/近90日峰值成交额 + 比率 + 近30日回看 `hist30`），旁挂展示、不影响 XXFI
- 🗓 [`output/dibudian_state.json`](output/dibudian_state.json) — 底部区域**跨日持久状态**：`{last_bottom_date, last_bottom_volume}`，让"最近一次底部区域日"一直显示到被新的满足日取代
- 📐 [`output/ma850_report.json`](output/ma850_report.json) — 850天线抄底坐标结构化结果（四大指数现价 / 850线 / 收盘偏离 / 当日最低偏离 / 最近触发日 + 综合状态），旁挂展示、不影响 XXFI
- 🧾 [`output/ma850_history.jsonl`](output/ma850_history.jsonl) — 850 信号每日一行历史：`{date, verdict, below_count, touch_count, dev, ma850, close}`（由 CI 自动累积，供以后回看信号反复性与复盘）
- 💾 [`output/_turnover_cache.json`](output/_turnover_cache.json) — 全市场成交额滚动缓存 `{date: 元}`，底部区域的近90日峰值来源（由 CI 每交易日追加、自动提交持久化）

### 🌐 网页版（GitHub Pages 自动发布）

每次运行后自动生成自包含静态页 **[https://homjanon.github.io/xiaoxu-fear/](https://homjanon.github.io/xiaoxu-fear/)**，内容含：

- **最新结果卡**：大号 XXFI（主表·决定信号）+ 贪婪指数（副表·辅助诊断）+ 信号徽章 + 一句话建议
- **分项得分**：恐惧 4 项 / 贪婪 5 项进度条（恐惧/贪婪两表列宽对齐、手机端自适应不溢出）
- **对照参考表**：XXFI 绝对区间 → 等级 / 信号 / 含义，并标注「两表独立、非互补」
- **历史趋势**：内联 SVG 折线（XXFI vs 贪婪）+ 近 10 日数据表（运行数日后自动出现）
- **冰点参考卡**（旁挂右侧）：独立"A股冰点"参考指标（不影响 XXFI 任何原始计算/展示）。含冰点结论 + 4 格冰冷计（满足维度点亮）+ 4 维度明细（下跌广度 / 指数·ETF跌幅 / 跌停数量 / 放量恐慌），**每个维度下方用小字标注判定标准**（如 `D1 下跌广度` 下注明 `（下跌≥4000 且 占比≥85%）`），溯源标记（legu / sina_spot / eastmoney_spot）一并呈现
- **850天线抄底坐标卡**（旁挂，📐 plutus 观点）：独立参考指标（不影响 XXFI）。含综合状态（未到 / 盘中跌破后收回 / 局部·多数·全面进入）+ 4 格指数坐标（中证1000 / 沪深300 / 上证 / 创业板：现价、850线、收盘偏离、当日最低偏离）+ 中证1000 上次收盘跌破日与“距上次收盘跌破已 N 个交易日” + 移动靶风险小注。收盘偏离按 A 股惯例红涨绿跌；中证1000 格加框（plutus 原文举例）
- **底部区域判断卡**（旁挂，🌱 地量区域）：独立参考指标（同样不影响 XXFI）。含判定状态（底部区域日 / 非底部区域日）+ **最近一次底部区域日**（跨日持久显示）+ 3 格明细（当日全市场成交额 / 近90日最高 / 当前比率与阈值）+ 比率进度条（50% 处标红线阈值）+ **近30日成交额趋势柱图**
- **近30日趋势柱图**（底部区域卡内，内联 SVG）：柱体 ≤ 阈值染绿、其余灰，最右一根为当日（加描边）；灰色虚线=近90日峰值、红色虚线=底部阈值（峰值×50%，标注具体万亿值），**参考线与文字绘制在柱体之上并带白色描边 halo**，任何底色下都清晰；x 轴标注首/中/尾三日，并额外用绿色加粗 + ▲ 标出**窗口内成交额最低日**（若最低日恰为首/中/尾则不重复标注）；日期统一 `MM-DD` 不含年份，跨年窗口直接显示 `12-31` / `01-05`
- **页头时间标识**：顶部一行同时标注「数据日期」（数据所属交易日，周末/非交易日运行时≠当天）与「更新时间」（数据生成的**北京时间，精确到秒**，如 `2026-07-20 16:35:12`），与 douban-tracker 看板口径一致，便于核对数据时效

由 `render_html.py` 读取 `xxfi_report.json` + `history.jsonl` + `bingdian_report.json` + `dibudian_report.json` + `ma850_report.json` 渲染，经 Actions 提交到 `docs/index.html`；GitHub Pages 源已设为 `main/docs` 自动发布，永远是最新结果。

## 自动运行触发方案

针对"开盘瞬间资金流向缺失、非交易日空跑"的问题，重新设计了触发逻辑。依据 A 股数据更新节奏（北京时间）：

```
09:30 开盘 → 15:00 收盘 → 15:00~16:00 涨跌家数 / 涨停跌停池 / 主力资金流向 陆续定稿（注：上证指数日K接口滞后约1天，当日指数值改由新浪实时 spot 补充）
                              ↑ 16:20 Cloudflare 触发（数据已就绪）
```

三条约束的落地：

| 约束 | 方案 | 实现 |
|---|---|---|
| **① 交易日筛选** | 仅在交易日执行，非交易日（含节假日/休市）完全不触发 | cron 仅覆盖周一至五；`check` 步骤用 `calendar_trade_date_hist_sina()`（经 `ak_compat` 兼容旧名）**精确排除法定节假日/休市日（含调休）**，不靠"周一到五"硬猜 |
| **② 执行时机** | 避开开盘数据空窗，待资金流向定稿后执行 | Cloudflare qdii-dispatch 每天 **16:20**（北京时间）触发 workflow_dispatch；`check` 步骤改判「交易日历 + 北京时间≥15:00 收盘后」，不再依赖滞后的指数日K末根（当日指数值由实时 spot 补充，见 `fetch_market_akshare.fetch_index_spot`） |
| **③ 每日频次** | 单日单次，不产生无效执行 | 盘后单次运行；非交易日 / 数据未就绪由 `check` 步骤 `skip`，后续步骤 `if: steps.check.outputs.trade == '1'` 全部跳过 |

- **四个指标同进同退**：XXFI 主表、冰点参考、底部区域判断、850天线抄底坐标没有各自独立的触发器，都是 `xxfi-daily.yml` 里的并列 step，`if` 条件逐字相同（`steps.check.outputs.trade == '1' || github.event.inputs.force == 'true'`）——同一个触发通道、同一个交易日闸门、同一次提交。
- 也可在 Actions 页面 **手动触发**（`workflow_dispatch`）：**勾选 `force=true`** 才是「任意时间强制重算」——盘中出**盘中快照**、收盘后出**当日收盘值**（周末/非交易日仍取最近交易日），用于验证链路或补算；
  **不勾则与自动调度同门控**（仅交易日 + 盘后执行）。⚠️ 自动调度（Worker 心跳）不得传 `force`。
- 防污染：仅当 `_data_date` == 当天 且 **该日为交易日**（交易日历判定，排除法定假期） 且 已收盘（北京时间 ≥15:00）才写入历史趋势；`_data_date` ≠ 当天（周末/非交易日）或盘中快照（<15:00）均跳过写入，避免脏数据/盘中值污染趋势；同日已存在则跳过（防手动触发与 cron 重复追加）。
- **桌面 tdx 实时播报仍保留 09:30**：那是 WorkBuddy 交互场景（用通达信连接器实时取数，小旭可在开盘看一眼），与 Actions 盘后跑（akshare 开盘数据不全）职责互补。

### ⚠️ 门控语义与 `force`（2026-10-03 修复）

**自动调度（Worker 心跳）与人工补算走的是同一个 `workflow_dispatch` 事件**，因此**无法用事件类型区分**两者。2026-09-02 把触发通道从 GitHub schedule 改为 Worker 每日 `workflow_dispatch` 后，step 条件里遗留的 `|| github.event_name == 'workflow_dispatch'` 让自动调度也命中了该分支 → **交易日门控被永久绕过**：中秋（09-25 周五）/ 国庆（10-01 周四、10-02 周五）三天照常运行，写入幽灵 `history.jsonl` 行与 `_turnover_cache.json` 缓存键。

修复分两层：

1. **门控条件改为显式输入**：`steps.check.outputs.trade == '1' || github.event.inputs.force == 'true'`，并在 `on.workflow_dispatch.inputs.force`（boolean，默认 `false`）声明。Worker 不传 `force` → 自动调度严格走门控；人工在 Actions 页面勾选 `force` → 强制重算。
2. **第二道防线（Python 层写入闸门）**：`trade_calendar.py` 提供全项目唯一的 `is_trade_day()`，被 `fetch_dibudian_akshare`（成交额缓存）、`fetch_bingdian_akshare`（D4 放量缓存）与 workflow 的 history 追加步骤共用。此前这些闸门各自用 `now.weekday() < 5` 近似"交易日"，**无法识别周中法定假期**，与门控判据不等价——正是幽灵数据能落盘的原因。

> 教训：判据必须收敛到一处共用；**改了触发通道，必须沿传播链检查到最后一个消费点**（门控 → 取数 → 缓存/历史落盘 → 展示）。

## 数据源与降级顺序（多源容错）

> **关键事实**：akshare 单个函数只绑定一个数据源，**函数本身不会自动换源**。本取数器自行实现「源链」——任一源失败自动切下一个，全部失败才降级，**绝不静默丢数据**。当前实际命中源记录在产品 `_breadth_source` / `_retail_net_source` 字段中。
>
> 📌 下表函数名为 **akshare 1.18.64**（requirements 固定版）的旧名；1.20.44+ 已批量更名，代码统一经 `ak_compat.py` 新名优先/旧名兜底，新名映射见下方「akshare 接口兼容层」。

| 计算分量 | 主源 | 兜底 1 | 兜底 2 | 兜底 3 | 全失败 |
|---|---|---|---|---|---|
| **指数分量**（回撤/动量/均线/波动率） | 新浪 `stock_zh_index_daily(sh000001)` | 腾讯 `stock_zh_index_daily_tx`（`proxy.finance.qq.com`，收盘价偏差 < 0.0001% 可透明兜底） | — | — | 双源均不通时报错（CI 告警） |
| **盘面广度**（up / down / 涨停 / 跌停） | `legu`（legu host，本地/CI 均通） | 新浪 `stock_zh_a_spot`（Sina host） | — | — | 退化指数版（up/down=1/1，广度分量失效） |
| **资金流** `retail_net`（散户·小单净占比）+ `main_net`（主力净占比） | 东方财富「大盘资金流」`ulist.np/get`（`上证+深证成指` secid 求和 `主力/小单净额÷成交额`，经 push2delay 补丁取真值） | — | — | — | 双双降级 `(None, 0.0)` 由 compute() 置中性占位 |
| **850天线**（四大指数日K + 当日 spot） | 新浪 `stock_zh_index_daily`（中证1000/沪深300/上证/创业板，各 850+ 根，0.2~0.5s/指数） | 腾讯 `stock_zh_index_daily_tx`（仅单指数新浪失败时启用，9~24s/指数） | 新浪实时 spot `stock_zh_index_spot_sina`（一次取齐四指数，补当日收盘/最低） | — | 单指数标「暂未获取」，其余照常；<2 个可取则整卡「暂未获取」 |

> 主力与散户净流入统一用东方财富大盘资金流的「净占比」（`Σ主力净额÷Σ成交额`、`Σ小单净额÷Σ成交额`，小数），**两者同口径可直接相减得 v2「主力—散户背离」**。该值复刻东财 zjlx 大盘页（dpzjlx.html / dapan.js）`loadchart2` 的口径：以 `secids=1.000001,0.399001`（上证+深证成指=“沪深两市”）请求 `ulist.np/get`，将两行求和，单请求无分页截断、与网站显示完全一致。东财 host 已从 `push2his` 迁移至 `push2delay`，且 `push2` 在境外 IP 亦被重置；本取数器在模块加载时注入 `push2his/push2→push2delay` URL 改写补丁（含 15s 超时防挂起，正则幂等），使两端均可直连取真值；仅当皆不可达才降级。

### akshare 接口兼容层（2026-11-18）

> **背景**：akshare **1.20.44~1.20.46 批量更名接口**，旧名在 1.20.65 已从包内移除（访问旧名直接 `AttributeError`）。本项目 `requirements.txt` 固定 1.18.64，当前 CI 不受影响；但一旦升级，7 个接口会连环失效，且各 fetch 的 `try/except` 会静默降级（日历→周几判定、成交额→暂未获取）。

**策略**：新增 `ak_compat.py`，所有调用点只依赖命名包装；解析顺序 **新名优先、旧名兜底**，新旧两版 akshare 均可跑。

| 包装（代码调用） | 新名（1.20.44+） | 旧名（1.18.64） |
|---|---|---|
| `calendar_trade_date_hist()` | `calendar_trade_date_hist_sina` | `tool_trade_date_hist_sina` |
| `index_daily(symbol)` | `index_zh_daily_sina` | `stock_zh_index_daily` |
| `index_daily_tx(symbol)` | `index_zh_daily_tx` | `stock_zh_index_daily_tx` |
| `index_spot_sina()` | `index_zh_spot_sina` | `stock_zh_index_spot_sina` |
| `index_spot_em(symbol)` | `index_zh_spot_em` | `stock_zh_index_spot_em` |
| `stock_a_spot()` | `stock_zh_a_spot_sina` | `stock_zh_a_spot` |
| `fund_flow_individual(symbol)` | `stock_fund_flow_individual_ths` | `stock_fund_flow_individual` |

- 覆盖范围：`trade_calendar.py`、4 个 fetch 文件、workflow 的 `check` 步骤，共 14 处调用。
- **零网络自检**：`python ak_compat.py --check` 打印每个包装命中的新/旧名；Actions 在 `pip install` 后、交易日门控前**每次运行都跑**（含非交易日）。
- **升级清单**：① 先看 akshare 包内 `akshare/data/renames.json`（`removed` / `renamed` 两张表）扫一遍本项目用到的接口；② 在新版本下跑 `ak_compat.py --check`；③ 跑 `run_xxfi` / `run_bingdian` / `run_dibudian` / `run_ma850` 全链路对比数值；④ 再提 `requirements.txt` 的版本。

### v2 新增：主力—散户背离维度

XXFI 原为「散户情绪反向器」，v2 引入**聪明钱确认**——把主力资金流向作为散户情绪的对照：

- **背离 = 主力净占比 − 散户(小单)净占比**（同口径小数，均来自 `ulist.np/get` 的 `Σ净额÷Σ成交额`）。
  - 负 且「散户追高·主力派发」→ **顶部出货**（危险，强化 REDUCE/SELL）；
  - 正 且「散户割肉·主力进场」→ **底部吸筹**（机会，强化 BUY/ACCUMULATE）。
- 实现：作为**贪婪副表第 5 个分量**（权重 0.20），其余 4 项重平衡为 0.25/0.15/0.20/0.20；
  显著背离时还在报告/网页附「背离确认/提示」标注。**XXFI 主表（决定信号）的合同不变**，背离仅作辅助诊断与确认。
- 数据源同「资金流」：东方财富「大盘资金流」`ulist.np/get`（经 `push2delay` 补丁两端直连取真值）；仅当两端皆不可达时降级取中性占位（不影响主信号，网页标注「无数据（资金流降级）」）。

## 数据源扩展评估（已调研，维持三源现状）

> 2026-07-11 对「东方财富全面接管」「雪球新增散户热度分量」两类扩展做了实证评估，结论均为**维持现状**。记录于此，避免重复调研。

### 东方财富全面接管评估（结论：不采用）

逐一实测东财各 host 在本地（中国 IP）的可达性：

| 接管目标 | 东财函数 | host | 实测结果 |
|---|---|---|---|
| 指数派生 4 项（回撤/动量/均线/波动率） | `stock_zh_index_daily_em` | push2his | 原始 RST；改写 push2delay 后 **返回空**（kline 端点 push2delay 不支持）→ 不可用 |
| 广度 up/down | `stock_zh_a_spot_em` | 82.push2 | 改写 `82.push2delay` 可通但 **77s 极慢**（58 页全量）→ legu 秒级完胜 |
| 涨停家数 | `stock_zt_pool_em` | push2ex | 直通 0.3s，92 行明细 ✅ |
| 跌停家数 | `stock_zt_pool_dtgc_em` | push2ex | 直通 0.1s，含封板/连板明细 ✅ |
| 资金流 2 项 | `stock_market_fund_flow`(daykline) → 改 `ulist.np/get`(大盘) | push2his→push2 / push2delay | daykline/get 端点**已废弃**（任何日期均 `data:null`）；2026-07-14 改用 `ulist.np/get`（大盘资金流，单请求求和沪深两市，无分页截断），经 push2delay 补丁两端直连 ✅ |

- 东财各接口分布在不同 host、封锁状态各异；`push2delay` 补丁对 `ulist` / `fflow` 端点有效，对 kline 端点返回空，故**指数派生无法换东财，新浪不可替代**。
- 即便换涨跌停，同日口径断层（legu 93/7 vs 东财封板池 92/4），会让历史曲线出现一次性台阶。
- **结论**：东财实际只能多接涨跌停，收益有限且付出口径代价；当前 9 分量已全真值、零降级，无痛点需要东财补位。

### 雪球 `stock_hot_*` 新增第 10 分量评估（结论：不采用）

- 本地实测 `stock_hot_tweet_xq` / `stock_hot_follow_xq` / `stock_hot_deal_xq` **全部连通**（~14s/个），返回的是**全市场 ~5610 只股票的完整注意力列表**（非排行榜）；但**无涨跌幅列**，需 join 新浪 spot 才得方向。
- 属性评估：雪球「零售关注度」本质与现有 `retail_in`（散户净流入）高度共线，属同一潜在因子 double-count，会损害信息多样性与稳健性；且绝对关注度日度不可比、需历史基线校准。
- **结论**：不增加第 10 分量。若未来要做「零售注意力」展示，属独立新功能（需另立项 + 权重重平衡 + GitHub 美 IP 连通验证），不在此列。

### 当前终态（三源分工，9 分量全有兜底）

- **新浪 → 腾讯**（指数 4 项）：回撤/波动率/动量/高于20日线 → `stock_zh_index_daily` 主力，`stock_zh_index_daily_tx` 兜底（收盘价偏差 < 0.0001%，透明容灾）。
- **legu → 新浪 spot**（广度 3 项）：涨跌家数比 / 跌停·涨停比 → `stock_market_activity_legu` 主力，`stock_zh_a_spot` 兜底。
- **东方财富**（资金流 2 项）：散户净流入 / 主力—散户背离 → `ulist.np/get`（大盘资金流，push2delay 补丁）。
- 9 个输入全真值、零降级维度；代码已清理死代码 `_fetch_up_down` 与副表对齐回填机制。
- **溯源字段**：`_index_source`（sina/tx）、`_breadth_source`（legu/sina_spot）、`_retail_net_source`（eastmoney/degraded）。
- **为何 legu 广度保持主力、新浪 spot 兜底**：legu 在本地与 GitHub（美国 IP）两端均验证过直通，保证两端 XXFI 完全一致；新浪 spot 在 GitHub 美 IP 未实测，翻转为主力有两端不一致风险。

### 冰点参考（旁挂指标）的数据源与判定

> 冰点参考是**独立于 XXFI 的参考指标**，仅作旁挂展示，**不修改 XXFI 任何原始计算/展示**。4 个维度**全部同时满足**才判为冰点（一年 3 次以内，纪律不出手）。

**4 维度判定标准**（全部满足 = 冰点）：

| 维度 | 判定标准 | 主源 | 兜底 1 | 兜度 2 |
|---|---|---|---|---|
| **D1 下跌广度** | 下跌 ≥ 4000 且 下跌占比 ≥ 85% | [P0] 复用同轮 XXFI 的 `legu` 广度 → 否则 `legu`（聚合家数） | 新浪 `stock_zh_a_spot`（板块差异化·剔除 ST） | 东财 `stock_zh_a_spot_em`（板块差异化·剔除 ST） |
| **D2 指数/ETF 跌幅** | 上证 ≤ -2.0% 且 创业板指 ≤ -2.5% 且 核心 ETF 跌幅≤-2.5% 占比 ≥ 60% | 东财 `stock_zh_index_spot_em` + `ulist.np/get`（secids 精确查 45 只核心 ETF 白名单，~0.1s） | `fund_etf_spot_em` 全量（命中不足/异常时兜底） | — |
| **D3 跌停数量** | 跌停 ≥ 50 且 跌停/涨停 ≥ 3 | [P0] 复用同轮 XXFI 的 `legu` 广度 → 否则 `legu`（聚合跌停） | 新浪 `stock_zh_a_spot`（板块差异化·剔除 ST） | 东财 `stock_zh_a_spot_em`（板块差异化·剔除 ST） |
| **D4 放量恐慌** | 放量倍数（当日上证成交额 / 上证近 20 日均）≥ 1.3 | [P2] 东财当日额（复用 `fetch_index_em`）+ 本地滚动缓存 `_sh_amt_cache.json` 近 20 日均额 | 腾讯 `stock_zh_index_daily_tx` 近 20 日均额（仅首次/缓存不足建基准） | — |

- **源链**：
  - **D1/D3（[P0] 优先复用 XXFI 广度）**：同轮 `run_xxfi` 已用 `legu` 取过广度并写入 `xxfi_report.json` 的 `inputs`；冰点直接复用其 `down/up/limit_down/limit_up`（**零额外取数**），仅 `total`（总家数）用 `legu` 补取精确值，legu 不可达时退化为 `up+down` 近似（忽略平盘，源标记 `legu(reuse)-approx`）。仅当 XXFI 广度缺失/降级才回退自有 `legu → 新浪 spot → 东财 spot` 链——**规避「冰点 legu 抖动失败 → 新浪/东财逐股兜底」14~63s 耗时**。
  - **D2（东财快）**：指数 spot（`stock_zh_index_spot_em`，~0.1s）+ ETF spot（**[提速] 改用东财 `ulist.np/get` + secids 精确查询 45 只核心 ETF 白名单，~0.1s**，替代原 `fund_etf_spot_em` 全量分页 37 页 ~18s；命中 <40 或异常时回退 `fund_etf_spot_em` 全量兜底，源标记 `eastmoney_etf(secids)`）。白名单 = 宽基11（含国证2000 `159628`、中证2000 `563300` 微盘高β）+ 行业34（补 `512070` 保险 / `159930` 能源 / `159666` 交运；半导体仍含 `588200`）。
  - **D4（[P2] 去腾讯日K）**：当日上证成交额复用 `fetch_index_em` 已取到的 `sh_amount`（~0.1s），近 20 日均额由本地滚动缓存 `output/_sh_amt_cache.json`（每日滚动保留 20 日）提供；**仅首次/缓存样本不足时用腾讯日K一次性建基准（~17s），之后纯东财零额外网络**。实测滚动均值与腾讯全量重算差异 <1.2%，对「≥1.3」阈值判定无影响。
- **板块差异化跌停**：主板 ±10%（≤-9.5%）、创业板/科创板 ±20%（≤-19.5%）、北交所 ±30%（≤-29.5%）、**ST/*ST 不纳入跌停统计**（按代码前缀 + 名称识别）。
- **溯源标记**：维度命中源记入 `_src_D1/D2/D3/D4`，取值 `legu` / `legu(reuse)` / `legu(reuse)-approx` / `sina_spot` / `eastmoney_spot` / `eastmoney_index` / `eastmoney_etf` / `eastmoney_etf(secids)` / `eastmoney_spot+cache`；任一维度取数失败 → 该维度标 `暂未获取`；全部失败 → 冰点整体 `暂未获取`。

### 冰点实操计划（战术桶 · 仅抢反弹，非长持）

冰点触发时，网页冰点卡底部展示的**实战操作计划**（固化于 `render_html.py` 的 `ICE_OP_PLAN`，纯宽基指数 ETF、不做行业周期押注）：

| 批次 | 触发条件 | 标的 | 仓位 |
|---|---|---|---|
| 第一批 | 触发当日尾盘 14:30–15:00 / 最迟次日开盘 | 中证2000增强(159552) + 中证1000 + 创业板 + 科创50 | 战术桶 1/3 |
| 第二批 | 触发后 3–5 日不破前低 | 中证500 + 沪深300 + 中证2000 | 1/3 |
| 第三批 | 5–8 日收盘不破冰点日低点即补 | 补齐 + 恒生科技（卫星仓） | 1/3 |

- **退出**：沪深300 自低点 +8~12% / 高β +15~25% 分批止盈；D1 下跌<2000、涨停>跌停连续 2 日退场。
- **铁律**：战术桶 ≠ 战略桶（红利/债券不动）· 单信号 ≤ 1/3 · 获利转回红利/债券。
- **修订依据（2026-08-19，7-17 冰点实战 20 交易日回测）**：原计划含行业 ETF（半导体/券商/新能源），组合收益仅 +2.02%；改为纯宽基后组合 +3.02%（首批由 +2.85% 提至 +6.03%）。单标的中 **159552 中证2000增强 +12.22%** 最优（vs 563300 纯指数 +7.23%，增强超额逐日扩大、回撤更小）；第三批「右侧站上 5/10 日线」过晚（8-04 实测 -1.63%），改为「5–8 日不破低点即补」。

### 国家队护盘追踪（旁挂指标 · 宽基 ETF）

> 与冰点/850 平行的**第四个旁挂指标**（页面顺序：冰点 → **护盘** → 850 → 底部区域），独立于 XXFI，不修改其任何计算与展示。
> 回答三个问题：**今天有没有疑似买入 / 买了哪只 / 什么时间**。

**判定逻辑**（`guard_index.py`，纯标准库、零依赖）：

```
行为（当日）：13 只宽基 ETF，逐段判断
  三段 = 上午 09:30–11:30 / 午后 13:00–14:45 / 尾盘 14:45–15:00
  任一段「占比 ≥50% 且 金额 ≥20 亿 且 放量 ≥2.5 倍」→ 该 ETF 触发
  （每只只记最强的一段，避免上午/午后同时过线被重复计数）
  ≥2 只触发 → 疑似买入（主段按**金额**加权命名：尾盘扫货 / 午后扫货 / 上午扫货）
  ＝1 只    → 疑似买入·单只异动
  0         → 未发现护盘（副标题写明差在哪一项）
事实（T-1）：份额日变化 × 当日收盘价 = 净申购（沪市 7 只，篮子固定不动）
```

- **为什么必须三段而不是只判尾盘**：11-19 中证500ETF 上午 60 亿（2.9 倍）、11-20 中证500ETF 午后 74 亿（3.2 倍）+ 300ETF·易方达 36 亿（3.6 倍），只判尾盘会一只都看不见。
- **为什么必须有放量闸门**：缩量日任何一段占比都会自然偏高（11-30 上午占比 57~66%，但 15 只全天合计仅 583 亿）。回测 21 个交易日标定：闸门 2.0 倍时 11-27 暴涨日误报 3 只（午后 2.4 倍）；取 2.5 倍 → 13 个 ETF-日 / 6 天，零误报。
- **主段为什么按金额加权**：11-20 午后有 2 只但合计 110 亿，尾盘 2 只合计 387 亿；按只数会把主战场判反。
- **不做 0–100 综合分**：权重没有样本外验证，硬给分会让结论看起来比实际更确定。
- 卡片用 `① 今天买了什么`（当日分时三段分布）与 `② 昨日份额确认`（T-1 份额）两条独立时间线，**不混**——成交量含双边，只能说明「有大资金在某些时段承接」；份额才是唯一能确认净买入的口径。

**篮子成员（15 只 = 13 判定 + 2 观察）**：

| 层 | 成员 | 说明 |
|---|---|---|
| 判定篮子 13 只 | 上证50ETF(510050)、沪深300 四只(510300/159919/510310/510330)、中证500 两只(510500/159922)、创业板两只(159949/159915)、科创50 两只(588000/588080)、**中证1000 两只(512100/159845)** | 参与判定、卡片 top4、份额计算（份额仍只取沪市 7 只，见下） |
| 观察层 2 只 | **中证2000ETF(563300)**、**中证A500ETF(563360)** | 只出现在详情页明细表，不参与判定 |

- 中证1000 进篮子（2026-11-30）：512100 日均 70.1 亿、159845 日均 25.5 亿，都过 20 亿闸门。
- **中证2000 不进篮子**：四只候选日均 1.0~10.7 亿（最大 563300 仅 10.7 亿），连 20 亿闸门的一半都到不了，进篮子就是永远不触发的死条款。
- 中证A500 进观察层：日均 64.9 亿够格，但与沪深300 成分高度重叠，信息增量低。
- **份额篮子故意固定为沪市 7 只**，不跟着判定篮子走：加标的会让 `guard_share_history.jsonl` 的口径在某天突变（7 只→8 只），「近5日累计」直接失真。

**数据源**：

| 链 | 源 | 说明 |
|---|---|---|
| ETF 分时（15 只） | 新浪 5 分钟 1023 根 | 一次请求同时得到「全天成交额 / 上午·午后·尾盘三段 / 收盘价 / 放量倍数」；失败退腾讯 1 分钟（仅当日，放量倍数记 None） |
| 沪市份额 | 上交所 `commonQuery.do`（**自实现**，非 akshare） | `sqlId=COMMON_SSE_ZQPZ_ETFZL_XXPL_ETFGM_SEARCH_L`，一次返回全市场 900+ 只；返回的 `TOT_VOL` 单位是**万份**；当日份额 T+1 才发布，故取「最近已发布日」 |
| 深市份额 | 深交所 `ShowReport` **xlsx**（**自实现**） | `CATALOGID=1000_lf` 一次拿全 1088 条；列名「当前规模(份)」带千分位逗号。**不用 JSON 接口**：它每页固定 20 条（`PAGESIZE` 参数无效），55 页太慢且易触发风控。数据日用「净值 ≈ 收盘价」反推 |

**为什么不用 akshare**：akshare 的 `fund_etf_scale_sse/szse` 把域名写死在内部，无法套代理前缀；而 CI 侧必须走代理（见下）。自实现后两者都只有 `urllib` + `pandas`，行为与 akshare 逐字段对齐（`TOT_VOL × 10000`、`当前规模(份)` 去逗号）。

**CI 取数路径（三层降级）**：

```
直连 query.sse.com.cn / fund.szse.cn
  ↓ ConnectionReset（GitHub Actions 美国 IP，2026-11-20 实测）
经 GUARD_PROXY（Cloudflare cors-proxy）转发
  ↓ 仍失败（代理故障 / 交易所侧风控持续）
回落 output/guard_share_history.jsonl 最后一行（并标注「最近一次本地推送」）
```

- 切换是**连接层错误立即切**（1~2 秒），不是逐次重试——2026-11-20 曾因逐日重试把 10 秒的步骤拖成 **9 分 24 秒**。
- 走代理时会遇到两类拦截，已分别处理：
  - **Cloudflare 入口 1010**：对「无 UA / `Python-urllib` / `python-requests`」一律 403（浏览器完整性检查，Worker 代码执行不到）→ 请求代理时固定带 Chrome UA。
  - **上交所站点自身在 Cloudflare 后面**，对「其他 Worker 的 subrequest」有风控，实测成功率 6/8 → `fetch_exchange()` 对 403/429/5xx 做退避重试（5 次后残存失败率约 0.1%）。
- 代理侧配套改动：`cors-proxy` Worker 对 `sse.com.cn` / `szse.cn` 域名**固定补齐 `Referer` + `User-Agent`**（上交所缺 Referer 直接返回 `{"success":"false","error":"System Error"}`），其余目标域名行为不变。

**产物**：`output/guard_report.json`（卡片消费）+ `output/guard_share_history.jsonl`（每交易日一行，按日去重）+ `output/guard_szse_snapshot.json`（深市快照，按数据日去重）。

**写入闸门**：与冰点/底部区域一致——`trade_calendar.is_trade_day()` + 北京时间 ≥15:00 + 按日去重；非交易日/盘中只读不写。首次运行（历史不足 20 行）自动回补最近 22 个交易日。

**风险口径**：深市无历史份额接口，159919 / 159949 / 159915 的份额从部署日起累积，此前不可回补；沪市分时只回溯 21 个交易日，因此回补窗口取 22 天。深市 xlsx 的「当前规模」官方注明「T 日晚间更新的 T 日规模仅供参考，以 T+1 日早间更新的为准」——故深市份额一律按「净值 ≈ 收盘价」反推数据日，不直接标今天。

### 850天线抄底坐标（旁挂指标 · plutus 观点）

> 与冰点参考平行的**第二个旁挂指标**（页面顺序：冰点 → 850 → 底部区域），同样**独立于 XXFI**，不修改 XXFI 任何原始计算/展示。
> 观点来源：财经博主 plutus（2026-10）——「各大指数往下跌，可以大资金抄底的位置是 850天线」，并举例中证1000 ≈ 6500。定位是**短线抄底坐标**，不是精确抄底点。

**判定逻辑**（`ma850_index.py`，纯标准库、零依赖）：

```
ma850_i  = 最近 850 个交易日收盘均价（含当日，≈3.4 年成本线）
收盘跌破 ⇔ close < ma850
盘中跌破 ⇔ low ≤ ma850 且 close > ma850（跌破后收回）
综合状态 ⇔ 任一收盘跌破 → 按家数分「局部(1/4) / 多数(2–3/4) / 全面(4/4)」
           否则任一盘中跌破 → 盘中跌破后收回
           否则 → 未到
可取指数 < 2 个 → 暂未获取（单指数失败只标该格，不拖累其他）
```

- 指数池：中证1000(sh000852，plutus 原文举例) / 沪深300(sh000300) / 上证(sh000001) / 创业板指(sz399006)。
- **盘中跌破单独成态**：2026-10-23 实测 2/4（中证1000 最低 -3.21%、沪深300 -1.63%）盘中跌破后收回，收盘 0/4 跌破——只认收盘会漏掉这种信号。
- 最近一次收盘跌破 / 盘中跌破由日K序列逐日滚动 MA850 回溯得出，**不引入跨日状态文件**；右侧固定展示中证1000 的上次收盘跌破日，并用「距上次收盘跌破已 N 个交易日」说明已离开线下多久。
- `output/ma850_history.jsonl` 每日记录四指数偏离 / 850线 / 收盘与综合状态，闸门与冰点/底部区域历史一致（交易日 + 收盘后 + 按日去重），供以后回看信号反复性。

**数据源**：新浪 `stock_zh_index_daily`（四指数各 850+ 根，本地实测 0.2~0.5s/指数）→ 腾讯 `stock_zh_index_daily_tx` 单指数兜底（9~24s/指数，仅失败时启用）；当日用新浪 spot `stock_zh_index_spot_sina` 一次取齐四指数补收盘/最低（仅交易日且日K末根早于今天，非交易日不补）。实测 850 线与交接文档完全一致：**中证1000 6510.89 / 沪深300 4023.90 / 上证 3437.24 / 创业板 2457.91**（2026-10-23 收盘）。

**风险口径**：850 线是移动靶/滞后指标；2018-04 以来四指数共同窗口，收盘在 850 线下方的天数占比 44.8%~52.4%，并非稀有极端信号。卡片保留历史小注（中证1000 深度跌破 8 次、1年后 7/8 为正、平均先跌 10.3%，2010以来周K近似、样本少），只做坐标提示，不构成投资建议。

### 底部区域判断（旁挂指标 · 地量区域）

> 与冰点参考平行的**第三个旁挂指标**，同样**独立于 XXFI**，不修改 XXFI 任何原始计算/展示。

**判定逻辑**（`dibudian_index.py`，纯标准库、零依赖）：

```
底部区域日  ⇔  当日全市场成交额 ≤ 近 90 个交易日最高成交额 × 50%
```

立场：**底部区域 = 地量区域**。成交额缩至近一个季度峰值的一半及以下，视为市场极度冷清、抛压衰竭。它是一个**状态标记而非瞬时值**——某日一旦满足，该日期就持续显示在卡片上，直到下一个满足条件的日期取代它（由 `run_dibudian.py` 编排层读写 `dibudian_state.json` 实现跨日持久）。

**口径：全市场，非指数成分股**

`全市场成交额 = 上证指数(sh000001) + 深证成指(sz399001) 的全市场成交额之和`（单位：元）。当日与历史峰值**必须同口径**，否则比率失真。

| 分量 | 数据源 | 说明 |
|---|---|---|
| **当日** `today_total` | 新浪实时 spot `stock_zh_index_spot_sina()` | 返回**全市场**成交额，本地/CI 均直连可用（实测 2026-07-31 ≈ 2.542 万亿） |
| **近90日峰值** `max90_total`<br>**近30日回看** `hist30` | 本地滚动缓存 `output/_turnover_cache.json` | 冷启动由**通达信连接器 `tdx_kline`** 一次性回填 2026 全年交易日（139 天，2026-01-05 ~ 07-31），经 `build_cache.py` 合并为 `{date: 元}` 提交入库；此后每个交易日把当日值追加进缓存，保留最近 `CACHE_KEEP=400` 日滚动，由 CI 的 `git-auto-commit` 持久化回仓库 |

**弃用记录（避免重复踩坑）**：

- ❌ 东财 `stock_zh_index_daily_em`（push2his）/ 东财指数 spot：本机被代理拦截、`push2delay` 改写后 kline 端点返回空，**不可靠**。
- ❌ 腾讯 `stock_zh_index_daily_tx`：其 `amount` 是**指数成分股成交额（约半量，≈1.3 万亿）**，与全市场口径（≈2.54 万亿）对不上，会让卡片绝对值与用户实际查到的数字不符。
- ❌ 新浪历史日线 `stock_zh_index_daily`：**不含成交额列**，故历史峰值只能走缓存。

**防污染**：仅在 **`_data_date` == 当天(北京) 且 已收盘(北京时间 ≥15:00) 且 工作日(周一~周五) 且 同日未写过** 时才写入历史缓存；盘中快照(<15:00) / 周末 / 非交易日(`_data_date`≠当天) 一律跳过写入，避免脏数据/盘中值污染 90 日峰值窗口；同日已存在则跳过（防手动触发与 cron 重复追加）——已在 `fetch_dibudian_akshare.fetch_em_total()` 与 `run_dibudian.py` 的 state 更新处用**收盘闸门 + `date not in cache`** 双重拦截（根治 2026-08-03 盘中手动触发污染事件）。

**近30日趋势柱图口径（2026-08-25 修复）**：图表的「近90日峰值」参考线与「底部阈值(峰值×50%)」红线，以及柱体绿/灰染色，**统一使用 `_turnover_cache.json` 滚动窗口的真·近90日峰值 `max90_total`**——与卡片右上角明细、`is_bottom_today` 判定完全同源同口径。此前 bug：`dip_trend_svg()` 用 `max(hist30)`（仅30日窗口内最大值）冒充"近90日峰值"，一旦真峰值日滑出 30 日窗口（如 2026-08-25：真峰值 3.74 万亿 vs 图表假峰值 2.96 万亿、阈值 1.48 vs 正确 1.87 万亿），图表与卡片右上角两处数值自相矛盾、且今日柱漏染绿。`peak90` 缺失时回退窗口内最大值（兼容旧数据）。

**降级**：新浪 spot 不可达时全部字段返回 `None`，卡片显示「暂未获取」，**不影响 XXFI 与冰点**。

## 运行方式

### 1) 纯 akshare 模式（CI / 无通达信环境，直接联网）

```bash
pip install -r requirements.txt
python run_xxfi.py --akshare --vol_window 60 --out output
```

- 指数：新浪 `stock_zh_index_daily` → 腾讯 `stock_zh_index_daily_tx` 兜底（偏差 < 0.0001%）
- 盘面广度：`legu` → 新浪 `stock_zh_a_spot`（多源兜底，任一源失败自动切换）
- 资金流 `retail_net` / `main_net`：东方财富「大盘资金流」`ulist.np/get` 经 `push2delay` 补丁取真值（净占比口径，两端直连；复刻 zjlx 大盘页 loadchart2 求和算法）
- `--vol_window`：波动率分位窗口。`60`=近 60 日纯情绪相对冷热（默认）；`260`=相对全年极端程度。
- **多源容错**：akshare 单函数只绑一个源、不会自动换源；本取数器实现「源链」，产物含 `_breadth_source` / `_retail_net_source` 溯源字段，报告展示当前实际命中源。

### 2) 通达信模式（WorkBuddy 技能交互 / 历史复盘）

```bash
python run_xxfi.py --hs300 <指数日K文件路径> \
                   --breadth '{"up":2400,"down":2600,"limit_up":55,"limit_down":25,"retail_net":-0.01}' \
                   --out <目录>
# 或
python run_xxfi.py --json '{"drawdown":-0.08,"ret20":0.02,"above_ma20":0.01,"up":1800,"down":3200,"limit_up":40,"limit_down":30,"vol_pct":0.78,"retail_net":-0.02}'
```

### 3) 旁挂参考指标（冰点 / 护盘 / 850天线 / 底部区域）

三者均**独立于 XXFI**，可单独运行，产物各自落到 `output/`，由 `render_html.py` 旁挂渲染：

```bash
# 冰点参考（4 维度全满足才判冰点）
python run_bingdian.py --akshare --out output

# 国家队护盘追踪（11 只宽基 ETF 尾盘三段分布 + 昨日份额净申购）
python run_guard.py --akshare --out output
#   本地：不设环境变量 → 直连交易所（0.4s / 6.5s）
#   CI  ：GUARD_PROXY=https://proxy.hellohopo.dpdns.org → 直连失败自动走代理
#   应急：GUARD_SKIP_EXCHANGE=1 → 只算形态，② 段读仓库已有历史

# 850天线抄底坐标（plutus 观点：四大指数 vs 850日线，收盘跌破/盘中跌破）
python run_ma850.py --akshare --out output

# 底部区域判断（地量：当日 ≤ 近90日峰值×50%）
python run_dibudian.py --akshare --out output
```

底部区域首次部署需**冷启动缓存**（仅一次）：用通达信连接器 `tdx_kline` 导出上证/深证日 K 原始数据到 `sh_kline_raw.txt` / `sz_kline_raw.txt`，再执行 `python build_cache.py` 合并为 `output/_turnover_cache.json`。之后每交易日由 CI 自动滚动追加，无需再手动干预。

渲染完整页面（含三张旁挂卡）：

```bash
python render_html.py --json output/xxfi_report.json \
                      --history output/history.jsonl \
                      --bingdian output/bingdian_report.json \
                      --dibudian output/dibudian_report.json \
                      --ma850 output/ma850_report.json \
                      --guard output/guard_report.json \
                      --out docs/index.html
```

> 📌 **2026-08-27 加固**：`--bingdian` / `--dibudian` / `--ma850` / `--guard` 可省略（自动探测 `output/` 默认产物）；生成后**自检四大板块**（冰点参考卡 / 护盘追踪卡 / 850天线抄底卡 / 底部区域判断卡），任一缺失打印 `[warn]` 防残缺页被静默提交（曾因漏传参数导致两卡丢失 46 行事故）。

> ⛔ **模拟区块已撤出本页（2026-10-23 用户决定）**：原「📊 秋哥操作 · 实盘模拟」区块（`sim_block.py` 三件套固定内联 + 运行时从 `output/simulation_state.json` / `accuracy_stats.json` / `simulation_history.jsonl` 拉数）**已整体移除**。
> - **原因**：净值 / 持仓 / 胜率属个人资产数据，公开页面 + raw URL 无鉴权即可直读；
> - **去向**：统一迁到 **qg 盘中检测页**（Cloudflare Worker，需 `INTRADAY_KEY`），与短线战绩合并为一张卡；
> - **连带**：上述 3 个 simulation JSON 与 `pnl_stats.json` **已从本仓删除**（是文件已不存在，不只是停止更新）；
> - **回滚**：`render_html.py` 顶部把 `SIM_CSS` / `SIM_HTML` / `SIM_JS` 三行改回 `from sim_block import ...` 即可（`sim_block.py` 保留未删）。

### 4) 自检

```bash
python ak_compat.py --check                # akshare 接口兼容自检（新名/旧名均可）
python xiaoxu_fear_index.py --demo         # 内置恐慌/贪婪样例，应分别输出 BUY / SELL
python run_dibudian.py --demo-bottom --out output   # 地量样例：比率 0.375 ≤ 0.5 → 底部区域日
python run_dibudian.py --demo-normal --out output   # 正常量样例：比率 1.125 > 0.5 → 非底部区域日
python run_ma850.py --demo-touched --out output     # 850样例：2 个指数盘中跌破后收回 → 盘中跌破后收回
python run_ma850.py --demo-entered --out output     # 850样例：3 个指数收盘跌破 → 多数进入
python run_ma850.py --demo-none --out output        # 850样例：全部在线 850 上方 → 未到
```

## 指标定义

- **XXFI（0–100）**：越大 = 越恐惧。≥75 极度恐惧，≤25 极度贪婪。
- **反向信号五档**（按 XXFI 绝对区间，非相对比较）：
  `BUY`(≥75) / `ACCUMULATE`(60–75) / `HOLD`(40–60) / `REDUCE`(25–40) / `SELL`(<25)。
  *注意：XXFI 越低 = 越贪婪，低分区应判 REDUCE/SELL，勿误判为 BUY。*

| XXFI | 市场状态 | 信号 | 建议 |
|---|---|---|---|
| ≥75 | 极度恐惧 | BUY | 分批低吸 |
| 60–75 | 恐惧 | ACCUMULATE | 逢低吸纳，不杀跌 |
| 40–60 | 中性 | HOLD | 按自身策略 |
| 25–40 | 偏贪婪 | REDUCE | 逢高减仓，不追涨 |
| <25 | 极度贪婪 | SELL | 减仓避险 |

> 反向指标仅在「情绪极端 + 趋势反转」时有效，震荡市会频繁假信号。务必与自身交易系统、止损纪律配合，切勿单独作为买卖依据。

## 作为 WorkBuddy 技能使用

本仓库即一个 WorkBuddy 技能。克隆到技能目录即可：

```bash
git clone <this-repo> ~/.workbuddy/skills/xiaoxu-fear-index
```

## 秋哥操作（只保留脱敏卡面 · 2026-10-23 起）

> 定位：**推荐质量的客观验证器**——每日 picks/holdings 由本地模拟盘自动记录，用真实行情检验净值与命中率，沉淀客观统计。
> ⚠️ 2026-10-23 用户决定：**实盘模拟区块已撤出本页**，净值 / 持仓 / 胜率 / 短线战绩统一迁到 **qg 盘中检测页**（需 access key）。本仓只保留脱敏后的每日卡面。

### 为什么迁走

净值曲线、持仓成本、胜率、累计盈亏属**个人资产数据**。放在公开页面时，`raw.githubusercontent.com` 的 raw URL **无需任何鉴权即可直读**；迁到 Cloudflare Worker 后由 `INTRADAY_KEY` 鉴权，同时与盘中判定、短线战绩合并成一张卡，看到的也是同一份数据（不再两处维护）。

### 本仓保留什么

| 文件 | 说明 |
|---|---|
| `output/qiuge_report.json` | 每日秋哥操作卡面（**已剥离 `outlook` / `watch` / `avoid`**；holdings 字段由推送脚本按模拟器 state 自动对账覆写） |
| `output/stock_cards.json` | 个股快照（行情 + 行业/概念标签 + 股东 + 财务摘要），供 nav 站 `stock.html?code=` 使用 |

### 迁到哪里

| 内容 | 位置 |
|---|---|
| 净值 / 累计收益 / 沪深300·红利低波双基准超额 / 净值曲线（60 点归一） | qg 盘中检测页「📊 实盘模拟」卡（默认收起，点开看曲线 + 三线数值对照） |
| 短线战绩：盈亏比 / 胜率 / 累计盈亏（**不含招行底仓** · 仅已平仓） | 同上卡内，2026-10-23 起与实盘模拟合并为一张卡 |
| 持仓 / picks 实时判定 | qg 盘中检测页主区 |
| 完整版 state / 卡面归档 | 私人仓 `qiugecaozuo/archive/`（可审计，不外露） |

## 文件结构

| 文件 | 作用 |
|---|---|
| `xiaoxu_fear_index.py` | 纯计算（仅标准库，零外部依赖）★ 数据源解耦 |
| `fetch_market_akshare.py` | 纯 akshare 取数器（CI/实时，新浪→腾讯指数日K + legu 广度 + 东财大盘资金流 ulist.np/get（push2delay 补丁），含多源兜底与重试） |
| `run_xxfi.py` | 编排入口（`--akshare` / `--hs300` / `--json`） |
| `bingdian_index.py` | 冰点纯计算（仅标准库，零外部依赖）：输入 4 维度实测 → 输出冰点判定 + 维度明细（含 `threshold` 判定标准）+ 溯源标记 |
| `fetch_bingdian_akshare.py` | 冰点 akshare 取数器（[P0] D1/D3 优先复用同轮 XXFI 的 legu 广度 → 否则 legu→新浪→东财；D2: 东财指数 + `ulist.np/get`(secids) 精确查 45 只核心 ETF（宽基含中证2000微盘、行业补保险/能源/交运），替代全量分页；[P2] D4: 东财当日额 + 本地滚动缓存近20日均额，去腾讯日K；含多源兜底） |
| `run_bingdian.py` | 冰点编排入口（`--akshare` / `--demo` / `--json`），产出 `output/bingdian_report.json` + `.md` |
| `dibudian_index.py` | 底部区域纯计算（仅标准库，零外部依赖）：输入当日 + 近90日峰值成交额 → 输出是否底部区域日 + 比率 + 判定文案 |
| `fetch_dibudian_akshare.py` | 底部区域取数器：当日走**新浪实时 spot**（全市场口径），近90日峰值 + 近30日回看走**本地滚动缓存**（通达信冷启动回填）；含周末写入闸门防污染 |
| `run_dibudian.py` | 底部区域编排入口（`--akshare` / `--demo-bottom` / `--demo-normal` / `--json`），产出 `output/dibudian_report.json` + 跨日持久的 `dibudian_state.json` |
| `ma850_index.py` | 850天线纯计算（仅标准库，零依赖）：四大指数日K → MA850 / 收盘偏离 / 盘中跌破 / 最近触发日 / 综合状态（局部·多数·全面进入） |
| `fetch_ma850_akshare.py` | 850天线取数器：四指数新浪日K（850+根）→ 腾讯单指数兜底；新浪 spot 一次取齐四指数补当日收盘/最低；单指数失败只标该格 |
| `guard_index.py` | 护盘纯计算（仅标准库，零依赖）：11 只 ETF 尾盘三段分布 → 三档判定（疑似买入/单只异动/未发现）+ 份额净申购汇总 |
| `fetch_guard_akshare.py` | 护盘取数器：11 只 ETF 新浪 5 分钟（→ 腾讯 1 分钟兜底）+ 沪市 commonQuery.do JSON + 深市 ShowReport xlsx；`fetch_exchange()` 直连→代理→历史 三层降级 |
| `run_guard.py` | 护盘编排入口（`--akshare` / `--demo-buy/weak/none/degraded` / `--json`），产出 `output/guard_report.json` + 份额历史 |
| `run_ma850.py` | 850天线编排入口（`--akshare` / `--demo-touched` / `--demo-entered` / `--demo-none` / `--json`），产出 `output/ma850_report.json` + `.md` |
| `build_cache.py` | **冷启动一次性工具**：把通达信 `tdx_kline` 导出的上证/深证日 K 原始数据合并为 `output/_turnover_cache.json`（全市场成交额 `{date: 元}`） |
| `render_html.py` | 把 `xxfi_report.json` + `history.jsonl` + `bingdian_report.json` + `dibudian_report.json` + `ma850_report.json` 渲染为自包含静态页 `docs/index.html`（含冰点参考卡 + 850天线抄底卡 + 底部区域判断卡与30日趋势图，GitHub Pages）；2026-08-27 加固：`--bingdian/--dibudian/--ma850` 缺省自动探测 `output/` 产物，生成后自检三卡齐全（缺失 warn）；2026-10-23：**撤出「实盘模拟」区块**（`SIM_*` 恒为空串，已迁 qg 盘中页） |
| `sim_block.py` | ⚠️ **已弃用（2026-10-23）**：「秋哥操作·实盘模拟」区块的样式与渲染脚本（CSS + 容器 + JS），`render_html.py` 不再引用（区块已迁 qg 盘中检测页）。文件保留仅为回滚便利，**勿在新页面引用** |
| `retry_utils.py` | 网络调用通用工具：指数退避 + 随机间隔 + UA 轮换 |
| `ak_compat.py` | akshare 接口兼容层：新名优先/旧名兜底（1.20.44+ 更名），`python ak_compat.py --check` 零网络自检 |
| `trade_calendar.py` | 全项目唯一交易日判据 `is_trade_day()`（门控、缓存与历史写入共用） |
| `calibration.json` | 实证统计、关键案例、权重、解读区间 |
| `references/` | 港股核验 K 线（akshare 新浪源） |
| `SKILL.md` | WorkBuddy 技能文档 |
| `.github/workflows/xxfi-daily.yml` | 每日自动播报（Cloudflare qdii-dispatch 每天 16:20 触发 · 仅交易日 · 数据就绪校验）。先跑 `ak_compat.py --check`（akshare 接口兼容自检），XXFI / 冰点 / 底部区域 / 850天线四个计算步骤**共用同一闸门**，产物由 `git-auto-commit`（`file_pattern: "output/* docs/*"`）持久化 |
| `output/_turnover_cache.json` | 全市场成交额滚动缓存（底部区域近90日峰值来源），每交易日由 CI 自动追加并提交 |
| `output/ma850_history.jsonl` | 850 信号每日一行历史（verdict / 四指数偏离 / 850线 / 收盘），供信号反复性复盘 |

## License

[MIT](LICENSE)
