# 假如苏联没有解体 — 架空历史地图动画

用 Python 逐帧生成的一部《钢铁雄心》战略地图风格架空历史短片（1920×1080，30fps，约 3 分 46 秒），外加一个用来观看的网页播放器。

本仓库只包含代码，不包含成片视频、预览图、地图数据和字体——这些都可以用下面的脚本下载或生成。

## 简介

- **剧情**：1991 年新联盟条约签署，苏联没有解体，之后三十五年（1991—2026）的地图推演。人物均为虚构。
- **地图**：Natural Earth 1:50m / 1:10m 两级精度随缩放切换——国界、省州界、河流、湖泊、带中文名的城市；
  战术特写额外叠加城区、公路、铁路和地形纹理。阵营配色、发光国界、胶片颗粒与暗角。国界采用中国视角绘制。
- **画面元素**：章节、年份、领土占比、比例尺与坐标；部队番号牌、推进箭头、导弹/航线弧线、油气管道、冲击波纹、
  国策面板、事件卡、人物内心独白（打字机效果）、盖章、中央大字、人物结局卡和片尾字卡。无旁白。
- **配乐**：默认使用 `src/audio.py` 原创合成的三段式配乐与音效；也可以用 `--bgm` 指定外部音轨。

## 目录

| 路径 | 说明 |
| --- | --- |
| `src/scenes.py` | 分镜脚本，所有时间都是绝对秒数 |
| `src/render.py` | 时间线与逐帧绘制，管道输出给 ffmpeg；同时导出 `web/src/chapters.json` |
| `src/geo.py` | 地图图层的读取、投影、分级简化与缓存 |
| `src/audio.py` | 合成配乐、音效与混音 |
| `scripts/fetch_fonts.sh` | 下载 Noto Serif/Sans SC 字体（SIL OFL）到 `fonts/` |
| `scripts/fetch_data.sh` | 下载 Natural Earth 地图数据（公有领域）到 `data/raw/` |
| `scripts/encode_web.sh` | 把成片压成网页用的视频与封面（`web/public/video/`） |
| `scripts/encode_4k_delivery.sh` | 把 4K 母版压成 HEVC 交付文件 |
| `web/` | Vite 网页：播放器、章节跳转、人物结局 |

## 依赖

- Python 3.10+，`pip install -r requirements.txt`（numpy、pillow、shapely）
- ffmpeg（导出视频时需要；只导出预览 PNG 不需要）
- curl（下载字体和地图数据）
- Node.js 18+（仅网页播放器需要）

## 渲染

所有命令都在仓库根目录执行，输出写到 `build/`。

```bash
pip install -r requirements.txt
scripts/fetch_fonts.sh                          # 字体，约 40 MB
scripts/fetch_data.sh                           # 地图数据，约 220 MB

python3 -m src.render --preview 30 95.5         # 只导出这几秒的预览 PNG（build/preview_ussr_*.png）
python3 -m src.render --range 30 33             # 只渲染 30–33 秒的测试片段
python3 -m src.render                           # 完整成片：build/jiaru_sulian_meiyou_jieti.mp4
python3 -m src.render --bgm 音轨.mp4 --no-sfx    # 使用外部音轨，关闭合成音效
python3 -m src.render --scale 2                 # 原生 4K（3840×2160）
```

其他选项：`--jobs N` 并行进程数（默认 CPU 核数），`--crf N` x264 质量，`--out 路径` 输出文件。
第一次运行会把投影和简化后的地图缓存到 `build/`，之后会快很多。

## 网页播放器

```bash
python3 -m src.render                      # 先生成成片
scripts/encode_web.sh                      # 压缩到 web/public/video/
cd web && npm install && npm run dev       # http://127.0.0.1:4317
```

## 数据与许可

地图数据来自 [Natural Earth](https://www.naturalearthdata.com/)（公有领域），字体为 [Noto CJK](https://github.com/notofonts/noto-cjk)（SIL Open Font License），均在运行时下载，不随仓库分发。
