# République 简体中文补丁

适用于 Windows Steam 普通版（App 317100，Build 20421263）。本非官方项目提供补丁源码、校对规则和部分修订译文。安装时读取玩家本机的游戏文件，不附带游戏 DLL、字体、整包译文或存档。

补丁代码采用 [MIT 许可证](LICENSE)。游戏文本和译文不在授权范围内，详见[许可与版权](#许可与版权)。

- **只有普通版**也能启用内置简中、中文字体和自适应对白字幕。
- **同时安装了 VR 版**（App 915200，Build 20275522）还可导入 VR 简中，并应用键鼠提示、谜题、人名、五章对白及调查点校对。只读取 VR 版，不修改 VR 安装。

## 安装

1. 下载 [源码 ZIP](https://github.com/TiercelX/Republique-Steam-ZH/archive/refs/heads/main.zip) 并解压。退出普通版游戏。
2. 安装 [PowerShell 7](https://github.com/PowerShell/PowerShell/releases) 和 [.NET 10 SDK](https://dotnet.microsoft.com/download/dotnet/10.0)。首次生成需要联网从 NuGet 获取 Mono.Cecil。
3. 在含有 patch.ps1 的目录打开 PowerShell 7。通过 Steam 的“浏览本地文件”找到游戏根目录，按实际路径修改下方变量。

~~~powershell
$pc = 'D:\SteamLibrary\steamapps\common\Republique'
.\patch.ps1 -Action Install -GamePath $pc
~~~

若 Windows 提示脚本来自网络，请先阅读脚本，确认后运行 `Unblock-File -LiteralPath .\patch.ps1` 再重试。

在 Steam 中保持游戏语言为英语。进入游戏后，在音频设置中打开“字幕”（普通版内置翻译可能显示为“副标题”）。

### 可选：导入 VR 版简中和校对

先完成上面的安装。另需 Python 3（测试使用 3.14）及普通版所在磁盘至少 13 GB 可用空间。安装时会生成备份和两个临时资源包，处理期间请勿启动游戏或验证 Steam 文件。

~~~powershell
$vr = 'D:\SteamLibrary\steamapps\common\RepubliqueVR'
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\patch.ps1 -Action ImportVR -GamePath $pc -VRPath $vr -Python .\.venv\Scripts\python.exe
~~~

脚本按条目标识和英文原文匹配，检查格式标记，导入 131 个资源中的 8,506 处对白和 827 处其他文本。保留普通版的配音、时间轴和谜题逻辑。校对包括将人名 Hope 统一为“霍普”、修正键鼠提示及部分线索，并润色部分对白。第一轮对照英文修订了 488 条对白、61 条界面文本和 15 条人物资料，另有 1,171 条仅统一了省略号。第二轮在第一轮的基础上修改了 82 份资源中的 2,557 条对白，包括五章剧情、场景提示、警卫通话、物品解说和录音。两轮有部分条目重合，尚未逐句校对全游戏。

已安装旧版的玩家请保留原始备份，重新运行 ImportVR 更新译文。第二轮的校对表位于 [dialogue-review.json](source/dialogue-review.json)，按资源名分组，每行依次为语音标识、字幕序号、原字幕 ID 和修订译文。生成脚本会逐条回读校对表中的译文。

## 切换与还原

以下命令可单独使用。请先退出游戏，在同一 PowerShell 窗口中运行，或重新设置上面的 $pc 变量。

~~~powershell
# 保留简中，切回原字号。重新运行 Install 可恢复自适应字幕。
.\patch.ps1 -Action Standard -GamePath $pc

# 若导入过 VR 译文，恢复普通版原始文本
.\patch.ps1 -Action RestoreText -GamePath $pc

# 恢复原始 DLL 和语言选择行为
.\patch.ps1 -Action Restore -GamePath $pc
~~~

原始文件保存在普通版根目录下的 Republique-ZH-backup-20421263。还原前请保留此目录。脚本校验输入、备份和生成文件的 SHA-256，遇到未知版本或其他修改会停止。Steam 更新或验证文件完整性可能覆盖补丁。若备份缺失，可通过 Steam 验证文件完整性恢复原版，这也可能覆盖其他模组。

## 字幕与测试范围

以 2560 × 1440 为基准，按画面高度调整原生字号、行距和字幕框，并补偿游戏界面缩放。字幕在安全区顶部居中，留白约 1%。

| 画面高度 | 等效字号 | 额外行距 |
| --- | ---: | ---: |
| 1080p | 24 | 3.75 |
| 1440p | 32 | 5 |
| 2160p | 48 | 7.5 |

字号为换算目标，实际渲染有取整差异。多分辨率计算经过离线验证，尚未在所有分辨率和章节逐一实测。

## 逐章校对进度

第一章《序幕》已对照英文复核 1,987 条带第一章标记的对白、录音和物品解说，另保留 1 条测试数据。相较第二轮校对版，修订 22 份资源中的 1,060 条字幕，见 `source/chapter-1.json`。已离线回读核对字幕内容、时间码和格式标记，未实机逐场验收。跨章共用的对白另计。

第二章已对照英文复核 1,486 条字幕，修订 850 条，详见 source/chapter-2.json。第一、二章另修订 213 个扫描物品、收藏列表、邮件和报纸字段，详见 source/poi-1-2.json。已与第一章版本逐项比对，画面显示效果待实机验收。

第三至五章按章节保存为 source/chapter-3.json 至 source/chapter-5.json。下表也计入了独立存放的相关录音和现场对白，每条只计一次。

| 章节 | 对照复核 | 实际修订 | 复核内容举例 |
| --- | ---: | ---: | --- |
| 第三章 | 2,332 | 910 | 《晨钟》调查、库珀的收藏品解说、萨格录音 |
| 第四章 | 1,971 | 762 | 培养皿、多普与猛犸的现场对白、语音拼句 |
| 第五章 | 2,654 | 959 | 两条剧情路线、警卫喊话、Haystack 通话录音 |

后三章另有 174 个调查点、收藏标题和文档字段修订，见 source/poi-3-5.json。已回读生成包并与第二章版逐项比对。

五章合校版在上述分章版基础上修订 609 条字幕、197 条界面文本和 1 个调查点标题，分别见
`source/cross-dialogue.json`、`source/cross-ui.json` 和 `source/cross-poi.json`。
本轮复核了霍普和警卫的共用对白，统一了重复录音、人物称谓、识别码及测序提示。合校字幕和界面文本优先于前几轮的同键译文。
已离线核对资源差异，实机字幕的断句和显示时长待验收。

语境复核版再修订 55 条对白和广播、261 个摄像头名称、14 个地图标签、6 个能力名称，以及 8 个物品和报纸字段。
另补齐 98 个开发者评论详情标题，沿用同一条目的中文列表名并保留换行。摄像头按 GUID 对照英文标签，保留楼层、方位和编号。
离线比对确认上述 442 处改动仅涉及显示文本。尚未在游戏中逐场核对配音和排版。

## 许可与版权

本项目的原创补丁代码及配套技术文档采用 [MIT 许可证](LICENSE)，包括安装脚本、资源处理程序、字幕和界面适配代码。分发这些代码或其实质性部分时，请保留版权声明和许可声明。

**游戏内容和译文不适用上述 MIT 许可证。**《République》及其 VR 版的原文、译文、美术、字体、音频、商标等权利归各自权利人所有。本项目未获官方背书。

校订文本包括 `source/*.json` 中的对白、界面、调查点和摄像头名称，以及 Python 脚本内嵌的游戏文本和译文。项目未授予这些文本的再分发许可。玩家可按上文步骤在本机应用补丁。如需另行发布译文或打补丁后的游戏文件，请先确认已取得相应授权。

安装或构建时获取的第三方依赖各自适用其上游许可，详情见 [Mono.Cecil 0.11.6](https://www.nuget.org/packages/Mono.Cecil/0.11.6)、[UnityPy 1.25.4](https://pypi.org/project/UnityPy/1.25.4/) 和 [lz4 4.4.5](https://pypi.org/project/lz4/4.4.5/)。
