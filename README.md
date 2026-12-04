# china-geoip-srs

自用仓库：每天生成含 IPv4 + IPv6 的中国大陆 IP 规则集 `geoip_cn.srs`，供 HomeProxy 国内直连分流使用。

数据来源：[gaoyifan/china-operator-ip](https://github.com/gaoyifan/china-operator-ip) 的 `ip-lists` 分支（`china.txt` 为 IPv4、`china6.txt` 为 IPv6），经 sing-box 编译为 `.srs` 规则集。每天北京时间 08:17 自动更新，并以当天日期为 tag 发布 release。
