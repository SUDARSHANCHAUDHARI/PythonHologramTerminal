import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { spawnSync } from 'node:child_process';
process.on('uncaughtException', (e) => { console.error(e); process.exit(2); });

const pagePath = new URL('../../../ThreeJS/ThreeJSHologram/index.html', import.meta.url);
let src;
try { src = readFileSync(pagePath, 'utf8'); } catch (e) { console.error(`page unavailable: ${e.message}`); process.exit(2); }
const cut = (name) => {
  const m = src.match(new RegExp(`function ${name}\\([\\s\\S]*?\\n}\\n`));
  if (!m) throw new Error(`page function missing: ${name}`);
  return m[0];
};
try {
  const code = `${cut('beamFit')}\n${cut('hash1')}\n${cut('flicker')}\n${cut('frame')}`;
  const frameSrc = cut('frame');
  if (!frameSrc.includes('planet.rotation.y += dt * 0.25 * state.spin;') || !frameSrc.includes('spill.intensity = 3.2 * state.glow * on;')) throw new Error('per-frame scene updates missing');
  const control = process.argv.includes('--control');
  const py = spawnSync('python3', ['-B', 'hologram.py', '--dump', '180'], { encoding: 'utf8' });
  if (py.error || py.status !== 0) throw new Error(`python dump failed: ${py.stderr || py.status}`);
  const expected = JSON.parse(py.stdout);
  const run = new Function('control', `
    ${cut('beamFit')} ${cut('hash1')} ${cut('flicker')}
    let last = 0;
    const state = {power:1,reveal:0,spin:1,flick:0.2,glow:1,time:0};
    const holoUniforms={uTime:{},uReveal:{},uLevel:{},uGlitch:{}};
    const holoColor={};
    const planet={visible:false,rotation:{y:0}}, beamMesh={visible:false}, orbit={visible:false,rotation:{z:0}};
    const moon={position:{set(x,y,z){this.x=x;this.y=y;this.z=z;}}};
    const orbitMat={opacity:0,color:{copy(){}}}, glowMat={color:{copy(){return this},multiplyScalar(){}}};
    const poolMat={opacity:0,color:{copy(){}}}, spill={intensity:0,color:{copy(){}}}, bloom={strength:0};
    const controls={update(){}}, composer={render(){}}, requestAnimationFrame=()=>{}, reduceMotion={matches:false};
    const THREE={MathUtils:{clamp:(x,a,b)=>Math.min(b,Math.max(a,x))}};
    ${frameSrc}
    const rows=[];
    for(let i=0;i<180;i++){
      if(control && i===50) state.spin += 1e-7;
      frame((i+1)*1000/60);
      rows.push({time:state.time,reveal:holoUniforms.uReveal.value,level:holoUniforms.uLevel.value,glitch:holoUniforms.uGlitch.value,
        planetY:planet.rotation.y,orbitZ:orbit.rotation.z,moon:[moon.position.x,moon.position.y,moon.position.z],
        on:holoUniforms.uReveal.value*holoUniforms.uLevel.value,ringOn:orbitMat.opacity/0.5,
        spill:spill.intensity,pool:poolMat.opacity,bloom:bloom.strength});
    }
    return rows;
  `)(control);
  const within = (x, y) => {
    const d = Math.abs(x - y), rel = d / Math.max(Math.abs(x), Math.abs(y), Number.MIN_VALUE), TOL=1e-9;
    return (Number.isNaN(x) && Number.isNaN(y)) || d <= TOL || rel <= TOL;
  };
  for (let i=0;i<run.length;i++) for (const k of Object.keys(run[i])) {
    const aa=Array.isArray(run[i][k])?run[i][k]:[run[i][k]], bb=Array.isArray(expected[i][k])?expected[i][k]:[expected[i][k]];
    if (aa.length!==bb.length || aa.some((v,j)=>!within(v,bb[j]))) { console.error(`frame ${i} ${k}: page ${JSON.stringify(run[i][k])}, python ${JSON.stringify(expected[i][k])}`); process.exit(1); }
  }
  console.log(`js-twin ok: ${run.length} page frames, every value within 1e-9`);
} catch (e) { console.error(e); process.exit(2); }
