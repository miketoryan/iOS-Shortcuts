# LiveContainer 一键续签 V2 — 候选版本

只手动点击运行，不设置定时、不记录日期、不更换 Shadowrocket 节点。

V1 导入第三方 App Intent 后显示未知操作。V2 将第三方动作留在手机本地快捷指令中，由系统“运行快捷指令”调用。这是兼容性绕行方案，不是已经证明修复了苹果导入器。公开模板不包含真实的团队 ID、VPN 配置 UUID、账号或设备数据。

## 首次配置（仅一次）
1. 在 iPhone 快捷指令 App 内复制原生的“设定VPN”，重命名为 LC-Refresh-Core。删除两个 VPN 动作，把保留的原生动作排列为 Launch App（sidestore://）→ 等待 3 秒 → Refresh All Apps。不要使用 V1 导入的未知操作。
2. 下载 dist/LC-Refresh-V2.shortcut（仅在 CI 签名并发布成功后存在）。
3. 导入，检查第一个和第五个动作分别为“连接 LocalDevVPN”和“连接 Shadowrocket”。公开模板只有名称，没有设备配置 UUID；如未绑定，点选真实的本机 VPN 配置。检查第三个动作“运行快捷指令”指向 LC-Refresh-Core（如未绑定，选择一次）。
4. 在 Wi-Fi 下手动运行。流程：连接 LocalDevVPN → 等待 8 秒 → 运行本地续签核心 → 等待 2 秒 → 恢复 Shadowrocket → 通知。若中途报错，快捷指令可能直接终止，请手动恢复 Shadowrocket。

## 验收
必须确认所有动作正常显示、SideStore 实际续签、My Apps 有效期更新、iOS 实际采用新的有效描述文件、Shadowrocket 恢复。通知不代表续签成功。参考 https://livecontainer.github.io/docs/guides/refresh-verification 。
设备：iOS 27.2.1，LC 3.8.18，SS 0.7.0。当前未在该设备实测，不标记为正式版。

## 生成与签名
公开 CI：python3 native-bridge-v2/build.py --output build/LC-Refresh-V2.unsigned.shortcut
本机专用生成：可用 --local-plist 指向自行解码的私有原生 plist；生成结果不得进入公开仓库或公共签名服务。
复用仓库既有 sign_hubsign.py 签名公开模板。只有签名程序返回 AEA1 文件才发布候选文件。
保留原 main 及 DND 构建、已签名文件不变。未来第三方 App 仍可能需要首次本地动作绑定。
