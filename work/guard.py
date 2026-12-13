"""只在项目内暂存，低空间时保持已有文件。"""
from pathlib import Path
import os, shutil, tempfile
import ctypes
ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / "work" / "cache"


def available():
    if os.name!="nt":
        return None
    info=(ctypes.c_uint64*8)()
    info[0]=64
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(info)):
        return None
    return info[2]//1048576


def enough(size=0):
    if shutil.disk_usage(ROOT).free<1536*1024**2 + size:
        raise OSError("项目所在盘空间不足，现有原件不作变更")
    mb=available()
    if mb is not None and mb<850:
        raise MemoryError("可用内存不足，保留进度")


def check_path(path):
    path=Path(path)
    if path.is_symlink() or path.resolve().parent!=CACHE:
        raise ValueError("保留文件仅限项目内一级缓存目录")
    return path


def publish(path,data):
    path=check_path(path)
    if not data:
        raise ValueError("空响应或空正文不写作资料")
    enough(len(data))
    with tempfile.NamedTemporaryFile(dir=CACHE,prefix="incoming_",suffix=".partial",delete=False) as temp:
        if temp.write(data)!=len(data):
            raise OSError("文件未写全")
        temp.flush()
        os.fsync(temp.fileno())
    local=check_path(temp.name)
    if local.stat().st_size!=len(data):
        raise OSError("中间文件长度不符")
    local.replace(path)

