# 百家安 ESP32-C3 传感器盒

**先测门磁**　断电接 GPIO4 和 GND，解压整个包，打开 `baijiaan_esp32_c3/baijiaan_esp32_c3.ino`，将 `ENABLE_RADAR` 改为 `false`。在仓库内直接取源码时，把同目录的 ino 与 h 一起放入名为 `baijiaan_esp32_c3` 的文件夹。

## 交叉核对接线

以板上 GPIO 标签为准，先确认你手里的模块供电、逻辑电平和引脚标识。断电接线，信号线不可接入 5V。

| 部件 | 信号 | 接到 C3 | 如何判断 |
|---|---|---|---|
| 两线干簧门磁 | 两根引线 | GPIO4、GND | 默认靠近闭合为关门，分离为开门。反相时调整 DOOR_OPEN_STATE。 |
| 红色按键 | OUT / VCC / GND | GPIO5 / 3V3 / GND | 默认低电平有效，高电平模块把 BUTTON_PRESSED_STATE 改为 HIGH。 |
| LD2410C | TX / RX | GPIO6 / GPIO7 | 雷达发接 C3 收，雷达收接 C3 发。串口 256000，OUT 悬空。 |
| LD2410C | VCC / GND | 5V / GND | 按模块规格核对供电，所有模块共地。 |

未接门磁时将 ENABLE_DOOR 设为 false。接好雷达后再启用 ENABLE_RADAR。

## Arduino 烧录步骤

1. 在 Arduino IDE 的开发板管理器中安装 Espressif Systems 的 esp32 板包。若未找到，按[官方安装说明](https://docs.espressif.com/projects/arduino-esp32/en/latest/installing.html)添加开发板索引。本次编译使用 Arduino-ESP32 2.0.17。
2. 用 USB 数据线连接 C3，选择对应板型和端口。使用原生 USB 串口时启用 USB CDC On Boot，通过串口桥读取 UART0 时关闭该选项。
3. 按下节填写 Wi-Fi 和可选配对值，先点击“验证”，再点击“上传”。打开串口监视器，波特率设为 115200，按一次 RESET/EN 查看启动和采集日志。

## 上报和配对

1. 在本地副本填写 WIFI_SSID 和 WIFI_PASS。使用 2.4 GHz 网络。公网仅限测试数据，默认上报至 `http://47.110.151.209:8000/api/v1/events`。不要传输真实住户信息。
2. **独立调试**　DEMO_KEY 和 API_TOKEN 留空。启动时自动生成演示值，通过 X-BaiJiaAn-Demo 发送。每次重启会话独立。串口 115200，观察采集日志和 `[HTTP 200] 已接收`。
3. **跨端合测**　在本地生成随机的 32 位小写十六进制临时值。只在本地把同一值填入 DEMO_KEY 和前端的临时配对输入框。每页先调用 `api.useDemoSession(key)`，再调用 `api.watchDemo(...)` 和 `api.getDashboard()`。手动配对时跳过自动加入 joinDemoSession()，避免换到另一个家庭。不要把值写进 URL、群聊或提交到 Git。
4. 演示会话不发送飞书通知。独立家庭部署仅可用经过验证的 HTTPS 地址、ROOT_CA 和 API_TOKEN，且 DEMO_KEY 留空。未完成家庭专网验证前请保持默认演示配置。

## 四步验收

| 操作 | 串口与看板预期 |
|---|---|
| 分离门磁，再合上 | 稳定 120 ms 后上报 door_open，is_open 分别为 true、false。看板显示已打开、已关闭。 |
| 雷达前移动，再静坐 | 每 15 秒检查串口数据并上报 presence。数据超过 10 秒未更新时不复用旧读数，断流上报 unavailable，恢复后重新上报。 |
| 红色按键短按松开 | 触发一次 sos_button，进入 L4。运行中按板载 BOOT（GPIO9）也可触发 SOS。 |
| 重置演示，长按红色按键满 2 秒 | 仅演示模式下发送一次 co_alarm，标明模拟，松开不再触发 SOS。无需、也不得释放气体。 |

家庭模式或将 DEMO_LONG_PRESS_CO 设为 false 时，红色按键在消抖确认按下后直接求助，无需等待松手。模拟 CO 无法代替真实探测器。

网络发送独立于 GPIO 采样。待发告警优先，门磁和雷达各保留最新状态。设备断网、断电、队列满或服务器超时时仍可能丢失事件。串口出现“未确认”时先看平台是否收到，避免重复操作。当前固件用于项目联调，不能作为唯一紧急求助通道。
