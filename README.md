# 直播账本
单场直播真实礼物面值、在线人数、历史记录；无演示数据。仅在授权数据源接入时统计，断线和不完整记录必须标注。
## 连接既有受保护 DyHub 采集服务
在 Render 的 Environment 中设置 DYHUB_BRIDGE_URL（HTTPS 地址）、DYHUB_TOKEN（与采集器 COLLECTOR_TOKEN 一致）、ROOM_ID、ANCHOR_NAME、DASHBOARD_PASSWORD（至少16字符）。可选 DYHUB_ACCOUNT_ID。不要提交任何登录凭据。采集器自身必须拥有正常有效的抖音授权登录态。适配器通过受保护的 WebSocket 接收事件，通过正常授权接口订阅指定房间。未配置授权时网页只显示空状态。
## 限制
免费服务休眠及重启会漏记并可能丢失 SQLite 数据；完整记录需要常驻服务和持久化存储。不能补回连接前漏记的礼物，也不等于主播实际到账金额。
