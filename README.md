# 假如苏联没有解体 — 架空历史地图动画

用代码生成的一条《钢铁雄心》战略地图风格架空历史短片（1920×1080，30fps，3 分 46 秒），外加一个用来观看的网页。

- **节奏**：28 个镜头的切点、盖章、事件卡、人物独白、战术图特写都按参考视频的时间轴逐秒对齐
  （片头 0–9 秒、序章 9–23 秒、23 秒重拍进入第一章、3:01 转入尾声慢板、3:10 大字日期、3:16 中央标题、3:26 人物结局、3:39 片尾）。
- **地图**：Natural Earth 1:50m / 1:10m 两级精度随缩放切换——国界、省州界、河流、湖泊、带中文名的城市；
  战术特写额外叠加城区、公路、铁路和地形纹理。阵营配色、发光国界、胶片颗粒与暗角。
- **画面元素**：左上章节、右上年份、左下领土占比、右下比例尺与坐标；部队番号牌、推进箭头、导弹/航线弧线、油气管道、冲击波纹、
  国策面板、事件卡、人物内心独白（打字机效果）、盖章、中央大字、人物结局卡和片尾字卡。无旁白。
- **配乐**：用 `--bgm 参考视频.mp4 --no-sfx` 直接使用参考视频的音轨（参考音轨自带音效，所以关掉合成音效）；
  不传 `--bgm` 时使用 `src/audio.py` 里按同样三段结构原创合成的配乐和音效。

## 目录

- `src/scenes.py` — 分镜脚本，所有时间都是绝对秒数
- `src/geo.py` — 地图图层的读取、投影、分级简化与缓存
- `src/scenes_japan.py` — 《假如日本没有无条件投降》分镜（同一节拍时间线，1945 年四国分区方案）
- `src/render.py` — 时间线与逐帧绘制，管道输出给 ffmpeg；同时导出 `web/src/chapters.json`
- `src/audio.py` — 合成配乐、音效与混音
- `web/` — Vite 网页：播放器、章节跳转、人物结局、下载

## 生成视频

需要 Python 3.10+ 和 ffmpeg。

```bash
pip install -r requirements.txt
scripts/fetch_fonts.sh                                   # Noto Serif/Sans SC 字体
scripts/fetch_data.sh                                    # Natural Earth 地图数据
python3 -m src.render --bgm 参考视频.mp4 --no-sfx          # 用参考视频音轨，输出 build/jiaru_sulian_meiyou_jieti.mp4
python3 -m src.render                                    # 用原创合成配乐
python3 -m src.render --preview 30 95.5                  # 指定秒数导出预览 PNG
python3 -m src.render --film japan --bgm 参考视频.mp4 --no-sfx   # 第二部《假如日本没有无条件投降》（手机端放大字幕/UI）
```

## 运行网页

```bash
scripts/encode_web.sh                      # 压缩成网页用的视频与封面（web/public/video/）
cd web && npm install && npm run dev       # http://127.0.0.1:4317
```
