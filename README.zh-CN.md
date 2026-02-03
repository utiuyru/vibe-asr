<div align="center">
  <h1>Vibe ASR（豆包语音转文字）</h1>
  <p>macOS 语音转文字小窗应用：WebSocket 流式连接火山引擎（豆包语音识别大模型）</p>
  <p><strong>Vibe Coding：只用语音输入，实时可见，结束即复制</strong></p>
  <p>
    <img alt="python" src="https://img.shields.io/badge/python-3.9%2B-3776AB?logo=python&logoColor=white" />
    <img alt="platform" src="https://img.shields.io/badge/platform-macOS-111827?logo=apple&logoColor=white" />
    <img alt="license" src="https://img.shields.io/badge/license-MIT-16a34a" />
    <img alt="websocket" src="https://img.shields.io/badge/WebSocket-流式-0ea5e9" />
  </p>
</div>

> 本项目为**非官方**实现，与火山引擎/豆包无关联。

[English README](README.md)

## 为什么是「Vibe Coding」
在写代码或文档时，输入法会打断思路，尤其是和 AI 反复沟通时更明显。  
**目的：**用语音把想法更快、更完整地传达给 AI，让 AI 更及时地反馈，从而推进项目、节省时间、提升沟通效率。

这个项目让你用语音保持思考节奏：  
- 一边说，一边看到实时文字  
- 识别结束自动复制  
- 让语音成为你的“输入法”  

## 功能亮点
- 一键开始/停止录音
- 小窗口实时显示中间结果
- 最终结果自动复制到剪贴板
- 通过 `.env` 配置（或首次启动弹窗填写）
- 使用**窗口内快捷键**，稳定不崩溃

## 快速开始
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python run.py
```

或双击运行：
```bash
chmod +x start.command
./start.command
```

首次启动会弹出配置窗口并写入 `.env`。

## 配置说明
创建 `.env`（参考 `.env.example`）：

- `VOLC_APP_KEY`（必填）
- `VOLC_ACCESS_KEY`（必填）
- `VOLC_SECRET_KEY`（可选）
- `VOLC_RESOURCE_ID`（必填）
- `VOLC_WS_URL`（可选，默认已填）
- `ASR_UID`（可选，用户标识）

## 如何获取密钥（概览）
1. 登录火山引擎控制台，开通 **豆包语音/语音识别**。
2. 在产品控制台创建应用，获得 **App Key**。
3. 在访问控制/密钥管理中创建 **Access Key**。
4. 在你的资源包/实例中找到 **Resource ID**。

（控制台入口可能会调整，以官方说明为准。）

## 工作原理（简版）
- 采集麦克风 16kHz PCM
- WebSocket 流式发送
- 窗口展示中间结果
- 完成后复制最终文本

## 预览
建议加入 GIF/截图，点击率会更高。

```
assets/demo.gif
```

## 目录结构
```
.
├── doubao_asr/        # 核心逻辑：ASR、音频、协议、UI
├── run.py             # 启动入口
├── start.command      # macOS 一键启动
├── requirements.txt
├── .env.example
└── README.md
```

## 常见问题
- **没有声音/没识别**：请到 macOS 系统设置里给终端或应用开启麦克风权限。
- **握手失败**：检查 `VOLC_APP_KEY` / `VOLC_ACCESS_KEY` / `VOLC_RESOURCE_ID` 以及 `VOLC_WS_URL`。
- **文字不显示**：保持窗口在前台，等待中间/最终结果。

## License
MIT
