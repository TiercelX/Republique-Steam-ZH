import argparse
from collections import Counter
import json
from pathlib import Path
import re
import runpy
import struct
import xml.etree.ElementTree as ET

from bundle import Bundle

port = runpy.run_path(str(Path(__file__).with_name("transplant-vr-text.py")))
align_assets = port["align_assets"]
keyed_rows = port["keyed_rows"]
keyed_attributes = port["keyed_attributes"]
tree_leaves = port["tree_leaves"]
patch_bundle = port["patch_bundle"]
RESOURCE = port["RESOURCE"]
MARKUP = port["MARKUP"]
normalized = port["normalized"]
HOPE = re.compile(r"\bHope\b")

# Loc IDs from the PC build. Keep input placeholders identical.
UI = {
    "UIMainMenuPCControlsLocalization94194544": "选择扒窃",
    "UIMainMenuPCControlsLocalization12708236": "选择胡椒喷雾",
    "UIMainMenuPCControlsLocalization6241239": "放置地雷",
    "UIMainMenuPCControlsLocalization9143890": "指挥霍普 / 交互",
    "UIMainMenuPCControlsLocalization6373311": "切换武器\\n地图：下一层",
    "UIMainMenuPCControlsLocalization48156400": "地图：上一层",
    "UIMainMenuPCControlsLocalization32583538": "奔跑\\n（配合鼠标左键）",
    "UIMainMenuPCControlsLocalization20331386": "转动摄像头\\n地图：平移视图",
    "UICharacterIcon32452718": "扒窃",
    "UINetworkWeaponsButton65316396": "扒窃",
    "TutorialPopup78490160": "[UseWeapon]选择扒窃后，出现提示时按键",
    "TutorialPopup23188796": "[MoveX]摄像头自动切换时继续按住方向键，让霍普沿原方向移动",
    "TutorialPopup4365683": "[Dpad][UseWeapon]用方向键选择武器，出现提示时按使用键攻击",
    "FallbackTutorialText24529674": "用{0}来{1}",
    "UIPrinterPuzzleLocalization88841984": "重来",
    "UIPrinterPuzzleLocalization53797276": "解谜",
    "PrinterPuzzleSelectBlueprint40779168": "空",
    "JournalismPuzzle92770304": "第 4 卷第 59 期",
    "TriviaPuzzleManager46055896": "正在找回 PIN 码",
    "TriviaPuzzleManager81967400": "PIN 码找回",
    "TriviaPuzzleManager80363656": "已找回 PIN 码",
    "TriviaPuzzleManager44409208": "PIN 码找回系统",
    "TriviaPuzzleManager547814": "忘记 PIN 码？",
}

# Station/operator names retain the original spelling next to the Chinese.
TRIVIA = {
    ("question0", "question"): "你曾在哪座欧洲城市住过？",
    ("question2", "question"): "你上一次订的是哪家铁路公司的车票？",
    ("question2", "answers", "answer0"): "西伯利亚特快（Siberian Express）",
    ("question2", "answers", "answer1"): "东方城际（Intercapital Orient）",
    ("question2", "answers", "answer2"): "芝加哥隐匿者（Chicago Stealth）",
    ("question2", "answers", "answer3"): "太平洋特快（Pacific Limited）",
}

EVIDENCE_LABELS = {
    "Bank Notice": "银行通知", "COMIC": "漫画", "Comic": "漫画",
    "Kitchen Knife": "菜刀", "Knife": "刀", "Liquor Poster": "酒类广告海报",
    "Magazine": "杂志", "Manifesto": "宣言", "Mask": "口罩",
    "Newspaper": "报纸", "PHONE": "手机", "POSTER": "海报", "Phone": "手机",
    "Photo": "照片", "Photograph": "照片", "Pills": "药片",
    "TASER": "电击枪", "Taser": "电击枪", "Video Game": "电子游戏",
}

EVIDENCE_FIXES = {
    (case, *key): translation
    for case, rows in json.loads(
        Path(__file__).with_name("chapter-3-news-review.json").read_text(encoding="utf-8")
    ).items()
    for *key, translation in rows
}

COMMENTARY_TITLES = {
    "DEV_POI_EP2_DEV_2_Hope_States_Obj": "图书馆大厅 - “霍普的情境对白”",
    "DEV_POI_EP2_DEV_3_Hope_&_Weep": "图书馆一楼 - “霍普与阿泪”",
    "DEV_POI_EP3_DEV_Big_Hope_and_the_FOVs": "检查点 - “放大的霍普与摄像头视野”",
}

DIALOGUE = {
    ("cmn_Cooper_CH1_Call", ("VO_Cooper_CH1_Tut_Confiscate04", 0, "0")):
        r"你得让霍普\n去扒窃那名没收东西的幽灵秘警……",
}


# Spoken phrasing checked against the English cue and its surrounding lines.
# A cue's timing and speaker metadata are retained.
DIALOGUE.update({
    ("cmn_Hope_CH1_Cin", ("VO_CIN_Hope_HopeCell090", 0, "0")): "是啊……那又怎么样？",
    ("cmn_Hope_CH1_Cin", ("VO_CIN_Hope_HopeCell091", 0, "0")): "你在那头根本帮不了我……",
    ("cmn_Hope_CH1_Cin", ("VO_CIN_Hope_HopeCell107", 0, "0")): "我不知道你是谁，也不知道你是怎么做到的……",
    ("cmn_Hope_CH1_Cin", ("VO_CIN_Hope_HopeCell108", 0, "0")): "可你居然能接进这里的系统。",
    ("cmn_Hope_CH1_Cin", ("VO_CIN_Hope_HopeCell109", 0, "0")): "你能帮我逃出去吗？",
    ("cmn_Hope_CH1_Cin", ("VO_CIN_Hope_HopeRoom023", 0, "0")): "可你跟他们是一伙的。",
    ("cmn_Hope_CH1_Mayday", ("VO_Hope_Mayday_CH1_Call0101", 1, "1")): "今晚能找到你，真是太好了。",
    ("cmn_Hope_CH1_Mayday", ("VO_Hope_Mayday_CH1_Call0102", 0, "0")): "我一个人办不到，你得帮我。",
    ("cmn_Hope_CH1_Mayday", ("VO_Hope_Mayday_CH1_Call0103", 0, "0")): "我们得继续走，",
    ("cmn_Hope_CH1_Mayday", ("VO_Hope_Mayday_CH1_Call0103", 1, "1")): "先离开禁闭区，再想下一步。",
    ("cmn_Hope_CH1_Mayday", ("VO_Hope_Mayday_CH1_Call0105", 0, "0")): "不管你是谁，谢谢你。",
    ("cmn_Hope_CH1_Mayday", ("VO_Hope_Mayday_CH1_Call0201", 0, "0")): "图书馆员说过，做什么事都得有个计划。",
    ("cmn_Hope_CH1_Mayday", ("VO_Hope_Mayday_CH1_Call0202", 0, "0")): "眼下，我们先去找他。",
    ("cmn_Hope_CH1_Mayday", ("VO_Hope_Mayday_CH1_Call0203", 0, "0")): "希望他能想出办法，带我们离开这里。",
    ("cmn_Hope_CH1_Mayday", ("VO_Hope_Mayday_CH1_Call0302", 1, "1")): "有一次，走廊那头的几个姑娘",
    ("cmn_Hope_CH1_Mayday", ("VO_Hope_Mayday_CH1_Call0302", 2, "2")): "想偷偷溜进男生宿舍那边。",
    ("cmn_Hope_CH1_Mayday", ("VO_Hope_Mayday_CH1_Call0305", 0, "0")): "从那以后，我就再没听到过那几个姑娘的消息。",
    ("cmn_Cooper_CH1_Call", ("VO_Cooper_CH1_Brig02_01", 0, "0")): "进了欧姆尼之眼，就能手动切换摄像头。",
    ("cmn_Cooper_CH1_Call", ("VO_Cooper_CH1_BrigPC_12", 0, "0")): "打开欧姆尼之眼，就能在各个摄像头之间切换。",
    ("cmn_Cooper_CH1_Call", ("VO_Cooper_CH1_Tut_Scouting03", 0, "0")): "先看看前面的情况，能省下不少麻烦。",
    ("cmn_CH3_CIN_PrizrakArrest", ("VO_CH3_PrizrakArrest_Mattie_01", 0, "0")): "楼下那群喊着要动私刑的人还没散呢。",
    ("cmn_CH3_CIN_PrizrakArrest", ("VO_CH3_PrizrakArrest_Derringer_05", 1, "1")): "那是在求人饶你。",
    ("cmn_CH4_CIN_Graveyard", ("VO_CH4_GraveyardCIN_Zager06", 0, "0")): "刚才的事，对不住。",
    ("cmn_CH4_CIN_Graveyard", ("VO_CH4_GraveyardCIN_Zager08", 0, "0")): "戏得做得像真的。",
    ("cmn_CH4_CIN_Graveyard", ("VO_CH4_GraveyardCIN_Mireille10", 0, "0")): "反正你给我添麻烦，我早就习惯了。",
    ("cmn_CH5_CIN_HopeTour", ("VO_CH5_HopeTourCIN_Zager01", 3, "2")): "还死过一回。",
    ("cmn_CH5_CIN_HopeTour", ("VO_CH5_HopeTourCIN_Zager01", 4, "3")): "从今天早上起，我也是来解放你们的人。",
})


# Reviewed Chinese by stable localization ID. Cue order varies between assets.
UI.update({
    'ControllerReq37586396': '请连接控制器或手柄以继续游戏。',
    'CostumeDatabase91575728': '速通',
    'DummyHack33618312': '和霍普一起看',
    'EpisodeSpecificLocalizedStrings36729720': '让霍普决定',
    'GamepadIconSpawner70089632': '让霍普决定',
    'HubspaceControls76456312': '欧姆尼之眼／按住回正视角',
    'NGUILocalizer9376432': 'R1 - 打开欧姆尼之眼\\nR2 - [按住]奔跑',
    'QualityCategory30945626': '粒子效果',
    'QualityCategory35516144': '画质优先',
    'QualityCategory56078844': '后期处理',
    'QualityCategory56969376': '性能优先',
    'QualityCategory8769167': '帧率上限',
    'QualityCategory92712008': '模型细节',
    'RewiredWrapper26150706': '按下鼠标按键或沿某一方向移动鼠标，即可绑定到 {0}。',
    'RewiredWrapper33189038': '{0} 已分配给 {1}。要将此手柄改分配给 {2} 吗？',
    'RewiredWrapper37011364': '按下按钮或移动控制轴，将其绑定到 {0}。',
    'RewiredWrapper49564724': '按键即可绑定到 {0}。可配合修饰键使用。要单独绑定修饰键，请按住该键 1 秒。',
    'RewiredWrapper53591472': '按键冲突',
    'RewiredWrapper79766656': '{0} 已被占用，无法替换。',
    'RewiredWrapper99909936': '请先让所有摇杆和控制轴回到中位或归零，再按任意键，或等待倒计时结束。',
    'TutorialPopup14017643': '[ToggleCrouch]按下蹲伏',
    'TutorialPopup59553428': '[Menu]查看物品栏、游戏数据和地图，或定位霍普',
    'TutorialPopup62198096': '[OMNI]打开欧姆尼之眼，查看霍普周围的情况',
    'TutorialPopup90097104': '[Run]按住奔跑。跑动可能惊动其他警卫',
    'TutorialStepRotate72600896': '用 W、A、S、D 键在三维空间中旋转部件',
    'TutorialStepTurn31173566': '按 A 或 D 键旋转部件',
    'TutorialStepTurntable61333172': '拨动右摇杆转动转盘',
    'TutorialStepTurntable70487864': '滑动即可转动转盘',
    'TutorialStepTurntable89508072': '按 A 或 D 键转动转盘',
    'UIIntroScreens35554008': '“以前我生气，是因为我以为\\n政府根本没在听我说话。”',
    'UIIntroScreens83815840': '建议佩戴高品质耳机，获得更好的游戏体验。',
    'UIIntroScreens95724784': '\\n“现在我生气，是因为我知道他们一直在听。”\\n\\n——丹尼尔·萨格',
    'UIMainMenu38950580': '检测到本地数据',
    'UIMainMenu42373244': '暂时无法使用游戏存档。要先离线游玩吗？',
    'UIMainMenu60636060': '选择存档',
    'UIMainMenu69162032': '您尚未登录，游戏进度可能无法保存。要改为离线游玩吗？',
    'UIMainMenu74426832': '无法将本地临时数据转为存档。请检查网络连接后重试。',
    'UIMainMenu77310160': '要将临时保存在本机的数据转为正式存档吗？如果选择“否”，这些数据将被删除。',
    'UIMainMenu93000768': '无法打开存档。请检查网络连接，稍后重试，或选择其他存档。',
    'UIMainMenuDeleteConfirmationWindow8540607': '即将删除此存档及其所有相关数据。\\n\\n此操作无法撤销。确定删除吗？',
    'UIMainMenuDifficultySelectWindow16112806': '普通模式',
    'UIMainMenuDifficultySelectWindow35693780': '标准难度。适合既想体验剧情，又喜欢挑战潜行关卡的玩家。',
    'UIMainMenuDifficultySelectWindow37888164': '难度较低。适合想轻松探索环境、体验剧情的玩家。',
    'UIMainMenuDifficultySelectWindow42399436': '选择游戏难度',
    'UIMainMenuDifficultySelectWindow8398331': '剧情模式',
    'UIMainMenuEpisode4BacktrackingWarning70711128': '进入第 5 章后，你将离开地表，无法再返回地表的各个区域。\\n\\n请谨慎决定。',
    'UIMainMenuEpisode4BacktrackingWarning80172136': '进入第 4 章后，霍普可能再也无法回到蜕变城，也无法重返之前的区域。\\n\\n请谨慎决定。',
    'UIMainMenuGooglePlayGamesMenu58573444': '成就',
    'UIMainMenuOptionPC16118778': '操作设置',
    'UIMainMenuOptions26923194': '恢复默认画质',
    'UIMainMenuOptions31776038': '画质',
    'UIMainMenuOptions6769574': '手柄按键说明',
    'UIMainMenuOptions84650304': '当前画质高于设备推荐设置，可能影响游戏性能。仍要使用这些设置吗？',
    'UIMainMenuOptions96726480': '*游戏语言跟随设备的语言设置',
    'UIMainMenuPS4SaveData23231164': '读取存档',
    'UIMainMenuPS4SaveData91178504': '删除存档',
    'UIMainMenuSaveDataList33963756': '正在优化存档格式，请稍候。',
    'UIMainMenuSaveDataList47032444': '确定要删除此存档及其所有相关数据吗？此操作无法撤销。',
    'UIPCPauseMenu13296296': '上次到达检查点后尚未保存的进度将会丢失。',
    'UIPCPauseMenu34638776': '查看按键说明',
    'UISpeedRunResults30828228': '速通成绩',
})

REVIEWED_CUES = {
    'cmn_Broker_CH4_Call': {
        ('VO_CH3_EndCIN_Cooper_02', 0, '0'): '这里肯定有控制水流的装置。去花园找找，我看八成就在那儿。',
    },
    'cmn_Broker_CH4_Forest': {
        ('VO_CH3_EndCIN_Cooper_02', 0, '0'): '你的欧姆尼系统也快修好了。',
    },
    'cmn_Broker_CH4_Garden': {
        ('VO_CH3_EndCIN_Cooper_02', 0, '0'): '有人把实验室的识别码记下来了。走旁边那扇门应该能回到墓地，再从那儿去迷宫。',
    },
    'cmn_Broker_CH4_General': {
        ('VO_CH3_EndCIN_Cooper_02', 0, '0'): '猛犸耳朵灵得很，脚步放轻点。',
    },
    'cmn_Broker_CH4_Greenhouse': {
        ('VO_CH3_EndCIN_Cooper_02', 0, '0'): '猛犸听得很清楚。别出声，得从他手里把断线钳偷回来。',
    },
    'cmn_Broker_CH4_Maze': {
        ('VO_CH3_EndCIN_Cooper_02', 0, '0'): '最后一个了！快带那姑娘去隧道，让她逃出去。',
    },
    'cmn_CH1_ATRIUM_POI': {
        ('VO_POI_CH2_Librarian_Atrium2ndFlr', 1, '0'): '图书馆员，已经很久\\n没人敢这样跟我说话了。',
    },
    'cmn_CH1_COOPER_POI': {
        ('VO_COOPER_CH1POI_PassportLibrarian', 0, '0'): '看来图书馆员已经被盯上了……',
        ('VO_COOPER_CH1POI_HeadmasterFlag', 4, '4'): '时间一久，什么都看得清了……\\n真有意思，对吧？',
        ('VO_COOPER_CH1POI_EmailCameraMaintenance', 0, '0'): '这间神秘的屋子连监控画面都没有，\\n到底是干什么的？',
        ('VO_COOPER_CH1POI_EmailEyeDoctorFC', 0, '0'): '这间屋子没连上监控，到底是干什么的？',
        ('VO_COOPER_CH1POI_PostItNote', 0, '0'): '看来我有位同事把识别码随手一放，谁都能看见。',
    },
    'cmn_CH2_3DPrinterComment': {
        ('VO_Hope_Wild_3DPrinterComment03', 1, '1'): '不知道那张蓝图是不是用在这儿的。',
    },
    'cmn_CH2_AfterDerringerFT': {
        ('VO_Hope_Wild_AfterDerringerFT01', 0, '0'): '我一直都不喜欢德令加。',
        ('VO_Hope_Wild_AfterDerringerFT01', 1, '1'): '可我怎么也没想到，他会杀了图书馆员。',
        ('VO_Hope_Wild_AfterDerringerFT02', 0, '0'): '不知道死是什么感觉。',
        ('VO_Hope_Wild_AfterDerringerFT02', 1, '1'): '也许就跟接受矫正差不多。',
        ('VO_Hope_Wild_AfterDerringerFT03', 0, '0'): '他们就把奥克塔沃先生扔在那儿。',
        ('VO_Hope_Wild_AfterDerringerFT03', 1, '1'): '好像他从来就无足轻重。',
        ('VO_Hope_Wild_AfterDerringerFT04', 1, '1'): '我现在看出来了，他的悲痛都是装的。',
    },
    'cmn_CH2_AfterOpeningCIN': {
        ('VO_CH2_AfterOpeningCIN_Hope01', 0, '0'): '谢谢你带我逃出来。',
        ('VO_CH2_AfterOpeningCIN_Hope01', 2, '2'): '还好我们没留下来等着瞧。',
        ('VO_CH2_AfterOpeningCIN_Hope01', 3, '3'): '穿过这几扇门就是图书馆了。',
        ('VO_CH2_AfterOpeningCIN_Hope01', 4, '4'): '图书馆员会帮我们的。',
        ('VO_CH2_AfterOpeningCIN_Hope01', 5, '5'): '他知道怎么出去。',
    },
    'cmn_CH2_BlueprintComment': {
        ('VO_Hope_Wild_BlueprintComment01', 0, '0'): '奥克塔沃先生为了找一条出路，连命都丢了。',
        ('VO_Hope_Wild_BlueprintComment01', 1, '1'): '一条能让我们这些未矫正者逃出去的路。',
    },
    'cmn_CH2_Elevator': {
        ('VO_CIN_CH2_Elevator_Hope_00b', 0, '0'): '一定能从这儿出去。',
        ('VO_CIN_CH2_Elevator_Hope_03', 2, '2'): '怎么停了？',
        ('VO_CIN_CH2_Elevator_Hope_04', 1, '1'): '你能想想办法吗？',
        ('VO_CIN_CH2_Elevator_Hope_00c', 0, '0'): '还等什么？快走！',
    },
    'cmn_CH2_EndingAtrium': {
        ('VO_Hope_Wild_EndingAtrium04', 1, '1'): '要是奥克塔沃先生也在就好了。',
    },
    'cmn_CH2_FindLibrarian': {
        ('VO_CH2_EnterLibrarian_Hope_01', 1, '1'): '上了这段楼梯就能见到他了。',
    },
    'cmn_CH2_LIBRARY_POI': {
        ('VO_POI_CH2_OverseerAdmiral_MeetinginDC', 37, '37'): '恐怕您说得对。中将，这就得请您帮忙了。',
        ('VO_POI_CH2_Mattie_TapeRecorder', 1, '1'): '哟，这不是我最喜欢的\\n那位《晨钟》记者吗？',
    },
    'cmn_CH2_LeavingOverseerOffice': {
        ('VO_CH2_LeavingOverseerOffice_Hope01', 0, '0'): '进图书馆员办公室要用的东西都齐了吗？',
    },
    'cmn_CH2_LibrarianDoor': {
        ('VO_Hope_Wild_LibrarianDoor01', 0, '0'): '这是图书馆员办公室的门。',
    },
    'cmn_CH2_MusicComment': {
        ('VO_Hope_Wild_MusicComment04', 0, '0'): '音乐是从哪儿传来的？',
    },
    'cmn_CH2_OpeningFT': {
        ('VO_CH2_OpeningCIN_Hope_03', 1, '0'): '我这边出了点麻烦。',
        ('VO_CH2_OpeningCIN_Hope_07', 0, '0'): '怎么才能离开这个房间？',
        ('VO_CH2_OpeningCINLoop_Hope_01', 0, '0'): '我们怎么出去？',
        ('VO_CH2_OpeningCINLoop_Hope_03', 0, '0'): '一定有办法把门打开。',
        ('VO_CH2_OpeningCINLoop_Hope_04', 0, '0'): '上哪儿找这扇门的识别码呢？',
        ('VO_CH2_OpeningCINLoop_Hope_05', 0, '0'): '说不定摄像头拍到了什么线索。',
    },
    'cmn_CH2_PUZ_3DPrinter': {
        ('VO_CH2_3DPrintPuzzleHint_Hope02', 0, '0'): '看来得先把机器的温度调对。',
        ('VO_CH2_3DPrintPuzzleHint_Hope05', 0, '0'): '好，温度对了！',
        ('VO_CH2_3DPrintPuzzleHint_Hope05', 1, '1'): '接下来得选对材料。',
        ('VO_CH2_3DPrintPuzzleHint_Hope06', 0, '0'): '太好了，材料选对了。',
        ('VO_CH2_3DPrintPuzzleHint_Hope06', 1, '1'): '接下来把温度调好。',
        ('VO_CH2_3DPrintPuzzleHint_Hope09', 0, '0'): '好，接下来应该要\\n设置蓝图了。',
        ('VO_CH2_3DPrintPuzzleHint_Hope10', 0, '0'): '我看得先设置蓝图。',
        ('VO_CH2_3DPrintPuzzleHint_Hope11', 0, '0'): '现在该设置蓝图了。',
        ('VO_CH2_3DPrintPuzzleHint_Hope12', 0, '0'): '好，把蓝图放进去吧。',
        ('VO_CH2_3DPrintPuzzleHint_Hope16', 0, '0'): '好了，可以通电了。',
        ('VO_CH2_3DPrintPuzzleHint_Hope19', 0, '1'): '有办法让它重新启动吗？',
        ('VO_CH2_3DPrintPuzzleHint_Hope21', 1, '1'): '这把钥匙跟校长在\\n办公室用的那把一模一样。',
        ('VO_CH2_3DPrintPuzzleHint_Hope21', 2, '2'): '我们现在就过去吧。',
        ('VO_CH2_3DPrintPuzzleHint_Hope22', 0, '0'): '但愿这把钥匙能用。',
        ('VO_CH2_3DPrintPuzzleHint_Hope23', 0, '0'): '啊！是不是得把摄氏度换算成华氏度？',
    },
    'cmn_CH2_PUZ_Quiz': {
        ('VO_Hope_Wild_FailQuizPuzzle01', 0, '0'): '也许去博物馆就能找到答案。',
        ('VO_Hope_Wild_FailQuizPuzzle02', 0, '0'): '去博物馆听听校长的生平介绍吧。',
        ('VO_Hope_Wild_FailQuizPuzzle04', 0, '0'): '我们能再答一次题吗？',
    },
    'cmn_CH2_PianoComment': {
        ('VO_Hope_Wild_PianoComment01', 0, '0'): '我会弹，可我得有谱子。',
        ('VO_Hope_Wild_PianoComment03', 0, '0'): '弹琴只会引人注意。',
        ('VO_Hope_Wild_PianoComment04', 0, '0'): '要是能找到乐谱，倒是可以试试。',
    },
    'cmn_CH3_CIN_MattieOffice': {
        ('VO_CIN_CH3_MattieOffice_Hope_01', 2, '2'): '门卡。',
        ('VO_CIN_CH3_MattieOffice_Mattie_19', 0, '0'): '女人嘛，总得学会装出一副歉疚的样子。',
    },
    'cmn_CH3_CIN_OpeningFT': {
        ('VO_CH3_OpeningFT_Hope_07', 1, '1'): '咱们想办法上去吧。',
    },
    'cmn_CH3_CIN_TerminusFT': {
        ('VO_CH3_TerminusFT_Hope_05', 0, '0'): '校长一直想保护我们，\\n怕的就是这东西吧。',
    },
    'cmn_CH3_Hope_Mayday': {
        ('VO_Hope_Mayday_CH3_Call0101', 1, '0'): '米雷耶刷了门卡，\\n坐电梯去了地表。',
        ('VO_Hope_Mayday_CH3_Call0102', 0, '0'): '找找附近的办公室，\\n看有没有一样的门卡。',
        ('VO_Hope_Mayday_CH3_Call0201', 1, '0'): '你说我们该怎么办？',
        ('VO_Hope_Mayday_CH3_Call0202', 0, '0'): '我记得人体扫描仪旁边有个通风口。',
        ('VO_Hope_Mayday_CH3_Call0203', 0, '0'): '不知道通风口那头有什么，',
        ('VO_Hope_Mayday_CH3_Call0203', 1, '1'): '但想找到门卡，走这儿也许最有希望。',
        ('VO_Hope_Mayday_CH3_Call0301', 1, '0'): '玛蒂让我们找\\n“大西洋”或“太平洋”服务器。',
        ('VO_Hope_Mayday_CH3_Call0302', 0, '0'): '先去哪边？听你的。',
        ('VO_Hope_Mayday_CH3_Call0402', 0, '0'): '这里干吗要弄得这么冷？',
        ('VO_Hope_Mayday_CH3_Call0403', 1, '0'): '这儿的幽灵秘警比平时多。',
        ('VO_Hope_Mayday_CH3_Call0404', 0, '0'): '他们在守着什么呢？',
        ('VO_Hope_Mayday_CH3_Call0405', 1, '0'): '继续走吧，\\n我看咱们走对了。',
        ('VO_Hope_Mayday_CH3_Call0501', 0, '0'): '玛蒂让我们找的两台服务器，\\n这肯定是其中一台。',
    },
    'cmn_CH3_Hope_Wild': {
        ('VO_EP3_Hope_Wild01', 0, '0'): '出口在反方向。',
        ('VO_EP3_Hope_Wild02', 0, '0'): '米雷耶刷了张蓝色门卡，\\n进了那部服务电梯。',
        ('VO_EP3_Hope_Wild02', 1, '1'): '今晚要想去地表……',
        ('VO_EP3_Hope_Wild02', 2, '2'): '我就得找到一张跟她一样的门卡。',
        ('VO_EP3_Hope_Wild03', 0, '0'): '《晨钟》报。',
        ('VO_EP3_Hope_Wild03', 1, '1'): '阿泪说，校长那些谎话\\n就是在这儿印出来的。',
        ('VO_EP3_Hope_Wild03', 2, '2'): '你说，这附近能找到门卡吗？',
        ('VO_EP3_Hope_Wild04', 2, '2'): '这儿好臭。',
        ('VO_EP3_Hope_Wild04', 3, '3'): '《晨钟》的人\\n居然一直没察觉。',
        ('VO_EP3_Hope_Wild05', 3, '3'): '毕竟，她让我留下了那张门卡。',
        ('VO_EP3_Hope_Wild_TerminusComment_07', 0, '0'): '不管那是什么，我可不想吵醒它。',
    },
    'cmn_CH3_POI': {
        ('VO_POI_CH3_George_MedMask', 12, '12'): '（我倒想知道，你是怎么把它偷带进来的。）',
        ('VO_POI_CH3_Derringer_VideoGame', 28, '28'): '我和我的雇主都想向你',
        ('VO_POI_CH3_Derringer_VideoGame', 29, '29'): '致以最深切的哀悼。',
        ('VO_POI_CH3_David_KitchenKnife', 21, '19'): '到了目的地，\\n看看你随身带的那个灰色行李箱。',
        ('VO_POI_CH3_June_Polaroid', 20, '19'): '听这口气，他像是搞了个邪教。',
        ('VO_POI_CH3_Derringer_MorningBellVoicemail03', 0, '0'): '《晨钟》的各位，你们好。\\n我是奎恩·德令加。',
        ('VO_POI_CH3_Overseer_Houston01OpenEnvelope', 14, '14'): '天哪，这雨下得真大啊！',
        ('VO_POI_CH3_Overseer_Houston03RedPhone', 36, '36'): '不，是他挂了我的电话！',
        ('VO_POI_CH3_OverseerAdmiral_MeetinginDC', 39, '39'): '中将，这就得请您帮忙了。',
        ('VO_POI_CH3_Mattie_MattieVoiceMachine', 0, '0'): '你好，这里是《晨钟》玛蒂·萨德的留言信箱。',
        ('VO_POI_CH3_Mattie_MorningBellOnline01', 7, '7'): '今晚还有篇棘手的讣告要写，\\n恕我先失陪了……',
        ('VO_POI_CH3_Mattie_MorningBellOnline04', 2, '1'): '我是《晨钟》网络版的\\n玛蒂·萨德。',
    },
    'cmn_CH3_PUZ_GuardCase': {
        ('VO_PUZ_CH3_George_MedMask', 2, '2'): '（我倒想知道，你是怎么把它偷带进来的。）',
        ('VO_PUZ_CH3_June_Polaroid', 1, '1'): '听这口气，他像是搞了个邪教。',
    },
    'cmn_CH3_PUZ_GuardCaseOK_Mattie': {
        ('VO_PUZ_CH3_June_Polaroid', 1, '1'): '听这口气，他像是搞了个邪教。',
    },
    'cmn_CH3_PUZ_GuardCaseSZ_Mattie': {
        ('VO_PUZ_CH3_George_MedMask', 2, '2'): '（我倒想知道，你是怎么把它偷带进来的。）',
    },
    'cmn_CH4_CIN_GiantIntro': {
        ('VO_CH4_GiantIntroCIN_Mammoth10', 3, '3'): '还记得队长怎么说的吗？',
        ('VO_CH4_GiantIntroCIN_Mammoth10', 4, '4'): '花园干干净净，心里坦坦荡荡，长官。',
        ('VO_CH4_GiantIntroCIN_Mammoth12', 0, '0'): '你还想重见天日吗？',
        ('VO_CH4_GiantIntroCIN_Mammoth12', 1, '1'): '想，长官！',
        ('VO_CH4_GiantIntroCIN_Mammoth13', 0, '0'): '这事得让队长知道。',
    },
    'cmn_CH4_POI': {
        ('VO_POI_CH4_Shovel', 9, '15'): '我不抱任何指望，但凡事都留有准备。',
    },
    'cmn_CH4_Wild': {
        ('VO_EP4_DataBroker_Wild01_07', 0, '0'): '扫出来的知识，件件都是宝。',
        ('VO_EP4_DataBroker_Wild01_07', 1, '1'): '你帮我，我帮你，谁也不吃亏。',
        ('VO_EP4_DataBroker_Wild02_01', 0, '0'): '欧姆尼之眼多数功能都不太稳定，',
        ('VO_EP4_DataBroker_Wild02_01', 1, '1'): '好在还有一项能用。',
        ('VO_EP4_DataBroker_Wild02_02', 0, '0'): '那姑娘的手机自带相机，',
        ('VO_EP4_DataBroker_Wild02_02', 1, '1'): '点一下屏幕上的图标就行。',
        ('VO_EP4_DataBroker_Wild02b_01', 0, '0'): '挨了顿狠揍还不算，',
        ('VO_EP4_DataBroker_Wild02b_01', 1, '1'): '巨人还把断线钳夺了回去。',
        ('VO_EP4_DataBroker_Wild02b_02', 0, '0'): '姑娘得瞅准机会，把钳子拿回来，',
        ('VO_EP4_DataBroker_Wild02b_02', 1, '1'): '再逃到墓地，咱们才能继续往前走。',
        ('VO_EP4_DataBroker_Wild03_01', 0, '0'): '切到相机画面，你就能收集数据，',
        ('VO_EP4_DataBroker_Wild03_01', 1, '1'): '我的生意可全靠这些数据。',
        ('VO_EP4_DataBroker_Wild05_01', 0, '0'): '老朋友，欢迎来到我的地盘，',
        ('VO_EP4_DataBroker_Wild05_01', 1, '1'): '这里月光如水，雨水成潭。',
        ('VO_EP4_DataBroker_Wild05_02', 0, '0'): '你带路的那位姑娘还得靠你，',
        ('VO_EP4_DataBroker_Wild05_02', 1, '1'): '才能闯过巨人这一关。',
        ('VO_EP4_DataBroker_Wild05_03', 0, '0'): '可惜上回她逃到半路被拦下时，',
        ('VO_EP4_DataBroker_Wild05_03', 1, '1'): '你的欧姆尼之眼也出了故障。',
        ('VO_EP4_DataBroker_Wild05_04', 0, '0'): '别灰心，你还有一招，',
        ('VO_EP4_DataBroker_Wild05_04', 1, '1'): '兴许能帮她逃出这座魔窟。',
        ('VO_EP4_DataBroker_Wild05_05', 0, '0'): '她的手机能记录数据，',
        ('VO_EP4_DataBroker_Wild05_05', 1, '1'): '正是我四处搜罗、囤积的那些。',
        ('VO_EP4_DataBroker_Wild06_01', 0, '0'): '那道大门走不通，不过这片墓地里，',
        ('VO_EP4_DataBroker_Wild06_01', 1, '1'): '也许还藏着一扇门，值得找找看。',
        ('VO_EP4_DataBroker_Wild06_02', 0, '0'): '这里是亡魂长眠的墓园，',
        ('VO_EP4_DataBroker_Wild06_02', 1, '1'): '去往另一个世界的入口，就在 X 标记处。',
    },
    'cmn_CH5_CIN_DeepBlue': {
        ('VO_CH5_DeepBlue_Prizrak46', 0, '0'): '他们全都接受了矫正。一个不剩。',
        ('VO_CH5_DeepBlue_Overseer58', 0, '0'): '霍普！',
    },
    'cmn_CH5_CIN_Opening': {
        ('VO_CH5_OpeningCIN_03Overseer', 0, '0'): '听好了。',
        ('VO_CH5_OpeningCIN_05Overseer', 0, '0'): '我可没在反问。我在等你回答。',
        ('VO_CH5_OpeningCIN_05Overseer', 1, '1'): '你知道自己是……',
        ('VO_CH5_OpeningCIN_08Overseer', 0, '0'): '好吧，既然你甘心这么称呼自己，我就依你。',
        ('VO_CH5_OpeningCIN_09Overseer', 0, '0'): '可你远不止是个人。',
        ('VO_CH5_OpeningCIN_10Overseer', 0, '0'): '像你这样的，世上可没几个。',
        ('VO_CH5_OpeningCIN_11Overseer', 0, '0'): '身为未矫正者，你承载着人类积累的智慧和经验。',
        ('VO_CH5_OpeningCIN_11Overseer', 1, '1'): '从人类诞生之初起，有记录的一切都在你体内。',
        ('VO_CH5_OpeningCIN_14Overseer', 0, '0'): '在你的 DNA 里。你出生时，我们就把它们写了进去。',
        ('VO_CH5_OpeningCIN_15Overseer', 0, '0'): '你是个活生生的……会呼吸、会思考的……海量存储器。',
        ('VO_CH5_OpeningCIN_16Overseer', 0, '0'): '一块容量近乎无限的硬盘。',
        ('VO_CH5_OpeningCIN_17Overseer', 0, '0'): '和硬盘一样，你的数据偶尔也会损坏。',
        ('VO_CH5_OpeningCIN_17Overseer', 1, '1'): '好在你并非唯一的那一份。',
        ('VO_CH5_OpeningCIN_19Overseer', 0, '0'): '你是备份。是副本的副本……',
        ('VO_CH5_OpeningCIN_20Overseer', 0, '0'): '再复制出来的副本。',
        ('VO_CH5_OpeningCIN_21Overseer', 0, '0'): '通常，未矫正者的数据一旦损坏，重新格式化就行了。',
        ('VO_CH5_OpeningCIN_23Overseer', 0, '0'): '统统抹掉，从头再来。',
        ('VO_CH5_OpeningCIN_24Hope', 0, '0'): '我不想让你们抹掉我的意识。',
        ('VO_CH5_OpeningCIN_26Overseer', 0, '0'): '失忆只是副作用，我们的本意并非如此。',
        ('VO_CH5_OpeningCIN_27Hope', 0, '0'): '我有些事不想忘。',
        ('VO_CH5_OpeningCIN_29Overseer', 0, '0'): '今晚，外头那位朋友让你窥见了真实的世界。',
        ('VO_CH5_OpeningCIN_29Overseer', 1, '1'): '你也看到了它种种令人作呕的丑态。',
        ('VO_CH5_OpeningCIN_30Overseer', 0, '0'): '他们拿那些错误的人生经验毒害你，',
        ('VO_CH5_OpeningCIN_31Overseer', 0, '0'): '引诱你犯下滔天罪行，',
        ('VO_CH5_OpeningCIN_31Overseer', 1, '1'): '让你亲眼目睹他们那个腐朽的世界。',
    },
    'cmn_CH5_CIN_Rendezvous': {
        ('VO_CH5_RendezvousChoiceCIN_Hope_Zager03', 1, '1'): '可有些事就是没法原谅。',
        ('VO_CH5_RendezvousChoiceCIN_Hope_Mireille03', 0, '0'): '这一晚，我见过的苦难已经够多了。',
    },
    'cmn_CH5_CIN_Terminus': {
        ('VO_CH5_TerminusCIN_Hope01', 0, '0'): '成了！还剩多少时间？',
        ('VO_CH5_TerminusCIN_Derringer02', 1, '1'): '来不及了。',
        ('VO_CH5_TerminusCIN_Derringer06', 1, '1'): '电池快撑不住了。',
        ('VO_CH5_TerminusCIN_Derringer09', 0, '0'): '你和你那位朋友，今晚可真没少惹麻烦！',
        ('VO_CH5_TerminusCIN_Derringer13', 0, '0'): '你……',
        ('VO_CH5_TerminusCIN_Derringer13', 1, '1'): '真该看看……',
        ('VO_CH5_TerminusCIN_Derringer13', 2, '2'): '你自己的样子……',
    },
    'cmn_CH5_POI': {
        ('VO_POI_CH5_Prizrak1_LockBox', 12, '12'): '她已经接受过矫正，根本不会发现东西不见了。',
    },
    'cmn_Cooper_CH1_Call': {
        ('VO_Cooper_CH1_Atrium01_02', 0, '0'): '你现在用的\\n欧姆尼之眼版本太低，\\n打不开那扇门。',
        ('VO_Cooper_CH1_Atrium01_03', 0, '0'): '得去守护进程服务器\\n更新软件。',
        ('VO_Cooper_CH1_Atrium01_04', 0, '0'): '升到 1.0 版，\\n就能开这扇门了。',
        ('VO_Cooper_CH1_Atrium01_05', 0, '0'): '然后就能带那姑娘去图书馆。',
        ('VO_Cooper_CH1_Atrium02_01', 0, '0'): '最近的守护进程服务器\\n在食堂，',
        ('VO_Cooper_CH1_Atrium02_01', 1, '1'): '就在宿舍另一头。',
        ('VO_Cooper_CH1_Atrium02_02', 0, '0'): '我会在欧姆尼之眼里标出目的地。',
        ('VO_Cooper_CH1_Atrium02_02a', 0, '0'): '地图上我也会给你标出来。',
        ('VO_Cooper_CH1_Atrium02_02b', 0, '0'): '我会把目的地标在地图上。',
        ('VO_Cooper_CH1_Atrium02_03', 0, '0'): '路上小心。',
        ('VO_Cooper_CH1_BodyScan01_01', 0, '0'): '嘿，搭档！',
        ('VO_Cooper_CH1_BodyScan01_03', 0, '0'): '都带你走到这一步了，\\n我现在信心十足。',
        ('VO_Cooper_CH1_BodyScan01_04', 0, '0'): '我有办法让那姑娘\\n通过图书馆的安检。',
        ('VO_Cooper_CH1_BodyScan01_05', 0, '0'): '不过，\\n你得先去一趟发电站。',
        ('VO_Cooper_CH1_BodyScan01_06', 0, '0'): '到了我再解释。',
        ('VO_Cooper_CH1_BodyScan01_07', 0, '0'): '打开欧姆尼之眼，\\n找找发电站的标记。',
        ('VO_Cooper_CH1_Brig01_02', 0, '0'): '别被我的声音\\n吓着了。',
        ('VO_Cooper_CH1_Brig01_04', 0, '0'): '我用的是\\n语音合成，',
        ('VO_Cooper_CH1_Brig01_04', 1, '1'): '用我本人的声音\\n太冒险了。',
        ('VO_Cooper_CH1_Brig01_05', 0, '0'): '是我把手机\\n还给那可怜姑娘的。',
        ('VO_Cooper_CH1_Brig01_05', 1, '1'): '她有危险，\\n我想帮她。',
        ('VO_Cooper_CH1_Brig01_06', 0, '0'): '看来你也想帮她。',
        ('VO_Cooper_CH1_Brig01_07', 0, '0'): '我不能指望你也\\n像我这么懂技术。',
        ('VO_Cooper_CH1_Brig01_08', 0, '0'): '咱们就省了那些行话，\\n直奔主题吧。',
        ('VO_Cooper_CH1_Brig01_09', 0, '0'): '那姑娘看不见拐角那头有什么，',
        ('VO_Cooper_CH1_Brig01_10', 0, '0'): '但你能。',
        ('VO_Cooper_CH1_Brig01_11', 0, '0'): '这部手机似乎能让你\\n接入这里的网络。',
        ('VO_Cooper_CH1_Brig01_11b', 0, '0'): '它叫“欧姆尼之眼”。',
        ('VO_Cooper_CH1_Brig02_03', 0, '0'): '试试看，先替她探探路。',
        ('VO_Cooper_CH1_Brig02_03b', 0, '0'): '碰上巡逻的幽灵秘警，等他转过身再让她过去。',
        ('VO_Cooper_CH1_Brig02_04', 0, '0'): '这地方的难关，我相信你都能破解。',
        ('VO_Cooper_CH1_Brig02_04a', 0, '0'): '祝你好运！这地方的难关，我相信你都能破解。',
        ('VO_Cooper_CH1_Brig03_01', 0, '0'): '对了，刚才那是个笑话。',
        ('VO_Cooper_CH1_Brig03_02', 0, '0'): '我的双关，\\n有时候一翻译就不好笑了。',
        ('VO_Cooper_CH1_BrigPC_02', 0, '0'): '别让我的声音吓着了。',
        ('VO_Cooper_CH1_BrigPC_04', 0, '0'): '你听到的是合成语音。用我本人的声音太冒险了。',
        ('VO_Cooper_CH1_BrigPC_05', 0, '0'): '刚才在那姑娘房里捡到手机的就是我！',
        ('VO_Cooper_CH1_BrigPC_06', 0, '0'): '她有危险，我想帮她，所以把手机还给了她。',
        ('VO_Cooper_CH1_BrigPC_07', 0, '0'): '看来你也想帮她。',
        ('VO_Cooper_CH1_BrigPC_08', 0, '0'): '我不能指望你也像我这么懂技术。',
        ('VO_Cooper_CH1_BrigPC_09', 0, '0'): '咱们就省了那些行话，直奔主题吧。',
        ('VO_Cooper_CH1_BrigPC_10', 0, '0'): '通过她手里的那部手机，你能接入这里的网络。',
        ('VO_Cooper_CH1_BrigPC_11', 0, '0'): '它叫“欧姆尼之眼”。',
        ('VO_Cooper_CH1_BrigPC_13', 0, '0'): '想让她避开别人的视线，你就得先替她探路。',
        ('VO_Cooper_CH1_BrigPC_14', 0, '0'): '剩下的，咱们边走边说。',
        ('VO_Cooper_CH1_BrigPC_15', 0, '0'): '祝你好运！这地方的难关，我相信你都能破解。',
        ('VO_Cooper_CH1_Tut_BannedBook05', 0, '0'): '不知道附近还有没有\\n这样的书。',
        ('VO_Cooper_CH1_Brig01Alt_14', 0, '0'): '按下屏幕上的欧姆尼之眼按钮，就能手动切换摄像头。',
        ('VO_Cooper_CH1_Brig01Alt_15', 0, '0'): '先用欧姆尼之眼探探路，\\n好带她避开警卫。',
        ('VO_Cooper_CH1_Brig01Alt_17', 0, '0'): '这地方的难关，我相信你都能破解。',
        ('VO_Cooper_CH1_Brig01Alt_18', 0, '0'): '对了，刚才那是个笑话。',
        ('VO_Cooper_CH1_Brig01Alt_19', 0, '0'): '我的双关，有时候一翻译就不好笑了。',
        ('VO_Cooper_CH1_Difficulty01', 0, '0'): '今晚这帮幽灵秘警可真够难缠的。',
    },
    'cmn_Cooper_CH1_Inventory': {
        ('VO_COOPER_EP3_BlueKeycard', 0, '0'): '这张门卡得谢谢玛蒂·萨德……',
        ('VO_COOPER_EP3_BlueKeycard', 1, '1'): '有了它，就能坐服务电梯去地表。',
        ('VO_COOPER_GCVR_UnseenDiplomacy', 2, '2'): '从一个不见踪影的超级反派手里拯救世界。',
    },
    'cmn_Cooper_CH1_Item': {
        ('VO_Cooper_CH1_Tut_BannedBookFull', 4, '4'): '不知道附近还有没有\\n这样的书。',
    },
    'cmn_Cooper_CH2_Call': {
        ('VO_CH2_Cooper02_01', 0, '0'): '欧姆尼之眼得升到 2.0 版，才能打开图书馆员办公室的门。',
        ('VO_CH2_Cooper02_02', 0, '0'): '去守护进程服务器就能升级欧姆尼之眼。',
        ('VO_CH2_Cooper02_04', 0, '0'): '从二楼走最近，\\n路上会经过图书馆员的画像。',
        ('VO_CH2_Cooper04_04', 0, '0'): '用欧姆尼之眼扫描显示器，你就能单独看了。',
        ('VO_CH2_Cooper07_04', 0, '0'): '打开欧姆尼之眼或地图，朝橙色的目的地标记走。',
        ('VO_CH2_Cooper08_05', 0, '0'): '不过，我正给你的欧姆尼之眼\\n加个服务台。',
        ('VO_CH2_Cooper09_01', 0, '0'): '我建议你用欧姆尼之眼扫描那台摄像机。',
        ('VO_CH2_Cooper10_01', 0, '0'): '看来那姑娘想找图书馆员。',
        ('VO_CH2_Cooper10_04', 0, '0'): '找图书馆员的时候，\\n别忘了你还有地图。',
        ('VO_CH2_Cooper11_01', 0, '0'): '那姑娘肯定急着见图书馆员。',
        ('VO_CH2_Cooper12_02', 0, '0'): '去守护进程服务器就能升级欧姆尼之眼。',
        ('VO_CH2_Cooper19_01', 0, '0'): '这下，进图书馆员办公室要用的东西都齐了。',
        ('VO_CH2_Cooper20_01', 0, '0'): '图书馆员遇害的经过。',
        ('VO_CH2_Cooper20_05', 0, '0'): '打开欧姆尼之眼，你就能单独看了。',
        ('VO_CH2_Cooper34_04', 0, '0'): '打开欧姆尼之眼或地图，\\n朝橙色的目的地标记走。',
        ('VO_CH2_Cooper38_01', 0, '0'): '别忘了，我给欧姆尼之眼装了地图，\\n方便你熟悉周围的环境。',
    },
    'cmn_Cooper_CH3_Call': {
        ('VO_CH3_Cooper01_04', 0, '0'): '她得有门卡才能坐服务电梯。',
        ('VO_CH3_Cooper04_01', 0, '0'): '米雷耶刷了张蓝色门卡，\\n进了服务电梯。',
        ('VO_CH3_Cooper04_02', 0, '0'): '去附近的媒体办公室找找，\\n看有没有一样的门卡。',
    },
    'cmn_Data_Broker_Tutorial': {
        ('VO_DataBroker_EP4_PetriDishTutorial01', 0, '0'): '早先，人们就是用这些培养皿里的样本，',
        ('VO_DataBroker_EP4_PetriDishTutorial01', 1, '1'): '把所有知识储存在人类的基因里。',
        ('VO_DataBroker_EP4_PetriDishTutorial01', 2, '2'): '要想听到加密的录音，',
        ('VO_DataBroker_EP4_PetriDishTutorial01', 3, '3'): '就去找数据测序仪。',
        ('VO_Databroker_Inventory_EncodedPetriDish', 0, '0'): '这附近没有解码用的机器。',
        ('VO_Databroker_Inventory_EncodedPetriDish', 2, '2'): '可惜，眼下你回不去。',
        ('VO_Databroker_Inventory_EncodedPetriDish', 3, '3'): '这数据是拿不到了……至少今天没戏。',
    },
    'cmn_Derringer_CH1_Cin': {
        ('VO_CIN_Derringer_HopeRoom028', 0, '0'): '电脑捕捉到了“毒药”这个词，我得过来查查。',
        ('VO_CIN_Derringer_HopeRoom031', 0, '0'): '听着，我得弄清楚有没有人在这里的食物和饮水里下毒。',
        ('VO_CIN_Derringer_HopeRoom033', 0, '0'): '这不就是本《宣言》吗？',
        ('VO_CIN_Derringer_HopeRoom035a', 0, '0'): '萨格已经死了。不过倒是可以把他挖出来，再毙一次。',
        ('VO_CIN_Derringer_HopeRoom040', 0, '0'): '这姑娘已经受感染了。',
        ('VO_CIN_Derringer_HopeRoom041', 0, '0'): '偷看禁书被逮个正着。这是第三回了。',
        ('VO_CIN_Derringer_HopeRoom042', 0, '0'): '我们要带她去接受矫正。',
        ('VO_CIN_Derringer_HopeRoom051', 0, '0'): '记得赶在“抵岸”之前办完。',
        ('VO_CIN_Derringer_HopeRoom052', 0, '0'): '还有，走路当心点。',
    },
    'cmn_Dope_Wild': {
        ('hopeDenied09', 0, '0'): '我看这儿不太安全。',
        ('cantOpenDoorGeneric01', 0, '0'): '门锁上了，过不去。',
        ('keycardReminder02', 1, '1'): '不知道这是干什么用的。',
        ('keycardReminder03', 0, '0'): '你说这张门卡能开什么门？',
        ('valveTooEarly02', 0, '0'): '这些轮子是靠什么转起来的呢？',
    },
    'cmn_Hope_CH1_Cin': {
        ('VO_CIN_Hope_HopeRoom043', 0, '0'): '我什么都没看！',
        ('VO_Hope_CH1_Interrogation007', 0, '0'): '防着什么？',
        ('VO_Hope_CH1_Interrogation008', 0, '0'): '一切。',
        ('VO_Hope_CH1_Interrogation009', 0, '0'): '不管你们对我做什么……',
        ('VO_Hope_CH1_Interrogation010', 0, '0'): '他们都会看见。',
        ('VO_Hope_CH1_HopeRoomFT04', 0, '0'): '求你了，帮帮我。',
        ('VO_Hope_CH1_HopeRoomFT04', 1, '1'): '我时间不多了。',
        ('VO_Hope_CH1_HopeRoomFT05', 0, '0'): '他们想把我抹掉。',
        ('VO_Hope_CH1_HopeRoomFT06', 0, '0'): '让我忘了自己是谁。',
        ('VO_CIN_Hope_HopeCell092', 0, '0'): '你也在监视我，跟他们一样。',
        ('VO_CIN_Hope_HopeCell095', 0, '0'): '很快，你就会看着他们把我彻底抹去。',
        ('VO_CIN_Hope_HopeCellIdle097', 0, '0'): '我受污染了。',
        ('VO_CIN_Hope_HopeCellIdle099', 0, '0'): '可我一点也不觉得自己有病。',
        ('VO_CIN_Hope_HopeCellIdle102', 0, '0'): '谁也逃不出这里。',
        ('VO_CIN_Hope_HopeCellIdle103', 0, '0'): '米雷耶明早就来。',
        ('VO_CIN_Hope_HopeCellIdle104', 0, '0'): '不知道还有谁读过\\n那本“有毒”的《宣言》？',
        ('VO_CIN_Hope_HopeCellFace076', 0, '0'): '你……',
        ('VO_CIN_Hope_HopeCellFace076', 1, '1'): '你还在？',
        ('VO_CIN_Hope_HopeCellFace080', 0, '0'): '他们要给我做矫正。',
        ('VO_CIN_Hope_HopeCellFace081', 0, '0'): '说不定她现在就在看着我。',
        ('VO_CIN_Hope_HopeCellFace082', 0, '0'): '他们说我被感染了……',
        ('VO_CIN_Hope_HopeCellFace083', 0, '0'): '说我受了污染，就因为我看了不该看的东西。',
        ('VO_CIN_Hope_HopeCellFace084', 0, '0'): '你能想办法帮帮我吗？',
        ('VO_CIN_Hope_BodyScanFT303', 0, '0'): '哪怕这条命只有一小部分属于我。',
        ('VO_CIN_Hope_BodyScanFT304', 0, '0'): '走，去找图书馆员。他会帮我们的。',
        ('VO_CIN_Hope_BodyScanFT305', 0, '0'): '求你了，别丢下我。',
        ('VO_CIN_Hope_BodyScanFT306', 0, '0'): '要杀我就痛快点。',
    },
    'cmn_Hope_CH1_Mayday': {
        ('VO_Hope_Mayday_CH1_Call0105', 1, '1'): '从小到大，我一直独自困在这片黑暗里。',
        ('VO_Hope_Mayday_CH1_Call0106', 0, '0'): '是你给我照亮了出去的路。',
        ('VO_Hope_Mayday_CH1_Call0303', 0, '0'): '我听见她们在我门外说悄悄话……',
        ('VO_Hope_Mayday_CH1_Call0303', 1, '1'): '还笑个不停。',
        ('VO_Hope_Mayday_CH1_Call0304', 2, '2'): '笑声一下子就没了。',
        ('VO_Hope_Mayday_CH1_Call0402', 0, '0'): '以前，我总把镜子想象成一扇通往外面的窗。',
        ('VO_Hope_Mayday_CH1_Call0403', 1, '1'): '透过那扇窗，我能看见群山和城市，',
        ('VO_Hope_Mayday_CH1_Call0404', 0, '0'): '还有漆黑无边的大海，海上是万里无云的夜空。',
        ('VO_Hope_Mayday_CH1_Call0405', 0, '0'): '我想象中的世界，就在眼前。',
        ('VO_Hope_Mayday_CH1_Call0406', 0, '0'): '可现在，我只能看见自己的倒影。',
        ('VO_Hope_Mayday_CH1_Call0408', 0, '0'): '现实容不下想象。',
        ('VO_Hope_Mayday_CH1_Call0501', 0, '0'): '我们平时就在这儿吃饭。',
        ('VO_Hope_Mayday_CH1_Call0502', 0, '0'): '那边是校长的私人餐厅。',
        ('VO_Hope_Mayday_CH1_Call0503', 0, '0'): '也许那儿有什么东西能帮我们逃出去。',
        ('VO_Hope_Mayday_CH1_Call0602', 0, '0'): '说不定墙上的肖像',
        ('VO_Hope_Mayday_CH1_Call0602', 1, '1'): '能帮我们出去。',
        ('VO_Hope_Mayday_CH1_Call0701', 1, '1'): '德令加堵住了出口。',
        ('VO_Hope_Mayday_CH1_Call0702', 1, '1'): '我没主意了。你也许有办法？',
        ('VO_Hope_Mayday_CH1_Call0703', 1, '1'): '想去图书馆，',
        ('VO_Hope_Mayday_CH1_Call0703', 2, '2'): '就得把他从安检口引开。',
        ('VO_Hope_Mayday_CH1_Call0801', 0, '0'): '你这计划可真够大胆的！',
        ('VO_Hope_Mayday_CH1_Call0802', 0, '0'): '等德令加和幽灵秘警被引开，',
        ('VO_Hope_Mayday_CH1_Call0802', 1, '1'): '我应该就能悄悄溜过安检口了。',
        ('VO_Hope_Mayday_CH1_Call0803', 0, '0'): '帮我照亮前面的路！',
    },
    'cmn_Hope_CH1_Vin': {
        ('VO_VIN_Hope_AtriumCorner132', 0, '0'): '趁现在！快从这扇门过去。',
        ('VO_VIN_Hope_AtriumDoor133alt', 0, '0'): '好，动手破解吧。',
        ('VO_VIN_Hope_AtriumDoor138', 0, '0'): '看来你有主意了。咱们怎么做？',
        ('VO_VIN_Hope_AtriumPerch115', 0, '0'): '只要能到图书馆，我就能找到图书馆员。',
        ('VO_VIN_Hope_AtriumReturn253', 0, '0'): '太好了，你成功了！',
        ('VO_VIN_Hope_AtriumReturn255', 0, '0'): '好了，咱们走吧……',
        ('VO_VIN_Hope_BodyScan01_257', 0, '0'): '糟了，明明就差一点了……',
        ('VO_VIN_Hope_BodyScan01_259', 0, '0'): '幽灵秘警不走，\\n我们就过不去。',
        ('VO_VIN_Hope_BodyScan01_263', 0, '0'): '明明就差一点了……',
        ('VO_VIN_Hope_BodyScan01_264', 0, '0'): '你有办法吗？',
        ('VO_VIN_Hope_BodyScan01_265', 0, '0'): '咱们去哪儿？',
        ('VO_VIN_Hope_BodyScan01_266', 0, '0'): '但愿你已经想好办法了。',
        ('VO_VIN_Hope_DormReception140', 0, '0'): '又是宿舍。\\n我真不想回这儿。',
        ('VO_VIN_Hope_DormReception141', 0, '0'): '米雷耶今晚可是盯上我了。',
        ('VO_VIN_Hope_DormReception142', 0, '0'): '不过，只要你觉得这样能到图书馆，我就信你。',
        ('VO_VIN_Hope_DiningRoom171', 0, '0'): '米雷耶来了……',
        ('VO_VIN_Hope_DiningRoom172', 0, '0'): '一定还有别的路能出去……',
        ('VO_VIN_Hope_DiningRoom193a', 0, '0'): '你一定有办法的……',
        ('VO_VIN_Hope_PanicRoom213', 0, '0'): '得想办法打开那个通风口。',
        ('VO_VIN_Hope_PanicRoom217', 0, '0'): '校长到底还藏着多少秘密？',
        ('VO_VIN_Hope_PanicRoom219', 0, '0'): '听起来……像是活的。',
        ('VO_VIN_Hope_PanicRoom220', 0, '0'): '你来这儿就是为了它吗？',
        ('VO_VIN_Hope_PanicRoom221', 0, '0'): '又一扇门打不开。咱们被困住了吗？',
        ('VO_VIN_Hope_PanicRoom222', 0, '0'): '不知道你刚才做了什么，\\n听起来好像奏效了。',
        ('VO_VIN_Hope_PanicRoom223a', 0, '0'): '成了！这下能去图书馆入口了吧？',
        ('VO_VIN_Hope_PanicRoom223b', 0, '0'): '咱们回中庭吧。',
        ('VO_VIN_Hope_PostPanicRoom228', 0, '0'): '你能引开他们吗？',
    },
    'cmn_Hope_Wild': {
        ('VO_Hope_Wild_Danger_198h', 0, '0'): '把你的脏手拿开！',
        ('VO_Hope_Wild_Defeat_0357', 0, '0'): '行，你抓到我了。我乖乖跟你走。',
        ('VO_Hope_Wild_Defeat_200a', 0, '0'): '我跟你走，不反抗。',
        ('VO_Hope_Wild_Denied_0372', 0, '0'): '门锁了，前面过不去。',
        ('VO_Hope_Wild_Denied_0373', 0, '0'): '锁住了，我过不去。',
        ('VO_Hope_Wild_Distract_0045', 0, '0'): '他分心了。',
        ('VO_Hope_Wild_Distract_0046', 0, '0'): '幽灵秘警的注意力被引开了。',
        ('VO_Hope_Wild_Distract_0049', 0, '0'): '你把他的注意力引开了。',
        ('VO_Hope_Wild_Distract_187a', 0, '0'): '这下应该能引开他们了。',
        ('VO_Hope_Wild_Distract_187b', 0, '0'): '这下应该能引开他们了。',
        ('VO_Hope_Wild_Distract_188b', 0, '0'): '看看他们听见没有。',
        ('VO_Hope_Wild_Distract_188c', 0, '0'): '看看他们听见没有。',
        ('VO_Hope_Wild_Distract_189a', 0, '0'): '刚才动静够大吗？',
        ('VO_Hope_Wild_EquipPepper_0293', 0, '0'): 'P-Zero 准备就绪。',
        ('VO_Hope_Wild_Escape_0050', 0, '0'): '机会来了！',
        ('VO_Hope_Wild_Escape_0051', 0, '0'): '干得漂亮！趁现在！',
        ('VO_Hope_Wild_Escape_0052', 0, '0'): '太好了！趁现在快跑！',
        ('VO_Hope_Wild_Escape_0055', 0, '0'): '谢谢你帮我甩开他。',
        ('VO_Hope_Wild_Escape_0056', 0, '0'): '机会来了。',
        ('VO_Hope_Wild_EscapeCell_0336', 0, '0'): '走吧。',
        ('VO_Hope_Wild_EscapeCell_0337', 0, '0'): '总算逃出来了。',
        ('VO_Hope_Wild_HelpVoicePanel_0210', 0, '0'): '得有人通过声纹验证，门才会开。',
        ('VO_Hope_Wild_HelpVoicePanel_0211', 0, '0'): '这扇门得靠声纹识别才能开。',
        ('VO_Hope_Wild_HelpVoicePanel_0212', 0, '0'): '我的声音不管用，\\n得换个人试试。',
        ('VO_Hope_Wild_Hide_0365', 0, '0'): '但愿我躲这儿他们看不见。',
        ('VO_Hope_Wild_HideSuccess_124a', 0, '0'): '这儿挺适合藏身。',
        ('VO_Hope_Wild_HideSuccess_125b', 0, '0'): '躲这儿不错。',
        ('VO_Hope_Wild_Idle_240f', 0, '0'): '断线了吗？',
        ('VO_Hope_Wild_Idle_240g', 0, '0'): '你挂了？',
        ('VO_Hope_Wild_InventFull_0179', 0, '0'): '我拿不下了。',
        ('VO_Hope_Wild_InventFull_0180', 0, '0'): '这么多，我拿不下。',
        ('VO_Hope_Wild_InventFull_0181', 0, '0'): '我口袋里塞满了。',
        ('VO_Hope_Wild_InventFull_0183', 0, '0'): '再也装不下了。',
        ('VO_Hope_Wild_Investigate_257d', 0, '0'): '门后面是什么？',
        ('VO_Hope_Wild_Investigate_258d', 0, '0'): '玻璃那边是什么？',
        ('VO_Hope_Wild_Investigate_260b', 0, '0'): '透过窗户能看见里面吗？',
        ('VO_Hope_Wild_ItemBoltCut_0124', 0, '0'): '断线钳。正好用得上。',
        ('VO_Hope_Wild_ItemBoltCut_0124b', 0, '0'): '断线钳。正好用得上。',
        ('VO_Hope_Wild_ItemBoltCutExtra_0126', 0, '0'): '有一把断线钳就够了。',
        ('VO_Hope_Wild_ItemBoltCutExtra_0126b', 0, '0'): '有一把断线钳就够了。',
        ('VO_Hope_Wild_ItemBoxHack_0032', 0, '0'): '你能把锁破解掉吗？',
        ('VO_Hope_Wild_ItemBoxHack_0033', 0, '0'): '能帮我破解这个箱子的锁吗？',
        ('VO_Hope_Wild_ItemBox02', 0, '0'): '看看箱子里有什么。',
        ('VO_Hope_Wild_ItemBox03', 0, '0'): '你能打开，对吧？',
        ('VO_Hope_Wild_ItemFound_0349', 0, '0'): '这个我拿走了。',
        ('VO_Hope_Wild_ItemFound_0350', 0, '0'): '这个我就收下了。',
        ('VO_Hope_Wild_ItemFound_0352', 0, '0'): '嗯，这个我收下了。',
        ('VO_Hope_Wild_ItemFound_0352b', 0, '0'): '嗯，这个我收下了。',
        ('VO_Hope_Wild_LockerEnter_0362', 0, '0'): '躲在这儿他们找不到我。',
        ('VO_Hope_Wild_LockerEnter_0362b', 0, '0'): '躲在这儿他们找不到我。',
        ('VO_Hope_Wild_LockerEnter_0363', 0, '0'): '躲在这儿应该安全了。',
        ('VO_Hope_Wild_LockerItem_0361', 0, '0'): '柜子里有东西。',
        ('VO_Hope_Wild_LootBody_0247', 0, '0'): '我来翻翻他的口袋。',
        ('VO_Hope_Wild_LootBody_182c', 0, '0'): '我搜搜他身上。',
        ('VO_Hope_Wild_LootBody_182e', 0, '0'): '不知道他身上带了什么。',
        ('VO_Hope_Wild_LootFail_0256', 0, '0'): '没什么有用的。',
        ('VO_Hope_Wild_Negative_171d', 0, '0'): '这可说不准。',
        ('VO_Hope_Wild_Negative_171i', 0, '0'): '我看这儿不太安全。',
        ('VO_Hope_Wild_Negative_172a', 0, '0'): '我觉得这儿不安全。',
        ('VO_Hope_Wild_BoysCom06', 0, '0'): '不知道他们给咱们吃的是不是一样的饭菜？',
        ('VO_Costume_HopeGravityRush03', 0, '0'): '不知道蜕变城会不会也浮在空中。',
    },
    'cmn_Mireille_CH1_Cin': {
        ('VO_Mireille_CH1_Interrogation010', 0, '0'): '（花言巧语只会掩盖真相。）',
        ('VO_Mireille_CH1_Interrogation011', 0, '0'): '（你知道对我们撒谎有什么下场。）',
        ('VO_Mireille_CH1_Interrogation019', 0, '0'): '（谁指使你袭击我们的幽灵秘警？）',
        ('VO_Mireille_CH1_Interrogation021', 0, '0'): '（我们为你做了这么多……）',
        ('VO_Mireille_CH1_Interrogation022', 0, '0'): '我们是在照看你。',
        ('VO_Mireille_CH1_Interrogation024', 0, '0'): '你自己。',
        ('VO_Mireille_CH1_Interrogation026', 0, '0'): '毁了外面那个世界的人，也会毫不犹豫地毁了我们。',
        ('VO_Mireille_CH1_Interrogation027', 0, '0'): '我们能活到今天，只是因为他们还不知道我们的存在。',
        ('VO_Mireille_CH1_Interrogation028', 0, '0'): '孩子，但愿你没把我们全给害了。',
        ('VO_Mireille_CH1_Interrogation032', 0, '0'): '我这儿发现了一个迷了路的未矫正者。',
        ('VO_Mireille_CH1_Interrogation033', 0, '0'): '用不着。',
        ('VO_Mireille_CH1_Interrogation033', 1, '1'): '我看这孩子会乖乖跟我们走的。',
        ('VO_CIN_Mireille_HopeRoom10', 0, '0'): '是谁在这本《宣言》上乱涂乱写的？',
        ('VO_CIN_Mireille_HopeRoom11a', 0, '0'): '这下可糟了。',
        ('VO_CIN_Mireille_HopeRoom11b', 0, '0'): '这是毒药。',
        ('VO_CIN_Mireille_HopeRoom12', 0, '0'): '谁给你灌的毒？',
        ('VO_CIN_Mireille_HopeRoom13', 0, '0'): '是图书馆员，对不对？',
        ('VO_CIN_Mireille_HopeRoom14', 0, '0'): '那条毒蛇……',
        ('VO_CIN_Mireille_HopeRoom15', 0, '0'): '有人在散发这些东西，怎么就没人发现？',
        ('VO_CIN_Mireille_HopeRoom16', 0, '0'): '库珀，去给我们拿点水。',
        ('VO_CIN_Mireille_HopeRoom17', 0, '0'): '去食堂拿。要特供的。',
        ('VO_CIN_Mireille_HopeRoom18', 0, '0'): '快去！',
        ('VO_CIN_Mireille_HopeRoom19', 0, '0'): '东西呢？',
        ('VO_CIN_Mireille_HopeRoom20', 0, '0'): '我说的不是那本被涂改的《宣言》。',
        ('VO_CIN_Mireille_HopeRoom21', 0, '0'): '东西在哪儿？',
        ('VO_CIN_Mireille_HopeRoom22', 0, '0'): '你不告诉我，我就去告诉他们。',
        ('VO_CIN_Mireille_HopeRoom25', 0, '0'): '孩子，东西到底在哪儿？',
        ('VO_CIN_Mireille_HopeRoom30', 0, '0'): '这个未矫正者，我自己能处理。',
        ('VO_CIN_Mireille_HopeRoom32', 0, '0'): '我说的是这个，蠢货。',
        ('VO_CIN_Mireille_HopeRoom32', 1, '1'): '这是毒害人心的东西。',
        ('VO_CIN_Mireille_HopeRoom34', 0, '0'): '没那么简单。',
        ('VO_CIN_Mireille_HopeRoom34b', 0, '0'): '这本《宣言》被人动了手脚。上面写的是萨格的话。',
        ('VO_CIN_Mireille_HopeRoom44', 0, '0'): '德令加，这里我说了算。',
        ('VO_CIN_Mireille_HopeRoom45', 0, '0'): '把她关进禁闭室。',
        ('VO_CIN_Mireille_HopeRoom46', 0, '0'): '没有我的许可，谁也不准给她做矫正。',
        ('VO_CIN_Mireille_HopeRoom53', 0, '0'): '你才该当心点。',
        ('VO_CIN_Mireille_HopeRoom55', 0, '0'): '给她拿条毯子。我可不想她熬不到天亮就冻死了。',
        ('VO_VIN_Mireille_Escort309', 0, '0'): '走到我前面，慢慢往前走。',
        ('VO_VIN_Mireille_Escort310', 0, '0'): '不许回头。',
        ('VO_VIN_Mireille_Escort311', 0, '0'): '你已经卷进了一件自己根本不了解的事。',
        ('VO_VIN_Mireille_Escort312', 0, '0'): '今晚发生的事，远比这些摄像头拍到的多。',
        ('VO_VIN_Mireille_Escort314', 0, '0'): '你拿走了我的一样东西。',
        ('VO_VIN_Mireille_Escort319', 0, '0'): '你给这个闯入者打了电话，把人引进了我们的共和国。',
        ('VO_VIN_Mireille_Escort320', 0, '0'): '我会查清楚你为什么这么做……',
    },
    'cmn_Mireille_CH1_Vin': {
        ('VO_Mireille_DiningRoom205', 0, '0'): '站住。我要跟她单独谈谈。',
        ('VO_Mireille_DiningRoom208', 0, '0'): '出来吧，孩子。\\n别自讨苦吃。',
        ('VO_Mireille_DiningRoomPA161', 0, '0'): '我让你多活了一阵子，你就这么报答我？',
        ('VO_Mireille_DiningRoomPA162', 0, '0'): '我那点怜悯的余火，如今也凉透了。',
        ('VO_Mireille_DiningRoomPA163', 0, '0'): '火已经灭了。我发誓，等我下去，你也活不成了。',
        ('VO_VIN_Mireille_Escort309', 0, '0'): '走到我前面，慢慢往前走。',
        ('VO_VIN_Mireille_Escort310', 0, '0'): '不许回头。',
        ('VO_VIN_Mireille_Escort311', 0, '0'): '你已经卷进了一件\\n自己根本不了解的事。',
        ('VO_VIN_Mireille_Escort312', 0, '0'): '今晚发生的事，\\n远比这些摄像头拍到的多。',
        ('VO_VIN_Mireille_Escort313', 0, '0'): '我说了，不许回头。',
        ('VO_VIN_Mireille_Escort314', 0, '0'): '你拿走了我的一样东西。',
        ('VO_VIN_Mireille_Escort319', 0, '0'): '你给这个闯入者打了电话，\\n把人引进了我们的共和国。',
        ('VO_VIN_Mireille_Escort320', 0, '0'): '我会查清楚你为什么这么做……',
        ('VO_Mireille_DiningRoom209', 0, '0'): '到此为止了。',
        ('VO_Mireille_DiningRoomPA164', 1, '1'): '真该让校长看看你现在的样子。',
        ('VO_Mireille_DiningRoomPA165', 0, '0'): '染上了病，像只脏老鼠一样到处乱窜，',
        ('VO_Mireille_DiningRoomPA166', 0, '0'): '还在他吃饭的地方\\n散播瘟疫。',
        ('VO_Mireille_DiningRoomPA167', 0, '0'): '算你走运，我没告诉他\\n你藏了什么。',
        ('VO_Mireille_DiningRoomPA168', 0, '0'): '这事就留在\\n你我之间。',
        ('VO_Mireille_DiningRoomPA169', 0, '0'): '不惊动校长，也不惊动德令加。\\n就我，带两个听话的幽灵秘警。',
        ('VO_Mireille_DiningRoomPA170', 0, '0'): '我马上下来，\\n亲自收拾你。',
    },
    'cmn_Zager_CH1_Tapes': {
        ('VO_Zager_02ContractNegotiator', 20, '20'): '不管你为什么来这儿，不管他们是怎么拉你入伙的……',
        ('VO_Zager_02ContractNegotiator', 21, '21'): '你总归是签了血契，\\n对吧？',
        ('VO_Zager_02ContractNegotiator', 22, '22'): '早知道就该看清那些小字条款了。',
    },
    'cmn_Zager_CH2_Tapes': {
        ('VO_Zager_08Instigator', 12, '11'): '怎么，你还打算用善意\\n把他们感化到死吗？',
    },
    'cmn_Zager_CH3_Tapes': {
        ('VO_Zager_12TheDetective', 47, '44'): '你最好当众把事情闹大。',
    },
    'cmn_Zager_CH4_Tapes': {
        ('VO_Zager_18TheRomantic', 15, '15'): '我想告诉她我是谁。你懂吗？我真正的身份。',
        ('VO_Zager_20TheConfessor', 11, '11'): '所以我才想跟你谈谈。',
        ('VO_Zager_20TheConfessor', 18, '18'): '我叫丹尼尔·萨格，是个记者。',
    },
    'cmn_Zager_CH5_Tapes': {
        ('VO_Zager_21TheTruth', 28, '28'): '朋友，你胆子可真够大的！',
    },
}


# Each row stores audio cue, subtitle index, original subtitle ID and Chinese text.
# The later pass supersedes individual readings from the first pass.
def load_dialogue_review(filename):
    path = Path(__file__).with_name(filename)
    for asset, entries in json.loads(path.read_text(encoding="utf-8")).items():
        cues = {}
        for cue, index, subtitle_id, text in entries:
            key = (cue, index, subtitle_id)
            if key in cues or not text.strip():
                raise ValueError(f"Duplicate or empty subtitle: {asset} {key}")
            cues[key] = text
        REVIEWED_CUES.setdefault(asset, {}).update(cues)


load_dialogue_review("dialogue-review.json")
for chapter in range(1, 6):
    load_dialogue_review(f"chapter-{chapter}.json")
load_dialogue_review("cross-dialogue.json")
load_dialogue_review("context-dialogue.json")
load_dialogue_review("voice-review.json")
load_dialogue_review("chapter-1-scene-review.json")
load_dialogue_review("chapter-2-scene-review.json")
load_dialogue_review("chapter-3-scene-review.json")
load_dialogue_review("chapter-4-scene-review.json")
load_dialogue_review("chapter-5-scene-review.json")
load_dialogue_review("all-chapters-scene-review.json")
load_dialogue_review("side-stories-dialogue.json")
load_dialogue_review("misc-dialogue-review.json")
load_dialogue_review("commentary-scene-review.json")
COMMENTARY = json.loads(Path(__file__).with_name("developer-commentary.json").read_text(encoding="utf-8"))
UI.update(json.loads(Path(__file__).with_name("cross-ui.json").read_text(encoding="utf-8")))
UI.update({
    "MireillePathUILocalizedStrings21183184": "阿扎里",
    "MireillePathUILocalizedStrings42363708": "乔卡拉",
    "UIHackWidget8717955": "PIN 码",
    "UIHackWidgetHackIcon95243968": "PIN 码",
    "UIPincodePanel36093168": "输入 PIN 码：",
    "UIMainMenuPCControlsLocalization12708236": "选择辣椒喷雾",
})
for asset, cues in REVIEWED_CUES.items():
    DIALOGUE.update({(asset, key): text for key, text in cues.items()})


def load_poi_review(filename, reviews):
    path = Path(__file__).with_name(filename)
    for asset, entries in json.loads(path.read_text(encoding="utf-8")).items():
        fields = reviews.setdefault(asset, {})
        for item_id, attribute, text in entries:
            key = (item_id, attribute)
            if key in fields or not text.strip():
                raise ValueError(f"Duplicate or empty POI field: {asset} {key}")
            fields[key] = text


POI_REVIEW = {}
load_poi_review("poi-1-2.json", POI_REVIEW)
load_poi_review("poi-3-5.json", POI_REVIEW)
load_poi_review("cross-poi.json", POI_REVIEW)
load_poi_review("context-poi.json", POI_REVIEW)
load_poi_review("side-stories-poi.json", POI_REVIEW)

CAMERA_LABELS = json.loads(Path(__file__).with_name("camera-labels.json").read_text(encoding="utf-8"))
PASSPORT_REVIEW = json.loads(Path(__file__).with_name("passport-review.json").read_text(encoding="utf-8"))
MAP_LABELS = {"Archives": "档案室", "Investigation": "调查室", "Cafeteria": "食堂",
              "Staff Dining": "员工餐厅", "Printing": "文印室", "Morning Bell": "《晨钟》报社",
              "Atlantic Server": "大西洋机房", "Pacific Server": "太平洋机房"}
ABILITY_LABELS = {"BatterySiphon": "抽取电力", "Uncensor": "解除审查", "Silence": "静音",
                  "Overload": "分散注意力", "Read": "扫描邮件", "ExtraTime": "延长时间"}


def glossary(english, chinese):
    result = chinese
    name_count = len(HOPE.findall(english))
    if name_count and chinese.count("希望") == name_count:
        result = result.replace("希望", "霍普")
    if "Metamorphosis" in english and "The Metamorphosis" not in english             and re.search(r"\b(?:in|inside|into|to|of|from|at) Metamorphosis\b", english):
        result = result.replace("变形记", "蜕变城")
    return result.replace("普利扎科", "幽灵秘警")


def add_commentary_subtitles(localized, name):
    variants = {variant.findtext("AudioCueName"): variant
                for variant in localized.iter("DialogVarientData")}
    count = 0
    for cue, lines in COMMENTARY[name].items():
        subtitles = variants[cue].find("Subtitles")
        if subtitles is None or len(subtitles):
            raise ValueError(f"Expected an empty subtitle list for {name}: {cue}")
        position = 0
        for start, end, text in lines:
            if not (position <= start < end) or not text.strip():
                raise ValueError(f"Invalid commentary subtitle at {start} ms for {name}: {cue}")
            intervals = [(end - start, text)]
            if start > position:
                intervals.insert(0, (start - position, ""))
            for duration, caption in intervals:
                subtitle = ET.SubElement(subtitles, "Subtitle")
                ET.SubElement(subtitle, "ID").text = str(len(subtitles) - 1)
                ET.SubElement(subtitle, "UseDefaultCharacterName").text = "false"
                ET.SubElement(subtitle, "CharacterName")
                ET.SubElement(subtitle, "Text").text = caption
                ET.SubElement(subtitle, "TimeDisplayed").text = f"{duration / 1000:.3f}"
                ET.SubElement(subtitle, "AudioLanguageInt").text = "0"
            position = end
            count += 1
    return count


def edit(english, localized, name, vr_english, vr_chinese):
    changes = Counter()

    def replace(element, old, new, category, attr=None, check_markup=True):
        if old == new:
            return
        if check_markup and Counter(MARKUP.findall(old)) != Counter(MARKUP.findall(new)):
            raise ValueError(f"Formatting placeholders changed unexpectedly: {name}: {MARKUP.findall(old)} -> {MARKUP.findall(new)}")
        if attr is None:
            element.text = new
        else:
            element.set(attr, new)
        changes[category] += 1

    mode = localized.tag
    if mode in ("DialogCueSheetData", "HardcodedStrings"):
        eng, chn = keyed_rows(english), keyed_rows(localized)
        for key in sorted(eng.keys() & chn.keys(), key=str):
            old = chn[key].text or ""
            source = eng[key].text or ""
            new = UI.get(key) if mode == "HardcodedStrings" else DIALOGUE.get((name, key))
            if new is not None:
                replace(chn[key], old, new, "Controls, menus and tutorial" if mode == "HardcodedStrings" else "Dialogue review")
            elif source and old:
                replace(chn[key], old, glossary(source, old), "Character and setting terminology")
            if mode == "DialogCueSheetData":
                text = chn[key].text or ""
                if "..." in text and re.search(r"[一-鿿]", text):
                    replace(chn[key], text, re.sub(r"\.{3,}", "……", text), "Dialogue ellipses")
        if name in COMMENTARY:
            changes["Developer commentary subtitles"] += add_commentary_subtitles(localized, name)
    elif mode == "BioCams":
        labels = {cam.get("GUID"): cam.text for cam in english.findall("BioCam")}
        for cam in localized.findall("BioCam"):
            source = labels.get(cam.get("GUID"))
            if source in CAMERA_LABELS:
                replace(cam, cam.text, CAMERA_LABELS[source], "Camera labels")
    elif mode == "MapLabels":
        labels = keyed_rows(english)
        for key, label in keyed_rows(localized).items():
            if key in labels and labels[key].text in MAP_LABELS:
                replace(label, label.text, MAP_LABELS[labels[key].text], "Map labels")
    elif mode == "abilities":
        for ability, title in ABILITY_LABELS.items():
            label = localized.find(f"{ability}/friendlyname")
            replace(label, label.text, title, "Ability labels")
    elif mode == "characters":
        original_fields = tree_leaves(english)
        localized_fields = tree_leaves(localized)
        for key, elem in localized_fields.items():
            if key[-1:] == ("domain",) and elem.text:
                replace(elem, elem.text, elem.text.replace("普利扎科", "幽灵秘警"), "Character domains")
            elif key[-1:] == ("charges",) and elem.text and key in original_fields:
                if "Grand Theft Auto" in (original_fields[key].text or "").splitlines():
                    replace(elem, elem.text, elem.text.replace("侠盗猎车手", "盗窃汽车"), "Passport charges")
        for character, fields in PASSPORT_REVIEW.items():
            for field, translation in fields.items():
                elem = localized_fields[character, field]
                # The clean-record label uses literal square brackets.
                replace(elem, elem.text, translation, "Passport review",
                        check_markup=elem.text != "[清除记录]")
    elif mode in ("BaseItemCollection", "EnvDataStringsCollection"):
        eng, chn = keyed_attributes(english), keyed_attributes(localized)
        reviewed = POI_REVIEW.get(name, {})
        for key in sorted(eng.keys() & chn.keys()):
            original, original_attr = eng[key]
            target, attr = chn[key]
            old = target.get(attr)
            source = original.get(original_attr)
            if key in reviewed:
                replace(target, old, reviewed[key], "POI titles and documents", attr)
            elif key[0] in COMMENTARY_TITLES and attr in ("displayName", "textHead"):
                replace(target, old, COMMENTARY_TITLES[key[0]], "Character and setting terminology",
                        attr, check_markup=False)
            else:
                replace(target, old, glossary(source, old), "Character and setting terminology", attr)
        # Commentary detail headers have their own field, separate from list titles.
        for (item_id, attr), (item, _) in chn.items():
            if attr != "textHead" or not item_id.startswith(("DEV_POI_", "CH1_dev_com_")):
                continue
            title = item.get("displayName", "")
            old = item.get(attr)
            if not re.search("[一-鿿]", title):
                raise ValueError(f"Untranslated commentary title: {item_id}")
            if r"\n" in old:
                title = title.replace(" - ", r" -\n", 1)
            replace(item, old, title, "Commentary headers", attr)
    elif mode in ("TriviaPuzzleManager", "JournalismPuzzle"):
        eng, chn = tree_leaves(english), tree_leaves(localized)
        ve = tree_leaves(vr_english) if vr_english is not None else {}
        vz = tree_leaves(vr_chinese) if vr_chinese is not None else {}
        suffix = name.rsplit("_", 1)[-1]
        for key in sorted(eng.keys() & chn.keys()):
            old = chn[key].text or ""
            source = eng[key].text or ""
            if mode == "TriviaPuzzleManager":
                if key[0] != "triviaPuzzleQuestions":
                    continue
                new = TRIVIA.get(key[1:], old)
            else:
                if key[-1] not in ("completedTitle", "completedSubtitle", "completedBodyText",
                                   "displayedFileName", "newspaperText"):
                    continue
                override = EVIDENCE_FIXES.get((suffix, *key))
                if override is not None:
                    new = override
                elif old == source and source in EVIDENCE_LABELS:
                    new = EVIDENCE_LABELS[source]
                elif key in ve and key in vz and normalized(source) == normalized(ve[key].text)                         and port["compatible"](source, vz[key].text):
                    new = vz[key].text
                else:
                    new = glossary(source, old).replace("普利扎科", "幽灵秘警").replace("普里兹拉克", "幽灵秘警")
            replace(chn[key], old, new, "Puzzle and evidence text")
    return changes


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("pc", type=Path)
    parser.add_argument("vr", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    pc, vr = Bundle(args.pc), Bundle(args.vr)
    prefix, positions, texts, read = align_assets(pc)
    _, _, _, read_vr = align_assets(vr)
    origin, size, _ = pc.nodes[RESOURCE]
    extra = bytearray(bytes((-size) % 8))
    expected = {}
    stats = Counter()
    for name in sorted(texts):
        if not name.startswith("cmn_"):
            continue
        original, translated = read(name[4:]), read(name)
        if not original or not translated:
            continue
        obj, root, head, suffix = translated
        other_en = read_vr(name[4:]) if root.tag == "JournalismPuzzle" else None
        other_zh = read_vr(name) if other_en else None
        changes = edit(original[1], root, name, other_en[1] if other_en else None,
                       other_zh[1] if other_zh else None)
        if not changes:
            continue
        stats.update(changes)
        data = ET.tostring(root, encoding="utf-8", xml_declaration=True)
        asset = head + struct.pack("<I", len(data)) + data + bytes((-len(data)) % 4) + suffix
        new_offset = size + len(extra)
        struct.pack_into("<II", prefix, positions[obj.path_id], new_offset - len(prefix), len(asset))
        extra.extend(asset)
        extra.extend(bytes((-size - len(extra)) % 8))
        expected[name] = data

    assert len(expected) >= 12, stats
    assert COMMENTARY.keys() <= expected.keys(), "Missing developer commentary assets"
    struct.pack_into(">I", prefix, 4, size + len(extra))
    patch_bundle(pc, args.output, origin, size, prefix, extra)
    _, _, _, read_output = align_assets(Bundle(args.output))
    for name, data in expected.items():
        root = read_output(name)[1]
        assert ET.tostring(root, encoding="utf-8", xml_declaration=True) == data, name
    menu = keyed_rows(read_output("cmn_HardcodedStrings")[1])
    assert menu["DialogEngine92471408"].text == "霍普"
    assert menu["UIMainMenuPCControlsLocalization94194544"].text == "选择扒窃"
    for key, value in UI.items():
        assert menu[key].text == value, key
    for name, cues in REVIEWED_CUES.items():
        rendered = keyed_rows(read_output(name)[1])
        for key, text in cues.items():
            assert rendered[key].text == text, (name, key)
    for name, fields in POI_REVIEW.items():
        rendered = keyed_attributes(read_output(name)[1])
        for key, text in fields.items():
            element, attribute = rendered[key]
            assert element.get(attribute) == text, (name, key)
    cameras = {cam.get("GUID"): cam.text for cam in read_output("cmn_BioCamNames")[1]}
    assert set(CAMERA_LABELS) <= {cam.text for cam in read("BioCamNames")[1]}
    for cam in read("BioCamNames")[1]:
        if cam.text in CAMERA_LABELS:
            assert cameras[cam.get("GUID")] == CAMERA_LABELS[cam.text], cam.text
    for item in read_output("cmn_EnvDataStrings")[1]:
        if item.get("id", "").startswith(("DEV_POI_", "CH1_dev_com_")):
            assert item.get("textHead").replace(r"\n", " ") == item.get("displayName"), item.get("id")
    # All non-display values in the four puzzle XML files must remain identical.
    for name in expected:
        before = read(name)[1]
        if before.tag not in ("TriviaPuzzleManager", "JournalismPuzzle"):
            continue
        after = read_output(name)[1]
        def non_display(root):
            return {k: e.text for k, e in tree_leaves(root).items()
                    if not (root.tag == "TriviaPuzzleManager" and k[0] == "triviaPuzzleQuestions")
                    and k[-1] not in ("completedTitle", "completedSubtitle", "completedBodyText",
                                      "displayedFileName", "newspaperText")}
        assert non_display(before) == non_display(after), name
    print(json.dumps({"changed_assets": len(expected), "fields": stats}, ensure_ascii=False))


if __name__ == "__main__":
    main()
