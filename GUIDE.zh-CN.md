# 上海活动采集与复核 · 开发与使用说明

[返回项目首页](README.md)

下文使用在仓库根目录建立的 `.venv` 虚拟环境。

## 用已保存的公开页面验证

在规则允许的研究范围内手动保存 HTML 后，用 `--html /绝对路径/页面.html` 导入。不要把页面中的令牌、Cookie 或脚本拿来调用未公开接口。原型不执行任何网页 JavaScript。

本次真实 HTTP 单页响应已在研究工作区验证，未把包含站点脚本/令牌的原始 HTML 或真实活动数据库纳入交付包。`smoke-results.json` 提供结果：上图 5、活动行 12、豆瓣 10，共 27 条；重复导入仍是 27 条。上图 1 条跨月展期没有解析到开始时间，需人工补核；活动行默认列表 12 条类别未判定；豆瓣范围不是准确场次。以上全部未发布。

## 可选的一次联网请求

`sources.json` 默认关闭全部来源。逐源看清站点规则、记录此次采集用途和范围后，可设置：

- `enabled=true`：启用人工执行的单页采集。
- `terms_reviewed=true`：已经完成该来源规则复核。
- `basis_reference`：填写规则页/开放许可/自愿供稿许可或内部复核记录地址；不强制要求商业合同。
- `robots_missing_reviewed=true`：仅当 robots 返回 HTTP 404、且已人工评估缺失情形时适用；不能绕过明确拒绝。
- `publication_allowed`：预留字段。当前无发布功能，设置为 true 也不会发布。

```sh
.venv/bin/python collector.py ingest --source library --fetch --config sources.json --db .local/research.sqlite
```

自动检查 robots；遇 HTML 伪 robots、拒绝、异常、重定向、超时等停止并记失败。HTTP 200 不代表提取成功；找不到卡片会产生 EMPTY_RESULT，不会取消或删除历史活动。原型拒绝自动跟随重定向，需要显式审查新入口。只访问代码内固定的三个列表域名，不接受任意抓取 URL。

此命令没有跨次任务预算、缓存、自动退避或定时调度。不要直接放入无限循环。报告中的限速、重试与监控方案是下一阶段工作；本次没有创建后台任务。

## 主办方自愿投稿

请用与来源记录相同的 schema 提交 JSON 数组，固定 `source=organizer_submission`，`source_record_id` 为主办方稳定 ID。同一 ID 修改时间可更新活动候选并留下修订；不同场次使用不同 ID。示例在 `fixtures/submission.json`，均为虚构内容。

```sh
.venv/bin/python collector.py import-json fixtures/submission.json --db .local/demo.sqlite
```

导入只验证字段，不证明投稿者身份或授权；所有投稿继续进入人工复核。真实使用时另存投稿许可、主办方身份核验和编辑决策。当前不接受表单、不发送邮件、不联系任何主办方。

## 存储与去重

SQLite 包含 `source_records`、`revisions`、`review_queue`、`runs`。来源 ID 幂等；修订哈希不含观测时间。上图列表未确认稳定详情 ID，暂用标题与日期生成 ID，改名/改期可能产生新候选，需要人工映射。

跨来源只有日期相同、规范化地点完全一致、标题相似度 ≥0.88 时生成候选；它没有自动合并，也不代表重复已经核准。日期缺失不比较。这个规则优先避免错误合并，召回率有限，后续需要场馆标准化与人工标注样本。

`source_url` 只接受 HTTPS，清除跟踪参数但保留语义查询。上图没有可确认详情链接时记录列表 URL，不伪造直达报名链接。地点无法确认上海或显示线上时会进入复核。分钟时间含 `+08:00`；活动行仅给日期时保持日期精度，不补午夜；缺失价格保留 null，余票与活动状态 unknown。

## 证据与验证文件

| 文件 | 内容 |
|---|---|
| `方案与核验报告.md` | 完整实施方案及来源引用 |
| `access-evidence.json` | 15 个入口的单次请求结果，前 10 个含 robots 探测；UTC 时间戳 |
| `github-evidence.json` | GitHub 仓库、许可证、最近 push 和提交标识；失败候选也保留 |
| `smoke-results.json` | 真实页面解析与重复写入统计；不含完整活动内容 |
| `validation.json` | 自动测试与 CLI 验证汇总 |
| `tests/` | 幂等、修订、时间精度、上海范围、robots、空页、重复候选等回归验证 |

本项目只验证本次单页抽取与基础数据管线。没有宣称覆盖“上海所有活动”、获得来源授权、已部署连续采集或实现三类均衡。正式对外展示前，按报告完成来源规则复核、编辑核验和连续试运行。
