# 伊格尼斯 · YGODIY 4.6

在 DIY 工作台右击选中的效果、动作或参数所属积木，选择「解释这里」「修改这里」「检查这里」。这些窗口可以离线使用。点「交给伊格尼斯」会生成草稿，玩家手动发送后才调用模型。局部编辑绑定原卡和选区，默认待审，已有手写脚本时优先显示实际来源。请在「伊格尼斯工具」中体验实卡学习、分步教学、系列分析及独立评测，详见[使用手册](../../docs/4.6使用手册.md)。

从桌面顶栏打开「伊格尼斯」。面板可以停靠或浮动。第一次使用时，在设置中选择服务，填写支持工具调用的模型和自己的凭据。可选择 OpenAI 兼容 Chat Completions 或 Claude Messages。点「测试连接与工具调用」可以检查模型能否按要求返回一组参数。云端请求可能产生费用。

## 在一张卡上试用

1. 查看输入框旁的卡名。勾选「仅分析」，发送「按编号拆解这张卡的处理，先列出正例、反例与无法判断的规则」。此时可以读卡、查积木、看脚本、分析未应用候选。程序会拒绝写入、切卡、执行沙盒、删除、导出、安装以及修改旧批次。对话仍会保存，所选模型仍会收到请求。
2. 点「记忆」写下你确认的规则，例如「①仅限本卡攻击宣言，不能由其他怪兽触发」。需要先退出仅分析模式。记忆属于当前卡，只有玩家能在界面中确认和修改。它会随附带信息交给服务商，请不要填写私密信息。
3. 保持「自动应用」关闭，发送「只改①的条件，保留其他积木。核对实际使用的脚本，准备本卡和其他怪兽攻击的两组情景」。让助手确认已有手写脚本是否覆盖了积木。
4. 先不应用，再发「在上一版基础上，加上卡名一回合一次，给我看与上一版的区别」。同一会话、同一原卡才能继承待审候选。修改成功后上一版保留作比较，只有最新待审版可以应用。需要从原卡重新开始时先放弃候选或新建会话。
5. 核对每张卡的字段、设计稿、Lua、测试、缺项及实际结果。应用时会再次检查玩家手改和相关卡。若有冲突，请以手改后的版本重做。删除、导出和安装始终逐次确认。导出只包含已应用的卡。

不要把「取消附带」当成隐私隔离。取消后没有默认目标，仍可按明确卡片标识查询，也不会清空已发过的对话。正常发送、重试、继续都保留原卡身份。原卡被删、旧消息缺少身份或原卡的临时编辑器状态不再可用时，请重新指定目标。

## 制作、实测和调试

| 要完成的工作 | 助手可以使用的工具和数据 |
| --- | --- |
| 分解玩家原文 | `analyze_effect` 按编号拆解时机、条件、代价、对象、处理、次数及验收要求。需求提取不读取待测脚本。未识别的子句需人工复核 |
| 找用法 | `get_block_catalog` 查中文、近义术语、引擎接口和积木 ID。`get_guide` 分页读取[积木指南](block_guide.md)与[测试指南](test_guide.md) |
| 找实例 | `get_example` 先检索再用 ID 取完整卡文、模型和情景。内置 12 个实卡对照和 15 个项目案例，共 89 个情景。实卡只对比指定情景，不保证所有裁定等价 |
| 检查实际 Lua | `read_card_script` 区分优先使用的手写脚本与积木生成脚本。`get_lua_reference` 可查本地接口资料。读取单张官方脚本和卡文需要配置本机 MDPro3 |
| 局部修改 | `edit_block` 使用从 0 开始的节点路径和可选的原值校验，支持修改、替换、插入和删除。条件和筛选可嵌入通过只读语法检查的 Lua 表达式。整卡脚本优先于积木，请先确认生效来源 |
| 设计测试 | `suggest_scenarios` 依据卡文和卡种生成建议。支持常见数值、代价、次数、取对象、本卡攻击与送墓、召唤、反转等。遇到未知的组合仅列出待设计项。建议经 `write_test_scenario` 写入后才会保存 |
| 运行测试 | `run_sandbox_test` 按编号调用本机 MDPro3 引擎。组件缺失、条件不成立、断言未执行和脚本失败会分别保留线索。编译成功不能证明对局效果 |
| 调试 | 待审模式下，`repair_effect` 对能定位的积木差异在副本中试修一次。有原例时先实测，失败后重跑原例，要求原例通过并有本卡正例证据才接受。没有情景的编译修正仍须补测。整卡手写、动态数值等不明确的情况需根据日志人工或逐步修改 |

验收只认可当前卡、当前对局资料和当前情景的结果。断言与本次处理无关、来自另一张卡或只观察到发动时，不能据此判断原文已经实现。没有可归属结算的永续规则以及尚未识别的复杂语义仍需人工检查。修改关联卡、脚本、刻度、连接箭头等对局资料后请重新运行。4.5.1 及更早结果保留为历史记录。

有设计稿时以设计稿验收，否则按卡面核对。已保存的手写 Lua 优先于积木，待审候选与脚本页尚未保存的内容要分开看。文字差异按效果编号、共用限制和灵摆标记，文字一致也需要实际运行。

例如「抽 1 张，再丢弃 1 张手卡」，只检查抽卡数会留下缺项。请同时核对抽卡、手卡总数、墓地总数和本卡同一次结算的弃牌记录。顺序不符、普通送墓或支付代价都不能证明这一步。并列处理时点无法自动确认时会提示复核。

## 长任务与用量

- 任务栏根据实际工具显示阶段。暂停会等待正在运行的步骤结束，继续时跳过已执行工具。默认每次最多 60 次工具调用，可在高级设置调整。另发新要求会结束旧任务的续接机会。
- 断网或关闭后重新打开原会话，核对原目标、模型、地址、权限和已完成步骤。包含临时编辑器状态、图像对象或已经直接应用的操作不会跨进程自动重放。没有可用断点时请检查历史与原卡后重新发起。撤销记录仅在本次启动有效。
- 旧会话下次请求会按版本、协议和工具内容刷新能力。换协议保留可见对话，旧工具交换另存。接近容量时优先压缩早期内容，原文保留。32K 模型可在高级设置中填写实际窗口。更小的窗口可能只提供基础工具，单条超长要求仍应拆开。
- 点用量看各模型与阶段的输入、输出、缓存及费用。混合阶段的请求归到一次请求中。模型未提供的数字显示为未知。费用依赖配置单价，分币种估算，实际账单以服务商为准。
- 高级设置可启用单次任务费用上限，含摘要请求。检查发生在两次请求之间，单次响应可能超过设定金额。到达上限后点「继续」会增加一份额度。单价缺失、币种变化或用量未知时会暂停，缓存明细不全时使用较高输入单价保守估算。

## 数据与维护

- 会话和请求记录存放在 `AI服务设置.json` 旁的 `AI会话` 目录，旧卡上的对话会迁移。卡片、候选和测试内容可能包含个人资料。向云端模型发送时，涉及的卡文、规则、脚本、工具返回及对话可能交给所选服务商。聊天不会自动上传卡图。
- Windows 按当前用户用 DPAPI 保存 Key。更换系统账户可能需要重新填写。凭据不应出现在卡文、会话、卡包或发行文件中。余额只向受支持的官方地址查询，失败不影响普通制卡。
- 面板与请求入口在 `panel.py`、`controller.py`。上下文与协议见 `request_context.py`、`context_budget.py`、`conversation.py`。候选和断点见 `change_book.py`、`change_plan.py`、`drafts.py` 和 `continuation.py`。对局证明见 [sandbox](../../sandbox/README.md)。测试用单独的 `YGODIY_APP_DIR` 和 `YGODIY_AI_SETTINGS_DIR`。
- 在项目根目录按[构建说明](../../docs/构建说明.md)准备依赖和本机 MDPro3，执行 `python -B -m unittest discover -s diy_workbench/ai/tests -t .` 及 `python -B scripts/check_ignis.py`。界面检查使用隔离数据目录和离线流式响应，无需云服务凭据。执行 `python -B scripts/release_stats.py --run-tests` 查看完整统计。

按需加载资料、控制工具参数开销和独立检查结果的设计参考 [Anthropic 的上下文工程实践](https://www.anthropic.com/research/effective-context-engineering-for-ai-agents)、[OpenAI 的函数调用指南](https://developers.openai.com/api/docs/guides/function-calling)和 [Anthropic 的智能体评测实践](https://www.anthropic.com/research/demystifying-evals-for-ai-agents)。

## 服务预设依据（2026-11-01 核对）

预设是可修改的填写示例，不保证账户权限或模型始终可用，需用「测试连接」复核。

- [OpenAI Chat 流式格式](https://developers.openai.com/api/reference/resources/chat/subresources/completions/streaming-events)
- [OpenAI Models](https://developers.openai.com/api/reference/resources/models/methods/list)、[Function calling](https://developers.openai.com/api/docs/guides/function-calling)
- [Claude Models](https://platform.claude.com/docs/en/api/models/list)、[工具返回](https://platform.claude.com/docs/en/agents-and-tools/tool-use/handle-tool-calls)
- [DeepSeek 默认思考与工具续传](https://api-docs.deepseek.com/guides/thinking_mode/)、[模型列表](https://api-docs.deepseek.com/api/list-models/)
- [Grok 模型列表](https://docs.x.ai/developers/rest-api-reference/inference/models)、[Qt 5 QDockWidget](https://doc.qt.io/archives/qt-5.15/qdockwidget.html)
- [Qt 批次撤销的宏操作概念](https://doc.qt.io/qt-6/qundostack.html)、[Qt 对话框尺寸约束](https://doc.qt.io/qt-6/qdialog.html)：本项目用字段原值比较提供冲突保护，未引入另一套 Qt 或第三方库。
- [Claude Messages 流式格式](https://platform.claude.com/docs/en/build-with-claude/streaming)
- [DeepSeek 地址与模型](https://api-docs.deepseek.com/)
- [DeepSeek 余额](https://api-docs.deepseek.com/zh-cn/api/get-user-balance/)
- [Grok Chat Completions 和 API 地址](https://docs.x.ai/developers/model-capabilities/legacy/chat-completions)
- [Kimi 中国余额](https://platform.kimi.com/docs/api/balance)、[国际余额](https://platform.kimi.ai/docs/api/balance)、[当前模型](https://platform.kimi.ai/docs/models)
- [Claude 模型信息的 max_tokens](https://platform.claude.com/docs/en/api/models/retrieve)
- [硅基流动接口停用公告](https://docs.siliconflow.cn/docs/release-notes/overview)
- [百炼 OpenAI 兼容](https://help.aliyun.com/zh/model-studio/compatibility-of-openai-with-dashscope)：当前预设用仍兼容的北京公共域名，也可改成自己的业务空间域名。
- [智谱模型](https://docs.bigmodel.cn/cn/guide/start/model-overview)、[智谱地址示例](https://docs.bigmodel.cn/cn/best-practice/case/ai-search-engine)
- [硅基流动示例](https://docs.siliconflow.cn/docs/usercases/use-siliconcloud-in-openmanus)
- [Ollama OpenAI 兼容](https://docs.ollama.com/api/openai-compatibility)
