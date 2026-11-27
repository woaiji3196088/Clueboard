# 剧本杀便签

一款供剧本杀玩家在桌面边玩边记的离线便签工具，面向 Windows 10/11。

> 当前工程仍在开发中。已完成模块回归与本机离线 OCR 图像测试；尚未完成干净环境/无 Python EXE 全流程验收。Windows OCR 依赖系统简体中文 OCR 功能。

## 功能

- 关系图：人物档案、关系标签、手动拖放、自动布局。
- 时间线：事件与案件动线，按日期排序并显示真实时间轴。
- 线索整理：按案子归类、线索编辑和关联人物。
- 截图 OCR：全局快捷键 `Ctrl+``，Windows 内置简体中文 OCR，不联网下载模型。
- 本地 JSON 存储：开发运行时写项目目录 `data.json`；打包运行时写 `%APPDATA%\剧本杀便签\data.json`。

## 运行

需要 64 位 Python 3.11 和 Windows 10/11 桌面环境。Windows OCR 的简体中文文字识别能力需已安装。

```powershell
py -3.11 -m venv .venv
.venv\Scripts\activate
pip install -r requirements-dev.txt
$env:PYTHONPATH = 'src'
python src/app.py
```

## 打包

双击 `build.bat`。脚本使用 PyInstaller `--onefile --windowed --collect-all winsdk` 构建 `dist\剧本杀便签.exe`。打包产物不应提交进仓库，推荐随 GitHub Release 发布。

当前本机验证记录：PySide6 6.7.3、winsdk 1.0.0b10、PyInstaller 6.11.1；自动化回归 28 项通过、1 项真实 OCR 测试默认跳过；显式启用后 Windows OCR 合成图测试通过。尚未在干净、无 Python 的 Windows 环境完成 EXE 交互验收。

## 项目结构

- `src/clueboard/store.py`：原子 JSON 持久化及共享状态。
- `src/clueboard/graph_view.py`：人物档案和关系图。
- `src/clueboard/timelines.py`：事件与案件动线。
- `src/clueboard/clues_view.py`：案子和线索。
- `src/clueboard/platform/windows.py`：热键、截图与 Windows OCR。
- `tests/`：模块测试。

## 快捷键与数据

默认截图快捷键为 `Ctrl+``，可在“设置”中录制更换。快捷键注册失败时旧快捷键保持有效。无可用输入框时，识别结果复制到剪贴板。

## 隐私与限制

数据仅保存在本机 JSON 文件。OCR 由 Windows 系统组件本地处理，不会联网下载模型。全屏独占、受保护内容、安全桌面或高权限程序可能阻止截图或热键。

## 许可

本项目源码采用 MIT License。Qt/PySide6、winsdk、PyInstaller 等第三方组件仍受各自许可证约束；分发时请遵循其许可证要求。
