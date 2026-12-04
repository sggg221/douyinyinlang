# 直播账本 V0.2

手机优先的单场礼物面值和在线人数看板。`server-v02.py.gz` 是之前本地测试通过的 server.py 原始源码压缩包；`preview.py` 校验 SHA-256 后解压并启动。无数据源时使用独立空数据库；`?demo=1` 为标记的演示数据。真实采集需要通过 Render 私密环境变量配置授权的 DYHUB_URL、数字 ROOM_ID、至少16字符的 DASHBOARD_PASSWORD；可选 ANCHOR_NAME、AUTO_CONNECT。勿上传凭据。免费实例休眠和重启会导致漏记及数据丢失，正式使用需常驻服务器及持久化存储。礼物面值不是主播实际到手收入。
