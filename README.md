# Zero Block Copy Trading System

零区块跟单系统 - 高性能加密货币跟单交易系统

## 功能特性

- **零区块确认**: 实时监控和处理零确认交易
- **WebSocket实时数据流**: 低延迟的市场数据和交易信号
- **智能跟单**: 自动复制主账户交易策略
- **风险管理**: 内置止损止盈和仓位管理
- **Redis缓存**: 高性能数据存储和状态管理
- **异步架构**: 基于asyncio的高并发处理

## 系统架构

```
├── src/
│   ├── websocket_client.py      # WebSocket连接管理
│   ├── zero_block_monitor.py    # 零区块交易监控
│   ├── copy_trading_engine.py   # 跟单交易引擎
│   └── position_manager.py      # 仓位和风险管理
├── config/
│   └── config.py                # 配置管理
├── tests/                       # 单元测试
├── logs/                        # 日志文件
└── main.py                      # 主程序入口
```

## 安装步骤

1. 克隆项目
```bash
cd zero_fellow
```

2. 安装依赖
```bash
pip install -r requirements.txt
```

3. 配置环境变量
```bash
cp .env.example .env
# 编辑 .env 文件，填写你的API密钥和配置
```

4. 启动Redis服务
```bash
redis-server
```

## 配置说明

主要配置项（.env文件）：

- `API_KEY`: 交易所API密钥
- `API_SECRET`: 交易所API密钥
- `MASTER_ACCOUNT_ID`: 主账户ID
- `FOLLOW_RATIO`: 跟单比例（默认1.0）
- `MAX_OPEN_POSITIONS`: 最大持仓数量
- `STOP_LOSS_PERCENTAGE`: 止损百分比
- `TAKE_PROFIT_PERCENTAGE`: 止盈百分比

## 运行系统

```bash
python main.py
```

## 测试

运行单元测试：
```bash
pytest tests/
```

## 风险管理

系统内置多重风险控制：

1. **仓位限制**: 最大持仓数量和单个仓位价值限制
2. **止损止盈**: 自动设置每个仓位的止损止盈点
3. **每日亏损限制**: 达到每日最大亏损后停止交易
4. **紧急平仓**: 支持一键平仓所有持仓

## 注意事项

- 本系统仅供学习和研究使用
- 加密货币交易存在高风险，请谨慎使用
- 建议先在测试网环境下充分测试
- 确保API密钥权限设置正确
- 定期检查日志文件监控系统状态

## 技术栈

- Python 3.8+
- asyncio (异步编程)
- WebSocket (实时数据)
- Redis (缓存和状态管理)
- ccxt (交易所接口)
- loguru (日志管理)