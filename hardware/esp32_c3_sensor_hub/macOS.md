# Mac 烧录和排障卡

**先把问题分为四步。** 能看到新串口 → 编译通过 → 上传后串口有采集日志 → 接口确认接收。每次只排查第一个失败的步骤。无需在 Mac 上运行百家安后端或安装 Home Assistant。

## 1　识别开发板

拔下开发板，在终端执行一次，接上带数据线的 USB 再执行一次。

```sh
ls /dev | grep '^cu\.' | sort
```

对比新增项，Arduino IDE 的“工具 → 端口”选对应的 /dev/cu.…。原生 USB 和外接串口桥可能出现不同的名字。若无新增项，先换数据线、换直连端口，再在“系统信息 → USB”核对设备。先确认实际桥接芯片，按厂商说明处理驱动。不要关闭系统安全保护或随意修改设备权限。

## 2　编译与上传

1. 完整解压。Arduino IDE 2 的“设置 → 其他开发板管理器网址”加入 `https://espressif.github.io/arduino-esp32/package_esp32_index.json`。在开发板管理器安装 Espressif Systems 的 esp32。复现本次验证可选 Arduino-ESP32 2.0.17。
2. 选择 ESP32C3 Dev Module 或与手上 C3 一致的板型。原生 USB 用作串口时启用 USB CDC On Boot。通过 USB 转串口桥读取 UART0 日志时关闭该选项。没有同名菜单时先核对板型和 USB 接口。
3. 打开同名目录中的 `baijiaan_esp32_c3.ino`，确认旁边有 `sensor_logic.h`。只测门磁时设 `ENABLE_RADAR=false`。填写 2.4 GHz Wi-Fi 后先点“验证”，通过再上传。
4. 上传后选择实际出现的端口，串口监视器设 115200，按一次 RESET/EN。雷达的 256000 是板内另一路串口速率。

## 3　按现象定位

| 现象 | 处理 |
|---|---|
| 找不到 sensor_logic.h | 重新解压整个目录，避免只复制 ino。 |
| 找不到 WiFi.h 或 HTTPClient.h | 核对 esp32 板包与板型。无需另装同名 WiFi 库。 |
| 端口忙或无法打开 | 关掉其他 IDE、串口监视器和串口工具，拔插后重新选择端口。 |
| 一直 Connecting | 若开发板具备 BOOT 与 EN，按住 BOOT，点按 EN，松开 BOOT，再选端口上传。不要在程序已正常运行时用 BOOT 尝试刷新，它会触发演示求助。 |
| 上传成功但没有日志 | 复核 CDC 选项、端口与 115200，重新打开监视器再点 RESET。 |
| 门磁开关相反或无变化 | 断电检查 GPIO4 与 GND。看本地“门开/门关”，若逻辑正好相反再切换 DOOR_OPEN_STATE。 |
| 只有采集日志或 HTTP 负数 | 检查 2.4 GHz 网络、是否需要网页登录、设备能否访问服务地址。先核实 Wi-Fi，保留错误码。 |
| HTTP 401 或 403 | 确认已换新版固件，演示模式留空 API_TOKEN，检查 DEMO_KEY 格式与 user_id。 |
| HTTP 422 / 429 | 前者核对请求字段，后者等待限流窗口恢复，避免反复快速按键。 |
| HTTP 200 但网页没有变化 | 确认日志是“已接收”。开发板和网页须使用同一演示值。自动生成的独立会话不会出现在另一页。 |

## 4　反馈模板

发给后端同学时请写明板型、Mac 芯片、Arduino IDE 与 esp32 板包版本、失败步骤、第一条报错、门磁分合时的日志及测试时间。遮盖 Wi-Fi 信息、演示值和个人标识，不转发已填写配置的源码。

参考 [Espressif Arduino 安装说明](https://docs.espressif.com/projects/arduino-esp32/en/latest/installing.html) 和 [ESP32-C3 串口连接说明](https://docs.espressif.com/projects/esp-idf/en/stable/esp32c3/get-started/establish-serial-connection.html)。
