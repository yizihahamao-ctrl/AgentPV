# AgentPV · 光伏与储能故障诊断

从一段传感器序列出发，边缘服务用 ONNX 模型识别故障，云端服务检索相关知识并生成维护建议。运维人员可以在 Streamlit 仪表盘上对照告警、传感器证据和参考资料。

**团队项目** · Python · ONNX Runtime · FastAPI · Streamlit　｜　[英文项目说明](handoff_2026-10-28/AgentPV_Project_2026-10-28/README.md) · [架构](handoff_2026-10-28/AgentPV_Project_2026-10-28/docs/ARCHITECTURE.md) · [实验脚本](06_Full_Study_2026-11-17/)

![AgentPV 仪表盘与告警概览](handoff_2026-10-28/AgentPV_Project_2026-10-28/docs/screenshots/dashboard-main.png)

## 一次模拟告警如何产生

| 步骤 | 可核对的内容 |
| --- | --- |
| [选取测试窗口](handoff_2026-10-28/AgentPV_Project_2026-10-28/edge/edge_service.py) | 模拟接口按目标故障选取 50 个时间步的测试数据，分别记录请求的故障类型与模型预测 |
| [边缘推理](handoff_2026-10-28/AgentPV_Project_2026-10-28/edge/inference.py) | 读取传感器窗口并运行故障分类，生成结构化告警 |
| [生成建议](handoff_2026-10-28/AgentPV_Project_2026-10-28/cloud/rag_agent.py) | 检索知识并调用可用的模型服务。模型不可用时可返回规则建议，云端超时时边缘端仍保留告警 |
| [人工复核](handoff_2026-10-28/AgentPV_Project_2026-10-28/dashboard/app.py) | 在仪表盘检查告警历史、传感器快照和知识来源 |

| 传感器证据 | 检索来源 |
| --- | --- |
| ![传感器快照](handoff_2026-10-28/AgentPV_Project_2026-10-28/docs/screenshots/sensor-evidence.png) | ![检索到的知识来源](handoff_2026-10-28/AgentPV_Project_2026-10-28/docs/screenshots/knowledge-sources.png) |

## 本机演示

在 Windows PowerShell 中从仓库根目录开始。下面使用 Python 3.12。仓库包含 ONNX 模型，首次启动前需用[合成数据生成器](handoff_2026-10-28/AgentPV_Project_2026-10-28/data/generate_dataset.py)生成启动脚本检查的 `X_test.npy` 和 `y_test.npy`。生成过程也会更新本地 metadata.json。

```powershell
Set-Location handoff_2026-10-28/AgentPV_Project_2026-10-28
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-runtime.txt
.\.venv\Scripts\python.exe data/generate_dataset.py
.\start-local.ps1
```

打开 [仪表盘](http://127.0.0.1:8501)，选择模拟故障后对照请求类别和预测类别。可分别查看[边缘服务](http://127.0.0.1:8001/health)和[建议服务](http://127.0.0.1:8002/health)的健康状态。演示结束后在同一目录运行 `.\stop-local.ps1`。

## 演示与研究范围

- 默认可在无云端密钥的环境中体验规则回退。可选模型配置见[配置模板](handoff_2026-10-28/AgentPV_Project_2026-10-28/.env.example)。[仪表盘没有账号认证](handoff_2026-10-28/AgentPV_Project_2026-10-28/SECURITY.md)，请仅在受控环境使用。
- [实验目录](06_Full_Study_2026-11-17/)保留脚本和冻结样例。公开版本省略训练检查点、历史报告、生成记录与盲评材料，部分历史文档链接依赖完整交接包。模拟告警只用于演示，不能据此推断现场诊断准确率。
