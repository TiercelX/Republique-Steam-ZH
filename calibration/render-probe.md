# République 渲染诊断

适用于 Windows Steam 普通版 Build 20421263。当前组件只记录渲染接口、场景相机和可见的深度／运动矢量纹理。FSR 和 DLSS 的实际重建尚未接入。

## 测试环境

- **RX 6800**。现有游戏日志显示 Unity 2017.4.11f1、D3D11、Adrenalin 26.10.60（驱动版本 `32.0.21045.29003`）。[AMD SDK 2.4](https://gpuopen.com/amd-fsr-sdk/) 的 FSR 4.1.2 支持这张卡，需要 D3D12 或 Vulkan。游戏能否切到所需后端，要读新一轮启动日志确认。
- **RTX 3080 Ti**。[NVIDIA Streamline](https://developer.nvidia.com/rtx/streamline) 支持 D3D11 下的 DLSS 超分辨率集成。先用游戏默认后端采集同一组相机数据。

## 安装与运行

按仓库 README 安装校准组件。装过旧版时先执行 `calibrate.ps1 -Action Restore`，再执行 `-Action Install`。汉化和校准数值会保留。

在 Steam 的「属性 → 通用 → 启动选项」中填写下表对应的参数。RX 6800 按表中顺序逐项测试，每次只填一行。保留每轮的结果再开始下一轮。

| 测试 | Steam 启动选项 |
| --- | --- |
| 两台机器的基线 | `-republique-render-probe` |
| RX 6800 的 D3D12 尝试 | `-force-d3d12 -republique-render-probe` |
| RX 6800 的 Vulkan 尝试 | `-force-vulkan -republique-render-probe` |

进入第一章有监控视角的场景，同一视角按一次 **F10**。再切另一个监控视角，开欧姆尼之眼，按一次 **F10**。如果强制后端无法进入游戏，退出后删掉强制参数，记下现象。

在 PowerShell 7 里提取本轮日志。日志路径固定为当前 Windows 账户的普通版日志，游戏重启后可能覆盖。

~~~powershell
$log = Join-Path $env:USERPROFILE 'AppData/LocalLow/Camouflaj/République/output_log.txt'
Select-String -LiteralPath $log -Pattern 'Initialize engine|GfxDevice|Direct3D|Vulkan|Renderer:|Driver:|\[RepubliqueRenderProbe\]' |
    Select-Object -ExpandProperty Line
~~~

以日志中的 `api=` 判断实际后端。启动参数可能回退到 D3D11。诊断会在候选相机渲染时请求深度和运动矢量，并记录渲染结束时 Unity 全局纹理的尺寸和格式。全局纹理存在只说明能看到候选输入，仍需验证它是否来自当前相机，以及人物移动和切镜头时的数据是否正确。

结束后从 Steam 启动选项删掉诊断和强制后端参数。正常启动时诊断不会请求额外纹理。

## 采样相邻帧

安装新版校准组件后，在基线或 D3D12 测试的启动参数后加上 `-republique-capture-inputs`。这个选项只在测试时使用。它在 `MainCamera` 和 `VectorCam` 的不透明画面阶段读取样本。每次按 **F10** 为每台活跃相机记录最多八个连续帧，画面没有提示，采样时可能短暂停顿。

在普通监控画面下让霍普走起来，再按一次 **F10**。另一次可以在按下 **F10** 后立即切换监控机位或欧姆尼之眼。采样记录包括相机位姿、颜色格式、深度纹理的标识与原生缓冲可见性，以及运动矢量采样中非零和无效值的数量。深度值本身暂未读回，运动采样也还需要对照角色实际运动来校验方向。附加诊断在离开游戏后结束。

~~~powershell
$log = Join-Path $env:USERPROFILE 'AppData/LocalLow/Camouflaj/République/output_log.txt'
Select-String -LiteralPath $log -Pattern '\[RepubliqueRender(?:Probe|Capture)\]' |
    Select-Object -ExpandProperty Line
~~~

## 在游戏外检查 AMD SDK

`fsr-device-check.cpp` 在本机 AMD 显卡上创建独立的 D3D12 设备和 FSR 上下文，报告实际选中的超分提供程序。它用程序生成的颜色、深度和运动矢量处理一帧，再读回 GPU 输出，检查两个灰阶区域。此检查不会启动游戏。

使用 [AMD FSR SDK 2.4.0](https://github.com/GPUOpen-LibrariesAndSDKs/FidelityFX-SDK/releases/tag/v2.4.0) 和 Visual Studio 的 x64 Native Tools 命令环境。把两个 AMD 原版签名 DLL 放在测试程序旁边。构建和运行示例在仓库外的测试目录执行。

~~~powershell
$sdk = 'D:\FidelityFX-SDK-2.4.0\Kits\FidelityFX'
$src = 'D:\Republique-Steam-ZH\calibration\fsr-device-check.cpp'
cl.exe /nologo /EHsc /std:c++17 "/I$sdk" "$src" d3d12.lib dxgi.lib
Copy-Item "$sdk/signedbin/amd_fidelityfx_loader_dx12.dll","$sdk/signedbin/amd_fidelityfx_upscaler_dx12.dll" -Destination .
.\fsr-device-check.exe
~~~

RX 6800 上实际选中 4.1.2，且通过 1706×960 → 2560×1440 的单帧重建和回读。游戏的 DX12 帧还未接入。游戏原始播放器包含 Unity D3D12 v5 接口标识，可继续验证渲染线程的命令列表提交和纹理状态交接。

## DX12 视频播放样板

先验证 Unity 自带的 VideoPlayer 能否在本游戏的 DX12 后端显示和播放视频。样板在独立面板播放两支原版素材，终端画框和剧情触发仍走原来的路径。

| 面板按钮 | 本机原版素材 | 检查内容 |
| --- | --- | --- |
| Terminal preview | `AbilitySmall_Wiretap.usm` | 160×96 的窃听预览，11 帧，无声，连续循环 |
| Story video + audio | `Event_TV02.usm` | 1280×720 的剧情电视片段，466 帧，带音轨，正常播完 |

在游戏关闭时装新版校准组件。若之前已安装，先执行 Restore，再执行 Install。使用带 libx264 和 USM 支持的 FFmpeg 和 FFprobe，从本机文件生成样板缓存。脚本检查输出帧数、分辨率、音轨和时长，原始文件留在 Steam 安装目录中。

~~~powershell
.\calibration\prepare-video-prototype.ps1 -GamePath $pc
~~~

将 Steam 启动选项设为 `-force-d3d12 -republique-video-prototype`。在主菜单按 **F11** 打开测试面板，按顺序播放两支。等小预览循环，确认剧情片段有画面、有声且正常播完。再按 F11 停止并关闭。诊断行带有 `[RepubliqueVideoPrototype]` 前缀，记录 DX12、准备完成、首帧、循环／结束和播放错误。结束测试后删除这两个启动参数。

如果面板有画面和声音，下一轮再接终端材质和剧情回调。如果 DX12 界面无画面或无声，可从日志判断是资源准备、帧输出还是音轨配置环节的问题。

### 剧情电视字幕

七支 `Event_TV` 的简中字幕单独保存在 [subtitles](subtitles) 中。普通版原有全屏剧情播放器在播放这些片段时按视频帧显示字幕，并读取游戏的字幕开关。F11 的 `Event_TV02` 视频样板也会显示同一份字幕，方便对照视频时间。字幕未烧录进画面。

使用本机原版 ADX 音轨，经 Whisper large-v3 和语音活动检测制作。TV04 的数字与单位另外对照了 [2012 年对采访原话的报道](https://www.computerworld.com/article/1430137/harvard-stores-70-billion-books-using-dna.html)。

### Topaz 本地素材

`topaz-video.py export` 从普通版 Steam 目录读出 33 支 USM。视频保存为 FFV1 无损 MKV，含音频的片段将原音轨解码为 PCM。保留原始尺寸、帧数和帧率。七支直接解封装会报错的长预览使用其已验证的 MPEG 视频流。原始 Steam 文件留在游戏里。

~~~powershell
$topaz = 'E:\Studio\Republique-Topaz'
python .\calibration\topaz-video.py export $pc $topaz
~~~

用 Topaz 打开 `To Topaz` 中的素材，处理结果同名保存到 `From Topaz`。可导入 MKV、MOV 或 MP4。请保留帧数、帧率和画面比例。导入脚本会重新接回原片音轨，并生成游戏播放器用的 H.264/AAC 缓存。

~~~powershell
python .\calibration\topaz-video.py import $pc $topaz
~~~

缓存位于游戏根目录的 `Republique-ZH-backup-20421263/VideoPrototype/Enhanced`。F11 面板会优先使用这两支样板对应的高清缓存。其余片段的缓存可先生成，待接入游戏内终端和剧情入口后使用。
