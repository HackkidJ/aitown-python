# 🧠 AI 小镇模拟游戏 (Python AI 服务端)

## 📖 项目简介
本项目为“AI 小镇”多智能体模拟游戏的 **Python 后端 AI 服务**。负责接收 Unity 客户端的请求，驱动 12 个智能体的大模型决策、多线程并发调度及状态管理。

## 🛠️ 技术栈
*   **Web 框架**：Python (Django)
*   **AI 驱动**：大语言模型（LLM）接入，多智能体（Multi-Agent）逻辑
*   **并发处理**：异步处理与轮询决策机制，保障多 NPC 行动时不阻塞主线程

## 🚀 快速启动指南
1. 进入项目目录，安装依赖：
   ```bash
   pip install -r requirements.txt
2.在项目根目录下运行
   ```bash
   python manage.py runserver 

指令运行服务器