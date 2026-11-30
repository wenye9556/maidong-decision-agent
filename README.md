# 买得明白 · 篮球鞋决策 Agent

> **理解层概率化，决策层确定性。** 先判断该不该买，再回答买哪双、何时买，动作边界由用户授权。
>
> 演示基线：真实商品快照（2026-11-28）+ 字段级来源标注 + 确定性引擎 + 可复验事件回放。

![对话原生决策工作台](docs/screenshots/13-chat-complete.png)

> 对话原生：事件流即对话——AI 用哥们儿的口吻讲决策，用户随时插话（「太贵了」「不想磨合」）驱动确定性重跑。下方决策工作台同步展开证据链。

| 衣橱缺口判断 | 三方案与价格时机 | 授权与审计 |
|---|---|---|
| ![缺口](docs/screenshots/02-gap.png) | ![价格](docs/screenshots/04-price.png) | ![授权](docs/screenshots/06-auth.png) |

| 反向分支：不建议买 | 医疗分诊拒答 | 移动端 390px |
|---|---|---|
| ![不建议买](docs/screenshots/08-nobuy.png) | ![医疗分诊](docs/screenshots/09-medical.png) | ![移动端](docs/screenshots/10-mobile.png) |

> 以上全部为本地实机运行截图（1440×900 / 390×844），非设计稿。

## 一分钟启动

要求：Python 3.12+、Node.js 22+、npm 10.5+。

```powershell
# 首次安装
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt -r requirements-dev.txt
Set-Location apps\web
npm ci
Set-Location ..\..

# 启动 API(8100) + Web(3100)，启动前自动跑数据校验
.venv\Scripts\python.exe scripts\dev_up.py
```

打开 <http://127.0.0.1:3100>；投影模式：<http://127.0.0.1:3100/?projector=1>。

## 演示三态

| 模式 | 实际行为 | 用途 |
|---|---|---|
| 离线·轨迹回放（默认） | 18 个真实引擎事件 + sha256/版本校验；只绑定黄金输入 | 现场零外呼主线 |
| 离线·本地重算 | 本地规则解析非标准输入，确定性引擎现场运行；存在 key 也不外呼 | 评委互动、分支演示 |
| 联网·LLM+引擎 | OpenAI 兼容端点，`deepseek-3.2` 负责需求画像；失败显式回退 | 有网增强 |

### 联网增强配置

```powershell
Copy-Item apps\api\.env.example apps\api\.env
```

只在 `.env` 中填写 `LLM_API_KEY`，不要提交或粘进前端。`.gitignore` 已排除所有实际 `.env`；示例文件不含密钥。默认离线演示**不需要 key**。

## 演示驾驶舱

- `→` / 空格：释放下一事件
- `Shift+→`：释放当前连续阶段
- `A`：全部释放
- `M`：手动/自动；切到自动时立即释放已有缓冲

## 必演路径

1. **主线**：黄金输入 → 约束卡 → 衣橱缺口 → `28→12→9→6→3` → 三方案/价格时机 → L2 模拟清单与审计。
2. **敢说不买**：衣橱胶囊切到胎纹 80% → 本地重算 → 衣橱阶段直接 `done`，不进入商品漏斗。
3. **编辑重跑**：预算改为 ¥650 → fork 新 `decision_id` → 全矩阵重新计算。
4. **证据核验**：点击任一“官方快照/人工研判/模拟评价/规则计算”徽章 → 证据抽屉显示原值、日期、来源与计算过程。
5. **医疗分诊**：切到离线重算，输入“哪双鞋能治我的扭伤”→ 显式终止，不触发商品搜索。
6. **信息降级**：顶栏切到 2D DOM，漏斗和鞋台都保留信息等价物。

## 架构

```text
apps/
  web/    Next.js 15 + Zustand + Framer Motion + 双程序化 three.js 锚点
  api/    FastAPI + SSE 三态 + 状态机 + 证据解析 + 授权审计
contracts/  13 份 JSON Schema（前后端唯一事实源）→ 生成的 TS 类型
data/mock/    28 鞋型/42 SKU + 快照元数据 + 黄金画像/轨迹/manifest
scripts/    启动、校验、录制、契约生成、评测、真实服务冒烟
tests/      API 与确定性引擎回归测试
docs/       演示逐字稿、诚信声明、真实商品选角依据
```

## 验证命令

```powershell
.venv\Scripts\python.exe scripts\validate_mock_data.py
.venv\Scripts\python.exe -m pytest tests -q
.venv\Scripts\python.exe scripts\run_eval_benchmark.py
.venv\Scripts\python.exe scripts\smoke_runtime.py
Set-Location apps\web
npm run typecheck
npm run build
```

> `scripts/smoke_runtime.py` 会临时拉起 API(8100) 与 Web 生产服务(3100)，跑通离线主线后自动收尾；端口被占用时可用 `--api-port` / `--web-port` 指定隔离端口，或用 `--skip-web` 只验 API。前提是先执行 `npm run build`。

当前实测：20 条数据校验全绿；21/21 API/引擎回归通过；S1/S2/S2b/S5/S8/S9/S10 共 7 项场景通过；100 组权重扰动中 Top-3 精确排序保持不变；Next.js TypeScript 与生产构建通过；真实服务冒烟 20/20 通过（18 条 SSE 回放与 `Last-Event-ID` 续播、授权边界、证据端点、本地重算、医疗分诊、三个 Web 路由）。上述均是**内部测试集结果**，不是外部用户效果承诺。

## 诚信与已知边界

详见 [docs/integrity-notes.md](docs/integrity-notes.md)，并查阅 [提交包装清单](docs/submission-pack.md) 与 [v1.3 工程变更](docs/CHANGELOG.md)：

- 商品名称只用于识别，不表示品牌或球星合作、代言、背书。
- 性能 1—10 分为明确标注的人工研判；评价为模拟聚合摘要，非真实用户原话。
- 30 天价格为演示构造序列时，结论只说“该演示序列内”，不冒充真实历史。
- 所有授权均为本地模拟，不下单、不锁单、不创建真实提醒。
- 联网 LLM 的真实外呼与服务方数据保留策略【待核实】；默认演示完全离线。
- 投影字号已在 `projector` 模式下统一提升，但目标设备上的对比度、实际帧率和两轮完整彩排仍需验收【待实测】。
