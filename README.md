# 假如苏联没有解体 — 架空历史地图动画

用代码生成的一条《钢铁雄心》战略地图风格架空历史短片（1920×1080，30fps，约 3 分 31 秒），外加一个用来观看的网页。

- **画面**：深色战略地图、阵营配色与发光国界、领土渐变、胶片颗粒与暗角；左上章节标题、右上年份、左下领土占比面板、右下比例尺与坐标；
  北约式部队番号牌、发光推进箭头、导弹/航线虚线弧、油气管道、冲击波纹、战术图地形纹理、国策选项面板、事件卡片、人物内心独白（打字机效果）、盖章字幕、尾声人物结局卡和片尾字卡。
- **声音**：无旁白，与参考片一致；原创合成配乐分三段——片头低沉铺垫（约 66 BPM）、政变开始后的管弦进行曲（约 104 BPM，弦乐断奏、圆号、太鼓、军鼓）、
  第九章起的弦乐慢板（约 60 BPM，无打击乐）；配合低频重击、界面提示音、打字声、呼啸声等音效。

## 目录

- `src/scenes.py` — 分镜脚本：每个镜头的时长、镜头位置、领土变化、箭头、部队、事件卡、独白、盖章等
- `src/render.py` — 时间线与逐帧绘制，管道输出给 ffmpeg；同时导出 `web/src/chapters.json`
- `src/audio.py` — 配乐与音效合成、混音
- `data/countries.geojson` — Natural Earth 1:110m 国界（公有领域）
- `web/` — Vite 网页：播放器、章节跳转、人物结局、下载

## 生成视频

需要 Python 3.10+ 和 ffmpeg。

```bash
pip install -r requirements.txt
scripts/fetch_fonts.sh                     # 下载 Noto Serif/Sans SC 字体
python3 -m src.render                      # 输出 build/jiaru_sulian_meiyou_jieti.mp4
python3 -m src.render --preview            # 每个镜头导出一张预览 PNG
python3 -m src.render --preview 30 95.5    # 指定秒数导出预览
python3 -m src.render --bgm 音乐.mp3        # 用自己的音乐替换合成配乐（自动循环）
```

## 运行网页

```bash
cp build/jiaru_sulian_meiyou_jieti.mp4 web/public/video/jiaru-sulian-meiyou-jieti.mp4
cd web && npm install && npm run dev       # http://127.0.0.1:4317
```
