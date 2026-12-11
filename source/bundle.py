from bisect import bisect_right
from functools import lru_cache
import struct

import lz4.block


def read_c_string(stream):
    value = bytearray()
    while True:
        char = stream.read(1)
        if not char:
            raise EOFError("Unterminated UnityFS string")
        if char == b"\0":
            return value.decode("utf-8")
        value.extend(char)


class Bundle:
    def __init__(self, path):
        self.f = path.open("rb")
        stream = self.f
        signature = read_c_string(stream)
        version, = struct.unpack(">I", stream.read(4))
        read_c_string(stream)
        engine = read_c_string(stream)
        self.header_end = stream.tell()
        size, index_compressed, index_size, self.flags = struct.unpack(">QIII", stream.read(20))
        if (signature, version) != ("UnityFS", 6) or self.flags not in (0x43, 0xC2):
            raise ValueError(f"Unsupported UnityFS layout: {signature}, {version}, {self.flags:#x}")
        if size != path.stat().st_size:
            raise ValueError(f"Invalid UnityFS file size: {path}")
        data_offset = stream.tell()
        if self.flags & 0x80:
            stream.seek(size - index_compressed)
        directory = decompress(stream.read(index_compressed), index_size, self.flags)
        if not self.flags & 0x80:
            data_offset = stream.tell()

        cursor = 20
        block_count, = struct.unpack_from(">I", directory, 16)
        self.blocks = []
        self.offsets = []
        offset = 0
        for _ in range(block_count):
            raw_size, compressed_size, flags = struct.unpack_from(">IIH", directory, cursor)
            self.offsets.append(offset)
            self.blocks.append((data_offset, compressed_size, raw_size, flags))
            cursor += 10
            offset += raw_size
            data_offset += compressed_size

        node_count, = struct.unpack_from(">I", directory, cursor)
        cursor += 4
        self.nodes = {}
        for _ in range(node_count):
            start, length, flags = struct.unpack_from(">QQI", directory, cursor)
            cursor += 20
            end = directory.index(0, cursor)
            name = directory[cursor:end].decode("utf-8")
            self.nodes[name] = (start, length, flags)
            cursor = end + 1
        print(path, engine, size, hex(self.flags), flush=True)

    @lru_cache(maxsize=64)
    def block(self, index):
        offset, compressed_size, raw_size, flags = self.blocks[index]
        self.f.seek(offset)
        return decompress(self.f.read(compressed_size), raw_size, flags)

    def read(self, offset, length):
        chunks = []
        index = bisect_right(self.offsets, offset) - 1
        while length:
            block = self.block(index)
            start = offset - self.offsets[index]
            count = min(length, len(block) - start)
            if count <= 0:
                raise EOFError("UnityFS read extends beyond a block")
            chunks.append(block[start:start + count])
            offset += count
            length -= count
            index += 1
        return b"".join(chunks)


def decompress(data, raw_size, flags):
    method = flags & 63
    if method == 0:
        if len(data) != raw_size:
            raise EOFError("Incomplete uncompressed UnityFS block")
        return data
    if method in (2, 3):
        return lz4.block.decompress(data, uncompressed_size=raw_size)
    raise ValueError(f"Unsupported UnityFS compression method: {method}")
