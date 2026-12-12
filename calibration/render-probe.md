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
