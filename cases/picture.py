"""核查经历卷实际给图的文件结构、尺寸和隐藏题签风险，不改写原图像素。"""
from pathlib import Path
import struct
import zlib


def png_dimensions(stream):
    if stream.read(8) != b"\x89PNG\r\n\x1a\n":
        raise ValueError("PNG 文件头损坏")
    size = None
    has_image = False
    while True:
        header = stream.read(8)
        if len(header) != 8:
            raise ValueError("PNG 文件缺结尾")
        length, name = struct.unpack(">I4s", header)
        if name not in {b"IHDR", b"IDAT", b"IEND", b"PLTE", b"tRNS", b"pHYs", b"gAMA",
                        b"sRGB", b"cHRM", b"bKGD", b"sBIT"}:
            raise ValueError("PNG 含未准入的附加信息 " + repr(name))
        if not size and name != b"IHDR":
            raise ValueError("PNG 缺尺寸段")
        crc = zlib.crc32(name)
        if name == b"IHDR":
            if length != 13 or size:
                raise ValueError("PNG 尺寸段损坏")
            dimensions = stream.read(13)
            if len(dimensions) != 13:
                raise ValueError("PNG 头截断")
            size = list(struct.unpack(">II", dimensions[:8]))
            crc = zlib.crc32(dimensions, crc)
            length = 0
        if name == b"IDAT" and length:
            has_image = True
        if name == b"IEND" and length:
            raise ValueError("PNG 非空结束段")
        while length:
            part = stream.read(min(65536, length))
            if not part:
                raise ValueError("PNG 数据截断")
            crc = zlib.crc32(part, crc)
            length -= len(part)
        if stream.read(4) != struct.pack(">I", crc):
            raise ValueError("PNG 校验码错误")
        if name == b"IEND":
            if not has_image or stream.read(1):
                raise ValueError("PNG 缺有效图像或结尾异常")
            return size


def jpeg_dimensions(stream):
    # 单张已登记题图至多 1.5 MB，逐幅读取。跳过转义字节，覆盖渐进式图的多个扫描段。
    data = stream.read(1500001)
    if len(data)>1500000 or not data.startswith(b"\xff\xd8"):
        raise ValueError("JPEG 大小或文件头异常")
    pos = 2
    size = None
    scanning = False
    scans = 0
    while pos < len(data):
        if scanning:
            pos = data.find(b"\xff", pos)
            if pos < 0:
                break
        if data[pos:pos+1] != b"\xff":
            raise ValueError("JPEG 标记边界异常")
        while data[pos:pos+1] == b"\xff":
            pos += 1
        if pos == len(data):
            break
        marker = data[pos]
        pos += 1
        if scanning and (marker == 0 or 0xd0 <= marker <= 0xd7):
            continue
        scanning = False
        if marker == 0xd9:
            if pos != len(data) or not scans or not size:
                raise ValueError("JPEG 结尾异常")
            return size
        length = int.from_bytes(data[pos:pos+2], "big")
        if length < 2 or pos + length > len(data):
            raise ValueError("JPEG 数据段截断")
        label = data[pos+2:pos+min(length, 16)]
        if 0xe0 <= marker <= 0xef or marker == 0xfe:
            standard = (
                (marker == 0xe0 and label.startswith(b"JFIF\x00") and length == 16)
                or (marker == 0xe2 and label.startswith(b"ICC_PROFILE\x00"))
                or (marker == 0xee and label.startswith(b"Adobe") and length == 14)
            )
            if not standard:
                raise ValueError("JPEG 含批注、题签或非标准元数据 " + hex(marker))
        if marker in (0xc0, 0xc1, 0xc2):
            if length < 8 or size:
                raise ValueError("JPEG 尺寸段损坏或重复")
            height, width = struct.unpack(">HH", data[pos+3:pos+7])
            size = [width, height]
        if marker == 0xda:
            scans += 1
            scanning = True
        pos += length
    raise ValueError("JPEG 缺结束标记")


def check_material(path: Path, extraction: dict):
    with path.open("rb") as stream:
        if path.suffix == ".jpg":
            dimensions = jpeg_dimensions(stream)
        elif path.suffix == ".png":
            dimensions = png_dimensions(stream)
        else:
            raise ValueError("经历卷材料格式异常")
    wanted = extraction.get("size") or extraction["xywh"][2:]
    if dimensions != wanted or min(dimensions) < 128:
        raise ValueError(f"{path.name} 题图尺寸与提取记录不符 {dimensions} / {wanted}")
    if "source_size" in extraction:
        x, y, width, height = extraction["xywh"]
        max_width, max_height = extraction["source_size"]
        if x < 0 or y < 0 or x+width > max_width or y+height > max_height:
            raise ValueError("提取范围超出原图")
    return dimensions
