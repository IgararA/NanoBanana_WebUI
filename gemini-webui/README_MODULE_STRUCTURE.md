# NanoBanana WebUI - 模块化后端结构

## 概述
本项目已将原本单一的 `app.py` 文件重构为模块化结构，提高了代码的可维护性和可扩展性。

## 目录结构
```
gemini-webui/
├── app.py                 # Flask 应用入口，精简为初始化和蓝图注册
├── config.py              # 配置和常量
├── utils.py               # 工具函数
├── models.py              # 数据模型和历史记录管理
├── services/
│   ├── genai_service.py   # Gemini AI 服务封装
│   └── file_service.py    # 文件处理和清理服务
├── routes/
│   ├── main_routes.py     # 主页面路由
│   └── api_routes.py      # API 路由处理
├── static/                # 静态文件
├── templates/             # HTML 模板
├── uploads/               # 上传文件目录
├── generated/             # 生成文件目录
└── history/               # 历史记录目录
```

## 模块说明

### 1. app.py - 应用入口
- Flask 应用初始化
- 蓝图注册
- 日志配置
- 目录创建和清理

### 2. config.py - 配置模块
- Flask 配置
- 目录配置
- 文件类型配置
- 日志配置函数
- Gemini API 配置
- 全局变量

### 3. utils.py - 工具函数
- 文件验证函数
- UUID 生成
- 安全文件名处理
- 目录创建
- 客户端 IP 获取

### 4. models.py - 数据模型
- GenerationRecord 基类
- TextToImageRecord 文本生成图像记录
- ImageEditRecord 图像编辑记录
- GenerationStatus 生成状态跟踪
- HistoryManager 历史记录管理

### 5. services/genai_service.py - AI 服务
- GenAIService 类封装 Gemini API 交互
- API 密钥管理和验证
- 代理设置
- 文本生成图像功能
- 图像编辑功能

### 6. services/file_service.py - 文件服务
- 文件清理功能
- 上传文件处理
- 生成文件保存
- 文件验证

### 7. routes/main_routes.py - 主路由
- 主页路由处理
- 访问日志记录

### 8. routes/api_routes.py - API 路由
- API 密钥设置和验证
- 代理设置
- 图像生成 API
- 图像编辑 API
- 生成状态查询
- 历史记录管理
- 文件下载

## 优势

1. **模块化**: 代码按功能分离，便于维护
2. **可扩展性**: 新功能可以轻松添加到相应模块
3. **可测试性**: 每个模块可以独立测试
4. **可读性**: 代码结构清晰，易于理解
5. **重用性**: 服务和工具函数可以在不同部分重用

## 启动方式
```bash
python app.py
```

## 配置
修改 `config.py` 文件来调整应用配置。