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
    ("Farmhouse", "correctCombinations", "combination2", "completedSubtitle"):
        "幽灵秘警大卫·鲍文私下经营色情生意",
    ("Farmhouse", "printItems", "item0", "newspaperText"):
        "“要是特雷格拉左夫真像看起来那么疯，我就走人。”",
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


def glossary(english, chinese):
    result = chinese
    name_count = len(HOPE.findall(english))
    if name_count and chinese.count("希望") == name_count:
        result = result.replace("希望", "霍普")
    if "Metamorphosis" in english and "The Metamorphosis" not in english             and re.search(r"\b(?:in|inside|into|to|of|from|at) Metamorphosis\b", english):
        result = result.replace("变形记", "蜕变城")
    return result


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
    elif mode in ("BaseItemCollection", "EnvDataStringsCollection"):
        eng, chn = keyed_attributes(english), keyed_attributes(localized)
        for key in sorted(eng.keys() & chn.keys()):
            original, original_attr = eng[key]
            target, attr = chn[key]
            old = target.get(attr)
            source = original.get(original_attr)
            if key[0] in COMMENTARY_TITLES and attr in ("displayName", "textHead"):
                replace(target, old, COMMENTARY_TITLES[key[0]], "Character and setting terminology",
                        attr, check_markup=False)
            else:
                replace(target, old, glossary(source, old), "Character and setting terminology", attr)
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
    struct.pack_into(">I", prefix, 4, size + len(extra))
    patch_bundle(pc, args.output, origin, size, prefix, extra)
    _, _, _, read_output = align_assets(Bundle(args.output))
    for name, data in expected.items():
        root = read_output(name)[1]
        assert ET.tostring(root, encoding="utf-8", xml_declaration=True) == data, name
    menu = keyed_rows(read_output("cmn_HardcodedStrings")[1])
    assert menu["DialogEngine92471408"].text == "霍普"
    assert menu["UIMainMenuPCControlsLocalization94194544"].text == "选择扒窃"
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
