# 香港中文教師招聘追蹤

## 資料來源（僅限五站）
1. 教育局官方招聘索引和官立中小學非公務員教學職位頁
2. 香港教席網中文及普通話教師招聘
3. JobsDB 中文教師招聘列表
4. 明報 JUMP 教師招聘列表
5. CTgoodjobs Chinese Teacher 招聘列表

**已完全移除 Google News / Google 搜尋；不再使用任何 Google 來源採集招聘。**

## 更新方法
- GitHub Actions 工作流：`.github/workflows/daily.yml`
- 每天香港時間約 08:15 自動執行，也可在 Actions 手動 Run workflow。
- 工作流執行 `python update_jobs.py`，更新 `data/jobs.json`；GitHub Pages 在檔案推送後發布新版網頁。

## 中英文雙語關鍵詞
- 中文：中文教師、中國語文、普通話、漢語、中文科、代課教師、教學助理。
- English: Chinese Teacher, Chinese Language Teacher, Chinese Language and Literature Teacher, Mandarin Teacher, Putonghua Teacher, Primary Chinese Teacher, Secondary Chinese Teacher, Chinese Teaching Assistant, Supply / Substitute Chinese Teacher.
- 搜索不依賴 Google；只查詢五個指定招聘網站中的公開列表。不同招聘平台可能不支持某些查詢網址，將在抓取統計內反映。

## 收錄原則
- 聚焦中小學中文/中國語文/普通話教師及教學支援，包括全職、兼職、合約、代課；不以合約形式排除任何教師職位。
- **已知截止日期早於香港當日的職位一律移除。**
- 香港教席網需要有明確開放狀態和未到截止日。
- JobsDB／明報 JUMP／CTgoodjobs：僅保留能從當天公開列表辨識的獨立職位及最近14天刊登線索；沒有截止日期或未確認學校的必須標示「未核實」。這不是「確定未過期」的證明。
- 不保留前次已擷取但本次未重新確認的職位，不把失敗視為零空缺。
- 教育局只在列表提供明確的申請截止標籤時展示候選連結；仍需核對公告全文。

## 重要限制
- 招聘網站可能回傳 HTTP 403、405 或需要 JavaScript，從 GitHub Actions 的普通 HTTP 請求無法保證成功採集；目前的獨立平台來源未證明有完整的每日取得能力。
- `data/jobs.json` 的 `stats.platforms` 記載各平台成功抓取列表頁、找到的職位網址、保留數及錯誤訊息；`stats.edb` 記載教育局頁面檢查結果。
- 公開列表可能沒有截止日、PGDE要求或真正的學校名稱，不會推測或虛構。
- 網頁上的投遞狀態僅儲存在本機瀏覽器，不會自動發電郵提醒或投遞簡歷。
