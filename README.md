<p align="center">
  <img src="docs/images/banner.webp" width="100%" alt="YGODIY · 游戏王 DIY 制卡器">
</p>

<p align="center">
  <strong>游戏王 DIY 制卡器</strong><br>
  设计卡面，用中文积木生成 Lua，再把自己的卡带进 MDPro3 试牌。
</p>

<p align="center">
  <a href="#下载与安装"><strong>下载 4.5</strong></a> ·
  <a href="https://github.com/YYY-ZSJ/YGODIY/releases/tag/android-v1.0.0">安卓版</a> ·
  <a href="docs/快速上手.md">图文教程</a> ·
  <a href="docs/更新记录.md">更新记录</a>
</p>

<p align="center">
  <img src="docs/images/ocg.webp" width="29%" alt="巡星龙的 OCG 效果怪兽卡面"> &nbsp;
  <img src="docs/images/rush.webp" width="29%" alt="巡星龙的超速决斗卡面"> &nbsp;
  <img src="docs/images/manga.webp" width="29%" alt="巡星龙的黑白漫画卡面">
</p>

<p align="center">
  巡星龙 · OCG/TCG、超速决斗、漫画卡<br>
  <a href="https://github.com/YYY-ZSJ/YGODIY/raw/refs/heads/main/docs/examples/star-dragon.ydiy"><strong>下载可编辑的「巡星龙」工程</strong></a>
</p>

## 下载与安装

第一次使用，推荐下载 [**Windows 64 位安装向导**](https://github.com/YYY-ZSJ/YGODIY/releases/download/v4.5/YGODIY-4.5-Windows-x64-Setup.exe)。安装时自动下载高清图库，完整安装后可离线使用 14,401 张卡图。

| 版本 | 下载与使用 |
| --- | --- |
| 离线版 | 下载 [分卷一](https://github.com/YYY-ZSJ/YGODIY/releases/download/v4.5/YGODIY_4.5-Full.7z.001) 和 [分卷二](https://github.com/YYY-ZSJ/YGODIY/releases/download/v4.5/YGODIY_4.5-Full.7z.002)，放在同一文件夹。用 7-Zip 解压 `.001`，运行 `YGODIY_4.5.exe` |
| 便携版 | 解压 [主程序](https://github.com/YYY-ZSJ/YGODIY/releases/download/v4.5/YGODIY-4.5-Windows-x64.zip)，再把 [图库](https://github.com/YYY-ZSJ/YGODIY/releases/download/v4.5/YGODIY-4.5-HD-Art.zip) 解压到 `YGODIY.exe` 所在目录 |
| Android | [下载横屏版 APK](https://github.com/YYY-ZSJ/YGODIY/releases/download/android-v1.0.0/YGODIY-Android-1.0.0.apk) · Android 10 及以上，可离线制卡、拼中文积木、交换工程 |

[全部文件与校验值](https://github.com/YYY-ZSJ/YGODIY/releases/tag/v4.5) · [安装与旧版迁移](docs/快速上手.md#安装与迁移) · [示例包](https://github.com/YYY-ZSJ/YGODIY/releases/download/v4.5/YGODIY-4.5-Examples.zip)（37 张卡、129 个情景，附复验工具）

<details>
<summary><strong>在手机上制卡 · 安卓横屏版预览</strong></summary>

![安卓横屏版的卡包列表、卡面预览和编辑栏](android/screenshots/editor.png)

安卓端支持 240 种中文积木，可用 `.ydiy` 和桌面版交换工程。生成 Lua、使用伊格尼斯或在 MDPro3 中测试和安装卡包时，请切换到 Windows 桌面版。[安卓操作与界面](android/README.md)

</details>

## 试做一张巡星龙

在桌面版选择 **DIY 工作台 → 卡包 → 导入卡片或卡包…**，打开 [star-dragon.ydiy](https://github.com/YYY-ZSJ/YGODIY/raw/refs/heads/main/docs/examples/star-dragon.ydiy)。在「星轨」卡包里选中「巡星龙」，跟着下面的步骤试一遍。

### 设计卡面

切到 **OCG/TCG**，在右侧换图、改名或调整属性，左侧会同步预览。还可以制作灵摆卡、连接卡、旧版卡、场地中心卡和卡背，调整超框、罕贵度与水印。导出图片时可选 3 mm 印刷出血和裁切标记。

![桌面制卡界面，左侧管理卡包和卡片，中间预览巡星龙，右侧编辑卡图、属性和效果文字](docs/images/editor.webp)

### 用积木写效果

> ①：这张卡攻击宣言时发动。自己从卡组抽1张。

在 **DIY 工作台 → 效果** 打开「专注模式」。选「攻击宣言」作时机，在发动条件里加上 **攻击者是这张卡**，再把「抽卡」放入处理槽。选中「自己抽 1 张卡」就能在右栏改张数。

![积木编辑器，左栏选抽卡，中栏检查攻击者是这张卡，右栏设置抽卡玩家和张数](docs/images/blocks.png)

<details>
<summary><strong>查看这段积木生成的 Lua 和接口手册</strong></summary>

「脚本」页会显示生成结果。下面第 16 行用 `Duel.GetAttacker()==e:GetHandler()` 判断攻击者是不是巡星龙。在右侧手册搜索 `Attack` 可以查到对应接口。

![巡星龙的 Lua 脚本与 Duel.GetAttacker 接口说明](docs/images/lua.png)

保存手写脚本后，测试和导出会优先使用它。要重新跟随积木，请先备份手写内容，再点「改回积木生成」。[进阶积木与脚本说明](blocks/README.md)

</details>

### 让伊格尼斯帮你检查

打开顶栏的 **伊格尼斯**，核对附带的卡名。勾选「仅分析」可以先查卡文和脚本。取消勾选后，才能让助手修改积木或运行情景。你可以比较候选版本，再决定是否应用。

<p align="center">
  <img src="docs/images/analysis.png" width="365" alt="伊格尼斯仅分析模式，示例提问要求找出攻击条件并设计对照情景">
  <img src="docs/images/report.png" width="365" alt="另行运行的沙盒实测结果，巡星龙攻击和其他怪兽攻击两项均通过">
</p>

**换一只怪兽攻击，还会抽卡吗？** 上图是提问示例和单独运行的沙盒实测结果。巡星龙攻击时抽 1 张，换成另一只怪兽攻击时抽 0 张。工程自带这两个情景，改完效果可以再试一次。

对局测试需要 Windows 版 MDPro3。伊格尼斯需自行配置支持工具调用的模型，云端服务会收到相关卡片资料和对话，可能产生费用。[伊格尼斯使用说明](diy_workbench/ai/README.md) · [如何看测试结果](sandbox/README.md#45-的两类结论)

### 分享或试牌

在 **卡包** 页检查编号、字段和指示物，再选「导出并装进 MDPro3」。想把文件发给朋友，可以按用途选择格式。

| 想做什么 | 导出格式 |
| --- | --- |
| 让对方继续改卡面、积木和测试 | `.ydiy` 可编辑工程 |
| 把卡图、脚本和数据库一起装进游戏 | `.ypk` 游戏扩展包 |
| 只交换卡片资料和文字 | `.cdb` 数据库 |

## 学习与开发

第一次写效果，可以从顶部的 **积木入门 → 练习桌** 开始。离线手册包含 14 节入门课程、21 节决斗规则、7 道独立练习，以及 12 类、375 种积木的逐块用法。

- **玩家**　[第一道抽卡练习](docs/快速上手.md#第一次拼积木) · [卡包与导出](docs/快速上手.md#导出与分享) · [反馈问题](https://github.com/YYY-ZSJ/YGODIY/issues)
- **开发者**　[从源码运行与构建（含 macOS）](docs/构建说明.md) · [源码结构](docs/源码说明.md) · [积木](blocks/README.md) · [沙盒](sandbox/README.md) · [卡包](ygopack/README.md)

---

由 [YYY-ZSJ](https://github.com/YYY-ZSJ) 开发，GPT、Claude、DeepSeek 参与协作。代码采用 [MIT 许可](LICENSE)，素材与依赖见[第三方资料](THIRD_PARTY.md)。

YGODIY 是玩家自制的非官方工具，与 KONAMI 及游戏王官方无关。
