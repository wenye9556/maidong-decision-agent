# 买得明白 · 篮球装备决策 Agent

> 理解层概率化，决策层确定性——先判断该不该买，再回答买哪双、何时买，动作边界由用户授权。
> 「个人购物助手」挑战赛参赛作品。演示版：真实商品快照（2026-11-28）+ 标注模拟内容 + 确定性引擎。

## 一分钟启动

```bash
# 需要：Python 3.12+（.venv 已含依赖）、Node 18+
python scripts/dev_up.py
# 打开 http://127.0.0.1:3100        （投影模式 ?projector=1）
```

预飞检查（不启动，只验证）：`python scripts/dev_up.py --preflight`

## 演示三态

| 模式 | 说明 | 用途 |
|---|---|---|
| 离线·轨迹回放（默认） | 引擎真实输出的事件流（17 事件）+ sha256 校验 | 现场零外呼主模式 |
| 离线·本地重算 | 确定性引擎现场跑（chips/卡片/分支编辑驱动） | 评委互动、分支演示 |
| 联网·LLM+引擎 | LLM 需求理解（DeepSeek API，key 仅存服务端） | 有网增强 |

## 演示驾驶舱

SSE 事件入缓冲队列，演讲者按键释放节奏：

- `→` / 空格：释放下一事件批
- `Shift+→`：快进到当前阶段末
- `A`：全部释放

## 关键演示路径

1. **主线**：输入 Demo 句 → 四步金线（缺口→漏斗→价格→授权）
2. **激励一致证据**：衣橱胶囊「切换：胎纹健康」→ 3 秒重算 →「不建议买，保留预算」
3. **编辑重跑**：预算卡下「改成 ¥650 重算」→ LeBron 23 从结构拒变成连预算闸都过不去
4. **球星时刻**：LeBron 23 紫环（+13 加成）沿珊瑚红路径弹出——加成永远展示，硬闸一票否决

## 架构

```
apps/
  web/    Next.js 15 工作台（金线四步主舞台 + 3D 双锚点 + 降级矩阵）
  api/    FastAPI + SSE 三态（确定性状态机；LLM 只做理解/解释）
contracts/  8 传输 + 4 领域 JSON Schema（单一事实源 → TS 类型生成）
data/mock/  8 份 JSON（28 鞋型/42 SKU，字段级 provenance 六类）
scripts/    validate_mock_data.py(20条) / record_golden.py / run_eval_benchmark.py / dev_up.py
docs/       demo-golden-path.md / integrity-notes.md / research/
```

## 验证体系

| 层 | 命令 | 状态 |
|---|---|---|
| 数据校验（20 条） | `python scripts/validate_mock_data.py` | ALL GREEN |
| 评测（S1—S10+敏感性+消融） | `python scripts/run_eval_benchmark.py` | 7/7 |
| 前端类型 | `cd apps/web && npx tsc --noEmit` | 0 error |
| 回放完整性 | 启动自动校验 ReplayManifest sha256 | 通过 |

## 诚信基线

见 [docs/integrity-notes.md](docs/integrity-notes.md)。要点：商品型号真实（快照），价格标注快照日期，评价为蒸馏标注的模拟聚合，性能评级为人工研判（字段级标注），不代下单，不做医疗建议。
