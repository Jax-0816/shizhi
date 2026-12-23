# 拾知 · 每日选题

「拾知」读作 shí zhī。每天拾起一点有趣、有用的知识，把它变成值得分享的短视频选题。

[打开拾知](https://jax-0816.github.io/shizhi/)

免登录的静态选题页。每天从六个公开订阅源挑选近期动态，穿插生活和科普内容。打开一条选题可查看来源、推荐理由和拍摄思路，生成本地口播草稿。没有广告、付费模型或运行时第三方脚本。

## 本地预览

已生成的 HTML 可直接双击。要在电脑上刷新一期，在项目根目录执行以下命令。需要 Python 3.11 或更高版本、curl 和联网环境，无需安装 Python 依赖。

```sh
python3 -m unittest -q
python3 daily.py
open dist/index.html
```

最后一条是 macOS 命令，其他系统直接打开 `dist/index.html`。请不要直接修改生成的 HTML，下次更新会覆盖它。

## 上线到自己的 GitHub

1. 在 GitHub 建空的公开仓库。将解压后的 **shizhi 文件夹内容** 放在仓库根目录，默认分支用 `main`。务必包含隐藏的 `.github/workflows/daily.yml`。用 GitHub Desktop 可以添加整个本地仓库。若已有同名仓库，先在新分支合并，避免覆盖原文件。
2. 到仓库 **Settings → Pages → Build and deployment → Source** 选择 **GitHub Actions**。如果首次提交比开通 Pages 更早，首次部署可能失败，设置完成后手动重新运行。
3. 到 **Actions → 每日选题 → Run workflow**，首次保持推送选项未勾选。等待发布成功，打开部署记录中的网址。检查选题总数、原文、手机布局和收藏，再配置推送。

## 飞书推送

1. 在有权限的飞书群内打开 **设置 → 群机器人 → 添加机器人 → 自定义机器人**。确认群成员都可以看到选题。建议启用签名校验。如设置关键词，可用「拾知」。
2. 在 GitHub 仓库 **Settings → Secrets and variables → Actions → New repository secret** 添加 `FEISHU_WEBHOOK`，值为该机器人的完整 Webhook。若启用了签名校验，再添加 `FEISHU_SECRET`，值为机器人签名密钥。两项都只放在 Secrets 中，不写到代码、文档或网页里。
3. 保存配置后等待自动推送即可。需要立即收到今日早报时，也可手动运行并勾选发送。当天已经成功推送时，手动运行只刷新网页。未配置 Webhook 时跳过推送。

北京时间每天 **08:17** 首次尝试，另在 **08:47、09:37、11:37、15:37、19:37** 检查补发。实际启动时间以 GitHub 排队情况为准。工作流串行执行，`delivery.py` 按北京时间核对当日「推送飞书早报」步骤，已有成功记录时跳过后续自动任务。未发送时，先采集和发布网页，再推送前三条及网址。推送到 main 只更新页面。若飞书已接收但网络中断导致未记录成功，补发时仍可能重复。

GitHub 高峰期可能延迟或漏跑，公开仓库连续 60 天无活动可能停用定时任务，可在 Actions 重新启用。公开仓库的标准运行器和 Pages 按当前政策可免费使用。群机器人是否可用取决于群和组织权限。

## 怎么改，哪些内容会公开

- `daily.py` 管理来源和排序。只取近 8 天的订阅项，按新鲜程度、来源、吸引力和实用性等规则排序，按链接与标题相似度去重。每个来源最多四条。首页优先展示一条动态和两条不同类别的常青选题。目标 10～15 条，来源不足时宁少勿重复。完全没有有效动态时停止本次部署，保留上期。
- `topics.json` 里的 `notes` 可按原文完整网址添加自写标题、摘要、拍法和可选的口播稿。只在对应动态入选时生效。`evergreen` 存放轮换的长期素材，沿用「科学趣闻」或「生活妙招」分类。首版共 8 条，每个分类 4 条，首推内容每 4 天轮换一遍，后续建议定期扩充。
- `site/` 是布局、样式和交互，`notify.py` 只管飞书。网页把数据、插画和逻辑打包进一个 HTML。只有 `dist` 被部署，但**整个公开仓库及其提交历史均可读取**。不要放私人内容、凭证或不希望公开的选题。
- 自动摘要取自订阅源，部分可能是英文。媒体报道作为线索使用，不代表已验证。稿件由本地模板或自写稿生成，录制前核实日期、数字、适用范围和素材使用权。收藏只保存在当前浏览器，清除站点数据会丢失。手动编辑的口播稿只保留到本次页面关闭或刷新，请及时复制。
- 以后可以在同一仓库迭代。要改成仅本人访问，先把私有数据移到受保护的后端，验证登录和权限，再停用公开入口。前端隐藏按钮不能保护已公开的信息。

[GitHub Pages](https://docs.github.com/en/pages/getting-started-with-github-pages/using-custom-workflows-with-github-pages) · [定时任务限制](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule) · [飞书群机器人](https://open.feishu.cn/document/client-docs/bot-v3/add-custom-bot?lang=zh-CN)

## MediFlow 数据接口

构建同时发布 `dist/issue.json`，与网页内嵌数据同一期。MediFlow 从 `https://jax-0816.github.io/shizhi/issue.json` 读取，原网站继续独立运行。

- `schemaVersion: 1`、`issueId`、`updatedAt`（含时区）、`missing` 和 `items` 为数据契约。
- 每条选题含稳定 `id`，以及 `title/category/source/url/date/kind/fact/why/angle/script`。
- 常青选题在 `topics.json` 中显式维护 ID；编辑标题或调整顺序时保持 ID 不变，新主题分配新的唯一 ID。
- 动态选题 ID 来自原文 URL 身份，保留文章查询参数，只清理已知追踪参数。排名与发布日期不参与 ID。
- 收藏和用户稿件由 MediFlow 私有工作台保存，不写入本公开站。

运行 `python3 -m unittest` 验证导出与原功能。合并后沿用现有 GitHub Actions 发布整个 `dist`，无需增加采集服务。
