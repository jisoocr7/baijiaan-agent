# 小安主机与感应器

本目录配套 ESP32-C3 感应器和 ESP32-S3 主机。感应器采集门磁、雷达与按键事件。主机本地播放问安、识别短句并显示反馈。两板通过加密 ESP-NOW 交换状态，感应器负责将短状态送到 HTTPS 家属服务。手机确认已读后，主机收到确认并回传。已读只表示家人看到了提醒。

## 编译检查

使用 Arduino CLI、Arduino-ESP32 3.3.13 和 Python 3.12。两个草图均按文件夹名称编译。以下命令从仓库根目录执行，输出目录必须是新目录。只验证 C3 时省略 `--esp-sr`。

```sh
python hardware/rc18/prepare_build.py ../rc18-build --esp-sr /path/to/espressif__esp-sr-v2.6.2.zip
arduino-cli compile --fqbn esp32:esp32:esp32c3:CDCOnBoot=cdc,FlashMode=dio,FlashFreq=40 ../rc18-build/sensor18
arduino-cli compile --fqbn esp32:esp32:esp32s3:USBMode=hwcdc,CDCOnBoot=cdc,FlashSize=16M,FlashMode=dio,PSRAM=opi,PartitionScheme=app3M_fat9M_16MB --build-property upload.maximum_size=4128768 ../rc18-build/speaker18
```

使用 [Espressif ESP-SR 2.6.2](https://components.espressif.com/components/espressif/esp-sr/versions/2.6.2) 组件原始压缩包。脚本比对归档校验值，从组件中打包中文 MultiNet 模型和词表，保留其许可。若安装的开发板包缺少对应 xtensa 工具或 ESP32-S3 库，应先安装匹配的工具链。语音资源仅用于乐鑫设备。仓库不分发 ESP-SR 模型。

**编译检查生成的空配置不能用于实机部署。** 脚本只在新目录生成文件，不读串口、不烧录、不复制现有私有配置。

## 配置与接线

- C3 的门磁输入为 GPIO4，外接按钮为 GPIO5，板载按键为 GPIO9。雷达 UART 使用 RX6、TX7，波特率 256000。长按演练中的 CO 事件是模拟输入。
- S3 板型须核对屏幕、音频与 PSRAM 配置。相关引脚以 `speaker18/audio.c` 的板级定义为准，不同板型不能直接混用。
- 在仓库外配对。两个 `pair.h` 分别使用本机和对端的 STA 地址，方向相反。对应的密钥由每对设备独立配置。主机热点口令、路由器信息、设备凭据和信任根均在私有部署目录管理。不能使用示例空值。
- C3 的 `credentials.h` 需要网络名、网络口令、设备授权和受信任的 CA。修改服务地址时同步核对 `uplink.h` 中的连接目标、Host 和证书。保留 HTTPS 校验。
- 服务端工作目录下的 `.rc18/sessions.json` 启用真机接口。文件以凭据的 SHA-256 摘要为索引，值依次是角色、整型家庭编号和 Unix 到期时间组成的数组。设备和家属凭据分开签发，角色分别为 `device`、`reader`。仅通过 HTTPS 和私有邀请进入 `/link18/`。默认不配置该目录。任何真实邀请、家庭数据和编译产物都不随代码发布。

## 验收顺序

1. 不接设备运行 `tests/test_remote_family.py`，验证角色隔离、过期、旧事件、已读和板端回执。
2. 在主机上独立编译运行 `tests/` 中四个 C++ 文件，头文件搜索路径设为 `speaker18`。检查活动转静止、门磁、数据间断、屏幕和语音决策。
3. 实机使用已配对配置。门磁闭合，雷达先检测到移动，再持续检测到静止人体。核对问安。分别验证报平安、明确求助、含糊回答。
4. 异地手机查看求助并点击已读，确认主机显示家人已看到，再核对手机显示小安已收到。断网后不应把未确认求助显示为平安。

板端语音使用有限命令词。混合语句、方言和背景噪声可能导致转人工确认或漏识别。板端判定、浏览器文字交互和云端智能体是三条不同的执行路径。
