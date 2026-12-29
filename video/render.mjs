// Render studio.html frame by frame: node video/render.mjs [out.mp4]
//   --stills 0,2.6,8.5   write PNGs of those moments instead
// Needs Chromium (CHROMIUM=/path) and ffmpeg. dist/music.wav is added when it is there.
import { spawn, execFileSync } from "node:child_process";
import fs from "node:fs";
import http from "node:http";
import os from "node:os";
import path from "node:path";
import puppeteer from "puppeteer-core";

const ROOT = path.resolve(import.meta.dirname, "..");
const FPS = 60, JOBS = Math.min(8, Math.ceil(os.cpus().length / 2));
const args = process.argv.slice(2), stills = args[0] === "--stills" ? args[1].split(",").map(Number) : null;
const OUT = path.resolve(stills ? "dist/stills" : args[0] ?? "dist/texfont.mp4");
const TYPES = { ".html": "text/html", ".woff2": "font/woff2", ".otf": "font/otf", ".ttf": "font/ttf" };

const server = http.createServer((req, res) => {
  const file = path.join(ROOT, path.normalize(decodeURIComponent(new URL(req.url, "http://x").pathname)));
  fs.readFile(file, (err, data) => {
    res.writeHead(err ? 404 : 200, { "content-type": TYPES[path.extname(file)] ?? "application/octet-stream" });
    res.end(data);
  });
});
await new Promise(r => server.listen(0, "127.0.0.1", r));

async function open() {
  const browser = await puppeteer.launch({ executablePath: process.env.CHROMIUM ?? "chromium", args: ["--no-sandbox", "--font-render-hinting=none", "--disable-lcd-text", "--force-color-profile=srgb"] });
  const page = await browser.newPage();
  page.on("pageerror", e => { console.error(e); process.exit(1); });
  await page.setViewport({ width: 1920, height: 1080 });
  await page.goto(`http://127.0.0.1:${server.address().port}/video/studio.html?render`);
  await page.waitForFunction("window.ready");
  const shot = async t => { await page.evaluate(t => new Promise(r => { draw(t); requestAnimationFrame(() => requestAnimationFrame(r)); }), t); return page.screenshot({ type: "png", optimizeForSpeed: true }); };
  return { browser, page, shot };
}

const first = await open();
const film = await first.page.evaluate("film");
fs.mkdirSync(path.join(ROOT, "dist"), { recursive: true });
fs.writeFileSync(path.join(ROOT, "dist/film.json"), JSON.stringify(film));
if (stills) {
  fs.mkdirSync(OUT, { recursive: true });
  for (const t of stills) fs.writeFileSync(path.join(OUT, `${t.toFixed(2)}.png`), await first.shot(t));
  await first.browser.close();
} else {
  await first.browser.close();
  const frames = Math.round(film.end * FPS), tmp = fs.mkdtempSync(path.join(os.tmpdir(), "texfont-"));
  await Promise.all(Array.from({ length: JOBS }, async (_, j) => {
    const { browser, shot } = await open(), a = Math.floor(frames * j / JOBS), b = Math.floor(frames * (j + 1) / JOBS);
    const enc = spawn("ffmpeg", ["-y", "-v", "error", "-f", "image2pipe", "-framerate", FPS, "-c:v", "png", "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "14", "-pix_fmt", "yuv420p",
      "-vf", "scale=out_color_matrix=bt709:out_range=tv", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", path.join(tmp, `${j}.mp4`)], { stdio: ["pipe", "inherit", "inherit"] });
    for (let k = a; k < b; k++) if (!enc.stdin.write(await shot(k / FPS))) await new Promise(r => enc.stdin.once("drain", r));
    enc.stdin.end();
    await new Promise((ok, no) => enc.on("exit", c => c ? no(new Error("ffmpeg failed")) : ok()));
    await browser.close();
  }));
  fs.writeFileSync(path.join(tmp, "list"), Array.from({ length: JOBS }, (_, j) => `file '${j}.mp4'`).join("\n"));
  const music = path.join(ROOT, "dist/music.wav"), sound = fs.existsSync(music) ? ["-i", music, "-c:a", "aac", "-b:a", "256k", "-shortest"] : [];
  execFileSync("ffmpeg", ["-y", "-v", "error", "-f", "concat", "-i", path.join(tmp, "list"), ...sound, "-c:v", "copy", "-movflags", "+faststart", OUT], { stdio: "inherit" });
  fs.rmSync(tmp, { recursive: true });
  console.log(`${OUT}: ${frames} frames, ${(fs.statSync(OUT).size / 1e6).toFixed(1)} MB`);
}
server.close();
