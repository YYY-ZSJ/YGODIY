"""桌面主题的颜色。卡片、卡图和导出用的画布不读取这里的设置。"""
from dataclasses import dataclass


@dataclass(frozen=True)
class Theme:
    name: str
    detail: str
    base: str
    paper: str
    surface: str
    line: str
    ink: str
    muted: str
    soft: str
    accent: str
    primary: str
    pressed: str
    bar: str
    glow: str
    on_bar: str
    foil: str
    mat: str
    light: str
    on_mat: str
    heart: str
    on_heart: str
    disabled: str = "#8793a8"
    success: str = "#22663e"
    warning: str = "#925500"
    error: str = "#b3261e"
    trouble: str = "#ffe9e8"


WORKSHOP = Theme(
    "星轨工坊", "靛蓝与香槟金",
    base="#f1f2f8", paper="#ffffff", surface="#f7f8fd", line="#d8ddeb",
    ink="#252a46", muted="#5d6682", soft="#eaeafc", accent="#4943a0",
    primary="#554db7", pressed="#40389e",
    bar="#151931", glow="#39366c", on_bar="#f5f3ff", foil="#ffdb95",
    mat="#181d39", light="#454579", on_mat="#f9dfad", heart="#ffda96", on_heart="#623417",
)
NIGHT = Theme(
    "霓虹决斗", "深色与电光青",
    base="#0e1322", paper="#191f33", surface="#212a42", line="#374460",
    ink="#e6edff", muted="#aabbd8", soft="#153951", accent="#69edfc",
    primary="#146c97", pressed="#195c83",
    bar="#0b1221", glow="#1d294e", on_bar="#d8f5ff", foil="#5ff5ff",
    mat="#081120", light="#193d61", on_mat="#7df6fe", heart="#ffafce", on_heart="#551839",
    disabled="#7f91ad", success="#79dfac", warning="#ffcf81", error="#ffa4aa", trouble="#592b3c",
)
DAY = Theme(
    "晴空简白", "现代浅色与湖蓝",
    base="#f3f6f9", paper="#ffffff", surface="#f6f9fc", line="#d5e0e8",
    ink="#192f43", muted="#536b81", soft="#e1f2fa", accent="#036d98",
    primary="#006f9c", pressed="#005a81",
    bar="#ffffff", glow="#f2f8fd", on_bar="#29455e", foil="#0078a2",
    mat="#e0ebf3", light="#f8fcff", on_mat="#346887", heart="#ffd9d5", on_heart="#9a2926",
)
BLOOM = Theme(
    "樱花物语", "粉紫渐变与动漫插画",
    base="#faf3f8", paper="#fffdff", surface="#fff6fb", line="#ebd8e8",
    ink="#402a48", muted="#785e7c", soft="#fce4ef", accent="#a1306b",
    primary="#b13b74", pressed="#972c67",
    bar="#533669", glow="#925388", on_bar="#fff5fc", foil="#ffcee0",
    mat="#ded0f7", light="#fff4f7", on_mat="#714673", heart="#ffe1aa", on_heart="#75374a",
)
THEMES = {"workshop": WORKSHOP, "night": NIGHT, "day": DAY, "bloom": BLOOM}


def theme_for(widget):
    """子窗口也沿用所属编辑器的配色。独立打开的工具使用默认色。"""
    window = widget.window()
    while window is not None:
        if hasattr(window, "desktop_theme"):
            return window.desktop_theme
        parent = window.parentWidget()
        window = parent.window() if parent is not None else None
    return WORKSHOP
