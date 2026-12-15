<div align="center">

<sub><strong>L0NE-6 · DAILY SIGNAL</strong></sub>

# Doubao Work Daily

**豆包工作每日簽到單檔腳本：發現活動、領取獎勵，並透過活動詳情回查確認簽到狀態。**

[简体中文](../README.md) | [English](README.en.md) | [繁體中文](README.zh-Hant.md) | [日本語](README.ja.md) | [한국어](README.ko.md) | [Português (BR)](README.pt-BR.md)

**目前版本：** v1.4.0

<img src="https://img.shields.io/github/v/release/L0NE-6/DoubaoWork-Daily?style=for-the-badge&label=Release&color=2ea44f&logo=github" />
<img src="https://img.shields.io/github/stars/L0NE-6/DoubaoWork-Daily?style=for-the-badge&label=Stars&color=FFC75F&logo=github" />
<img src="https://img.shields.io/badge/Python-3.11-3776AB?style=for-the-badge&logo=python&logoColor=white" />

</div>

> 完整中文文件請見 [../README.md](../README.md)。

## ✨ 核心能力

- 呼叫 `/alice/user/launch` 識別目前活動組。
- 依活動組選擇 v3 detail 或一般 campaign list 介面。
- 只有詳情中存在唯一 `daily_checkin` 任務時才繼續。
- 已領取、活動未投放、尚未滿足條件都按中性狀態處理。
- 不發送合成的 `landing/report` 事件；只有文件化的 `landing/checkin` 會寫入簽到狀態。
- `710010702` 表示需要官方頁面 SDK 上下文；請在官方客戶端點擊簽到，再重跑腳本只做狀態確認。
- 領取後重新讀取詳情，只接受 `checked_in_today=true`；`task_status=3` 不會覆蓋明確的 false。
- 支援多帳號、`--query`、`--only` 與 PushPlus、Bark、企業微信通知。

> 簽到狀態機對齊 Agent2Providers `v3.4.2` 的 `doubaowork/checkin`、`checkin_state` 與 `rewards`。本腳本依相同 Cookie + campaign + reward 協議進行 clean-room 實作，首次使用建議先執行 `--query`。
## 🖥️ 瀏覽器簽到模式（v1.4.0）

landing/checkin 需要官方活動頁 SDK 生成的 `biz_params`，純 HTTP 無法重現；
真實瀏覽器可以 —— 頁面自己的 JS 會產生簽名。

```bash
pip install playwright && python -m playwright install chromium
python doubaowork_daily.py --browser
```

流程：注入 Cookie → 開啟 `https://www.doubao.com/pc/agent-explore` → 冪等判斷 →
點「立即簽到」→ 截圖存 `screenshots/`。

結果碼：`claimed` / `already` / `clicked` / `unknown` / `client_only` / `network`。

預設 UA 已加 `SamanthaDoubao/2.33.3`（活動頁以 `/SamanthaDoubao/` 檢測）。
`AgwCommonParam`（由 web bundle 還原的明文 JSON）可用 `DOUBAOWORK_SEND_AGW_PARAM=1` 送出；
`biz_params` 仍來自客戶端 SDK，尚未確認。


## 🚀 最短可行設定

```bash
python -m pip install -r requirements.txt
```

登入 `https://www.doubao.com/chat/`，以 F12 → Network 複製完整 Cookie，必須包含 `sessionid` 或 `sessionid_ss`。

單帳號：

```text
DOUBAOWORK_COOKIE=sessionid=...; sessionid_ss=...
```

多帳號：

```text
DOUBAOWORK_COOKIES=
主帳號|sessionid=...; sessionid_ss=...
小號|sessionid=...; sessionid_ss=...
```

執行：

```bash
python doubaowork_daily.py --query
python doubaowork_daily.py
python doubaowork_daily.py --only 1
python doubaowork_daily.py --no-notify
```

## 🐧 青龍面板

```bash
pip3 install requests
```

設定 `DOUBAOWORK_COOKIES`，建立任務：

```text
15 9 * * * python3 doubaowork_daily.py
```

首次接入請先手動執行 `--query`，確認帳號與活動狀態後再開啟定時。

## ☁️ GitHub Actions

工作流為 [../.github/workflows/daily.yml](../.github/workflows/daily.yml)。目前啟用手動觸發，排程區塊是註解狀態。預設執行唯讀 `query`；只有 `workflow_dispatch` 明確選擇 `mode=claim` 才提交簽到。未來啟用排程時也只會執行 `query`。

| Secret | 必填 | 用途 |
| :--- | :---: | :--- |
| `DOUBAOWORK_COOKIES` | 二選一 | 多帳號 Cookie |
| `DOUBAOWORK_COOKIE` | 二選一 | 單帳號 Cookie |
| `DOUBAOWORK_DEVICE_ID` | 否 | 設備 ID |
| `DOUBAOWORK_WEB_ID` | 否 | Web ID |
| `DOUBAOWORK_FINGERPRINT` | 否 | 指紋 |
| `DOUBAOWORK_PROXY` | 否 | 代理 |
| `DOUBAOWORK_CAMPAIGN_GROUP` | 否 | launch 缺少 `campaign_group_code` 時，query 專用的活動組詳情探測；claim 仍要求 launch 條件 |
| `PUSHPLUS_TOKEN` / `BARK_URL` / `WECOM_WEBHOOK` | 否 | 通知 |

若要啟用排程，取消兩行註解。`15 1 * * *` 使用 UTC，對應北京時間 09:15。

> 重要：部分帳號在 GitHub 託管 runner 的出口 IP 會得到 `campaign not found`，但同一 Cookie 在本機或可信 Tailscale exit node 可正常運作。此時 Actions 只作唯讀診斷，實際領取請使用可信本機/代理出口。

## 🔧 關鍵環境變數

| 變數 | 說明 |
| :--- | :--- |
| `DOUBAOWORK_COOKIES` | 多帳號：`備註\|cookie` |
| `DOUBAOWORK_COOKIE` | 單帳號 Cookie |
| `DOUBAOWORK_ACCOUNTS_FILE` | 帳號 JSON 檔案 |
| `DOUBAOWORK_DEVICE_ID` | 可選設備 ID |
| `DOUBAOWORK_WEB_ID` | 可選 Web ID |
| `DOUBAOWORK_FINGERPRINT` | 可選指紋；預設讀取 Cookie |
| `DOUBAOWORK_USER_AGENT` | 可選 User-Agent |
| `DOUBAOWORK_CLIENT_VERSION` | 可選版本，預設 `2.33.5` |
| `DOUBAOWORK_PROXY` | HTTP(S) / SOCKS5 代理 |
| `DOUBAOWORK_CAMPAIGN_GROUP` | query 的唯讀詳情探測用；不會繞過 claim 的 launch 前置 |
| `DOUBAOWORK_NO_NOTIFY` | `1` 關閉通知 |

## 📊 成功判據

領取介面回傳成功不是最終依據。送出領取後會重新讀取活動詳情，只接受 `checked_in_today=true`；`task_status=3` 不會覆蓋明確的 false。待確認任務保存在原子替換的 pending 台帳中，並由固定執行緒／跨程序鎖檔案保護。

## 🔒 隱私與安全

- Cookie 等同登入態。
- 只放在環境變數、GitHub Secrets 或本地暫存 shell。
- 不要把 Cookie 貼到公開 Issue、README、Release 或聊天。
- 日誌會遮罩 Cookie，不會寫入帳號資料。
- Cookie 若曾公開，請立即重新登入或使舊工作階段失效。

## 使用邊界與轉載聲明

官方版本免費。禁止付費包裝、付費部署、會員門檻、轉售、刪除署名、冒充作者、以作者身分或二維碼作背書，或搬運到無關帳號、群組與頻道引流。違規內容可能被要求下架；作者可暫停更新、封存或刪除倉庫。完整規則見 [../NOTICE.md](../NOTICE.md)。

## 🔗 專案連結

- [Releases](https://github.com/L0NE-6/DoubaoWork-Daily/releases)
- [Issues](https://github.com/L0NE-6/DoubaoWork-Daily/issues)
- [Changelog](../CHANGELOG.md)
- [License](../LICENSE)
