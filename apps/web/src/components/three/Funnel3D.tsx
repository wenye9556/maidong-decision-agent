"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import { Canvas, useFrame, useThree } from "@react-three/fiber";
import * as THREE from "three";
import { useDecisionStore } from "@/lib/store";

/**
 * 球场选秀夜 3D 漏斗（v2 重写）。
 * 叙事：28 颗篮球在左侧候场列队 → 逐个滚过四道发光闸（G1 场地 / G2 尺码 / G3 预算 / G4 保护）
 *       → 被淘汰的球在闸口弹飞出场淡出 → 决赛圈的球滚上右侧领奖台，金色光环。
 * - 篮球皮质纹+黑色接缝：程序化 CanvasTexture，无外部资产
 * - 木质球场地板：程序化纹理（木板+禁区漆线）
 * - 闸门计数用 CanvasTexture sprite 随事件流实时更新
 * - counts 与 DOM 信息等价；WebGL 不可用时 CSS 降级讲述同一套数字
 */

const GATE_X = [-4.2, -1.6, 1.0, 3.6];
const GATE_NAMES = ["G1 场地", "G2 尺码", "G3 预算", "G4 保护"];
const START_X = -8.2;
const PODIUM_X = 7.6;
const BALL_R = 0.27;
const COLOR_ALIVE = new THREE.Color("#ffffff");
const COLOR_REJECT = new THREE.Color("#d64541");
const COLOR_FINAL = new THREE.Color("#ffd9a0");

// ---------- 程序化纹理 ----------

function basketballTexture(): THREE.CanvasTexture {
  const c = document.createElement("canvas");
  c.width = 512;
  c.height = 256;
  const ctx = c.getContext("2d")!;
  // 皮质橙底 + 颗粒噪点
  const grad = ctx.createLinearGradient(0, 0, 0, 256);
  grad.addColorStop(0, "#e06a2b");
  grad.addColorStop(0.5, "#d35d22");
  grad.addColorStop(1, "#c55418");
  ctx.fillStyle = grad;
  ctx.fillRect(0, 0, 512, 256);
  for (let i = 0; i < 2600; i++) {
    const x = Math.random() * 512;
    const y = Math.random() * 256;
    ctx.fillStyle = Math.random() > 0.5 ? "rgba(0,0,0,0.05)" : "rgba(255,255,255,0.045)";
    ctx.fillRect(x, y, 1.4, 1.4);
  }
  // 黑色接缝线：竖直主缝 + 水平环缝 + 两侧弧缝
  ctx.strokeStyle = "#1c1009";
  ctx.lineWidth = 5;
  ctx.lineCap = "round";
  // 竖直缝（x=128 与 x=384，柱面展开后的两条经线）
  for (const x of [128, 384]) {
    ctx.beginPath();
    ctx.moveTo(x, 0);
    ctx.lineTo(x, 256);
    ctx.stroke();
  }
  // 水平环缝
  ctx.beginPath();
  ctx.moveTo(0, 128);
  ctx.lineTo(512, 128);
  ctx.stroke();
  // 弧缝（两端抛物线）
  for (const cx of [0, 256, 512]) {
    ctx.beginPath();
    ctx.moveTo(cx - 52, 0);
    ctx.quadraticCurveTo(cx, 128, cx - 52, 256);
    ctx.stroke();
  }
  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.anisotropy = 4;
  return tex;
}

function courtTexture(): THREE.CanvasTexture {
  const c = document.createElement("canvas");
  c.width = 1024;
  c.height = 512;
  const ctx = c.getContext("2d")!;
  // 木板底
  ctx.fillStyle = "#d9a05b";
  ctx.fillRect(0, 0, 1024, 512);
  for (let row = 0; row < 8; row++) {
    for (let col = 0; col < 6; col++) {
      const x = col * 172 + (row % 2) * 86;
      const y = row * 64;
      const shade = 0.92 + Math.random() * 0.14;
      ctx.fillStyle = `rgb(${Math.round(217 * shade)}, ${Math.round(160 * shade)}, ${Math.round(91 * shade)})`;
      ctx.fillRect(x, y, 170, 62);
      // 木纹
      ctx.strokeStyle = "rgba(120, 80, 40, 0.12)";
      ctx.lineWidth = 1;
      for (let g = 0; g < 4; g++) {
        ctx.beginPath();
        ctx.moveTo(x, y + 10 + g * 13 + Math.random() * 4);
        ctx.bezierCurveTo(x + 50, y + 8 + g * 13, x + 110, y + 14 + g * 13, x + 170, y + 10 + g * 13);
        ctx.stroke();
      }
    }
  }
  // 半透明暖色罩层统一色调
  ctx.fillStyle = "rgba(232, 152, 92, 0.08)";
  ctx.fillRect(0, 0, 1024, 512);
  // 中场圈 + 线（白漆）
  ctx.strokeStyle = "rgba(255, 252, 246, 0.85)";
  ctx.lineWidth = 6;
  ctx.beginPath();
  ctx.arc(512, 256, 92, 0, Math.PI * 2);
  ctx.stroke();
  ctx.beginPath();
  ctx.moveTo(512, 0);
  ctx.lineTo(512, 512);
  ctx.stroke();
  // 禁区（橙色漆区 + 白线）——左
  ctx.fillStyle = "rgba(214, 90, 40, 0.35)";
  ctx.fillRect(0, 176, 150, 160);
  ctx.strokeRect(0, 176, 150, 160);
  // 禁区——右
  ctx.fillRect(874, 176, 150, 160);
  ctx.strokeRect(874, 176, 150, 160);
  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.anisotropy = 8;
  return tex;
}

function gateLabelTexture(name: string, before: number | null, after: number | null): THREE.CanvasTexture {
  const c = document.createElement("canvas");
  c.width = 512;
  c.height = 192;
  const ctx = c.getContext("2d")!;
  ctx.clearRect(0, 0, 512, 192);
  ctx.fillStyle = "rgba(20, 12, 8, 0.78)";
  ctx.beginPath();
  ctx.roundRect(56, 18, 400, 156, 22);
  ctx.fill();
  ctx.strokeStyle = "rgba(255, 190, 120, 0.7)";
  ctx.lineWidth = 3;
  ctx.stroke();
  ctx.fillStyle = "#ffb46e";
  ctx.font = "bold 54px system-ui, sans-serif";
  ctx.textAlign = "center";
  ctx.fillText(name, 256, 88);
  ctx.fillStyle = "#fff3e4";
  ctx.font = "bold 46px system-ui, sans-serif";
  const counts = before != null && after != null ? `${before} → ${after}` : "…";
  ctx.fillText(counts, 256, 152);
  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
}

// ---------- 球 ----------

interface BallState {
  layer: number; // 已通过的闸数 0..4；淘汰球定格在死亡层
  out: boolean;
  angle: number;
  laneSeed: number; // z 向随机偏移
  spinSeed: number;
  isStar: boolean;
}

function useBallTargets(counts: number[], total: number) {
  return useMemo(() => {
    const c = counts.length >= 5 ? counts : null;
    const arr: { layer: number; out: boolean }[] = [];
    for (let i = 0; i < total; i++) {
      if (!c) {
        arr.push({ layer: 0, out: false });
        continue;
      }
      if (i < c[4]) arr.push({ layer: 4, out: false });
      else if (i < c[3]) arr.push({ layer: 3, out: true });
      else if (i < c[2]) arr.push({ layer: 2, out: true });
      else if (i < c[1]) arr.push({ layer: 1, out: true });
      else arr.push({ layer: 0, out: true });
    }
    return arr;
  }, [counts, total]);
}

/** 目标世界坐标：layer 决定 x（候场/各闸后/领奖台），out 决定是否弹飞 */
function ballHome(layer: number, out: boolean, laneSeed: number, idx: number): { x: number; z: number } {
  const zLane = (laneSeed - 0.5) * 2.4;
  if (out) {
    // 弹飞：向前（+z 朝观众席）冲出场外
    const gx = GATE_X[Math.min(3, Math.max(0, layer))];
    return { x: gx + 0.4 + laneSeed * 1.2, z: 5.2 + laneSeed * 2.4 };
  }
  if (layer >= 4) {
    // 领奖台：阶梯站位
    const step = idx % 3;
    return { x: PODIUM_X + (step - 1) * 0.72, z: (Math.floor(idx / 3) % 2) * 0.8 - 0.4 };
  }
  if (layer === 0) {
    // 左侧候场列队：两排
    const row = idx % 2;
    const col = Math.floor(idx / 2);
    return { x: START_X - (col % 4) * 0.72, z: row * 1.1 - 0.55 + (col % 3) * 0.14 };
  }
  // 已过 layer 道闸：停在第 layer 道闸后的缓冲区
  const gx = GATE_X[layer - 1];
  const jitter = ((idx * 7919) % 100) / 100;
  return { x: gx + 1.1 + jitter * 0.9, z: zLane * 0.7 };
}

function blobShadowTexture(): THREE.CanvasTexture {
  const c = document.createElement("canvas");
  c.width = 128;
  c.height = 128;
  const ctx = c.getContext("2d")!;
  const g = ctx.createRadialGradient(64, 64, 6, 64, 64, 62);
  g.addColorStop(0, "rgba(60, 35, 18, 0.42)");
  g.addColorStop(0.55, "rgba(60, 35, 18, 0.18)");
  g.addColorStop(1, "rgba(60, 35, 18, 0)");
  ctx.fillStyle = g;
  ctx.fillRect(0, 0, 128, 128);
  return new THREE.CanvasTexture(c);
}

function Balls({ counts, starIds }: { counts: number[]; starIds: number[] }) {
  const meshRef = useRef<THREE.InstancedMesh>(null);
  const starRef = useRef<THREE.InstancedMesh>(null);
  const shadowRef = useRef<THREE.InstancedMesh>(null);
  const { invalidate } = useThree();
  const dummy = useMemo(() => new THREE.Object3D(), []);
  const starDummy = useMemo(() => new THREE.Object3D(), []);
  const shadowDummy = useMemo(() => new THREE.Object3D(), []);
  const blobTex = useMemo(() => blobShadowTexture(), []);
  const total = counts[0] ?? 28;
  const targets = useBallTargets(counts, total);
  const ballTex = useMemo(() => basketballTexture(), []);

  const balls = useRef<BallState[]>([]);
  const posNow = useRef<{ x: number; z: number; scale: number }[]>([]);
  if (balls.current.length !== total) {
    balls.current = Array.from({ length: total }, (_, i) => ({
      layer: 0,
      out: false,
      angle: 0,
      laneSeed: ((i * 6271) % 100) / 100,
      spinSeed: ((i * 3313) % 100) / 100,
      isStar: starIds.includes(i),
    }));
    posNow.current = Array.from({ length: total }, (_, i) => {
      const home = ballHome(0, false, ((i * 6271) % 100) / 100, i);
      return { x: home.x, z: home.z, scale: 1 };
    });
  }

  // counts 变化时泵动画窗口
  const animStart = useRef(performance.now());
  const animFrom = useRef(posNow.current.map((p) => ({ ...p })));
  useEffect(() => {
    animFrom.current = posNow.current.map((p) => ({ ...p }));
    animStart.current = performance.now();
    const end = performance.now() + 2600;
    let raf: number;
    const pump = () => {
      invalidate();
      if (performance.now() < end) raf = requestAnimationFrame(pump);
    };
    raf = requestAnimationFrame(pump);
    return () => cancelAnimationFrame(raf);
  }, [counts, invalidate]);

  useFrame(({ pointer, camera, clock }) => {
    camera.position.x = 0.4 + pointer.x * 0.9;
    camera.position.y = 7.6 + pointer.y * 0.5;
    camera.position.z = 11.8;
    camera.lookAt(0.4, 0.2, 0.4);

    const mesh = meshRef.current;
    if (!mesh) return;
    const elapsed = performance.now() - animStart.current;
    const tSec = clock.getElapsedTime();

    for (let i = 0; i < balls.current.length; i++) {
      const ball = balls.current[i];
      const target = targets[i] ?? { layer: 0, out: false };
      const home = ballHome(target.layer, target.out, ball.laneSeed, i);
      const from = animFrom.current[i] ?? posNow.current[i];

      // 错峰滚动：每球延迟与距离成比例，先跳一下（过闸）再滚到位
      const delay = (i % 8) * 90;
      const dx = home.x - from.x;
      const dist = Math.hypot(dx, home.z - from.z);
      const dur = Math.max(500, 380 + dist * 210);
      const rawT = Math.min(1, Math.max(0, (elapsed - delay) / dur));
      // easeInOutCubic
      const t = rawT < 0.5 ? 4 * rawT * rawT * rawT : 1 - Math.pow(-2 * rawT + 2, 3) / 2;

      const x = from.x + dx * t;
      const z = from.z + (home.z - from.z) * t;
      // 滚动弧线：移动中弹跳（像运球过场），到位后静止或微呼吸
      const moving = rawT > 0 && rawT < 1;
      const dribble = moving ? Math.abs(Math.sin(rawT * Math.PI * 3)) * 0.34 : 0;
      const idle = !moving ? Math.sin(tSec * 1.4 + ball.spinSeed * 9) * 0.012 : 0;
      let y = BALL_R + dribble + idle;

      // 淘汰球：先红闪，再向外弹出、缩小淡出
      let scale = 1;
      if (target.out) {
        const ejectT = Math.max(0, (rawT - 0.45) / 0.55);
        y += ejectT * ejectT * 1.7;
        scale = Math.max(0.001, 1 - Math.max(0, ejectT - 0.35) * 1.6);
      }
      if (target.layer >= 4 && !target.out) {
        // 领奖台上的球抬高到台阶
        y += 0.34 + (i % 3) * 0.3;
      }

      dummy.position.set(x, y, z);
      // 滚动旋转：x 向移动绕 z 轴滚
      dummy.rotation.set(0, ball.spinSeed * Math.PI * 2, -x * 1.8 + ball.spinSeed * 3);
      dummy.scale.setScalar(scale);
      dummy.updateMatrix();
      mesh.setMatrixAt(i, dummy.matrix);

      const col = target.out
        ? COLOR_ALIVE.clone().lerp(COLOR_REJECT, Math.min(1, rawT * 2))
        : target.layer >= 4
          ? COLOR_ALIVE.clone().lerp(COLOR_FINAL, 0.65)
          : COLOR_ALIVE;
      mesh.setColorAt(i, col);

      posNow.current[i] = { x, z, scale };

      if (starRef.current) {
        if (ball.isStar && scale > 0.5) {
          starDummy.position.set(x, y, z);
          starDummy.rotation.set(Math.PI / 2.6, 0, tSec * 0.9);
          starDummy.scale.setScalar(scale);
        } else {
          starDummy.position.set(0, -100, 0);
          starDummy.scale.setScalar(0.001);
        }
        starDummy.updateMatrix();
        starRef.current.setMatrixAt(i, starDummy.matrix);
      }

      // blob shadow：贴地椭圆阴影，随球高度变淡变小——比 shadow map 便宜一个量级且软渲染不卡
      if (shadowRef.current) {
        const heightFade = Math.max(0.25, 1 - (y - BALL_R) * 0.5);
        shadowDummy.position.set(x, 0.015, z);
        shadowDummy.rotation.set(-Math.PI / 2, 0, 0);
        shadowDummy.scale.setScalar(scale * heightFade);
        if (target.out && scale < 0.3) shadowDummy.scale.setScalar(0.001);
        shadowDummy.updateMatrix();
        shadowRef.current.setMatrixAt(i, shadowDummy.matrix);
      }
    }
    mesh.instanceMatrix.needsUpdate = true;
    if (mesh.instanceColor) mesh.instanceColor.needsUpdate = true;
    if (starRef.current) starRef.current.instanceMatrix.needsUpdate = true;
    if (shadowRef.current) shadowRef.current.instanceMatrix.needsUpdate = true;
  });

  return (
    <>
      <instancedMesh ref={shadowRef} args={[undefined, undefined, total]} frustumCulled={false}>
        <planeGeometry args={[BALL_R * 2.6, BALL_R * 2.6]} />
        <meshBasicMaterial map={blobTex} transparent depthWrite={false} />
      </instancedMesh>
      <instancedMesh ref={meshRef} args={[undefined, undefined, total]} frustumCulled={false}>
        <sphereGeometry args={[BALL_R, 28, 20]} />
        <meshStandardMaterial map={ballTex} roughness={0.62} metalness={0.02} />
      </instancedMesh>
      <instancedMesh ref={starRef} args={[undefined, undefined, total]} frustumCulled={false}>
        <torusGeometry args={[BALL_R * 1.28, 0.022, 8, 24]} />
        <meshStandardMaterial emissive="#8b5cf6" emissiveIntensity={1.1} color="#8b5cf6" />
      </instancedMesh>
    </>
  );
}

// ---------- 闸门 ----------

function Gate({ x, name, before, after, active }: { x: number; name: string; before: number | null; after: number | null; active: boolean }) {
  const tex = useMemo(() => gateLabelTexture(name, before, after), [name, before, after]);
  const glowColor = active ? "#ff9e4f" : "#e8b98a";
  return (
    <group position={[x, 0, 0]}>
      {/* 门柱 */}
      {[-1.9, 1.9].map((z) => (
        <mesh key={z} position={[0, 1.15, z]}
>
          <boxGeometry args={[0.12, 2.3, 0.12]} />
          <meshStandardMaterial color="#5a3a24" roughness={0.5} metalness={0.3} />
        </mesh>
      ))}
      {/* 横梁 */}
      <mesh position={[0, 2.32, 0]}
>
        <boxGeometry args={[0.12, 0.12, 3.92]} />
        <meshStandardMaterial color="#5a3a24" roughness={0.5} metalness={0.3} />
      </mesh>
      {/* 光幕 */}
      <mesh position={[0, 1.1, 0]} rotation={[0, Math.PI / 2, 0]}>
        <planeGeometry args={[3.7, 2.1]} />
        <meshBasicMaterial color={glowColor} transparent opacity={active ? 0.16 : 0.07} side={THREE.DoubleSide} depthWrite={false} />
      </mesh>
      {/* 顶部发光条 */}
      <mesh position={[0, 2.32, 0]}>
        <boxGeometry args={[0.16, 0.05, 3.96]} />
        <meshBasicMaterial color={glowColor} />
      </mesh>
      {/* 计数牌 */}
      <mesh position={[0, 3.15, 0]}>
        <planeGeometry args={[2.2, 0.82]} />
        <meshBasicMaterial map={tex} transparent depthWrite={false} />
      </mesh>
    </group>
  );
}

// ---------- 领奖台 ----------

function Podium() {
  return (
    <group position={[PODIUM_X, 0, 0]}>
      {[0, 1, 2].map((step) => (
        <mesh key={step} position={[(step - 1) * 0.72, 0.1 + step * 0.15, 0]}
>
          <cylinderGeometry args={[0.42, 0.48, 0.2 + step * 0.3, 24]} />
          <meshStandardMaterial color={step === 2 ? "#f0c060" : "#d9a05b"} roughness={0.35} metalness={0.4} />
        </mesh>
      ))}
      {/* 决赛圈金色地环 */}
      <mesh position={[0, 0.02, 0]} rotation={[-Math.PI / 2, 0, 0]}>
        <ringGeometry args={[1.5, 1.72, 48]} />
        <meshBasicMaterial color="#ffc46e" transparent opacity={0.55} side={THREE.DoubleSide} />
      </mesh>
    </group>
  );
}

// ---------- 场景 ----------

function SceneContent({ counts, starIds }: { counts: number[]; starIds: number[] }) {
  const floorTex = useMemo(() => courtTexture(), []);
  const c = counts.length >= 5 ? counts : null;

  return (
    <>
      <ambientLight intensity={0.72} color="#fff1e0" />
      <directionalLight
        position={[5, 10, 6]}
        intensity={1.6}
        color="#ffe8cf"
      />
      <directionalLight position={[-6, 5, -4]} intensity={0.4} color="#ffd9b0" />
      {/* 球场地板 */}
      <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0, 0.6]}
>
        <planeGeometry args={[24, 13]} />
        <meshStandardMaterial map={floorTex} roughness={0.55} metalness={0.05} />
      </mesh>
      {/* 远景雾气靠 toneMapping，地面边缘渐暗 */}
      {GATE_X.map((x, i) => (
        <Gate
          key={i}
          x={x}
          name={GATE_NAMES[i]}
          before={c ? c[i] : null}
          after={c ? c[i + 1] : null}
          active={c != null}
        />
      ))}
      <Podium />
      <Balls counts={counts} starIds={starIds} />
    </>
  );
}

/** 纯渲染器：counts 经 props 传入（信息等价原则由调用方保证 DOM 备选） */
export function Funnel3DCanvas({ counts, starIds = [] }: { counts: number[]; starIds?: number[] }) {
  return (
    <Canvas
      frameloop="demand"
      role="img"
      aria-label={`${counts[0] ?? 28} 颗篮球经过四道闸的选秀示意，具体计数和拒绝理由见相邻 DOM 内容`}
      dpr={[1, 1.5]}
      gl={{
        antialias: true,
        preserveDrawingBuffer: true,
        toneMapping: THREE.ACESFilmicToneMapping,
        toneMappingExposure: 1.12,
      }}
      camera={{ fov: 38, position: [0.4, 7.6, 11.8] }}
      style={{ background: "linear-gradient(#f7f2ea, #efe3d0)", borderRadius: 12 }}
    >
      <SceneContent counts={counts} starIds={starIds} />
    </Canvas>
  );
}

function CSSFallback({ counts, starIds }: { counts: number[]; starIds: number[] }) {
  const total = counts[0] ?? 28;
  const display = counts.length >= 5 ? counts : [total, total, total, total, total];
  const gates = ["全部", "G1 场地", "G2 尺码", "G3 预算", "G4 保护"];
  return (
    <div className="rounded-xl bg-[var(--color-surface-raised)] px-4 py-4" role="img" aria-label={`2D 漏斗降级视图：${display.join(" → ")}；球星偏好候选 ${starIds.length} 个`}>
      <div className="flex items-center justify-around">
        {display.map((n, i) => (
          <div key={i} className="flex flex-col items-center gap-2">
            <div
              className="flex items-center justify-center rounded-full border transition-all"
              style={{
                width: 96 - i * 13,
                height: 96 - i * 13,
                borderColor: i === display.length - 1 ? "var(--color-accent-primary)" : "rgba(232, 98, 44, 0.35)",
                boxShadow: i === display.length - 1 ? "0 0 24px rgba(232, 98, 44, 0.2)" : "none",
              }}
            >
              <span className="font-bold text-[var(--color-accent-primary)]" style={{ fontSize: 28 - i * 2 }}>
                {n}
              </span>
            </div>
            <span className="text-[10px] text-[var(--color-text-muted)]">{gates[i]}</span>
          </div>
        ))}
      </div>
      <div className="mt-3 text-center text-[10px] leading-4 text-[var(--color-text-muted)]">
        紫环 = 球星偏好候选（{starIds.length || "无"}）；加成不能越过硬闸
      </div>
    </div>
  );
}

/** 自适应包装：WebGL 不可用/失败 → CSS 信息等价降级 */
export default function Funnel3D({ counts, starIds = [] }: { counts: number[]; starIds?: number[] }) {
  const [webglFailed, setWebglFailed] = useState(false);
  const enabled3D = useDecisionStore((s) => s.enabled3D);

  useEffect(() => {
    try {
      const canvas = document.createElement("canvas");
      const gl = canvas.getContext("webgl2") || canvas.getContext("webgl");
      if (!gl) setWebglFailed(true);
      else gl.getExtension("WEBGL_lose_context")?.loseContext();
    } catch {
      setWebglFailed(true);
    }
  }, []);

  if (webglFailed || !enabled3D) {
    return <CSSFallback counts={counts} starIds={starIds} />;
  }

  return (
    <div className="h-80 w-full overflow-hidden rounded-xl shadow-l1">
      <Funnel3DCanvas counts={counts} starIds={starIds} />
    </div>
  );
}
