import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import struct
import xml.etree.ElementTree as ET

import lz4.block
from UnityPy.files.ObjectReader import ObjectReader
from UnityPy.files.SerializedFile import SerializedFile
from UnityPy.streams import EndianBinaryReader

from bundle import Bundle


RESOURCE = "resources.assets"
LANGUAGE = "cmn_"
MARKUP = re.compile(r"\{[^{}]+\}|\[[^\[\]]*\]|<[^<>]+>|%[a-zA-Z]|\\[a-zA-Z]")
HAN = re.compile(r"[\u3400-\u9fff]")
PORTABLE_FIELDS = {"displayName", "description", "textHead", "textSubHead",
                   "textBody", "textNumber", "textDate", "textVolume"}


def normalized(text):
    return " ".join((text or "").split())


def compatible(english, candidate):
    return (HAN.search(candidate or "") and
            Counter(MARKUP.findall(english or "")) == Counter(MARKUP.findall(candidate or "")))


def align_assets(bundle):
    owner, size, _ = bundle.nodes[RESOURCE]
    metadata_end = struct.unpack_from(">I", bundle.read(owner, 16), 12)[0]
    prefix = bytearray(bundle.read(owner, metadata_end))
    positions = {}
    original = ObjectReader.__dict__["from_reader"]

    def track(cls, f, reader):
        at = (reader.Position + 3) & ~3
        obj = original.__get__(None, cls)(f, reader)
        assert f.header.version in (17, 18, 19, 20, 21) and not f.big_id_enabled
        assert struct.unpack_from("<II", prefix, at + 8) == (
            obj.byte_start - metadata_end, obj.byte_size)
        positions[obj.path_id] = at + 8
        return obj

    ObjectReader.from_reader = classmethod(track)
    try:
        assets = SerializedFile(EndianBinaryReader(bytes(prefix)), name=RESOURCE)
    finally:
        ObjectReader.from_reader = original

    assert assets.header.file_size == size
    texts = {}
    for obj in assets.objects.values():
        if obj.type.name != "TextAsset":
            continue
        raw = bundle.read(owner + obj.byte_start, min(256, obj.byte_size))
        length = struct.unpack_from("<I", raw)[0]
        if 0 < length <= len(raw) - 4:
            name = raw[4:4 + length].decode("utf-8")
            texts.setdefault(name, []).append(obj)

    def xml(name):
        objects = texts.get(name, ())
        if len(objects) != 1:
            return None
        obj = objects[0]
        raw = bundle.read(owner + obj.byte_start, obj.byte_size)
        name_end = (4 + len(name.encode("utf-8")) + 3) & ~3
        length = struct.unpack_from("<I", raw, name_end)[0]
        start = name_end + 4
        end = start + length
        aligned_end = (end + 3) & ~3
        try:
            root = ET.fromstring(raw[start:end])
        except ET.ParseError:
            return None
        return obj, root, raw[:name_end], raw[aligned_end:]

    return prefix, positions, texts, xml


def keyed_rows(root):
    if root.tag == "HardcodedStrings":
        return {elem.attrib["ID"]: elem for elem in root.iter("LOCString")}
    if root.tag == "DialogCueSheetData":
        rows = {}
        for variant in root.iter("DialogVarientData"):
            cue = variant.findtext("AudioCueName")
            for index, subtitle in enumerate(variant.findall("./Subtitles/Subtitle")):
                key = (cue, index, subtitle.findtext("ID"))
                text = subtitle.find("Text")
                if text is not None:
                    rows[key] = text
        return rows
    if root.tag == "MapLabels":
        return {(elem.get("guid"), elem.get("scene")): elem for elem in root.findall("Element")}
    return {}


def keyed_attributes(root):
    tag = {"BaseItemCollection": "BaseItem", "EnvDataStringsCollection": "EnvDataString"}[root.tag]
    return {(elem.get("id"), attr): (elem, attr)
            for elem in root.iter(tag) for attr in PORTABLE_FIELDS if attr in elem.attrib}


def tree_leaves(root, path=()):
    rows = {}
    if not len(root):
        rows[path] = root
    else:
        count = Counter(child.tag for child in root)
        if all(value == 1 for value in count.values()):
            for child in root:
                rows.update(tree_leaves(child, path + (child.tag,)))
    return rows


def merge(pc_en, vr_en, pc_zh, vr_zh):
    if len({root.tag for root in (pc_en, vr_en, pc_zh, vr_zh)}) != 1:
        return Counter()
    mode = pc_zh.tag
    use_attributes = mode in ("BaseItemCollection", "EnvDataStringsCollection")
    if use_attributes:
        mapper = keyed_attributes
    elif mode in ("characters", "abilities", "BioCams"):
        mapper = tree_leaves
    elif mode in ("HardcodedStrings", "DialogCueSheetData", "MapLabels"):
        mapper = keyed_rows
    else:
        return Counter()
    pe, ve, pz, vz = (mapper(root) for root in (pc_en, vr_en, pc_zh, vr_zh))
    stats = Counter()
    for key in pz.keys() & vz.keys() & pe.keys() & ve.keys():
        if use_attributes:
            original, source, existing, new = (rows[key][0].get(rows[key][1]) for rows in (pe, ve, pz, vz))
        else:
            original, source, existing, new = (rows[key].text for rows in (pe, ve, pz, vz))
        if not normalized(original) or normalized(original) != normalized(source):
            stats["english_differs"] += 1
            continue
        if normalized(existing) == normalized(new):
            stats["same"] += 1
            continue
        if not compatible(original, new):
            stats["format_or_missing_translation"] += 1
            continue
        if use_attributes:
            element, attr = pz[key]
            element.set(attr, new)
        else:
            pz[key].text = new
        stats["changed"] += 1
    return stats


def create_edits(pc, vr):
    prefix, positions, pc_texts, pc_xml = align_assets(pc)
    _, _, vr_texts, vr_xml = align_assets(vr)
    origin, old_size, _ = pc.nodes[RESOURCE]
    metadata_end = len(prefix)
    extra = bytearray(bytes((-old_size) % 8))
    expected = {}
    totals = Counter()
    by_category = {}
    for name in sorted(pc_texts.keys() & vr_texts.keys()):
        if not name.startswith(LANGUAGE):
            continue
        en = name[len(LANGUAGE):]
        values = (pc_xml(en), vr_xml(en), pc_xml(name), vr_xml(name))
        if not all(values):
            continue
        (obj, root, pre, suffix) = values[2]
        stats = merge(*(entry[1] for entry in values))
        by_category.setdefault(root.tag, Counter()).update(stats)
        totals.update(stats)
        if not stats["changed"]:
            continue
        data = ET.tostring(root, encoding="utf-8", xml_declaration=True)
        asset = pre + struct.pack("<I", len(data)) + data + bytes((-len(data)) % 4) + suffix
        at = old_size + len(extra)
        struct.pack_into("<II", prefix, positions[obj.path_id], at - metadata_end, len(asset))
        extra.extend(asset)
        extra.extend(bytes((-len(extra) - old_size) % 8))
        expected[name] = hashlib.sha256(data).hexdigest()
    assert totals["changed"] > 7000 and len(expected) > 100, totals
    struct.pack_into(">I", prefix, 4, old_size + len(extra))
    return origin, old_size, prefix, extra, expected, by_category


def patch_bundle(source, destination, origin, size, prefix, extra):
    positions = source.offsets
    end = origin + size
    head = origin + len(prefix)
    blocks = []
    source.f.seek(0)
    header_end = source.header_end
    header = source.f.read(header_end)
    output = destination.open("xb")
    with output:
        def write_block(data):
            for start in range(0, len(data), 128 * 1024):
                chunk = data[start:start + 128 * 1024]
                zipped = lz4.block.compress(chunk, store_size=False)
                if len(zipped) >= len(chunk):
                    zipped, flag = chunk, 0
                else:
                    flag = 2
                output.write(zipped)
                blocks.append((len(chunk), len(zipped), flag))

        output.write(header[:header_end])
        output.write(bytes(20))
        inserted = False
        for i, (physical, comp, raw_size, flag) in enumerate(source.blocks):
            left, right = positions[i], positions[i] + raw_size
            if (left < head and right > origin) or (left <= end < right):
                data = bytearray(source.block(i))
                lo, hi = max(left, origin), min(right, head)
                if lo < hi:
                    data[lo-left:hi-left] = prefix[lo-origin:hi-origin]
                if left <= end < right:
                    cut = end - left
                    write_block(data[:cut])
                    write_block(extra)
                    write_block(data[cut:])
                    inserted = True
                else:
                    write_block(data)
            else:
                source.f.seek(physical)
                output.write(source.f.read(comp))
                blocks.append((raw_size, comp, flag))
        if not inserted:
            assert positions[-1] + source.blocks[-1][2] == end
            write_block(extra)
        index = bytearray(16) + struct.pack(">I", len(blocks))
        for info in blocks:
            index.extend(struct.pack(">IIH", *info))
        index.extend(struct.pack(">I", len(source.nodes)))
        for name, (offset, node_size, flag) in source.nodes.items():
            if name == RESOURCE:
                node_size += len(extra)
            elif offset >= end:
                offset += len(extra)
            index.extend(struct.pack(">QQI", offset, node_size, flag))
            index.extend(name.encode("utf-8") + b"\0")
        compressed = lz4.block.compress(bytes(index), store_size=False)
        output.write(compressed)
        total = output.tell()
        output.seek(header_end)
        output.write(struct.pack(">QIII", total, len(compressed), len(index), 0xC2))


def verify(pc, patched, expected, size_delta):
    _, _, _, xml = align_assets(Bundle(patched))
    for name, expected_hash in expected.items():
        obj, root, prefix, suffix = xml(name)
        serialized = ET.tostring(root, encoding="utf-8", xml_declaration=True)
        assert hashlib.sha256(serialized).hexdigest() == expected_hash, name
    assert xml("cmn_HardcodedStrings")[1].find(".//LOCString[@ID='UIMainMenuOptions29220942']").text == "字幕"
    result = Bundle(patched)
    assert result.nodes.keys() == pc.nodes.keys()
    for name, (offset, size, _) in pc.nodes.items():
        new_offset, new_size, _ = result.nodes[name]
        if name == RESOURCE:
            assert new_size == size + size_delta
        elif size:
            assert new_size == size
            length = min(4096, size)
            for pos in (0, size // 2, size - length):
                count = min(length, size - pos)
                assert pc.read(offset+pos, count) == result.read(new_offset+pos, count), name


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("pc", type=Path)
    parser.add_argument("vr", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    pc, vr = Bundle(args.pc), Bundle(args.vr)
    origin, size, prefix, extra, expected, stats = create_edits(pc, vr)
    print(json.dumps({"changed_assets": len(expected), "text": stats}, ensure_ascii=False), flush=True)
    patch_bundle(pc, args.output, origin, size, prefix, extra)
    verify(pc, args.output, expected, len(extra))
    print("Verified transplanted text and bundle layout.", flush=True)


if __name__ == "__main__":
    main()
