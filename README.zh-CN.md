<p align="center">
  <img src="media/icon.svg" width="88" height="88" alt="">
</p>

<h1 align="center">南科大校园漫游 · 建模工具</h1>

<p align="center">将 Blender 校园母版导出为网页分区模型，逐段检查铺装，按同一机位复核改动。</p>

<p align="center">
  <a href="https://sustech-campus.online/?lang=zh"><img src="https://img.shields.io/badge/%E5%9C%A8%E7%BA%BF%E6%BC%AB%E6%B8%B8-087F72?style=flat-square" alt="在线漫游"></a>
  <a href="https://github.com/sustech-campus/sustech-campus-walk"><img src="https://img.shields.io/badge/GitHub-Campus_Walk-24292F?style=flat-square&amp;logo=github&amp;logoColor=white" alt="GitHub 网页工程"></a>
  <a href="https://www.modelscope.cn/datasets/hanxudong159/sustech-campus"><img src="https://img.shields.io/badge/ModelScope-%E6%A8%A1%E5%9E%8B%E4%B8%8B%E8%BD%BD-3564E8?style=flat-square" alt="魔搭模型下载"></a>
</p>

<p align="center">
  <a href="https://www.blender.org/download/releases/4-0/"><img src="https://img.shields.io/badge/Blender-4.0-E87508?style=flat-square&amp;logo=blender" alt="Blender 4.0"></a>
  <a href="https://www.python.org/"><img src="https://img.shields.io/badge/Python-3.11-3977A8?style=flat-square&amp;logo=python&amp;logoColor=white" alt="Python 3.11"></a>
  <a href="https://nodejs.org/"><img src="https://img.shields.io/badge/Node.js-22%2B-518339?style=flat-square&amp;logo=nodedotjs&amp;logoColor=white" alt="Node.js 22+"></a>
</p>

<p align="center"><a href="README.md">English</a> &nbsp;·&nbsp; <strong>简体中文</strong></p>

[![导出后的校园场景，画面中可见地标、飞行仪表与机位栏](media/campus-zh.jpg)](https://sustech-campus.online/?lang=zh)

[南科大校园漫游](https://github.com/sustech-campus/sustech-campus-walk)让你在浏览器中飞越深圳的南方科技大学。Studio 将[魔搭上的 Blender 场景](https://www.modelscope.cn/datasets/hanxudong159/sustech-campus)导出为网页使用的分区模型、植被、材质贴图和灯光。每次导出都会生成独立的预览站点，原始场景和网页工程保持不变。

| 想做什么 | 需要准备什么 |
| --- | --- |
| [在线漫游](https://sustech-campus.online/) | 支持 WebGL 2 的浏览器 |
| [检查现有网页](#检查现有网页) | 两个代码仓库、Python、NumPy 和 Node.js |
| [导出并预览](#导出并预览) | 在上述工具基础上准备 Blender 4.0 和校园模型 |

## 检查现有网页

准备 Python 3.11 和 Node.js 22 或以上版本。以下命令适用于 Linux 和 macOS，会把两个仓库放在同一父目录下。地面检查直接读取网页资源，可以先运行检查再下载模型。

```sh
git clone https://github.com/sustech-campus/sustech-campus-walk.git
git clone https://github.com/sustech-campus/sustech-campus-studio.git
cd sustech-campus-studio
python3 -m venv .venv
. .venv/bin/activate
python3 -m pip install numpy
python3 build.py --check-only
```

检查覆盖[楼前及周边的 21 段路线](audit/walk42.json)、[全校 122 段路线](audit/walk41.json)和[未来广场草坪](tools/check_plaza_lawn.py)。如果网页工程位于其他位置，检查和导出时都可以给 `build.py` 加上 `--web /path/to/sustech-campus-walk`。

## 下载 Blender 模型

从[魔搭数据集](https://www.modelscope.cn/datasets/hanxudong159/sustech-campus)下载 `SUSTech-Campus.blend`，保存到本仓库的 `model/` 目录。也可以在 Studio 根目录保持虚拟环境开启，用以下命令单独下载模型。

```sh
python3 -m pip install modelscope-hub
ms-hub --endpoint https://www.modelscope.cn download hanxudong159/sustech-campus \
  SUSTech-Campus.blend --repo-type dataset --local-dir model
```

文件约 1.06 GiB，32 张图像已全部内嵌，可直接用 Blender 4.0 打开。编辑前可将文件的 SHA-256 与[参考校验值](model/SHA256SUMS)比对，确认下载完整。

```sh
(cd model && shasum -a 256 -c SHA256SUMS)
```

## 导出并预览

Studio 默认读取 `model/SUSTech-Campus.blend`。如果编辑后另存了副本，用 `--model` 指定副本的路径。`--out` 需指向两个仓库之外尚未创建的目录。若系统找不到 `blender` 命令，可加上 `--blender /path/to/blender` 指定可执行文件。

```sh
stage="$(mktemp -d)/campus"
python3 build.py --model model/SUSTech-Campus.blend --out "$stage" &&
  python3 -m http.server 4174 --bind 127.0.0.1 --directory "$stage/public"
```

看到 `Validated site` 后，打开[本地预览](http://127.0.0.1:4174/?lang=zh)。预览服务器只提供 `public/` 目录中的网页资源，中间几何文件保留在 `geometry/`。

复核改动时，可在两个版本中选择同一机位进行对比。批量截图可使用 Python Playwright 和 Chromium 回放 [65 个参考机位](audit/views42.json)。同机位截图、地面路线回放和更新网页资源的步骤见[导出指南](.agents/skills/sustech-model-export/SKILL.md)。

## 测试建模工具

向 `main` 推送改动或创建面向 `main` 的合并请求时，[Studio CI](.github/workflows/ci.yml) 会自动运行。在 Studio 根目录中使用 Python 3.11 和 Node.js 24 可复现这些检查。

```sh
npm ci --ignore-scripts --no-audit --no-fund
npm test
```

测试覆盖脚本语法、路线与机位数据、输出目录保护和 Three.js 打包结果，无需 Blender 或网页工程。

## 参与项目

[纠正校园模型](https://github.com/sustech-campus/sustech-campus-studio/issues/new?template=campus.yml) · [反馈工具问题](https://github.com/sustech-campus/sustech-campus-studio/issues/new?template=tools.yml) · [贡献指南](https://github.com/sustech-campus/.github/blob/main/CONTRIBUTING.zh-CN.md)

如果模型与实景有出入，写下地点和你观察到的差异即可。可以用地标描述位置，也可以直接附上漫游分享链接。

## 许可

| 内容 | 许可 |
| --- | --- |
| 独立构建工具、网页资源打包与检查工具、测试和 CI | [Apache-2.0](LICENSES/Apache-2.0.txt) |
| 在 Blender 中运行的 Python 脚本及操作其对象的辅助模块 | [GPL-3.0-or-later](LICENSES/GPL-3.0-or-later.txt) |
| 原创模型、贴图、截图、机位与路线数据、文档 | [CC BY-NC 4.0](LICENSES/CC-BY-NC-4.0.txt) |

各源文件开头的 SPDX 标记注明了对应许可。原创模型和文档允许署名后非商业分享及改编，请注明修改。地图数据和校方标识等第三方内容沿用各自条款。详见[许可范围](LICENSE)及[第三方声明](THIRD_PARTY_NOTICES.md)。
