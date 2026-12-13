// The 42-doors film: world + camera + DOM overlay + score -> one MP4.
//
//   node film/render3d.mjs                # every beat
//   ONLY=b02,b07 node film/render3d.mjs    # just those, reusing the rest
//   AUDIT_ONLY=1 node film/render3d.mjs    # layout checks, no frames
//
// Deterministic by construction: every frame is a function of the frame number.
// One browser per beat, because a long-lived one crashed the renderer on this machine.
import fs from 'node:fs';
import {execFileSync as run} from 'node:child_process';
import {chromium} from 'playwright';
import {BEATS, cameraAt} from './choreo.mjs';
import {buildWorld} from './world.mjs';
import {overlayFor} from './type.mjs';

const F = 30, W = 1920, H = 1080;
const INK = '#0B0B0C', PAPER = '#F4F2ED';

const threeSrc = fs.readFileSync('node_modules/three/build/three.min.js', 'utf8');
// The three modules have no imports, so their source can run in the page once the
// `export` keywords are stripped. One bundle, one global.
// Each module gets its own function scope (they reuse names like INK) and exports only
// its public names into one global.
const MODULES = [['world.mjs', ['buildWorld']], ['choreo.mjs', ['BEATS', 'cameraAt']],
                 ['type.mjs', ['overlayFor']]];
const bundle = MODULES.map(([f, names]) => {
  const src = fs.readFileSync(f, 'utf8')
    .replace(/^export default .*$/gm, '')   // `default x;` would be a syntax error
    .replace(/^export\s+/gm, '');
  return `(function(){\n${src}\nObject.assign(window.__film = window.__film || {}, {${names.join(',')}});\n})();`;
}).join('\n');

const only = (process.env.ONLY || '').split(',').filter(Boolean);
fs.mkdirSync('out', {recursive: true});

function setupPage({beatId, is3d, cols}) {
  // Runs in the page. Builds the overlay, and for 3D beats the world and the renderer.
  const film = window.__film;
  const ov = document.getElementById('ov');
  const els = [];
  for (const n of film.overlayFor(beatId) || []) {
    const e = document.createElement('div');
    Object.assign(e.style, {
      position: 'absolute', left: n.x + 'px', top: n.y + 'px', width: n.w + 'px',
      height: (n.h || Math.ceil(n.size * 1.5)) + 'px', color: n.color,
      fontSize: n.size + 'px', fontWeight: n.weight || 400,
      lineHeight: (n.lh || Math.ceil(n.size * 1.4)) + 'px',
      letterSpacing: (n.ls || 0) + 'em', textAlign: n.align || 'left',
      fontFamily: n.font === 'mono' ? '"DejaVu Sans Mono", monospace' : "'Inter','Noto Sans',sans-serif",
      whiteSpace: 'pre', opacity: 0,
    });
    e.textContent = n.text;
    ov.append(e);
    els.push({el: e, start: 6 + els.length * 5});
  }
  if (!is3d) {
    window.seek = f => {
      for (const {el, start} of els) el.style.opacity = Math.max(0, Math.min(1, (f - start) / 12));
    };
    window.seek(0);
    return;
  }
  const canvas = document.getElementById('c');
  const renderer = new THREE.WebGLRenderer({canvas, antialias: true});
  renderer.setPixelRatio(1);
  renderer.setSize(1920, 1080, false);
  const world = film.buildWorld(THREE, {openSchedule: i => 570 + i * 10});
  window.seek = f => {
    world.update(f);
    const c = film.cameraAt(f);
    if (c) {
      world.camera.position.set(c.position[0], c.position[1], c.position[2]);
      world.camera.lookAt(c.lookAt[0], c.lookAt[1], c.lookAt[2]);
      world.camera.fov = c.fov;
      world.camera.updateProjectionMatrix();
    }
    renderer.render(world.scene, world.camera);
    for (const {el, start} of els) el.style.opacity = Math.max(0, Math.min(1, (f - start) / 12));
  };
  window.seek(0);
}

const list = [];
for (const b of BEATS) {
  if (only.length && !only.includes(b.id)) {
    if (fs.existsSync(`out/${b.id}.mp4`)) list.push(`file '${b.id}.mp4'`);
    continue;
  }
  const is3d = b.kind !== 'paper';
  const bg = is3d ? INK : PAPER;
  const browser = await chromium.launch();
  const page = await browser.newPage({viewport: {width: W, height: H}, deviceScaleFactor: 1});
  await page.setContent(`<style>*{margin:0}html,body{background:${bg};overflow:hidden}
    #c{position:absolute;left:0;top:0;width:${W}px;height:${H}px}
    #ov{position:absolute;inset:0}</style>
    <canvas id=c width=${W} height=${H}></canvas><div id=ov></div>`);
  await page.addScriptTag({content: threeSrc});
  await page.addScriptTag({content: bundle});
  await page.evaluate(setupPage, {beatId: b.id, is3d, cols: 7});

  if (process.env.AUDIT_ONLY) {
    const problems = await page.evaluate(() => {
      const bad = [];
      for (const e of document.querySelectorAll('#ov div')) {
        const r = e.getBoundingClientRect();
        if (r.left < 0 || r.top < 0 || r.right > 1920 || r.bottom > 1080) bad.push(e.textContent.slice(0, 20) + ' BOUNDS');
        if (e.scrollWidth > e.clientWidth + 1) bad.push(e.textContent.slice(0, 20) + ' OVERFLOW');
      }
      return bad;
    });
    console.log('audit', b.id, problems.length ? problems : 'ok');
    await page.close();
    await browser.close();
    continue;
  }

  const dir = `out/${b.id}`;
  fs.rmSync(dir, {recursive: true, force: true});
  fs.mkdirSync(dir, {recursive: true});
  const N = b.endFrame - b.startFrame + 1;
  for (let i = 0; i < N; i++) {
    const f = b.startFrame + i;
    await page.evaluate(f => window.seek(f), f);
    await page.screenshot({path: `${dir}/${String(i).padStart(5, '0')}.png`});
  }
  run('ffmpeg', ['-y', '-v', 'error', '-framerate', String(F), '-i', dir + '/%05d.png',
    '-c:v', 'libx264', '-crf', '17', '-pix_fmt', 'yuv420p', '-r', String(F), '-an',
    `out/${b.id}.mp4`]);
  list.push(`file '${b.id}.mp4'`);
  await page.close();
  await browser.close();
  console.log('ok', b.id, N, 'frames');
}

if (process.env.AUDIT_ONLY) process.exit(0);

fs.writeFileSync('out/list3d.txt', list.join('\n') + '\n');
run('ffmpeg', ['-y', '-v', 'error', '-f', 'concat', '-safe', '0', '-i', 'out/list3d.txt',
  '-c', 'copy', 'out/film-42doors-silent.mp4']);
if (fs.existsSync('out/score.wav')) {
  run('ffmpeg', ['-y', '-v', 'error', '-i', 'out/film-42doors-silent.mp4', '-i', 'out/score.wav',
    '-c:v', 'copy', '-c:a', 'aac', '-b:a', '192k', '-shortest', 'out/film-42doors.mp4']);
  console.log('wrote out/film-42doors.mp4 (with score)');
} else {
  console.log('wrote out/film-42doors-silent.mp4 (no score.wav yet)');
}
