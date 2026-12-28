# 翻译工具：当前仓库使用指南

[葡萄牙语参考](../README.md) · [Shell 文档](../../../README.md)

以下命令均从仓库根目录执行。翻译文件位于 `ii/translations/`，源代码目录为
`ii/`。其他 Quickshell 配置不属于本翻译工具的扫描范围。

## 工具与依赖

- `translation-manager.py`：提取文本，交互式更新翻译。
- `translation-cleaner.py`：清理未使用的键，或按参考语言同步。
- `manage-translations.sh`：Bash 包装脚本；`status` 使用 `jq` 统计键数。

Python 工具仅使用标准库。脚本中的旧默认路径和包装脚本计算的源码根目录
不完全适用于当前结构，因此应明确指定两个目录。

## 帮助与文本提取

```sh
python3 -B ii/translations/tools/translation-manager.py --help
python3 -B ii/translations/tools/translation-cleaner.py --help
bash ii/translations/tools/manage-translations.sh --help

python3 -B ii/translations/tools/translation-manager.py \
  --translations-dir ii/translations --source-dir ii --extract-only --show-temp
```

提取操作会创建临时文件，但不会更新翻译 JSON。工具识别静态的
`Translation.tr(...)` 调用；动态文本需要人工检查。本 shell 通过
`import qs.services` 提供翻译服务。

使用包装脚本查看状态：

```sh
bash ii/translations/tools/manage-translations.sh \
  --trans-dir ii/translations --source-dir ii status
```

## 会修改翻译文件的操作

```sh
python3 -B ii/translations/tools/translation-manager.py \
  --translations-dir ii/translations --source-dir ii --language zh_CN

python3 -B ii/translations/tools/translation-cleaner.py \
  --translations-dir ii/translations --source-dir ii --clean

python3 -B ii/translations/tools/translation-cleaner.py \
  --translations-dir ii/translations --source-dir ii --sync --source-lang en_US
```

更新时会询问是否添加或删除键；清理时会询问是否删除未使用的键。
同步会使用参考语言的值补全缺失项，并在确认后删除多余键。
`--yes` 会自动接受确认提示。

管理器与清理功能会按代码规则生成 `<语言>.json.bak`，清理时可用
`--no-backup` 禁用备份。同步不使用相同的备份流程。批量修改前请保留副本
或检查 Git 差异。`/*keep*/` 标记用于清理逻辑，不应假设它会阻止同步删除多余键。

包装脚本使用 `--trans-dir`、`--lang`；Python 工具使用
`--translations-dir`、`--language`。目录名包含空格时，请直接调用 Python
脚本并为参数加引号；包装脚本的基础参数字符串未完整引用。

## 格式与恢复

使用 UTF-8 JSON，并保留 `%1` 等消息占位符。确认备份存在且内容正确后，
可执行以下命令替换当前文件：

```sh
cp ii/translations/zh_CN.json.bak ii/translations/zh_CN.json
```

验证文档本身不需要执行翻译更新、清理、同步或恢复。
