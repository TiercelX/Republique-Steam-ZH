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

`fsr-device-check.cpp` 在本机 AMD 显卡上创建独立的 D3D12 设备和 FSR 上下文，报告 SDK 枚举及实际选中的超分提供程序。此检查不会启动游戏，也不向 GPU 提交超分帧。

使用 [AMD FSR SDK 2.4.0](https://github.com/GPUOpen-LibrariesAndSDKs/FidelityFX-SDK/releases/tag/v2.4.0) 和 Visual Studio 的 x64 Native Tools 命令环境。把两个 AMD 原版签名 DLL 放在测试程序旁边。构建和运行示例在仓库外的测试目录执行。

~~~powershell
$sdk = 'D:\FidelityFX-SDK-2.4.0\Kits\FidelityFX'
$src = 'D:\Republique-Steam-ZH\calibration\fsr-device-check.cpp'
cl.exe /nologo /EHsc /std:c++17 "/I$sdk" "$src" d3d12.lib dxgi.lib
Copy-Item "$sdk/signedbin/amd_fidelityfx_loader_dx12.dll","$sdk/signedbin/amd_fidelityfx_upscaler_dx12.dll" -Destination .
.\fsr-device-check.exe
~~~

RX 6800 上已用上述方法创建上下文。SDK 枚举出 4.1.2、3.1.6 和 2.3.4，实际选中 4.1.2。游戏内同帧输入仍待实测。
