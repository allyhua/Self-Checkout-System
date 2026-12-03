# 基于STM32H7R3的智能自助结账系统

## 项目简介

本项目是一个基于意法半导体STM32H7R3高性能MCU的智能自助结账系统，集成了AI商品识别、二维码支付、智能人机交互等功能，适用于超市、便利店、无人零售等多种应用场景。

## 技术亮点

### 核心技术
- **AI商品识别**: 采用STM32Cube.AI实现边缘AI推理，无需云端支持
- **MobileNetV2模型**: INT8量化，96×96输入，5类商品识别
- **HX711称重**: 3点中值滤波，自动触发识别
- **LVGL图形界面**: DMA加速LCD刷新，流畅的触摸交互体验
- **QR码扫描**: quirc库，多尺度ROI识别

## 硬件平台

**主控芯片**: STM32H7R3L8HxH
- Cortex-M7内核，主频550MHz
- 64KB内部Flash，512KB AXI SRAM，8KB DTCM SRAM
- 集成DCMIPP摄像头接口
- 外部存储器接口(XSPI)

**外设配置**:
- OV2640摄像头模块
- HX711重量传感器模块
- 4.3寸LCD触摸屏 (800×480分辨率)
- 电容触摸屏

**存储资源**:
- NOR Flash (XSPI1): 代码+AI权重存储
- HyperRAM (XSPI2): 帧缓冲+运行数据

**开发板**: 正点原子 ATK-DNH7R3

## 软件架构

系统采用分层架构设计：

```
应用层: 商品识别、支付结算、用户界面、系统管理
中间件层: LVGL GUI、ATKQR二维码库、STM32Cube.AI
驱动层: DCMIPP驱动、DMA2D驱动、FMC驱动、LTDC驱动
硬件层: STM32H7R3 MCU、外设模块、存储器
```

## 主要功能

### 1. 商品识别
- AI智能识别商品类别
- 自动重量检测触发拍照
- 实时显示识别结果
- 购物车管理

### 2. 支付结算
- 二维码扫描支付
- 支付信息验证
- 支付状态管理
- 支付结果展示

### 3. 用户界面
- 主识别页: 商品识别结果显示
- 购物车页: 已选商品管理
- 扫码支付页: 二维码扫描
- 支付成功页: 支付结果展示

## 项目结构

```
├── Drivers/              # STM32 HAL驱动
├── Middlewares/          # 中间件 (LVGL, STM32Cube.AI)
├── Projects/             # Keil工程文件
│   └── MDK-ARM/            # ARM工程
│       ├── atk_h7r3_full.uvprojx   # 完整版工程
│       └── atk_h7r3_fast.uvprojx   # 快速版工程
├── User/                 # 用户代码
│   ├── ai/                   # AI相关代码
│   │   ├── app_x-cube-ai.c       # AI推理接口
│   │   ├── network.c             # 神经网络模型
│   │   └── network_data.c        # 模型权重数据
│   ├── app/                  # 应用层代码
│   │   ├── camera_workflow.c     # 摄像头工作流
│   │   ├── cart_service.c        # 购物车服务
│   │   ├── product_catalog.c     # 商品目录
│   │   ├── payment_qr.c          # 支付二维码
│   │   └── checkout_ui.c         # 结账UI
│   ├── ui/                   # UI代码
│   │   └── lvgl_port.c          # LVGL移植
│   ├── Script/               # 链接脚本
│   ├── main.c               # 主程序
│   └── stm32h7rsxx_it.c     # 中断处理
└── README.md
```

## 编译说明

### 开发环境
- IDE: Keil MDK-ARM
- 编译器: ARM Compiler V6.22
- 调试器: ST-Link

### 编译步骤
1. 打开Keil工程: `Projects/MDK-ARM/atk_h7r3_full.uvprojx`
2. 选择目标: `atk_h7r3_full`
3. 点击编译按钮或按F7
4. 编译成功后生成: `Output/atk_h7r3_full.axf`

### 编译结果
- Code: 265KB
- RO-data: 2.5MB
- RW-data: 30KB
- ZI-data: 2.4MB
- 编译状态: 0 Error(s), 0 Warning(s)

## 使用说明

### 硬件连接
1. 连接OV2640摄像头到DCMIPP接口
2. 连接HX711重量传感器
3. 连接4.3寸LCD触摸屏
4. 连接ST-Link调试器

### 软件操作
1. 上电启动系统
2. 系统自动进入主识别页
3. 放置商品到称重台
4. 系统自动识别商品并显示结果
5. 点击"结账"进入购物车
6. 点击"扫码支付"进入支付页
7. 扫描二维码完成支付
8. 支付成功后返回首页

## 技术参数

| 参数 | 数值 |
|------|------|
| AI模型 | MobileNetV2 (INT8量化) |
| 输入分辨率 | 96×96 RGB |
| 分类类别 | 5类 |
| 模型大小 | ~2.17MB |
| 显示分辨率 | 800×480 |
| 触摸方式 | 电容触摸 |

## 技术支持

- 意法半导体STM32生态: https://www.stmcu.com.cn/
- STM32Cube.AI文档: https://www.st.com/zh/embedded-software/stm32cube-ai
- LVGL文档: https://docs.lvgl.io/

## 许可证

本项目仅用于学术研究用途。

---

**最后更新**: 2026年6月27日
