# V3 兼容性报告与验收记录

2026-12-30 · 候选版 · 未完成真机验收

## 已有证据

使用 iPhone 导出的原始签名文件在私有目录解包。AEA1 元数据中的 SigningCertificateChain 与工作流载荷分离，AA01 中只有目录和 Shortcut.wflow。原生工作流含 12 个顶层字段。未在这份工作流内发现单独的第三方动作注册表。

- 样本顺序为 Refresh All Apps、Launch App、LocalDevVPN、Shadowrocket。AppIntentDescriptor 包含 Name、BundleIdentifier、TeamIdentifier、AppIntentIdentifier。刷新标识是 RefreshAllIntent，启动标识是 LaunchAppExtension。样本未使用独立的 IntentIdentifier 字段。
- 这份自签样本中，应用标识末段与团队标识相同。动作标识由应用标识、点号及 AppIntentIdentifier 组成。不要把稳定的应用名前缀误作手机上实际注册的标识。更换签名身份、重装后需要重新比对注册。
- VPN 实体包含配置 UUID、应用描述、标题、服务器描述与状态字段。状态是导出时的快照，不能证明执行时的连接情况。full 使用两个原始实体。导入问题是可选实验，尚无证据表明它可以重新绑定 App Intent 的团队标识。
- V1 待签名文件中的四个动作与样本逐字段相同，包括动作 UUID。其余顶层参数无差异。V1 改了操作顺序并增加等待及通知。用户报告导入后两个 App Intent 未知。没有取得该次实际导入的签名文件，不能把故障归到特定签名服务。
- V2 调用未建立的 LC-Refresh-Core，手机报未找到快捷指令。V3 回归测试拒绝 runworkflow，并检查 full 中无 Launch App 依赖。

## 签名与控制变量

A 为原始签名样本，不改任何字节。B、C、D 和 full 均已通过 HubSign 私下签名，未提交任何真实样本、个人标识或私人签名文件。

| 对照 | 已完成的离线检查 |
| --- | --- |
| A | 原始 4 个动作可解包 |
| B | 同 4 个动作重签，保留参数和顺序 |
| C | 仅原生刷新动作，签后保留 |
| D | 连接、等待 8 秒、刷新、恢复，4 步已比对 |
| full | 24 个动作和控制步骤，含 Wi-Fi 检查、回调及通知 |

B、C、D 和 full 的签后工作流与相应签前内容比较，唯一观察到的语义差异均为 WFWorkflowClientVersion 从 5114.0.8.3 变为 1505.3。虚构应用对照也观察到版本变化。未发现重签删掉描述符、改写团队标识或丢失 VPN 配置。**版本变化与未知操作之间没有已证实的因果关系。**

四份归档的中间证书及根证书均与原生导出相同，以该根为参照的 OpenSSL 证书链检查通过。这不证明整个归档签名已由设备验证。签后内容比对、证书链检查和系统的导入授权是三个不同检查。Apple CLI 对照仅使用虚构标识，结果见下文。

## 实现依据及风险

- [LiveContainer 上游实现](https://github.com/LiveContainer/LiveContainer/blob/main/SideStoreSupport/SideStore.swift) 在需要时通过 LiveProcess 启动内置 SideStore，并等待调用返回，某些路径会抛错或提前返回。上游 main 不能代表每个已安装的二合一构建。未能按 3.8.18 或 v3.8.18 标签定位对应源码。缺少 LiveProcess 等运行错误应与导入时“未知操作”分开判断。
- [Apple 的回调说明](https://support.apple.com/en-am/guide/shortcuts/apdcd7f20a6f/10.0/ios/27) 支持 x-error 和 x-cancel。单文件自调用、名称解析、系统确认和取消回调仍需要真机确认。快捷指令被强制终止时不承诺自动恢复。回调仅使用 shortcuts 协议，不把任务结果传出设备。
- [Apple 导入问题](https://support.apple.com/zh-cn/guide/shortcuts-mac/apdf330fd3a0/mac) 和 [Apple 命令行签名](https://support.apple.com/zh-cn/guide/shortcuts-mac/apd455c82f02/mac) 分别说明共享字段问询和签名服务。具体条件字段参考 [Cherri v2.3.0](https://github.com/electrikmilk/cherri/tree/v2.3.0)。

## 发布记录

1. 源码已提交到 [独立 V3 开发提交](https://github.com/miketoryan/iOS-Shortcuts/commit/1d2e09a4ce77a19e5fca4a9c4d199bed869fb905)，未改 main 或 V2。
2. 本地与 [GitHub 构建任务](https://github.com/miketoryan/iOS-Shortcuts/actions/runs/52736473930/job/163218747874) 各通过 16 项单元测试。原稳定版 5 项测试复跑通过，已核对两个分支的原始免打扰成品 Git blob 一致。另对私人签后 full 重新模拟入口、离线、在线和恢复分支，路径符合预期。
3. 工作流结构、条件组、变量引用、原生实体、签名差异检查已通过。分支模拟无法验证 iOS 的实际行为。
4. 签名服务返回 AEA1，工作流可回读并比较。签名文件还需设备导入确认。
5. GitHub 公开发布仅包含可复用生成器及 Wi-Fi 诊断成品。真实第三方参数仅用于私下交付，未公开上传。

6. 公开 Wi-Fi 文件从 [固定提交](https://github.com/miketoryan/iOS-Shortcuts/commit/3f7142507c3afe6f50df5559dd0f5dc469e9be70) 下载返回 HTTP 200，22338 字节，Git blob 匹配，签后工作流复验通过。私人 .shortcut 在聊天预览时出现“未找到文件”，未进入快捷指令导入页。已改用只含一个同名签名文件的 ZIP 作为备用交付，并从私人资料库回读两种格式，与签名输出逐字节一致。ZIP 手机端打开结果待确认。
7. iPhone 导入待验证。文件预览错误不能用来判定 iOS 拒绝签名或第三方动作注册失败。
8. App Intent、两条 VPN、条件和 URL 动作识别待验证。
9. 续签、描述文件及应用启动待验证。
10. 正常和失败分支的 Shadowrocket 恢复均待验证。

[Apple CLI 合成样本对照任务](https://github.com/miketoryan/iOS-Shortcuts/actions/runs/52736473930/job/163218747469) 后续显示已取消，未得到原生签名结论。不能从 Linux 构建成功推断原生签名成功。

## 真机验收步骤

首次只导入 full，保留原名。检查动作后决定是否运行。对照文件只用于定位故障，无需作为依赖安装。

- 如有未知操作，先停止执行。比较 A 与 B 的导入预览，避免覆盖原件。A 也失败时优先检查当前安装注册与样本是否仍一致。A 成功而 B 失败时重点排查重签和重新序列化阶段。B 成功时再按需比较 C、D 和 full 来区分动作组合与调度问题。每项记录导入结果与未知操作名，不记录设备标识。
- 无 Wi-Fi 时，应停止并保持原 VPN。在线时，先记下 My Apps 原有效期和当前节点。运行后对照 My Apps 到期日期、LiveContainer 和容器内应用能否启动、代理是否恢复到原节点。
- 按 [官方续签验证指南](https://livecontainer.github.io/docs/guides/refresh-verification) 查看 StikDebug 的 Tools → App Expiry。核对最新描述文件到期日和所需权限，排除 Missing Entitlements。仅凭动作返回、通知、当天仍可启动或 My Apps 更新不足以通过此项。
- 确保能手动恢复代理后，再验证取消或实际错误时是否触发恢复分支。未观察到的情况保留待验状态。不要为了测试而删除有效描述文件或更改节点。

## V3 单文件首次手机反馈与 V3.1

后续截图确认从“文件”进入 LC-Refresh-V3 详情页。出现“请为此操作中的每个参数选取值。”截图没有显示对应的动作，尚不能判定具体出错位置或第三方动作是否已被识别。V3 签后工作流没有导入问询，两份 VPN 实体与刷新描述符存在。已进入详情页不等于已完整执行。

V3.1 的 direct 对照去掉快捷指令输入、同名 URL、自调用、取消和错误回调。只保留 Wi-Fi 判断、两份原始 VPN 实体、8 秒连接等待、Refresh All Apps 以及状态提示，共 10 个动作和控制步骤。正常返回后请求恢复代理。动作抛错或强制停止时可能需要手动重连。此版用于区分入口逻辑和原生动作问题，不取代 full 的错误恢复目标。

18 项本地单元测试通过。V3.1 专用成品已私下签名，回读动作及两条模拟路径均通过，客户端版本差异同前。手机验收待确认。

## 手机编辑页证据与 V3.2

后续三张截图标题均为 LC-Refresh-V3。已确认 V3 在 iPhone 编辑页中显示 Refresh All Apps、连接 LocalDevVPN、连接 Shadowrocket、Wi-Fi 名称、网络详情有任何值和等待 8 秒。该设备已识别刷新动作，V1 的未知操作现象在此版本的刷新动作上未重现。不据此推断 Launch App 已修复，也不能将动作显示等同于续签成功。

第一张的“没有值”由用户手动修改，不能用作原始导入状态的证据。第二、三张显示“输入快捷指令的信息 是”中的“是”标红，第三张对应的条件有缺少参数错误。原签名工作流有三处 WFCondition=4 对 ExtensionInput 的比较，含两个工作标记和一个恢复标记。签后文本存在，手机上两处未正确显示或绑定。具体的系统解析原因未确定。

V3.2 取消这三处比较。入口检查输入是否存在，在有输入的分支使用匹配文本识别完整标记。所有五处条件统一为 WFCondition=100。未识别输入停止执行。成功返回和错误恢复共用同一条原生代理连接操作。名称已更新，避免误调用旧版。

21 项本地回归测试通过。已回读私人签名文件，确认 30 个操作与控制步骤、两份 VPN 和原生刷新动作。签名后模拟手动入口、正常工作、Wi-Fi 不可读、恢复和未知输入五条路径均符合预期。V3.2 真机导入、自调用、实际续签、错误回调与连接恢复仍待验证。

## V3.2 真机文本弹窗与默认配方调整

用户反馈点击 V3.2 后系统显示文本输入框。签名文件声明文本输入并在入口判断 ExtensionInput，另有 URL 自调用和两处文本匹配。没有发现显式输入弹窗操作。仅凭截图不能确定弹窗具体由哪一步触发。手动运行无需填写内部标记，V3.2 停止作为默认候选。

默认改用 direct，继续使用已签名的 LC-Refresh-V3-1，不重复生成同一版本。已对签名文件重新解包，确认首个动作为读取 Wi-Fi，未引用快捷指令输入，没有 URL 自调用、导入问询或文本询问。与新默认配方的工作流内容相符，仅允许签名服务的客户端版本变化。本地 24 项测试通过，覆盖清理继承的输入提示以及拦截嵌套询问参数。未验证 V3.1 在目标设备上的执行。正常返回路径请求恢复代理，若刷新抛错中止，手动恢复代理。

## 不含个人标识的安装候选

LC-Refresh-Setup-V3 使用上游基础标识与 RefreshAllIntent，省略团队字段和后缀。两个 WFVPN 实体均未写入，导入问询对应从零计数的第 2 和第 5 个动作。公开生成器不接受私人输入，签名后须与白名单配方一致。27 项本地测试通过。已与原生样本对照，公开配方不含实际团队标识、两个 VPN 标识及原有动作 UUID。未在设备上核实导入问询、无后缀绑定及执行结果。

## 仅使用 GitHub 托管 Mac 的分享实验

[独立检查工作流](../.github/workflows/hosted-shortcuts-check.yml) 只读取仓库，用单个文本动作作对照，不配置 Apple 账号，不上传用户文件。任务成功仅表示收集到了诊断信息，是否发布需单独核实 URL 和目标内容。

- [macOS 26 任务](https://github.com/miketoryan/iOS-Shortcuts/actions/runs/52743876173/job/163243630247) 的 shortcuts 帮助列出 run、list、view、sign。share --help 返回顶层帮助，即使退出码为零也不代表支持分享。Shortcuts 和 Shortcuts Events 的脚本字典只列出 run。测试进程有辅助功能权限，原生签名仍因未登录 iCloud 退出，退出码为 1。没有 AEA1 成品或苹果分享链接。
- [macOS 15 对照](https://github.com/miketoryan/iOS-Shortcuts/actions/runs/52743876173/job/163243631000) 在记录时仍在排队，暂不据此作判断。
- [Apple 的命令行签名说明](https://support.apple.com/zh-cn/guide/shortcuts-mac/apd455c82f02/mac)规定输出文件。[Apple 的共享步骤](https://support.apple.com/zh-cn/guide/shortcuts-mac/apdf01f8c054/mac)通过快捷指令 App 拷贝 iCloud 链接。[GitHub 托管环境](https://docs.github.com/en/actions/how-tos/write-workflows/choose-where-workflows-run/choose-the-runner-for-a-job)为每个标准 macOS 任务分配新的虚拟机，不能依赖前一次交互登录状态。
- 已重新下载 [GitHub 分支中的通用安装候选](https://github.com/miketoryan/iOS-Shortcuts/raw/refs/heads/generator-v3/dist/v3/LC-Refresh-Setup-V3.shortcut)，HTTP 200，22912 字节，与已核验签名文件一致。现有流程继续用 HubSign 签名。此地址分发文件，不具备 iCloud 原生分享链接的功能。
