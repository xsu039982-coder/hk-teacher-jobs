# 香港中文教师招聘追踪网页

## 直接使用
下载并解压 ZIP，打开 `index.html` 即可看到初始职位及个人投递状态筛选。若浏览器不允许通过 `file://` 载入 `data/jobs.json`，在本目录运行 `python3 -m http.server 8000`，打开 `http://localhost:8000`。

## 开启每天自动更新
1. 创建 GitHub 仓库，将 ZIP 内**所有文件**上传到仓库根目录（包括 `.github/workflows/daily.yml`）。
2. 在仓库 **Settings → Pages → Build and deployment** 选择 `Deploy from a branch`，选择 `main` / `(root)`；等待发布后网页有固定公开网址。
3. 在 **Actions** 页面开启工作流；选择 `Refresh HK Chinese teacher leads`，可以先手动 Run workflow。随后每天约香港时间 08:15 自动运行（GitHub 可能延迟或中止定时任务）。
4. 在 **Settings → Actions → General → Workflow permissions** 确认工作流拥有写权限，否则自动提交会失败；仓库内工作流已申请 `contents: write`。

## 数据与提醒的限制
- 搜索来源是 Google News RSS，筛选到的仅是**可能相关的线索**，不保证全部是职位或仍开放；因此显示为 `未核实`，截止日期为空。RSS 服务变化或反爬可能影响更新。
- 初始教育局官立小学招聘来源由 2026-11-23 搜索核对，仅供查看；以官方原文为准。官方招聘公告有可能更新。
- 网页显示临近截止提示，仅在打开网站时看到，不能自行向手机或邮箱发送推送。ChatGPT 内单独设置的每日招聘查询任务可以提供主动提醒，两者的数据/状态不自动同步。
- 本地投递状态仅存浏览器 localStorage，更换浏览器设备将不会同步。不能储存简历，也不会自动投递。请勿在公开 GitHub 仓库存放个人信息。
- 要做真正端到端自动采集并发送邮件，需再接入具有访问权限的招聘来源 API / 服务及邮件服务，或专用后端。
