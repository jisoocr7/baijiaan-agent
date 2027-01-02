# 百家安无线联测

## 三种连接方式

| 安装包 | 访问范围 | 接入方法 |
|---|---|---|
| 百家安 USB 隔离版 | 仅本机回环 | 电脑通过 USB 反向转发 18443 |
| 百家安·联测 | 单个指定的内网地址，电脑和手机直连 | 用专用证书和六位配对码，手机不需要安装根证书 |
| 受信 HTTPS 版 | 获授权的独立家庭站点 | 使用家庭邀请，见[家庭联络](contact.md) |

网络语音使用双方同意的实时通话，单次最多五分钟。无线联测按用户操作开启 75 分钟接收，结束后需要手动重开。期间前台接收服务会增加耗电。设备休眠、终止进程或网络中断可能影响提醒，请另外保留紧急联系方式。

## 电脑与手机直连

在独立测试网络操作，家属端使用独立应用标识 cn.baijiaan.dialer.lab.field。电脑开启移动热点后查看该网卡实际 IPv4 地址。下面以 192.168.137.1 为例。使用安装了锁定项目依赖和 cryptography 的 Python，在仓库根目录执行。构建前按家庭联络说明设置 Android SDK 与本机签名环境。

```powershell
$env:PYTHONPATH = "$PWD/src"
$addr = "192.168.137.1"
$dir = Join-Path (Split-Path $PWD -Parent) "field-lab"
python scripts/field_family.py init $dir --lan $addr
$env:BJA_FIELD_HOST = $addr
$env:BJA_USB_CERT = Join-Path $dir "local.pem"
python android/build.py (Join-Path $dir "BaiJiaAn-WiFi.apk")
python scripts/field_family.py serve $dir --lan $addr
```

另开终端，使用安装 Playwright 和 Chromium 的 Python 执行 `python scripts/usb_console.py ../field-lab --field`。电脑浏览器使用回环地址，手机只连接指定的热点地址，端口同为 18447。控制台只在本机使用。不要录入配对码、证书私钥和家庭邀请。不要将测试目录放入源码仓或对外发布。

1. 安装对应版本，手机连接电脑热点。打开百家安·联测，输入电脑窗口的六位码，点「连接家庭」。配对码有效 15 分钟，仅可兑换一次，六次错误后失效。测试服务运行上限两小时。更换 IP 需要重新生成证书和安装包。
2. 点「开启 75 分钟接收」，允许通知。小米手机的权限按应用分别保存。核对「求助通知设置」「小米来电显示权限」和系统通知政策。只有客户端与服务的连接正常，页面才应显示实时连接。没有传感器上报时设备状态可为离线。
3. 经接收人同意后拔掉手机数据线。亮屏测试时，手机切到另一个应用，电脑按一次「12 秒后模拟求助」。观察顶部横幅，点它进入百家安。若未点击，检查横幅收起后能否从通知栏打开。另一次单独测试息屏，手机锁屏后不触碰，记录声振、自动亮屏、卡片是否可见。点「我已看到」后电脑核对回执。点击横幅仅打开应用，已读也不代表老人平安。
4. 通话时在不同房间或戴耳机。本人端在电脑窗口发起网络语音，家属端接听并解锁。两侧各说一组不同数字，由另一侧复述。检查静音、挂断、恢复接收和麦克风释放。再次测试拒接，确认没有发送人声。
5. 本轮结束时在手机停止接收，电脑在测试目录创建空文件 stop 或在服务终端按 Ctrl+C。需要再测时使用新的空目录。跨网络测试另用独立受信站点，勿把局域网端口转发至公网。

## 小米手机锁屏提醒

每个独立安装的应用都要单独核对权限。先确认当前应用为「百家安·联测」。

1. 进入应用信息，允许通知、锁屏通知、悬浮通知、发声和振动。按需将应用省电策略设为「无限制」，接收时会增加耗电。
2. 在应用中点「求助通知设置」，进入「问安与求助」。确认该类别允许在锁屏显示，声音为可听的通知音。允许显示内容时，请留意锁屏隐私。紧急卡片只显示通用联系提示。
3. 来电另需核对全屏通知权限。小米系统还需检查「后台弹出界面」和「锁屏显示」。这些权限不能保证普通求助卡片自动点亮屏幕。
4. 电脑热点、手机接收和硬件状态分别核对。模拟求助只上报一次时，19 秒后设备可以显示离线。已读仅表示家属确认看到了提醒。无法确认平安时应继续跟进。

## 长时接收测试

另用空目录运行 init 和 serve，省略 --lan，启动仅供 Android 模拟器使用的回环服务。构建时设置 BJA_FIELD_HOST 为 10.0.2.2，BJA_USB_CERT 指向该目录生成的 local.pem。使用独立的 emulator-5580 实例，确认没有反向转发，在模拟器上配对并开启接收后熄屏。运行以下指令。测试会在第 5、15、30、60 分钟各发一条模拟事件，仅限本机模拟器。脚本模拟已读，不能作为真人确认。测试中断后从第零分钟重跑。

```powershell
python scripts/field_soak.py ../emulator-lab "$env:ANDROID_SDK_ROOT/platform-tools/adb.exe"
```

小米真机需对当前应用单独核对系统省电策略、锁屏通知和来电权限。在用户允许耗电增加时可设为无限制。测试时记录服务端发出时间、应用接收和提交通知时间、系统实际振动、是否亮屏及是否看见卡片。系统已列出通知仍需现场核实。设备停止推送后重新建立连接，应补回尚未确认的求助。

## 原主机只读联测

在隔离外部上报、确认不会影响正在运行的联动后使用。电脑需同时保留家属手机接入的电脑热点和独立连接 XiaoAn-Home 的网卡。网卡必须使用主机热点分配的 192.168.4.x 地址，禁止在两个网络间开启转发。先确认联测手机已配对且无待确认求助，再从仓库根目录执行以下命令。

```powershell
python scripts/field_observer.py ../field-lab $speakerAdapterIPv4
```

只读程序从主机本地页面的 /state 读取状态。启动时已有求助则退出。60 秒内只转发一条事件编号变化、发生不超过 5 秒且未读的真实按键或主动问安求助。忽略实机测试来源。它仅向本机 18447 端口的临时家庭提交，不向主机写回已读，不操作串口，不提供语音。临时家庭应单独创建，避免与模拟事件混用。主机原有的 C3 上报仍由原固件控制。

## 离线联动回归

在安装项目依赖、cryptography、httpx、支持 proxy 参数的 websockets 及 JDK 的环境中运行。JAVA_HOME 指向 JDK，BJA_LIBS 目录包含 Android 构建脚本校验过的 OkHttp 3.14.9 和 Okio 1.17.2。用 C++17 编译器执行以下测试。命令示例使用 Windows PowerShell。

```powershell
$env:PYTHONPATH = "$PWD/src"
$test = Join-Path $env:TEMP "voice18_test.exe"
g++ -std=c++17 -Ihardware/rc18/voice18_tests/fakes hardware/rc18/voice18_tests/voice18_test.cpp -o $test
& $test
python hardware/rc18/voice18_tests/check_wire.py $test
python scripts/check_field_voice.py $test $env:BJA_LIBS
```

联动回归在临时回环网络中运行。测试使用固件的按键和音频处理代码、模拟 USB 与 I²S、电脑桥接、TLS 家庭服务和 Android 端 VoicePeer。核对求助、家属回执、按来电编号接听、双方各 16 帧 PCM 的样本值、挂断和停止采音。真机音量、回声及语音清晰度需由通话双方另行核实。

## 备用板语音与求助

[voice18 独立固件](../hardware/rc18/voice18/README.md)使用电脑作为加密网络中转，不能覆盖正在运行的雷达主机。测试电脑需要 pySerial 3.5、httpx 和支持 proxy 参数的 websockets。仅对已经装载独立测试固件、已确认串口号和硬件序列号的备用机执行。每条指令只处理一次操作。实际参数仅在本机传入。

```powershell
python scripts/voice18_bridge.py ../field-lab $port $serial sos
python scripts/voice18_bridge.py ../field-lab $port $serial call
python scripts/voice18_bridge.py ../field-lab $port $serial answer
```

sos 等待测试板按键 60 秒，向同一家庭发送一次求助并按原事件编号查询已读。call 经本人端确认后呼叫手机，answer 核对手机的当前来电编号再由本人端确认。通话的上下行均为 16 kHz 单声道有符号 16 位小端 PCM，单帧 1024 个采样。来电未接通不发送采音指令。终止通话后测试板回到空闲状态。双向音频不保存在文件中。
