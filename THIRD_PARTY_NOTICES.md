# 第三方声明

[根目录的许可](LICENSE)适用于月见的第一方代码及程序。下列项目保留各自的版权和许可。这个源码仓库不分发第三方运行时、词典数据库、新闻视频或新闻字幕。

## 软件组件

| 组件 | 用途和许可材料 |
| --- | --- |
| [Python](https://www.python.org/) | 运行时，见 [Python 许可](https://docs.python.org/3/license.html) |
| [Qt for Python / PySide6](https://doc.qt.io/qtforpython-6/) 与 Shiboken | GUI、多媒体及 Python 绑定。根据实际使用的模块和构建核对 [Qt 许可](https://www.qt.io/licensing/) |
| [Requests](https://github.com/psf/requests)、[pywin32](https://github.com/mhammond/pywin32) | HTTP 请求及 Windows 平台接口 |
| [youtube-transcript-api](https://github.com/jdepoix/youtube-transcript-api)、[yt-dlp](https://github.com/yt-dlp/yt-dlp) 和 [yt-dlp-ejs](https://github.com/yt-dlp/ejs) | 字幕及媒体访问，依赖安装包所附声明适用 |
| [FFmpeg / FFprobe](https://ffmpeg.org/legal.html)、[Node.js](https://github.com/nodejs/node/blob/main/LICENSE) | 独立外部程序，FFmpeg 许可随实际编译选项而异 |
| [Inno Setup](https://jrsoftware.org/isinfo.php) | 可选安装程序构建工具 |

如需分发自行构建的程序，应针对实际组件和版本核对再分发条件，随附所需的许可、版权声明、对应源码或获取方式，并保留适用的库替换权利。构建脚本仅复制提供给它的材料。

## 词典

- [ECDICT](https://github.com/skywind3000/ECDICT) 提供英文词目、词形、考试标签和释义。构建时使用上游 MIT 许可文件。
- [Princeton WordNet](https://wordnet.princeton.edu/license-and-commercial-use) 提供可选英文词义和词形补充。构建脚本从本地数据包读取许可文件。
- `scripts/webterms.txt` 收录项目补充词条。词频推断等级仅供学习参考。

## 服务与新闻内容

YouTube、新闻机构和 DeepSeek 分别提供外部内容或服务。月见不拥有第三方音视频、字幕、商标或新闻报道的权利。程序许可不授予这些内容的再分发权。
