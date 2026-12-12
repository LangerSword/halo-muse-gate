import fs from 'node:fs';
import {execFileSync as run} from 'node:child_process';
import {chromium} from 'playwright';

const F = 30;
const W = 1920, H = 1080;
const data = JSON.parse(fs.readFileSync('scenes.json'));
const gsapSrc = fs.readFileSync('node_modules/gsap/dist/gsap.min.js', 'utf8');
// The 3D layer is optional: a scene without `three` renders exactly as before.
let threeSrc = null;
try { threeSrc = fs.readFileSync('node_modules/three/build/three.min.js', 'utf8'); } catch {}
// Post-processing for the 3D layer, in dependency order (r128 ships these as scripts).
const threeAddons = {};
for (const p of ['examples/js/shaders/CopyShader.js', 'examples/js/shaders/LuminosityHighPassShader.js',
                 'examples/js/postprocessing/EffectComposer.js', 'examples/js/postprocessing/RenderPass.js',
                 'examples/js/postprocessing/ShaderPass.js', 'examples/js/postprocessing/MaskPass.js',
                 'examples/js/postprocessing/UnrealBloomPass.js']) {
  try { threeAddons[p] = fs.readFileSync('node_modules/three/' + p, 'utf8'); } catch {}
}
// ONLY=b02,b07 re-renders just those scenes and reuses the existing clips for the rest.
const only = (process.env.ONLY || '').split(',').filter(Boolean);
if (!only.length) fs.rmSync('out', {recursive: true, force: true});
fs.mkdirSync('out', {recursive: true});

function setup({s, F}) {
  const rep = n => {
    const r = n.repeat;
    if (!r) return [{...n, key: n.id, base: n.id, d: 0, x: n.x, y: n.y}];
    return Array.from({length: r.n}, (_, i) => {
      const c = i % r.cols, w = Math.floor(i / r.cols);
      let x = n.x + c * (r.dx || 0) + (w % 2) * (r.rowshift || 0),
        y = n.y + w * (r.dy || 0) + i * (r.diagy || 0), rot = 0;
      if (r.layout === 'arc') {
        const u = (c - (r.cols - 1) / 2) / ((r.cols - 1) / 2), k = 1 + w * .12;
        x = 960 + u * 820 * k - n.w / 2; y = 100 + w * 200 - 60 * u * u;
      }
      if (r.layout === 'ring') {
        const j = Math.floor(i / 16), a = (i % 16) / 16 * Math.PI * 2, R = 340 + j * 130;
        x = 960 + R * Math.cos(a) - n.w / 2; y = 540 + R * Math.sin(a) - n.h / 2;
        rot = a * 180 / Math.PI + 90;
      }
      const f = r.fills && r.fills[i % r.fills.length];
      return {...n, x, y, zi: (n.zi || 0) + i * (r.zstep || 0),
        key: n.id + '__' + i, base: n.id, d: i * (r.stagger || 0),
        fill: n.k === 'box' && f || n.fill,
        color: n.k === 'text' && f || n.color,
        init: {rotation: rot, ...n.init}};
    });
  };

  const root = document.getElementById('cam');
  const els = {cam: [root], cam2: [document.getElementById('cam2')]};
  const delay = new Map(), texts = new Map();

  for (const raw of s.nodes) for (const n of rep(raw)) for (let g = n.ghost || 0; g >= 0; g--) {
    const e = document.createElement('div');
    e.id = n.key + (g ? '_g' + g : '');
    e.dataset.node = JSON.stringify({k: n.k, color: n.color, on: n.on, size: n.size,
      bleed: n.bleed, deco: n.deco});
    Object.assign(e.style, {
      position: 'absolute', left: n.x + 'px', top: n.y + 'px',
      width: n.w + 'px', height: n.h + 'px', boxSizing: 'border-box',
      borderRadius: (n.r || 0) + 'px', background: n.fill || 'transparent',
      border: n.stroke ? '1px solid ' + n.stroke : 'none',
      zIndex: n.zi || 0, filter: n.blur ? `blur(${n.blur}px)` : 'none',
      whiteSpace: 'pre'
    });
    if (n.k === 'text') {
      Object.assign(e.style, {
        color: n.color, fontSize: n.size + 'px', fontWeight: n.weight || 400,
        lineHeight: (n.lh || Math.ceil(n.size * 1.3)) + 'px',
        letterSpacing: (n.ls || 0) + 'em', textAlign: n.align || 'left',
        fontFamily: n.font === 'mono' ? '"DejaVu Sans Mono", monospace'
          : n.font === 'serif' ? '"Noto Serif","Liberation Serif","Times New Roman",serif'
          : "'Inter','Noto Sans',system-ui,sans-serif"
      });
      e.textContent = n.type ? '' : n.text;
      texts.set(e, n.text);
    }
    if (n.k === 'svg') e.innerHTML = n.svg;
    // Anything the base styles do not cover: gradients, masks, shadows, blend modes,
    // backdrop filters, perspective. Kept generic so a scene can be as rich as CSS allows.
    if (n.style) Object.assign(e.style, n.style);

    const parent = n.parent === 'cam2' ? els.cam2[0]
      : n.parent ? document.getElementById(n.parent) : root;
    if (!parent) throw Error('missing parent ' + n.parent);
    const wrap = document.createElement('div');
    Object.assign(wrap.style, {position: 'absolute', left: 0, top: 0,
      zIndex: n.zi || 0, opacity: g ? [0, .3, .18, .08][g] : 1});
    parent.append(wrap);
    wrap.append(e);
    (els[n.base] ??= []).push(e);
    delay.set(e, n.d + g / F);
    gsap.set(e, n.init || {});
  }

  const tl = gsap.timeline({paused: true});
  for (const t of s.tweens) {
    if (!els[t.id]) throw Error('missing target ' + t.id);
    for (const e of els[t.id]) {
      const at = t.at + (delay.get(e) || 0);
      if (t.type) {
        const v = texts.get(e), o = {v: 0};
        tl.to(o, {v: v.length, duration: t.dur, ease: 'none',
          onUpdate() { e.textContent = v.slice(0, Math.floor(o.v + 1e-6)); }}, at);
      } else {
        tl.to(e, {...t.to, duration: t.dur, ease: t.ease}, at);
      }
    }
  }
  tl.to({}, {duration: .001}, s.dur);

  window.seek = f => {
    tl.time(f / F, false);
    document.getElementById('grain').style.backgroundPosition = `${f * 37 % 256}px ${f * 61 % 256}px`;
    if (window.threeSeek) window.threeSeek(f);
  };
  window.audit = () => {
    const lum = h => {
      const a = [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16) / 255)
        .map(v => v <= .04045 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4);
      return .2126 * a[0] + .7152 * a[1] + .0722 * a[2];
    };
    const errors = [];
    for (const e of document.querySelectorAll('[data-node]')) {
      const n = JSON.parse(e.dataset.node);
      if (n.k !== 'text' || n.deco || +getComputedStyle(e).opacity < .1) continue;
      if (n.size < 20) errors.push(e.id + ' SIZE');
      if (e.scrollWidth > e.clientWidth + 1 || e.scrollHeight > e.clientHeight + 1)
        errors.push(e.id + ' OVERFLOW');
      // Bounds are judged in layout space: undo the camera's scale/translate first, so a
      // deliberate push-in does not read as overflow.
      const b = e.getBoundingClientRect();
      const cm = new DOMMatrix(getComputedStyle(document.getElementById('cam')).transform);
      const k = cm.a || 1;
      const un = (v, t, c) => (v - c - t) / k + c;
      const L = un(b.left, cm.e, 960), R = un(b.right, cm.e, 960);
      const Tp = un(b.top, cm.f, 540), Bt = un(b.bottom, cm.f, 540);
      if (!n.bleed && (L < -0.5 || Tp < -0.5 || R > 1920.5 || Bt > 1080.5))
        errors.push(e.id + ' BOUNDS');
      if (!/^#[0-9A-F]{6}$/i.test(n.color || '') || !/^#[0-9A-F]{6}$/i.test(n.on || '')) {
        errors.push(e.id + ' COLOR'); continue;
      }
      const a = lum(n.color), c = lum(n.on);
      const q = (Math.max(a, c) + .05) / (Math.min(a, c) + .05);
      if (q < (n.size >= 24 ? 3 : 4.5)) errors.push(e.id + ' CONTRAST ' + q.toFixed(2));
    }
    return errors;
  };
}

function setupThree(spec) {
  // Deterministic 3D: every transform is a function of the frame number, never of a
  // clock, so seeking to frame f always paints the same picture.
  try {
    const THREE = window.THREE;
    const canvas = document.createElement('canvas');
    canvas.width = 1920; canvas.height = 1080;
    canvas.style.cssText = 'position:fixed;left:0;top:0;width:1920px;height:1080px;z-index:0;pointer-events:none';
    document.body.insertBefore(canvas, document.body.firstChild);

    const renderer = new THREE.WebGLRenderer({canvas, antialias: true, alpha: true});
    renderer.setPixelRatio(1);
    renderer.setSize(1920, 1080, false);
    const scene = new THREE.Scene();
    const camera = new THREE.PerspectiveCamera(spec.fov || 50, 1920 / 1080, 0.1, 200);
    const cp = spec.camera?.pos || [0, 0, 7];
    camera.position.set(cp[0], cp[1], cp[2]);

    const group = new THREE.Group();
    scene.add(group);
    for (const o of spec.objects || []) {
      let geo;
      if (o.kind === 'ico') geo = new THREE.IcosahedronGeometry(o.size || 1.6, o.detail ?? 1);
      else if (o.kind === 'torus') geo = new THREE.TorusGeometry(o.r || 1.8, o.tube || 0.06, 12, 96);
      else if (o.kind === 'octa') geo = new THREE.OctahedronGeometry(o.size || 1.4, 0);
      else continue;
      const mat = new THREE.MeshBasicMaterial({
        color: o.color || '#FF7A45', wireframe: o.wire !== false, transparent: true,
        opacity: o.opacity ?? 0.5,
      });
      const mesh = new THREE.Mesh(geo, mat);
      mesh.position.set(...(o.pos || [0, 0, 0]));
      mesh.userData = o;
      group.add(mesh);
    }

    window.threeSeek = f => {
      const t = f / 30;
      for (const m of group.children) {
        const o = m.userData;
        m.rotation.x = (o.rx || 0) * t;
        m.rotation.y = (o.ry || 0) * t;
        m.position.x = (o.pos?.[0] || 0) + (o.dx || 0) * Math.sin(t * (o.freq || 0.4));
        m.position.y = (o.pos?.[1] || 0) + (o.dy || 0) * Math.cos(t * (o.freq || 0.4));
      }
      if (spec.camera?.dz) camera.position.z = cp[2] + spec.camera.dz * t;
      camera.lookAt(0, 0, 0);
      renderer.render(scene, camera);
    };
    window.threeSeek(0);
  } catch (err) {
    // No WebGL in this environment: the DOM film still renders, so say so and continue.
    console.warn('three layer skipped:', err.message);
  }
}

function setupDoorWall(spec) {
  // A wall of glowing door frames in perspective: one frame per episode. The base
  // model leaves them dark, the adapter lights them, and the camera dollies in.
  // Everything is a function of the frame number, so a seek is exact.
  try {
    const THREE = window.THREE;
    const canvas = document.createElement('canvas');
    canvas.width = 1920; canvas.height = 1080;
    canvas.style.cssText = 'position:fixed;left:0;top:0;width:1920px;height:1080px;z-index:0;pointer-events:none';
    document.body.insertBefore(canvas, document.body.firstChild);

    const renderer = new THREE.WebGLRenderer({canvas, antialias: true, alpha: false});
    renderer.setPixelRatio(1);
    renderer.setSize(1920, 1080, false);
    renderer.setClearColor(new THREE.Color(spec.bg || '#0B0B0C'), 1);

    const scene = new THREE.Scene();
    scene.fog = new THREE.FogExp2(0x0B0B0C, spec.fog || 0.035);
    const camera = new THREE.PerspectiveCamera(spec.fov || 55, 1920 / 1080, 0.1, 200);

    const cols = spec.cols || 7, rows = spec.rows || 6;
    const gapX = spec.gapX || 1.55, gapY = spec.gapY || 1.75;
    const w = spec.doorW || 1.0, h = spec.doorH || 2.0;
    const lit = spec.lit || 0, openAt = spec.openAt ?? 0.2, stagger = spec.stagger ?? 0.035;
    const palette = spec.colors || ['#46D39A', '#FF7A45', '#6D8CFF'];

    const group = new THREE.Group();
    scene.add(group);
    const doors = [];
    const frameGeo = new THREE.EdgesGeometry(new THREE.BoxGeometry(w, h, 0.08));
    const panelGeo = new THREE.PlaneGeometry(w * 0.9, h * 0.9);
    for (let r = 0; r < rows; r++) {
      for (let c = 0; c < cols; c++) {
        const i = r * cols + c;
        const colour = new THREE.Color(palette[i % palette.length]);
        const frame = new THREE.LineSegments(
          frameGeo, new THREE.LineBasicMaterial({color: 0x2A2E36, transparent: true, opacity: 0.9}));
        frame.position.set((c - (cols - 1) / 2) * gapX, (r - (rows - 1) / 2) * gapY, 0);
        const panel = new THREE.Mesh(panelGeo, new THREE.MeshBasicMaterial(
          {color: colour, transparent: true, opacity: 0}));
        panel.position.z = 0.03;
        frame.add(panel);
        group.add(frame);
        doors.push({frame, panel, i});
      }
    }
    group.position.z = -2;
    group.rotation.y = spec.rotY || 0;

    let composer = null;
    if (spec.bloom && THREE.EffectComposer && THREE.UnrealBloomPass) {
      composer = new THREE.EffectComposer(renderer);
      composer.addPass(new THREE.RenderPass(scene, camera));
      const bloom = new THREE.UnrealBloomPass(new THREE.Vector2(1920, 1080),
                                              spec.bloom.strength ?? 0.9,
                                              spec.bloom.radius ?? 0.6,
                                              spec.bloom.threshold ?? 0.15);
      composer.addPass(bloom);
    }

    window.threeSeek = f => {
      const t = f / 30;
      camera.position.set(0, Math.sin(t * 0.15) * 0.3, (spec.camZ0 ?? 12) - t * (spec.camSpeed ?? 0.9));
      camera.lookAt(0, 0, group.position.z);
      for (const d of doors) {
        const on = d.i < lit && t > openAt + d.i * stagger;
        const k = on ? Math.min(1, (t - openAt - d.i * stagger) / 0.35) : 0;
        d.panel.material.opacity = 0.85 * k;
        d.frame.material.color.setHex(on ? 0x8A93A1 : 0x2A2E36);
      }
      group.rotation.y = (spec.rotY || 0) + Math.sin(t * 0.2) * 0.04;
      if (composer) composer.render(); else renderer.render(scene, camera);
    };
    window.threeSeek(0);
  } catch (err) {
    console.warn('door wall skipped:', err.message);
  }
}

const list = [];
let failed = false;

try {
  for (const s of data.scenes) {
    if (only.length && !only.includes(s.id)) {
      // Re-render mode: reuse what exists, skip what does not (a crashed earlier run).
      if (fs.existsSync(`out/${s.id}.mp4`)) list.push(`file '${s.id}.mp4'`);
      continue;
    }
    // One browser per scene. A shared browser accumulated enough GPU/heap state over a
    // few 1080p scenes that the renderer process crashed ("Target crashed"), and a
    // fresh launch costs about a second.
    const browser = await chromium.launch();
    const page = await browser.newPage({viewport: {width: W, height: H}, deviceScaleFactor: 1});
    page.on('pageerror', e => { console.error(s.id, e.message); failed = true; });
    const noise = `url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='256' height='256'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='.8' seed='7'/%3E%3C/filter%3E%3Crect width='256' height='256' filter='url(%23n)'/%3E%3C/svg%3E")`;
    await page.setContent(`<style>*{margin:0}body{overflow:hidden;background:${s.bg}}
      #cam,#cam2{position:absolute;width:${W}px;height:${H}px;transform-origin:${W / 2}px ${H / 2}px}
      .fx{position:fixed;inset:0;pointer-events:none;z-index:999}#grain{opacity:.035}</style>
      <div id=cam><div id=cam2></div></div>
      <div class=fx style="background:radial-gradient(transparent 55%,rgba(0,0,0,.12))"></div>
      <div class=fx id=grain></div>`);
    await page.evaluate(v => { document.getElementById('grain').style.backgroundImage = v; }, noise);
    await page.addScriptTag({content: gsapSrc});
    if (s.three && threeSrc) {
      await page.addScriptTag({content: threeSrc});
      if (s.three.bloom) {
        for (const src of Object.values(threeAddons)) await page.addScriptTag({content: src});
      }
      await page.evaluate(s.three.kind === 'doorWall' ? setupDoorWall : setupThree, s.three);
    }
    await page.evaluate(setup, {s, F});
    await page.evaluate(() => document.fonts.ready);

    const dir = 'out/' + s.id;
    fs.rmSync(dir, {recursive: true, force: true});
    fs.mkdirSync(dir, {recursive: true});
    const N = Math.round(s.dur * F);
    await page.evaluate(f => window.seek(f), Math.round((s.checkAt ?? s.dur - .2) * F));
    const errors = await page.evaluate(() => window.audit());
    if (errors.length) { failed = true; console.error(s.id, errors); }
    if (process.env.AUDIT_ONLY) {
      console.log('audit', s.id, errors.length ? 'FAIL' : 'ok');
      await page.screenshot({path: `${dir}/audit.png`});
      await page.close();
      await browser.close();
      continue;
    }
    await page.evaluate(() => window.seek(0));
    for (let f = 0; f < N; f++) {
      await page.evaluate(f => window.seek(f), f);
      await page.screenshot({path: `${dir}/${String(f).padStart(5, '0')}.png`});
    }
    run('ffmpeg', ['-y', '-v', 'error', '-framerate', String(F), '-i', dir + '/%05d.png',
      '-c:v', 'libx264', '-crf', '16', '-pix_fmt', 'yuv420p', '-r', String(F), '-an',
      `out/${s.id}.mp4`]);
    list.push(`file '${s.id}.mp4'`);
    await page.close();
    await browser.close();
    console.log('ok', s.id, N + ' frames');
  }
} finally {
}

if (process.env.AUDIT_ONLY) { process.exit(failed ? 1 : 0); }
fs.writeFileSync('out/list.txt', list.join('\n') + '\n');
run('ffmpeg', ['-y', '-v', 'error', '-f', 'concat', '-safe', '0', '-i', 'out/list.txt',
  '-c', 'copy', '-movflags', '+faststart', 'out/film.mp4']);

if (failed) { console.error('AUDIT FAILED'); process.exit(1); }
console.log('wrote out/film.mp4');