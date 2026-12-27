# Windows 构建说明

以下步骤以 Windows x64 和 Python 3.13 为例。先按[项目首页](../README.md)准备 Python 环境。所有命令均在仓库根目录执行。

## 离线词典

在仓库根目录新建 `components\lex\`。脚本只读取本地文件，不会自动下载数据。

1. 从 [ECDICT](https://github.com/skywind3000/ECDICT) 获取 `stardict.7z` 并解压，将 `stardict.csv` 和对应的上游 `LICENSE.txt` 放入该目录。已验证的 CSV 包含 word、translation、definition、phonetic、tag、frq、bnc 和 exchange 字段。
2. 若需 WordNet，将 [NLTK 数据仓库](https://github.com/nltk/nltk_data/tree/gh-pages/packages/corpora) 的 `wordnet.zip` 保存为同一目录下的 `wn.zip`，保留内部的 `wordnet/` 目录结构。
3. 在空的输出目录中执行以下命令。重建前请先备份或移走旧版数据库。

```powershell
.\.venv\Scripts\python.exe -X utf8 scripts\build_lexicon.py
.\.venv\Scripts\python.exe -X utf8 scripts\build_reverse_index.py
```

结果保存在 `components\lex\`。正向词典为 `moonlex.sqlite`，中文反查索引为 `search.sqlite`，统计信息为 `stats.json`。若使用 WordNet，还会生成 `wordnet-license.txt`。源码模式直接读取这些文件。初次构建会处理数百万条词目，请预留足够的磁盘空间。

## Windows 便携版

准备一个独立的 `components\` 目录。请勿使用已投入使用的个人数据目录作为组件来源。

| 目录 | 内容 |
| --- | --- |
| `components/runtime/` | Windows x64 Python 3.13 嵌入式发行版，包含 python.exe、pythonw.exe、python313.zip、依赖包、Qt 插件及 pywin32 所需 DLL |
| `components/tools/` | ffmpeg.exe、ffprobe.exe、node.exe |
| `components/lex/` | 上一步生成的词典、统计信息及授权文件 |
| `components/licenses/` | 运行时、第三方 Python 包与外部工具所需的授权和声明材料 |

建议从 [Python 官方发行页](https://www.python.org/downloads/windows/) 获取嵌入式发行版。使用同架构的 Python 3.13 为嵌入式环境准备依赖，保留各包元数据。确保 `win32crypt` 可以由嵌入式解释器直接导入，并将依赖的 pywin32 DLL 放入加载路径。程序使用的 `runtime/python313._pth` 至少包含以下路径，每行一项。

```text
python313.zip
.
../app
```

准备好 .NET Framework 4.x 的 64 位 C# 编译器后执行以下命令。

```powershell
.\.venv\Scripts\python.exe -X utf8 scripts\build_windows.py
```

便携版输出到 `dist\TsukiDailyNews\`。脚本拒绝覆盖现有目录，避免误伤已有用户数据。可通过 `--components`、`--lex`、`--output` 指定自定义路径。便携版启动器为 `TsukiDailyNews.exe`。

## 可选安装包

在 **全新、未运行过** 的默认便携版目录上，用 [Inno Setup 6](https://jrsoftware.org/isinfo.php) 编译 `packaging\installer.iss`。安装脚本以 `dist\TsukiDailyNews\` 为输入，输出 `dist\TsukiDailyNews-4.4.0-Setup.exe`。分发前请核查[第三方材料](../THIRD_PARTY_NOTICES.md)，避免包含个人配置、日志、媒体、密钥或无权分发的组件。
