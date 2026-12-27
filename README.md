<p align="center">
  <img src="docs/images/banner.webp" width="100%" alt="YGODIY · 游戏王 DIY 制卡器">
</p>

<p align="center">
  <strong>游戏王 DIY 制卡器</strong><br>
  设计卡面，用中文积木生成 Lua，再把自己的卡带进 MDPro3 试牌。
</p>

<p align="center">
  <a href="https://github.com/YYY-ZSJ/YGODIY/releases/download/v4.7.0/YGODIY-4.7.0-Windows-x64-Setup.exe"><strong>下载 Windows 4.7.0</strong></a> ·
  <a href="#下载与安装">离线版与便携版</a> ·
  <a href="https://github.com/YYY-ZSJ/YGODIY/releases/tag/android-v1.0.0">安卓版</a> ·
  <a href="docs/快速上手.md">图文教程</a> ·
  <a href="docs/更新记录.md">更新记录</a> ·
  <a href="https://afdian.com/a/yyyzsj"><strong>♡ 支持作者</strong></a>
</p>

**4.7.0 打开就能改卡。** 左侧选卡，中间看实时预览，右侧改卡名、属性和卡文。点「用积木写效果」可以从示例开始，点「测试这张卡」看它在对局中做了什么。[四套界面主题](docs/4.7.0桌面界面.md#四套主题)随时可换，导出的卡图保持原色。

## 下载与安装

**第一次使用，推荐 [Windows 64 位安装向导](https://github.com/YYY-ZSJ/YGODIY/releases/download/v4.7.0/YGODIY-4.7.0-Windows-x64-Setup.exe)。** 向导会下载高清图库。完整安装后，14,401 张卡图可离线使用。升级前请先[备份并迁移旧工程](docs/快速上手.md#安装与迁移)。

| 使用方式 | 下载与操作 |
| --- | --- |
| 完全离线安装 | 下载 [分卷一](https://github.com/YYY-ZSJ/YGODIY/releases/download/v4.7.0/YGODIY_4.7.0-Full.7z.001) 和 [分卷二](https://github.com/YYY-ZSJ/YGODIY/releases/download/v4.7.0/YGODIY_4.7.0-Full.7z.002) 放在一起，用 7-Zip 解压 `.001`，运行 `YGODIY_4.7.0.exe`。可核对[分卷和安装包的 SHA-256](https://github.com/YYY-ZSJ/YGODIY/releases/download/v4.7.0/YGODIY_4.7.0-Full.sha256) |
| 免安装 | 解压 [便携主程序](https://github.com/YYY-ZSJ/YGODIY/releases/download/v4.7.0/YGODIY-4.7.0-Windows-x64.zip)，再把 [高清图库](https://github.com/YYY-ZSJ/YGODIY/releases/download/v4.7.0/YGODIY-4.7.0-HD-Art.zip) 解压到 `YGODIY.exe` 所在目录。保留整个目录 |
| 安卓横屏版 1.0.0 | [下载 APK](https://github.com/YYY-ZSJ/YGODIY/releases/download/android-v1.0.0/YGODIY-Android-1.0.0.apk) · Android 10 及以上，可离线制卡、拼中文积木、交换工程 |

[4.7.0 完整发行页与校验值](https://github.com/YYY-ZSJ/YGODIY/releases/tag/v4.7.0) · [下载四个练习工程](https://github.com/YYY-ZSJ/YGODIY/releases/download/v4.7.0/YGODIY-4.7.0-Examples.zip) · [桌面界面与操作位置](docs/4.7.0桌面界面.md) · [积木入门](docs/4.6.2积木入门.md) · [积木与伊格尼斯](docs/4.6使用手册.md)

<details>
<summary><strong>在手机上制卡 · 安卓横屏版预览</strong></summary>

![安卓横屏版的卡包列表、卡面预览和编辑栏](android/screenshots/editor.png)

安卓端支持 240 种中文积木，可用 `.ydiy` 和桌面版交换工程。生成 Lua、使用伊格尼斯或在 MDPro3 中测试和安装卡包时，请切换到 Windows 桌面版。[安卓操作与界面](android/README.md)

</details>

## 试做一张巡星龙

<p align="center">
  <img src="docs/images/ocg.webp" width="29%" alt="巡星龙的 OCG 效果怪兽卡面"> &nbsp;
  <img src="docs/images/rush.webp" width="29%" alt="巡星龙的超速决斗卡面"> &nbsp;
  <img src="docs/images/manga.webp" width="29%" alt="巡星龙的黑白漫画卡面">
</p>

<p align="center">
  巡星龙 · OCG/TCG、超速决斗、漫画卡<br>
  <a href="https://github.com/YYY-ZSJ/YGODIY/raw/refs/heads/main/docs/examples/star-dragon.ydiy"><strong>下载可编辑的「巡星龙」工程</strong></a>
</p>

在桌面版选择 **卡包管理 → 导入工程**，打开 [star-dragon.ydiy](https://github.com/YYY-ZSJ/YGODIY/raw/refs/heads/main/docs/examples/star-dragon.ydiy)。在「星轨」卡包里选中「巡星龙」，跟着下面的步骤试一遍。

### 设计卡面

点 **卡面设计**，在预览上方选择 **OCG / TCG**。在右侧改名、调整属性，在预览下方点 **更换卡图**。还可以制作灵摆卡、连接卡、旧版卡、场地中心卡和卡背，调整超框、罕贵度与水印。导出图片时可选 3 mm 印刷出血和裁切标记。

![桌面制卡界面，左侧管理卡包和卡片，中间预览巡星龙，右侧编辑卡图、属性和效果文字](docs/images/desktop-470.png)

### 用积木写效果

> ①：这张卡攻击宣言时发动。自己从卡组抽1张。

从顶部打开 **制作效果**。默认三栏并排，点「显示预览」可以边改边看卡面。选「攻击宣言」作时机，在发动条件里加上 **攻击者是这张卡**，再把「抽卡」放入处理槽。选中「自己抽 1 张卡」就能在右栏改张数。

![积木编辑器，左栏选抽卡，中栏检查攻击者是这张卡，右栏设置抽卡玩家和张数](docs/images/blocks-470.png)

<details>
<summary><strong>查看这段积木生成的 Lua 和接口手册</strong></summary>

「脚本」页会显示生成结果。下面第 16 行用 `Duel.GetAttacker()==e:GetHandler()` 判断攻击者是不是巡星龙。在右侧手册搜索 `Attack` 可以查到对应接口。

![巡星龙的 Lua 脚本与 Duel.GetAttacker 接口说明](docs/images/lua.png)

保存手写脚本后，测试和导出会优先使用它。要重新跟随积木，请先备份手写内容，再点「改回积木生成」。[进阶积木与脚本说明](blocks/README.md)

</details>

### 测试这张卡

**换一只怪兽攻击，还会抽卡吗？** 在「制作效果」点 **测试这张卡**。本页的 `star-dragon.ydiy` 带有两个情景。巡星龙攻击时抽 1 张，另一只怪兽攻击时，巡星龙的效果没有发动。

<p align="center">
  <img src="docs/images/test-470.png" width="620" alt="巡星龙的效果测试报告，本卡攻击和其他怪兽攻击两项实测均通过">
</p>

对局测试需要本机 Windows 版 MDPro3。报告会区分通过、不符和暂时无法验证。打开「查看详细对局」可继续布场、回放或检查整包。[一键试卡](docs/4.6.1一键试卡.md) · [如何看测试结果](sandbox/README.md#45-的两类结论)

### 让伊格尼斯帮你检查

打开顶栏的 **伊格尼斯**，核对附带的卡名。勾选「仅分析」可以先查卡文和脚本。需要它修改积木或运行情景时，取消「仅分析」，保持「自动应用」关闭，比较候选版本后再决定是否应用。

![霓虹决斗主题下的积木编辑器与伊格尼斯面板](docs/images/ignis-470.png)

卡面制作、积木练习和一键试卡都不需要模型。使用伊格尼斯时，需自行配置支持工具调用的模型。云端服务会收到相关卡片资料和对话，可能产生费用。[伊格尼斯使用说明](diy_workbench/ai/README.md)

### 分享或试牌

在 **卡包管理** 检查编号、字段和指示物，再选「导出并安装到 MDPro3」。想把文件发给朋友，可以按用途选择格式。

| 想做什么 | 导出格式 |
| --- | --- |
| 让对方继续改卡面、积木和测试 | `.ydiy` 可编辑工程 |
| 把卡图、脚本和数据库一起装进游戏 | `.ypk` 游戏扩展包 |
| 只交换卡片资料和文字 | `.cdb` 数据库 |

## 学习与开发

第一次写效果，可以从顶部的 **积木入门 → 学习路线** 开始。离线手册包含 19 节入门课程、21 节决斗规则、11 道独立练习，以及 12 类、378 种积木的逐块用法。

- **玩家**　[第一道抽卡练习](docs/快速上手.md#第一次拼积木) · [卡包与导出](docs/快速上手.md#导出与分享) · [反馈问题](https://github.com/YYY-ZSJ/YGODIY/issues)
- **开发者**　[从源码运行与构建（含 macOS）](docs/构建说明.md) · [源码结构](docs/源码说明.md) · [积木](blocks/README.md) · [沙盒](sandbox/README.md) · [卡包](ygopack/README.md)

---

由 [YYY-ZSJ](https://github.com/YYY-ZSJ) 开发，GPT、Claude、DeepSeek 参与协作。代码采用 [MIT 许可](LICENSE)，素材与依赖见[第三方资料](THIRD_PARTY.md)。

YGODIY 是玩家自制的非官方工具，与 KONAMI 及游戏王官方无关。
