# iOS 快捷指令生成器 V3

当前是开发候选版。公开仓库用于生成器、自动化测试和通用成品。带有个人注册参数的快捷指令在仓库外签名并私下交付。

- [兼容性报告和真机验收表](VERIFICATION.md)
- [V3 独立工作流](../.github/workflows/generator-v3.yml)
- [首次构建记录](https://github.com/miketoryan/iOS-Shortcuts/actions/runs/52736473930)
- [已签名的公开 Wi-Fi 检查示例](https://raw.githubusercontent.com/miketoryan/iOS-Shortcuts/3f7142507c3afe6f50df5559dd0f5dc469e9be70/dist/v3/WiFi-Check-V3.shortcut) 只检查能否读取网络名，不显示或上传名称，不操作 VPN。

## 模块和扩展

- `archive.py` 解析可信来源的小型、单块 AEA1 / AA01 归档和普通 plist。只提取 Shortcut.wflow。未知布局直接报错。此工具只比较结构和签名前后内容，设备仍需验证签名与动作注册。不要用它解析来历不明的归档。
- `builder.py` 提供原生动作、变量引用、条件、网络、通知、VPN 和 App Intent 模板。通过 `template(wf, name, intent_id)` 提取实际注册动作。新应用需确认标识格式和实体参数，补充该应用的校验与最小对照。当前支持按 BundleIdentifier 和 AppIntentIdentifier 拼接标识的模板。
- `pipeline.py` 负责公开配方白名单、虚构数据对照、私人生成、HubSign 或 macOS 命令行签名、签后比对。公开成品以确定性的动作 UUID 重建，比较完整 plist，只允许 WFWorkflowClientVersion 变化。任何其他差异中止发布。
- 新公开配方应使用不含个人数据的工厂函数，加到 PUBLIC 并单独评审 GitHub 工作流中的发布文件清单。当前发布清单为 WiFi-Check-V3 与 LC-Refresh-Setup-V3。增加功能时另存版本，保持已分发的固定提交地址可用。
- `test_builder.py` 包含分支模拟器和回归测试。模拟器不操作手机，未覆盖 iOS 如何解释各字段或如何调度回调。

## 维护命令

在仓库根目录使用 Python 3.12。以下是维护者命令，手机使用者无需执行。

```bash
python3 -m pip install -r generator-v3/requirements.txt
python3 -m unittest discover -s generator-v3 -v
python3 generator-v3/pipeline.py probe
python3 generator-v3/pipeline.py public --out dist/v3
python3 generator-v3/pipeline.py check --out dist/v3
```

V3 直接编译 plist，沿用根目录 sign_hubsign.py。原有 Cherri 流程保持独立。公开 CI 的 probe 用虚构标识完成全流程签后比对，随后丢弃样本。macOS 对照步骤允许失败，需要查看该步骤日志。禁止在公开 CI 中使用真实样本、个人标识或私人成品。

## 私下交付

仅在明确获准后，先检查原始工作流的全部字段。只使用经过审核的专用样本，移除与功能无关的内容。输入和输出目录都应在仓库外。原始 AEA1 证书链不进入重签请求。HubSign 收到工作流中的全部参数，包括自签团队、应用标识与所选 VPN 的描述字段。原生签名也会把工作流发送给 Apple 验证。

```bash
python3 generator-v3/pipeline.py private --source "$PRIVATE_EXPORT" --out "$NEW_PRIVATE_DIR" --recipe direct --authorized
```

- 默认使用 HubSign。macOS 可加 `--native` 调用 shortcuts sign。源样本只能包含已审核的动作，尤其 B 对照会保留全部动作。
- B 原样重签，C 仅刷新，D 切换 VPN、等待、刷新、恢复。direct 是默认的无输入候选。full 保留作回归对照，真机出现文本弹窗。D 没有错误恢复，勿用作日常版本。
- D 和 full 可加 `--ask-vpn` 移除两份 VPN 实体，按动作索引构造两条导入问询。仍会包含 LiveContainer 注册标识，只能私下交付。VPN 字段能否在目标设备通过问询绑定尚待真机验证。
- 禁止把私人文件作为 GitHub Actions 构件上传。构建器不覆盖已存在的私人文件。重新签名请使用新目录。

## 手机上的运行逻辑

默认使用 LC-Refresh-V3-1。直接读取 Wi-Fi，不使用快捷指令输入或内部 URL，运行步骤为下方第 1 至 4 步。若中途报错，请手动重连 Shadowrocket。第 5 步只适用于实验分支。

仅供回归的 full 版本保留名称 LC-Refresh-V3-2，避免出现同名副本。正常点击会用 Shortcuts 自身的 URL 调用同一个文件，其中 x-error 和 x-cancel 指向同一文件的恢复分支。没有本地辅助快捷指令。初次调用或切换 VPN 可能需要系统授权。

1. 读取 Wi-Fi 名称。无法读取则提示并退出，定位权限不足也可能触发此分支。
2. 连接 LocalDevVPN。等待 8 秒只给隧道建立留时间。
3. 调用导出样本的 Refresh All Apps。不会逐个启动容器内应用，刷新范围由 SideStore 管理，可能包含其他已侧载项目。
4. 动作返回后，直接请求连接原来的 Shadowrocket 配置，提示核对有效期和连接。无测速、改节点、定时、持久化或自动化。
5. 若 iOS 交付错误或取消回调，则尝试连接 Shadowrocket 并提示失败或取消。如果系统终止进程、回调未送达或 VPN 操作失败，请手动重新连接 Shadowrocket。没有验证实际隧道状态的接口，不能保证恢复。

## V3.1 直接运行对照

使用 `--recipe direct` 构建 LC-Refresh-V3-1。该版没有快捷指令输入和自调用，也没有错误回调。适用于检查 V3 的参数提示是否与入口逻辑相关。若刷新抛出错误而中断，请手动恢复 Shadowrocket。正常返回路径会请求连接原配置。

## V3.2 入口与恢复逻辑

已暂停作为默认入口的 full 使用 LC-Refresh-V3-2。较早版本的源代码和测试保留在 Git 历史中。设计上手动点击不传文本应进入 URL 调度分支，但真机提示输入文本，故已停用该默认路径。输入有值时，匹配文本动作分别识别完整的工作和恢复标记，条件只判断是否存在匹配结果。未知输入会提示并退出，不切换 VPN。不要把入口改成“没有值”，这会让没有输入的手动点击进入错误分支。V3.1 direct 仍可独立使用。

## 无本机标识的安装候选版

[下载 LC-Refresh-Setup-V3.shortcut](https://github.com/miketoryan/iOS-Shortcuts/raw/refs/heads/generator-v3/dist/v3/LC-Refresh-Setup-V3.shortcut)

该文件从空工作流构建，生成器不读取任何私人样本。基础应用标识来自 [LiveContainer 的上游配置](https://github.com/LiveContainer/LiveContainer/blob/main/xcconfigs/Global.xcconfig)。不写入签名团队、应用标识的团队后缀、个人 VPN 实体或样本动作 UUID。工作流内部生成的 UUID 仅用于引用动作。

按安装问询依次选择 LocalDevVPN 和 Shadowrocket。实际是否出现两个选择器及能否绑定自签版的 Refresh All Apps 尚需真机验证。导入后先检查编辑页，缺少动作或 VPN 时不要运行，保留原来的 V3.1 专用版。若运行中断，请检查代理。

GitHub 链接分发签名文件。苹果的原生共享链接由快捷指令 App 的“拷贝 iCloud 链接”生成，两种入口不同。不得将已有个人标识的工作流作为公开链接发布。
