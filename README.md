# 上海活动采集与复核

**简体中文** · [English](README.en.md) · [项目详情](https://a279679426.github.io/shanghai-events-mvp.html)

## 多个网页收录了同一场上海活动，怎么用 SQLite 去重？

用同一套流程处理来自不同页面的活动。把 HTML 或主办方投稿转为结构化记录，在 SQLite 中去重，再导出待复核的 JSON。

## 快速开始

使用 Python 3.11+ 和独立环境。从虚构的图书馆读书会开始，全程无需访问活动网站。

```sh
python -m pip install -r requirements.txt
python collector.py ingest --source library --html fixtures/library.html --db demo.sqlite
python collector.py export --db demo.sqlite --out demo.json
```

在空数据库上应看到 1 条解析成功、1 条待复核、0 条公开发布。重复导入同一份文件，检查导出结果有没有重复条目。

## 导入结果

```json
{"source":"library","parsed":1,"queued_for_review":1,"publicly_published":0}
```

## 使用说明

20 项测试通过，虚构样本导出 1 条待复核、0 条发布。

执行 `python -m unittest discover -s tests` 可运行 20 项测试。真实来源的访问、展示和报名权限需要分别核实。

## 相关文件

[collector.py](collector.py) · [fixtures/library.html](fixtures/library.html) · [fixtures/submission.json](fixtures/submission.json) · [tests/test_collector.py](tests/test_collector.py) · [详细使用说明](GUIDE.zh-CN.md)
