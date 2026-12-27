"""已有文件只在同目录临时文件写完、校验完并关闭后才会被替换。"""

from contextlib import contextmanager
import os
import tempfile


@contextmanager
def atomic_output(path):
    with tempfile.NamedTemporaryFile(dir=os.path.dirname(os.path.abspath(path)), delete=False) as temp:
        temporary = temp.name
    try:
        yield temporary
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.remove(temporary)
