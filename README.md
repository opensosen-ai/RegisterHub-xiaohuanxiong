# RegisterHub-xiaohuanxiong

小浣熊（商汤 Raccoon Work）手机号注册与账号导出工作台。

当前项目基于本地 Web 控制台工作流，支持通过疾驰短信卡商接口取号、接收短信验证码、完成小浣熊登录/自动注册，并把成功账号导出为 [xiaohuanxiong2api](https://github.com/haoxinyu1/xiaohuanxiong2api) 可直接导入的 JSON。

## 功能

- 小浣熊手机号 + 短信验证码登录，未注册手机号自动注册
- 疾驰短信官方引擎 / 卡商引擎接入
- 卡商 ID 自动回退，避免单个卡商下线导致任务中断
- 每次注册使用独立 `BrowserContext`，连续注册不继承上一个账号的 Cookie、localStorage 和登录态
- 注册成功自动导出账号 JSON
- 注册成功、失败、任务取消都会释放疾驰手机号
- Web 工作台实时查看注册日志
- 账号资产页一键下载小浣熊 JSON

## 一键部署

### Windows（推荐）

```bat
git clone https://github.com/opensosen-ai/RegisterHub-xiaohuanxiong.git
cd RegisterHub-xiaohuanxiong
py -3 -m pip install -r requirements.txt
py -3 -m playwright install chromium
run_web.bat
```

### Linux / macOS

```bash
git clone https://github.com/opensosen-ai/RegisterHub-xiaohuanxiong.git
cd RegisterHub-xiaohuanxiong
python3 -m pip install -r requirements.txt
python3 -m playwright install chromium
chmod +x run_web.sh
./run_web.sh
```

启动后打开：

```text
http://127.0.0.1:18886
```

建议首次启动前执行：

```bash
python main.py doctor
```

`run_web.bat` / `run_web.sh` 会自动从 `config.example.json` 初始化 `config.json`。

## 推荐资源与邀请码

### 疾驰短信

注册邀请链接：

<https://www.jcsms.cc/index/index/reg?invite_code=NK6EG7YK>

邀请码：

```text
NK6EG7YK
```

注册后进入「我的 Token」生成 `fcToken`，填入小浣熊控制台。

### 中转站

注册链接：

<https://newapi.opensosen.com/sign-up?aff=fNkM>

- 国模 0.2 倍率，无峰谷计价
- GPT 原生不降智 0.1
- 可对公开票，无税点

## 使用注册

1. 启动 Web 工作台，打开主工作台左侧最上方的「小浣熊注册」。
2. 在「疾驰短信 fcToken」填入 Token。
3. 取号引擎选择「卡商引擎 · getCardEnginePhone」。
4. 填写项目 ID `70973`、卡商 ID `1031208`。
5. 按需填写「连续注册数量」，每个账号会使用独立浏览器上下文。
6. 点击「检查接口配置」，确认余额与卡商状态。
7. 点击「保存并开始注册」，右侧日志会实时显示流程。
8. 注册完成后，在「账号资产」页面点击「下载小浣熊 JSON」，或直接使用 `results/xiaohuanxiong_accounts.json`。

### 控制台字段

| 字段 | 说明 |
|---|---|
| 手机号 | 可选；留空时自动调用疾驰 API 取号 |
| 短信验证码 | 手动模式可填写；留空时自动轮询疾驰取码 |
| 疾驰短信 fcToken | 疾驰用户 Token |
| 取号引擎 | 卡商引擎 / 官方引擎 |
| 项目 ID | 默认 `70973` |
| 卡商 ID | 默认 `1031208`，不可用时自动切换其他可用卡商 |
| 连续注册数量 | 本次连续执行的账号数量 |
| 无头模式 | 不显示浏览器窗口 |

## 账号导出

注册成功后生成：

- `results/xiaohuanxiong/<uid>.json`：单个账号记录
- `results/xiaohuanxiong_account.json`：最近一次账号
- `results/xiaohuanxiong_accounts.json`：全部账号汇总

汇总文件格式：

```json
{
  "accounts": [
    {
      "id": "user-<user_id>",
      "name": "小浣熊-1",
      "user_id": "<user_id>",
      "access_token": "eyJhbGci…",
      "refresh_token": "",
      "expires_at": 1798544227000,
      "enabled": true,
      "priority": 100,
      "last_refresh_at": 0,
      "cooldown_until": 0,
      "last_error": ""
    }
  ]
}
```

导入 xiaohuanxiong2api：

```bash
cp results/xiaohuanxiong_accounts.json <xiaohuanxiong2api>/data/accounts.json
```

如果目标文件已有账号，将 `accounts` 数组合并到现有账号数组即可。

## 号码释放

每次取号会写入：

```text
results/jcsms_leases.json
```

注册成功、失败、任务取消都会调用疾驰释放接口；任务被强制终止时，下一次 Web 任务启动或停止会自动补释放。

## 项目结构

```text
RegisterHub-xiaohuanxiong/
├── core/
│   ├── runner.py             # 注册执行器，每个账号独立 BrowserContext
│   ├── exporter.py           # xiaohuanxiong2api JSON 导出
│   ├── sms_jcsms.py          # 疾驰短信 API 客户端
│   ├── sms_leases.py         # 号码释放台账
│   └── ...
├── sites/
│   └── xiaohuanxiong.py      # 小浣熊注册适配器
├── web/
│   ├── server.py             # Web 服务与控制台接口
│   ├── static/xiaohuanxiong.html
│   └── static/xiaohuanxiong-integration.js
├── config.example.json
├── main.py
└── run_web.bat / run_web.sh
```

## 配置

可在 `config.json` 中配置疾驰接口：

```json
{
  "jcsms": {
    "token": "加密后的 fcToken",
    "base_url": "https://www.jcsms.cc",
    "engine": "card",
    "project_id": 70973,
    "code_id": 1031208,
    "project_name": "商汤科技"
  }
}
```

Token 会使用 Windows DPAPI / Linux localv1 加密保存，控制台只显示掩码。

## 测试

```bash
pytest tests/ -q
```

## 许可

本项目使用 Apache License 2.0，详情见 [LICENSE](LICENSE)。
