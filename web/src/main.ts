import "./style.css";
import data from "./chapters.json";

type Chapter = { title: string; en: string; start: number; date?: string };
type Character = { name: string; role: string; faction: string; fate: string };

const VIDEO_SRC = "/video/jiaru-sulian-meiyou-jieti.mp4";
const POSTER_SRC = "/video/poster.jpg";
const chapters = data.chapters as Chapter[];
const characters = data.characters as Character[];

function fmt(t: number) {
  const m = Math.floor(t / 60);
  const s = Math.floor(t % 60);
  return `${m}:${s.toString().padStart(2, "0")}`;
}

function el<K extends keyof HTMLElementTagNameMap>(tag: K, cls?: string, text?: string) {
  const node = document.createElement(tag);
  if (cls) node.className = cls;
  if (text !== undefined) node.textContent = text;
  return node;
}

const app = document.querySelector<HTMLDivElement>("#app")!;

const header = el("header", "hero");
header.append(
  el("p", "kicker", "架空推演 · ALT HISTORY"),
  el("h1", "title", "假如苏联没有解体"),
  el("p", "lede", "一纸新联盟条约，让红色帝国多活了三十五年。以《钢铁雄心》式战略地图推演 1991—2026 的另一种世界。"),
);
const meta = el("div", "meta");
for (const m of [`时长 ${fmt(data.duration)}`, "1920×1080 · 30fps", `${chapters.length - 2} 个章节`, "人物虚构"]) {
  meta.append(el("span", "", m));
}
header.append(meta);

const stage = el("section", "stage");
const frame = el("div", "frame");
const video = el("video");
video.src = VIDEO_SRC;
video.poster = POSTER_SRC;
video.controls = true;
video.preload = "metadata";
video.playsInline = true;
const status = el("div", "status", "正在加载视频…");
frame.append(video, status);

const timeline = el("div", "timeline");
const progress = el("div", "timeline-progress");
timeline.append(progress);
for (const c of chapters) {
  const mark = el("button", "mark");
  mark.style.left = `${(c.start / data.duration) * 100}%`;
  mark.title = `${c.title} · ${fmt(c.start)}`;
  mark.setAttribute("aria-label", `跳转到 ${c.title}`);
  mark.addEventListener("click", () => seek(c.start));
  timeline.append(mark);
}

const actions = el("div", "actions");
const now = el("div", "now");
const download = el("a", "btn", "下载视频 MP4");
download.href = VIDEO_SRC;
download.setAttribute("download", "假如苏联没有解体.mp4");
actions.append(now, download);
stage.append(frame, timeline, actions);

const chapterSection = el("section", "section");
chapterSection.append(el("h2", "section-title", "章节 · CHAPTERS"));
const list = el("ol", "chapters");
const items: HTMLLIElement[] = [];
chapters.forEach((c) => {
  const li = el("li", "chapter");
  const btn = el("button", "chapter-btn");
  btn.append(el("span", "chapter-time", fmt(c.start)), el("span", "chapter-name", c.title), el("span", "chapter-en", c.en));
  btn.addEventListener("click", () => seek(c.start));
  li.append(btn);
  list.append(li);
  items.push(li);
});
chapterSection.append(list);

const castSection = el("section", "section");
castSection.append(el("h2", "section-title", "尾声 · 他们后来怎么样了"));
const cast = el("div", "cast");
for (const p of characters) {
  const card = el("article", `person faction-${p.faction.toLowerCase()}`);
  card.append(el("h3", "person-name", p.name), el("p", "person-role", p.role), el("p", "person-fate", p.fate));
  cast.append(card);
}
castSection.append(cast);

const footer = el("footer", "footer");
footer.append(
  el("p", "", "本片为架空推演：人物均为虚构，部分时间线参考真实历史。画面由代码生成，节奏按参考视频逐镜对齐，配乐使用参考视频的音轨。"),
  el("p", "", "地图数据：Natural Earth（公有领域）。"),
);

app.append(header, stage, chapterSection, castSection, footer);

function seek(t: number) {
  video.currentTime = t + 0.01;
  video.play().catch(() => undefined);
  stage.scrollIntoView({ behavior: "smooth", block: "start" });
}

function currentIndex(t: number) {
  let idx = 0;
  chapters.forEach((c, i) => {
    if (t >= c.start) idx = i;
  });
  return idx;
}

let lastIdx = -1;
function update() {
  const t = video.currentTime || 0;
  progress.style.width = `${(t / data.duration) * 100}%`;
  const idx = currentIndex(t);
  if (idx !== lastIdx) {
    items.forEach((li, i) => li.classList.toggle("active", i === idx));
    const c = chapters[idx];
    now.textContent = `正在播放：${c.title}${c.date ? ` · ${c.date}` : ""}`;
    lastIdx = idx;
  }
}

video.addEventListener("timeupdate", update);
video.addEventListener("seeked", update);
video.addEventListener("loadeddata", () => status.remove());
video.addEventListener("error", () => {
  status.textContent = "视频加载失败，请刷新页面重试。";
  status.classList.add("error");
});
timeline.addEventListener("click", (e) => {
  if ((e.target as HTMLElement).classList.contains("mark")) return;
  const r = timeline.getBoundingClientRect();
  seek(((e.clientX - r.left) / r.width) * data.duration);
});
update();
