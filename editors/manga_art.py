"""漫画卡插图的网点、金箔与图片缓存。"""


_MANGA_CARD_W = 1626
_MANGA_CARD_H = 2370


# 卡图「漫画」模式：上世纪黑白漫画质感
# ---------------------------------------------------------------------------
# 按官方漫画版卡片的画风归纳：纯黑白；大面积留白；粗而连贯的墨线勾边；
# 中间调用 45° 网点表现，暗处网点更大（渐变）；最暗处实心涂黑。步骤：
#   1. 灰度 + 自动对比度，两次中值滤波 + 轻微模糊，压掉照片式的细碎纹理；
#   2. 按这张图自己的亮度分布分层：最暗 12% 涂黑、接下来 38% 铺网点、其余留白，
#      层级图再做众数滤波，让每块区域干净成片；
#   3. XDoG（高斯差分）抽墨线，模糊后重新二值化成圆润的粗线，去掉孤立噪点；
#   4. 网点区内点的大小随亮度连续变化（调幅网点），最后叠上墨线。
# 在不超过 _MANGA_TONE_WORK_SIZE 的边长上计算（约 1 秒），结果按卡图缓存。
_MANGA_TONE = {
    "shares": (0.12, 0.16, 0.22),   # 涂黑 / 浓网点 / 淡网点 各占画面的比例，其余留白
    "line_thresh": 0.008,
    "region": 9,                    # 众数滤波尺寸（区域平整度）
    "tone_range": (0.08, 0.48),     # 网点覆盖率：最亮的网点区 ~ 最暗的网点区
    "pitch_div": 75.0,              # 网点间距 = 边长 / 75
}
_MANGA_TONE_WORK_SIZE = 1240
_MANGA_TONE_CACHE = {}
_MANGA_TONE_CACHE_LIMIT = 6


def _manga_screentone(image):
    """PIL 图（正方形）→ 黑白漫画网点风格的 PIL 'L' 图。"""
    import numpy as np
    from PIL import Image as _Image
    from PIL import ImageFilter, ImageOps

    def blur(a, sigma):
        img = _Image.fromarray(np.clip(a * 255, 0, 255).astype(np.uint8))
        return np.asarray(img.filter(ImageFilter.GaussianBlur(sigma))).astype(np.float32) / 255.0

    geo = _MANGA_TONE
    gray = ImageOps.autocontrast(image.convert("L"), cutoff=1)
    w, h = gray.size
    pitch = max(4.0, w / geo["pitch_div"])
    flat_img = gray.filter(ImageFilter.MedianFilter(5)).filter(ImageFilter.MedianFilter(5))
    flat = blur(np.asarray(flat_img).astype(np.float32) / 255.0, w / 400.0)

    b, d, l = geo["shares"]
    t_black, t_dense, t_light = np.quantile(flat, [b, b + d, b + d + l])
    levels = np.full((h, w), 3, np.uint8)
    levels[flat < t_light] = 2
    levels[flat < t_dense] = 1
    levels[flat < t_black] = 0
    levels = np.asarray(_Image.fromarray(levels * 60).filter(ImageFilter.ModeFilter(geo["region"]))).astype(np.uint8) // 60

    s = max(0.8, w / 500.0)
    dog = blur(flat, s) - 0.99 * blur(flat, s * 1.6)
    soft = blur((dog < -geo["line_thresh"]).astype(np.float32), max(0.6, w / 900.0))
    lines = np.asarray(_Image.fromarray(((soft > 0.32) * 255).astype(np.uint8)).filter(ImageFilter.MedianFilter(3))) > 127

    lo, hi = geo["tone_range"]
    darkness = np.clip((t_light - flat) / max(1e-4, t_light - t_black), 0, 1)
    coverage = np.clip(lo + (hi - lo) * darkness, 0, 0.78)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    angle = np.deg2rad(45.0)
    u = (xx * np.cos(angle) + yy * np.sin(angle)) / pitch
    v = (-xx * np.sin(angle) + yy * np.cos(angle)) / pitch
    du, dv = u - np.round(u), v - np.round(v)
    dots = np.sqrt(du * du + dv * dv) < np.sqrt(coverage / np.pi)

    white = np.ones((h, w), dtype=bool)
    white[levels == 0] = False
    white[(levels >= 1) & (levels <= 2) & dots] = False
    white[lines] = False
    return _Image.fromarray((white * 255).astype(np.uint8))


# ---------------------------------------------------------------------------
# 卡图「特典卡」模式：仿「决斗王之证」（高桥和希原画展特典，金箔加工）
# ---------------------------------------------------------------------------
# 照片放大观察：
#   * 卡面是哑光的卡其金，带细密金沙颗粒和零星闪点（不是拉丝）；
#   * 卡图是「浮雕烫金」：以原图明暗当作高度做浮雕光照，线条像凸起的金属，
#     有受光高光和背光阴影；暗部近黑，亮部是有金属反射的亮金；
#   * 镭射是大范围柔和的彩虹色块，落在卡图的金属亮部。
_MANGA_TOKUTEN = {
    "stock": (160, 140, 92),        # 卡面金色（照片实测约 153,134,88）
    "dark": (22, 18, 10),           # 卡图暗部墨色
    "gold_lo": (128, 98, 38),       # 烫金背光处
    "gold_hi": (242, 208, 112),     # 烫金受光处
    "relief": 28.0,                 # 浮雕起伏（越小越立体）
    "groove": 0.55,                 # 墨线刻成凹槽的深度
    "grain": 1.0,                   # 卡面金沙颗粒强度
    "holo": 0.65,                   # 彩虹镭射强度
}
_MANGA_TOKUTEN_CACHE = {}


def _manga_np_to_qimage(np, rgb):
    from PyQt5.QtGui import QImage

    rgb = np.ascontiguousarray(np.clip(rgb, 0, 255).astype(np.uint8))
    h, w = rgb.shape[:2]
    return QImage(rgb.tobytes(), w, h, w * 3, QImage.Format_RGB888).copy()


def _manga_qimage_to_np(np, image):
    from PyQt5.QtGui import QImage

    image = image.convertToFormat(QImage.Format_RGB888)
    pointer = image.constBits()
    pointer.setsize(image.byteCount())
    rows = np.frombuffer(pointer, np.uint8).reshape(image.height(), image.bytesPerLine())
    return rows[:, :image.width() * 3].reshape(image.height(), image.width(), 3).astype(np.float32)


def _manga_np_blur(np, a, sigma):
    from PIL import Image as _Image
    from PIL import ImageFilter

    img = _Image.fromarray(np.clip(a * 255, 0, 255).astype(np.uint8))
    return np.asarray(img.filter(ImageFilter.GaussianBlur(sigma))).astype(np.float32) / 255.0


def _manga_tokuten_gold(width, height):
    """哑光金沙卡面（按尺寸缓存；最多按标准卡宽生成，高清导出时由绘制放大）。"""
    if width > _MANGA_CARD_W:
        height = max(1, int(round(height * _MANGA_CARD_W / float(width))))
        width = _MANGA_CARD_W
    key = ("gold", width, height, _MANGA_TOKUTEN["stock"], _MANGA_TOKUTEN.get("grain"))
    cached = _MANGA_TOKUTEN_CACHE.get(key)
    if cached is not None:
        return cached
    import numpy as np

    rng = np.random.default_rng(3)
    base = np.array(_MANGA_TOKUTEN["stock"], np.float32)
    grain = _manga_np_blur(np, np.clip(rng.normal(0, 1, (height, width)).astype(np.float32) * 0.18 + 0.5, 0, 1), 0.9) - 0.5
    spark = _manga_np_blur(np, (rng.random((height, width)) > 0.993).astype(np.float32), 0.8) * 3.0
    yy, xx = np.mgrid[0:height, 0:width].astype(np.float32)
    sheen = 0.06 * np.sin((xx / width * 0.9 + yy / height * 0.6) * np.pi)
    amount = _MANGA_TOKUTEN.get("grain", 1.0)
    t = 1.0 + grain * 0.9 * amount + sheen + spark * 0.45 * amount
    image = _manga_np_to_qimage(np, base[None, None] * t[..., None])
    _MANGA_TOKUTEN_CACHE[key] = image
    return image


def _manga_tokuten_art_qimage(art_image, source, target_size, art_key):
    """卡图 → 浮雕烫金 + 柔和彩虹镭射（按卡图与尺寸缓存）。"""
    import numpy as np
    from PIL import Image as _Image
    from PIL import ImageOps

    geo = _MANGA_TOKUTEN
    size = int(min(_MANGA_TONE_WORK_SIZE, max(64, round(target_size))))
    key = ("art", art_key, size, tuple(sorted(geo.items())))
    cached = _MANGA_TOKUTEN_CACHE.get(key)
    if cached is not None:
        return cached
    crop = art_image.copy(int(source.x()), int(source.y()), int(source.width()), int(source.height()))
    pil = _Image.fromarray(_manga_qimage_to_np(np, crop).astype(np.uint8)).resize((size, size), _Image.LANCZOS)
    g = np.asarray(ImageOps.autocontrast(pil.convert("L"), cutoff=1)).astype(np.float32) / 255.0

    # 浮雕光照：明暗当高度，墨线（高斯差分）再刻成凹槽，光从左上方来。
    # 凹槽两侧一边受光一边背光，形成照片上那种刻进金属里的锐利线纹。
    base_h = _manga_np_blur(np, g, max(0.6, size / 900.0))
    s1 = max(0.8, size / 520.0)
    dog = _manga_np_blur(np, g, s1) - _manga_np_blur(np, g, s1 * 1.6)
    groove = np.clip(-dog * 25.0, 0, 1)
    height = base_h - geo["groove"] * _manga_np_blur(np, groove, max(0.6, size / 1000.0))
    gy, gx = np.gradient(height * (size / geo["relief"]))
    nz = 1.0 / np.sqrt(gx * gx + gy * gy + 1.0)
    nx, ny = -gx * nz, -gy * nz
    lx, ly, lz = -0.5, -0.6, 0.62
    diffuse = np.clip(nx * lx + ny * ly + nz * lz, 0, 1)
    hx, hy, hz = lx, ly, lz + 1.0
    hn = np.sqrt(hx * hx + hy * hy + hz * hz)
    spec = np.clip((nx * hx + ny * hy + nz * hz) / hn, 0, 1) ** 40

    gold_lo, gold_hi = np.array(geo["gold_lo"], np.float32), np.array(geo["gold_hi"], np.float32)
    lum = np.clip(0.35 + 0.75 * diffuse, 0, 1.2)[..., None]
    foil = gold_lo + (gold_hi - gold_lo) * np.clip(lum * (0.55 + 0.45 * g[..., None]), 0, 1)

    # 大范围柔和彩虹
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32) / size
    # 照片上的镭射以暖色为主：红 → 橙 → 黄 → 绿，在这段色相里来回渐变（不转满一圈）
    sweep = 0.5 + 0.5 * np.sin((0.55 * xx + 0.35 * yy) * 2.0 * np.pi + 0.15 * np.sin(xx * 5.0 + yy * 3.0))
    hue = 0.97 + 0.32 * sweep
    hue = hue % 1.0
    k = np.stack([(hue * 6 + n) % 6 for n in (5, 3, 1)], -1)
    rainbow = 255.0 * (1 - np.clip(np.minimum(k, 4 - k), 0, 1))
    patch = np.clip(np.sin(xx * 3.1 + 0.6) * np.cos(yy * 2.3 - 0.4) * 0.5 + 0.5, 0, 1)
    hmask = (geo["holo"] * patch)[..., None] * np.clip(g * 1.4, 0, 1)[..., None]
    foil = foil * (1 - hmask * 0.5) + (foil * 0.45 + rainbow * 0.55) * hmask * 0.5
    foil = foil + 255.0 * spec[..., None] * 0.75

    metal = (np.clip((g - 0.12) / 0.75, 0, 1) ** 0.8)[..., None]
    out = np.array(geo["dark"], np.float32) * (1 - metal) + foil * metal
    image = _manga_np_to_qimage(np, out)
    _MANGA_TOKUTEN_CACHE[key] = image
    while len(_MANGA_TOKUTEN_CACHE) > 12:
        _MANGA_TOKUTEN_CACHE.pop(next(iter(_MANGA_TOKUTEN_CACHE)))
    return image


def _manga_screentone_qimage(art_image, source, target_size, art_key):
    """裁成正方形的卡图 → 漫画网点 QImage（按卡图与尺寸缓存）。"""
    from PIL import Image as _Image
    from PyQt5.QtGui import QImage

    work = int(min(_MANGA_TONE_WORK_SIZE, max(64, round(target_size))))
    key = (art_key, work, tuple(sorted(_MANGA_TONE.items())))
    cached = _MANGA_TONE_CACHE.get(key)
    if cached is None:
        crop = art_image.copy(int(source.x()), int(source.y()), int(source.width()), int(source.height()))
        crop = crop.convertToFormat(QImage.Format_RGB888)
        pointer = crop.constBits()
        pointer.setsize(crop.byteCount())
        pil = _Image.frombuffer("RGB", (crop.width(), crop.height()), bytes(pointer), "raw", "RGB",
                                crop.bytesPerLine(), 1)
        pil = pil.resize((work, work), _Image.LANCZOS)
        result = _manga_screentone(pil)
        data = result.tobytes()
        cached = QImage(data, work, work, work, QImage.Format_Grayscale8).copy()
        _MANGA_TONE_CACHE[key] = cached
        while len(_MANGA_TONE_CACHE) > _MANGA_TONE_CACHE_LIMIT:
            _MANGA_TONE_CACHE.pop(next(iter(_MANGA_TONE_CACHE)))
    return cached
