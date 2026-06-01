# CIS 医嘱反压策略引擎

面向 CIS（临床信息系统）医嘱闭环的临床反压策略引擎。当医嘱复核规则命中后进入人工复核流程，若超时未处理，系统按预设策略（放行 / 挂起 / 阻断）自动处置，并触发升级路径、全程责任留痕。

## 核心场景

- **信息科**：配置策略规则（科室 × 药品 × 风险等级 → 超时阈值 + 升级链）
- **医务部**：制定 SOP，审批升级事件
- **临床药师**：执行复核操作，超时后接收升级通知

## 系统架构

```
接入层（HIS 医嘱日志 JSONL / REST Hook / 消息队列）
    ↓
策略配置层（YAML + JSON Schema + 版本管理）
    ↓
引擎层（超时优先级队列 + APScheduler 调度 + 策略执行）
    ↓
升级链（L1 药师 → L2 医疗组长 → L3 医务处）
    ↓
审计链（HMAC-SHA256 防篡改 + JSONL 写入）
    ↓
接口层（REST API + Typer CLI + 配置面板）
```

## 最小数据契约

- **HIS 医嘱日志 JSONL**：`order_id / timestamp / rule_result / reviewer_status`
- **策略配置 YAML**：科室 × 药品 × 风险等级 → 超时阈值 + 升级链
- **审计日志 JSONL**：`event_type / actor / timestamp / action / result / signature_hash`

## 快速启动

```bash
# 安装依赖
pip install -r requirements.txt

# 配置环境变量
cp .env.example .env

# 启动服务
python -m api.main
```

## CLI 用法

```bash
# 查询超时订单
python -m cli.main query --dept 急诊科 --status pending

# 导出审计日志
python -m cli.main export --format json --output audit.json

# 策略配置导入
python -m cli.main config-import --file policy.yaml
```

## API 文档

启动后访问 `http://127.0.0.1:8000/docs` 查看 Swagger UI。

## 测试

```bash
pytest -v
```

## 快速验收闭环

```bash
# 1. 安装依赖
pip install -r requirements.txt

# 2. 配置环境
cp .env.example .env

# 3. 启动服务
python -m src.api.main &
sleep 3

# 4. 验证 API 文档可访问
curl -sS http://127.0.0.1:8000/docs | grep -q "swagger" && echo "API 文档正常"

# 5. 创建策略配置
curl -sS -X POST http://127.0.0.1:8000/api/v1/policies \
  -H "Content-Type: application/json" \
  -d '{"departments":{"internal_medicine":{"antibiotics":{"high":{"timeout_minutes":30,"strategy":"suspend"}}},"icu":{"antibiotics":{"critical":{"timeout_minutes":5,"strategy":"block"}}}},"escalation":{"l1":{"role":"pharmacist","notify":["message_bus"]},"l2":{"role":"dept_chief","notify":["message_bus"]},"l3":{"role":"medical_affairs","notify":["sms"]}}}}' | python -c "import sys,json; d=json.load(sys.stdin); print(f'策略创建成功: {d.get(\"version\")}.{d.get(\"patch\")}')"

# 6. 查询超时状态
curl -sS "http://127.0.0.1:8000/api/v1/timeout-orders?page=1&page_size=10"

# 7. CLI 查询
python -m src.cli.main query --dept 内科 --status pending

# 8. 健康检查
curl -sS http://127.0.0.1:8000/health
curl -sS http://127.0.0.1:8000/ready
```

## 部署

### Docker 部署

```bash
# 构建镜像
docker build -t cis-order-backpressure-engine .

# 启动服务
docker run -d -p 8000:8000 \
  --env-file .env \
  -v ./data:/app/data \
  cis-order-backpressure-engine
```

### 手动部署

```bash
pip install -r requirements.txt
python -m src.api.main
```

## 环境变量说明

| 变量 | 说明 | 默认值 |
|------|------|--------|
| DATABASE_URL | SQLite 数据库路径 | `sqlite:///./data/backpressure.db` |
| SECRET_KEY | API 签名密钥 | `changeme` |
| LOG_LEVEL | 日志级别 | `INFO` |
| API_KEY | API 访问密钥 | `changeme` |

## 与 HIS 集成

### REST Hook 方式（推荐）

配置 HIS 系统在医嘱复核事件发生时，POST 到：
```
POST http://<service>/api/v1/ingest/order-event
Content-Type: application/json
X-API-Key: <your-api-key>

{
  "order_id": "<order_id>",
  "timestamp": "<ISO timestamp>",
  "rule_result": "timeout",
  "reviewer_id": "<reviewer_id>",
  "confirm_status": "pending",
  "dept": "<department>",
  "patient_risk_level": "high"
}
```

### 消息队列方式

支持 RabbitMQ / Kafka，具体配置见 `config.yaml`：
```yaml
mq:
  type: rabbitmq  # 或 kafka
  host: localhost
  port: 5672
  queue: his_order_events
```

### 文件轮询方式

将 HIS 医嘱日志写入 JSONL 文件，引擎定时扫描：
```yaml
file_poll:
  enabled: true
  path: /data/his_orders.jsonl
  interval_seconds: 60
```

## 故障排查

| 错误码 | 描述 | 解决方案 |
|--------|------|----------|
| 422 | 策略配置校验失败 | 检查 YAML 格式，参考 `config.yaml` 样例 |
| 404 | 策略版本不存在 | 使用 `GET /api/v1/policies/versions` 查看可用版本 |
| 401 | API Key 缺失或无效 | 检查请求头 `X-API-Key` 是否正确设置 |
| 503 | 依赖服务不可用 | 检查 RabbitMQ/Kafka 是否运行，`docker-compose ps` |

---

## 支持作者

如果您觉得这个项目对您有帮助，欢迎打赏支持！
Wechat:gdgdmp
![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| 币种 | 地址 |
|------|------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |
